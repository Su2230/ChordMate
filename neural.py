"""Local ChordMini ChordNet inference, using the musetric ONNX export."""

from pathlib import Path
from functools import lru_cache
import json
import numpy as np
from scipy.special import softmax
from scipy.ndimage import gaussian_filter1d

ROOT = Path(__file__).parent / "models"
DT = 2048 / 22050


@lru_cache(maxsize=1)
def session():
    import onnxruntime as ort

    opt = ort.SessionOptions()
    opt.intra_op_num_threads = 3
    opt.log_severity_level = 3
    return ort.InferenceSession(
        str(ROOT / "chordnet.onnx"), opt, providers=["CPUExecutionProvider"]
    )


def predict(y):
    import librosa

    c = librosa.cqt(
        np.pad(y, (0, max(0, 22050 - len(y)))),
        sr=22050,
        hop_length=2048,
        fmin=32.70319566257483,
        n_bins=144,
        bins_per_octave=24,
    )
    x = np.log(abs(c.T) + 1e-6).astype("f")
    n = int(np.ceil(len(y) / 2048))
    x = np.pad(x[:n], ((54, 108), (0, 0)), mode="edge")
    starts = list(range(0, n + 54, 54))
    w = np.sin(np.pi * (np.arange(108) + 0.5) / 108) ** 2
    score = np.zeros((len(x), 170))
    for i in range(0, len(starts), 16):
        batch = np.zeros((16, 108, 144), "f")
        group = starts[i : i + 16]
        for j, t in enumerate(group):
            batch[j] = x[t : t + 108]
        logits = session().run(None, {"features": batch})[0]
        for t, a in zip(group, logits):
            score[t : t + 108] += w[:, None] * a
    return score[54 : 54 + n], abs(c.T[:n])


from engine import KINDS, NAMES, estimate

suffix = {
    "": "",
    "min": "m",
    "maj6": "6",
    "min6": "m6",
    "min7": "m7",
    "minmaj7": "mMaj7",
    "hdim7": "m7b5",
}


def name(s):
    root, _, kind = s.partition(":")
    return root + suffix.get(kind, kind)


labels = [name(s) for s in json.loads((ROOT / "config.json").read_text())["chordVocab"]]


def decode_scores(s, c, duration, simple=False, penalty=5.2):
    probs = softmax(s, axis=1)
    probs[:, 169] += probs[:, 168]
    probs = probs[:, list(range(168)) + [169]]
    names = labels[:168] + ["N"]
    if simple:
        a = probs[:, :168].reshape(-1, 12, 14)
        minor = [0, 2, 4, 6, 7, 10, 11]
        m = a[:, :, minor].sum(2)
        probs = np.column_stack(
            [np.stack([a.sum(2) - m, m], axis=2).reshape(len(a), 24), probs[:, -1]]
        )
        names = [n + k for n in NAMES for k in ("", "m")] + ["N"]
    p = gaussian_filter1d(probs, 1.45, axis=0)
    # Viterbi with constant transition cost: O(frames * classes).
    v = np.log(p + 0.005)
    prev = []
    best = v[0]
    for row in v[1:]:
        winner = best.argmax()
        switch = best[winner] - penalty
        prev.append(np.where(best > switch, np.arange(len(best)), winner))
        best = row + np.maximum(best, switch)
    path = [best.argmax()]
    for h in reversed(prev):
        path.append(h[path[-1]])
    path = path[::-1]
    edges = np.r_[0, np.where(np.diff(path))[0] + 1, len(path)]
    rows = []
    for i, j in zip(edges, edges[1:]):
        idx = path[i]
        ch = names[idx]
        q = p[i:j].mean(0)
        alt = [names[k] for k in np.argsort(-q) if k != idx and names[k] != "N"][:2]
        if ch != "N" and j - i >= 6:
            root = idx // (2 if simple else 14)
            kind = ch[len(NAMES[root]) :]
            tones = KINDS.get(kind, [0, 3, 7, 11])
            band = c[i + 1 : j - 1, :54:2]
            # Lowest persistent local peak, not necessarily the loudest partial.
            peaks = (
                (band[:, 1:-1] > band[:, :-2])
                & (band[:, 1:-1] > band[:, 2:])
                & (band[:, 1:-1] > 0.57 * band.max(axis=1, keepdims=True))
            )
            votes = np.where(peaks.any(1), peaks.argmax(1) + 1, 0)
            k = np.bincount(votes).argmax()
            if not k or (votes == k).mean() < 0.62:
                # Alternating bass: check if one pitch dominates across the segment.
                strength = band.mean(0)
                k = strength.argmax()
                if (band[:, k] > 0.55 * band.max(axis=1)).mean() < 0.68 or strength[
                    k
                ] < 1.12 * np.partition(strength, -2)[-2]:
                    k = 0
            if k and (k - root) % 12 in tones[1:]:
                ch += "/" + NAMES[k % 12]
        rows.append(
            dict(
                start=round(i * DT, 4),
                end=round(j * DT if j < len(path) else duration, 4),
                chord=ch,
                review=bool(ch != "N" and (q[idx] < 0.55 or j - i < 6 or "/" in ch)),
                alternatives=alt if ch != "N" else [],
            )
        )
    # Estimate global key from duration-weighted model chord tones.
    templates = []
    for k, n in enumerate(names[:-1]):
        r = k // (2 if simple else 14)
        t = np.zeros(12)
        t[[(r + a) % 12 for a in KINDS.get(n[len(NAMES[r]) :], [0, 3, 7, 11])]] = 1
        t[r] = 1.45
        templates.append(t / t.sum())
    key = estimate((probs[:, :-1] @ templates)[probs[:, -1] < 0.5])
    return rows, key


def analyze(y, simple=False, limit=600):
    if np.max(abs(y)) < 1e-5:
        return [
            dict(
                start=0.0,
                end=min(limit, len(y) / 22050),
                chord="N",
                review=False,
                alternatives=[],
            )
        ], None
    s, c = predict(y)
    length = min(len(y), limit * 22050)
    n = (length + 2047) // 2048
    rows, key = decode_scores(s[:n], c[:n], length / 22050, simple)
    rows = recover_returns(rows, s[:n], c[:n])
    inspect_segments(rows, s[:n], c[:n])
    return rows, key


def inspect_segments(rows, logits, cqt):
    """Second pass: uncollapsed labels and local bass. Never split by duration alone."""
    for r in rows:
        if r["chord"] == "N" or r["end"] - r["start"] < 2:
            continue
        lo = round(r["start"] / DT)
        hi = min(len(logits), round(r["end"] / DT))
        if hi - lo < 17:
            continue
        local, _ = decode_scores(
            logits[lo:hi], cqt[lo:hi], (hi - lo) * DT, False, penalty=2.8
        )
        hints = []
        for left, right in zip(local, local[1:]):
            if "N" in (left["chord"], right["chord"]):
                continue
            if min(left["end"] - left["start"], right["end"] - right["start"]) < 0.62:
                continue
            hints.append(
                dict(
                    at=round(r["start"] + right["start"], 2),
                    left=left["chord"],
                    right=right["chord"],
                    why="扩展和弦变化",
                )
            )
        root = r["chord"].split("/")[0]
        note = root[:2] if root[1:2] == "#" else root[:1]
        if note not in NAMES:
            continue
        tones = {
            (NAMES.index(note) + s) % 12
            for s in KINDS.get(root[len(note) :], [0, 3, 7, 11])
        }
        # Require different, stable pitch classes on both sides of a bass change.
        band = cqt[lo:hi, :54:2]
        strength = band.max(1)
        bass = band.argmax(1) % 12
        votes = np.eye(12)[bass] * (
            strength[:, None] > max(1e-5, np.median(strength) * 0.28)
        )
        w = min(14, len(band) // 3)

        def symbol(k):
            return root if NAMES[k] == note else root + "/" + NAMES[k]

        candidates = []
        for i in range(w, len(band) - w + 1):
            a = votes[i - w : i].mean(0)
            b = votes[i : i + w].mean(0)
            x, y = a.argmax(), b.argmax()
            if x == y or x not in tones or y not in tones or min(a[x], b[y]) < 0.72:
                continue
            candidates.append((a[x] + b[y], i, x, y))
        for _, i, x, y in sorted(candidates, reverse=True):
            t = round(float(r["start"] + i * DT), 2)
            if any(abs(t - h["at"]) < 1 for h in hints):
                continue
            hints.append(dict(at=t, left=symbol(x), right=symbol(y), why="低音变化"))
        if hints:
            r["hints"] = sorted(hints, key=lambda a: a["at"])
            r["review"] = True


def recover_returns(rows, s, c):
    """Check for A-B-A-B where a weak reprise of A was swallowed by B."""
    if not any(r["end"] - r["start"] >= 6 for r in rows):
        return rows
    post = softmax(s, axis=1)[:, :168].reshape(-1, 12, 14)
    roots = post.sum(2)
    spec = np.log1p(3 * c[:, ::2])
    out = []
    for index, r in enumerate(rows):
        out.append(r)
        if not index or r["end"] - r["start"] < 6:
            continue
        old = rows[index - 1]
        first = old["chord"].split("/")[0]
        base = r["chord"].split("/")[0]
        if old["end"] - old["start"] < 2 or "N" in (base, first):
            continue

        def root(n):
            return NAMES.index(n[:2] if n[1:2] == "#" else n[0])

        a, b = root(first), root(base)
        if a == b:
            continue
        l, i, j = [round(t / DT) for t in (old["start"], r["start"], r["end"])]
        ref = spec[l:j] - spec[l:j].mean(0)
        ref /= np.linalg.norm(ref, axis=1, keepdims=True) + 1e-8
        # Limit comparison to the preceding phrase, testing all plausible offsets.
        width = min(i - l, j - i, round(12 / DT))
        ratio = gaussian_filter1d(
            roots[i:j, a] / (roots[i:j, a] + roots[i:j, b] + 1e-6), 2
        )
        active = (ratio > 0.19) & (gaussian_filter1d(roots[i:j, a], 2) > 0.105)
        edges = np.flatnonzero(np.diff(np.r_[False, active, False].astype(int)))
        for start, end in zip(edges[::2], edges[1::2]):
            n = end - start
            if n < 16 or n > width or min(start, j - i - end) < 10:
                continue
            if ratio[start:end].mean() < 0.34:
                continue
            target = ref[i - l + start + 4 : i - l + end - 4]
            n = len(target)
            sim = max(
                float((target * ref[k : k + n]).sum() / n)
                for k in range(i - l - width, i - l - n + 1)
            )
            if sim < 0.5:
                continue
            # A repeated phrase must be supported by a root change in the audio.
            power = c[i:j, 2 * b : 72 : 24].max(1)
            before = power[:start].mean()
            after = power[end:].mean()
            if power[start:end].mean() > 0.60 * min(before, after):
                continue
            times = [
                r["start"],
                round((i + start) * DT, 4),
                round((i + end) * DT, 4),
                r["end"],
            ]
            out.pop()
            for ix, (u, v) in enumerate([(0, start), (start, end), (end, j - i)]):
                chord = first if ix == 1 else base
                k = root(chord)
                avg = post[i + u : i + v, k].mean(0)
                if chord == NAMES[k] + "m" and avg[6] > 0.42 and avg[6] > 2 * avg[0]:
                    chord += "7"
                out.append(
                    dict(
                        start=times[ix],
                        end=times[ix + 1],
                        chord=chord,
                        review=True,
                        alternatives=list(
                            dict.fromkeys(
                                x
                                for x in [r["chord"], *r["alternatives"]]
                                if x != chord
                            )
                        )[:2],
                        recovered=True,
                    )
                )
            break
    return out
