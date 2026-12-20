"""CPU-only optional second opinion and accompaniment separation."""

from pathlib import Path
from functools import lru_cache
import hashlib, urllib.request
import numpy as np
from scipy.signal import resample_poly
from scipy.ndimage import gaussian_filter1d
from scipy.special import softmax
from neural import (
    DT,
    ROOT,
    predict,
    decode_scores,
    recover_returns,
    inspect_segments,
    NAMES,
)


@lru_cache(maxsize=3)
def net(path):
    import onnxruntime as ort

    config = ort.SessionOptions()
    config.intra_op_num_threads = 3
    config.log_severity_level = 3
    return ort.InferenceSession(str(path), config, providers=["CPUExecutionProvider"])


def weights(folder, stem):
    checks = {
        "vocals": "24cef84aedcd1fe87c0b743ef3370ad34dc1fabf6c9014d6128a75a538c7b668",
        "accompaniment": "d14cea55793cc531a5875f5f4da08207d1c5ab9292e8e0099a104eecb014fcc0",
    }
    folder.mkdir(exist_ok=True, parents=True)
    p = folder / (stem + ".onnx")

    def good(file):
        return (
            file.is_file()
            and hashlib.sha256(file.read_bytes()).hexdigest() == checks[stem]
        )

    if not good(p):
        tmp = p.with_suffix(".part")
        url = (
            "https://huggingface.co/csukuangfj/sherpa-onnx-spleeter-2stems-fp16/resolve/main/"
            + stem
            + ".fp16.onnx"
        )
        try:
            with urllib.request.urlopen(url, timeout=35) as src, tmp.open("wb") as out:
                while block := src.read(1024**2):
                    out.write(block)
                    if out.tell() > 25000000:
                        raise ValueError("size")
            if not good(tmp):
                raise ValueError("weight mismatch")
            tmp.replace(p)
        finally:
            tmp.unlink(missing_ok=True)
    return net(p)


def separate(y, folder, progress):
    import librosa

    nets = [weights(folder, k) for k in ("vocals", "accompaniment")]
    # Half-rate signal, same physical window / bin frequencies as the 44.1k front end.
    stride = 512 * 512
    pad = 512 * 32
    out = np.zeros_like(y)
    for i in range(0, len(y), stride):
        if not progress("分离人声与伴奏 · %d%%" % (i * 100 / len(y))):
            raise InterruptedError
        a = max(0, i - pad)
        b = min(len(y), i + stride + pad)
        z = librosa.stft(y[a:b], n_fft=2048, hop_length=512)
        # Overlap context at block boundaries; feed fixed 512-frame slices.
        mag = 2 * abs(z[:1024].T)
        mask = np.empty_like(mag)
        for t in range(0, len(mag), 448):
            if t and t + 32 >= len(mag):
                break
            buf = np.zeros((2, 1, 512, 1024), np.float32)
            x = mag[t : t + 512]
            buf[:, 0, : len(x)] = x
            u, v = [m.run(None, {"x": buf})[0][:, 0, : len(x)] ** 2 for m in nets]
            start = 32 if t else 0
            mask[t + start : t + len(x)] = (u / (u + v + 1e-9)).mean(0)[start:]
        z[:1024] *= mask.T
        z[-1] = 0
        wave = librosa.istft(z, hop_length=512, length=b - a)
        n = min(len(y) - i, stride)
        out[i : i + n] = wave[i - a : i - a + n]
    return y - out, out


def second(y, n):
    model = net(ROOT / "crema_chords.onnx")
    # Exactly aligned 4096/44100 frames. Bound peak memory with context overlap.
    result = []
    for i in range(0, n, 300):
        a = max(0, i - 24)
        b = min(n, i + 324)
        chunk = resample_poly(y[a * 2048 : b * 2048], 2, 1)
        chunk = np.pad(chunk, (0, (b - a) * 4096 - len(chunk)))
        r = model.run(["chord_root"], {"audio": chunk[None]})[0]
        result.append(r[i - a : i - a + min(300, n - i)])
    return np.vstack(result)


def beats(y):
    import librosa

    bpm, frames = librosa.beat.beat_track(y=y, sr=22050, hop_length=512)
    return int(round(float(np.asarray(bpm).reshape(-1)[0]))), frames * 512 / 22050


def refine(rows, s, r, bt, key, simple):
    """Local corrections only. Never delete existing short changes."""
    p = gaussian_filter1d(softmax(s, axis=1)[:, :168].reshape(-1, 12, 14), 1, axis=0)
    roots = p.sum(2)
    from neural import labels

    def root(chord):
        if chord == "N":
            return -1
        return NAMES.index(chord[:2] if chord[1:2] == "#" else chord[0])

    def snap(t):
        if not len(bt):
            return t
        b = float(bt[abs(bt - t).argmin()])
        return round(b, 4) if abs(b - t) <= 0.105 else t

    scale = set()
    if key:
        scale = {
            (root(key) + z) % 12
            for z in (
                [0, 2, 3, 5, 7, 8, 10] if key.endswith("m") else [0, 2, 4, 5, 7, 9, 11]
            )
        }
    out = []
    count = 0
    for ix, row in enumerate(rows):
        a, b = round(row["start"] / DT), min(len(p), round(row["end"] / DT))
        base = root(row["chord"])
        if base < 0 or b - a < 14 or row.get("recovered"):
            out.append(row)
            continue
        mix = roots[a:b] * 0.58 + r[a:b, :12] * 0.42
        near = {root(rows[k]["chord"]) for k in [ix - 1, ix + 1] if 0 <= k < len(rows)}
        for j in range(12):
            mix[:, j] *= 1 + 0.07 * (j in scale) + 0.04 * (j in near)
        seq = mix.argmax(1)
        cuts = np.r_[0, np.flatnonzero(np.diff(seq)) + 1, len(seq)]
        last = row["start"]
        for u, v in zip(cuts, cuts[1:]):
            k = seq[u]
            if k == base or min(u, len(seq) - v) < 4 or v - u < 4:
                continue
            seg = slice(a + u, a + v)
            support = roots[seg, k].mean()
            other = r[seg, k].mean()
            if support < 0.23 or other < 0.35:
                continue
            q = p[seg, k].mean(0)
            label = labels[14 * k + q.argmax()]
            if simple:
                label = NAMES[k] + (
                    "m" if q.argmax() in (0, 2, 4, 6, 7, 10, 11) else ""
                )
            start, end = snap((a + u) * DT), snap((a + v) * DT)
            if start - last < 0.32 or row["end"] - end < 0.32 or end - start < 0.33:
                continue
            if (
                k not in near
                and support >= 0.39
                and other >= 0.54
                and v - u >= 5
                and mix[u:v, k].mean() - mix[u:v, base].mean() > 0.12
            ):
                out.extend(
                    [
                        dict(row, start=last, end=start, review=True),
                        dict(
                            start=start,
                            end=end,
                            chord=label,
                            alternatives=[row["chord"]],
                            review=True,
                            inserted=True,
                        ),
                    ]
                )
                last = end
                count += 1
            else:
                row.setdefault("hints", []).append(
                    dict(at=start, left=row["chord"], right=label, why="双模型候选")
                )
                row["review"] = True
        out.append(dict(row, start=last))
    moved = 0
    for left, right in zip(out, out[1:]):
        edge = right["start"]
        t = snap(edge)
        if (
            "N" not in (left["chord"], right["chord"])
            and min(t - left["start"], right["end"] - t) > 0.28
            and t != edge
        ):
            right["start"] = left["end"] = t
            moved += 1
    for row in out:
        lo = round(row["start"] / DT)
        hi = round(row["end"] / DT)
        k = root(row["chord"])
        if k < 0 or hi <= lo:
            continue
        vote = r[lo:hi, :12].mean(0)
        j = vote.argmax()
        if j != k and vote[j] > 0.52:
            row["secondRoot"] = NAMES[j]
            row["review"] = True
        if "hints" in row:
            row["hints"] = [
                h
                for h in row["hints"]
                if row["start"] + 0.2 < h["at"] < row["end"] - 0.2
            ]
    return out, dict(
        inserted=count, snapped=moved, disagree=sum("secondRoot" in x for x in out)
    )


def process(y, seconds, simple, folder, stem, progress):
    voice = None
    note = ""
    if stem:
        progress("加载分离模型，首次下载约 38 MB")
        try:
            inst, voice = separate(y, folder / "stems", progress)
        except InterruptedError:
            raise
        except Exception:
            note = "分离不可用，已改用原音。"
    progress("分析节拍和原曲和弦")
    length = min(len(y), seconds * 22050)
    if np.max(np.abs(y)) < 1e-5 or length < 22050 * 2:
        from neural import analyze

        rows, k = analyze(y, simple, seconds)
        return rows, k, dict(note="短片段或静音，使用基础模式。"), voice
    s, c = predict(y)
    n = (length + 2047) // 2048
    if voice is not None:
        progress("复核伴奏和弦")
        if np.std(inst) > 0.10 * np.std(y):
            s = 0.68 * s + 0.32 * predict(inst)[0]
    s, c = s[:n], c[:n]
    rows, k = decode_scores(s, c, length / 22050, simple)
    rows = recover_returns(rows, s, c)
    progress("CREMA 复核根音和换弦位置")
    bpm, bt = beats(y[:length])
    r = second(y, n)
    rows, stats = refine(rows, s, r, bt, k, simple)
    inspect_segments(rows, s, c)
    return rows, k, dict(stats, bpm=bpm, note=note, separated=voice is not None), voice
