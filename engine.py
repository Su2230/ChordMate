"""Transparent CPU baseline. Times in seconds. No song-specific rules."""

import numpy as np
from scipy.signal import find_peaks
from scipy.ndimage import gaussian_filter1d

NAMES = "C C# D D# E F F# G G# A A# B".split()
KINDS = {
    "": [0, 4, 7],
    "m": [0, 3, 7],
    "5": [0, 7],
    "dim": [0, 3, 6],
    "aug": [0, 4, 8],
    "sus2": [0, 2, 7],
    "sus4": [0, 5, 7],
    "7": [0, 4, 7, 10],
    "maj7": [0, 4, 7, 11],
    "m7": [0, 3, 7, 10],
    "m7b5": [0, 3, 6, 10],
    "dim7": [0, 3, 6, 9],
    "6": [0, 4, 7, 9],
    "m6": [0, 3, 7, 9],
    "add9": [0, 2, 4, 7],
    "9": [0, 2, 4, 7, 10],
    "maj9": [0, 2, 4, 7, 11],
    "m9": [0, 2, 3, 7, 10],
}


def features(y, sr):
    size = int(0.4 * sr)
    stride = int(0.1 * sr)
    x = np.pad(y, size // 2)
    window = np.hanning(size)
    rows = []
    low = []
    volume = []
    for i in range(0, len(y), stride):
        block = x[i : i + size] * window
        volume.append(np.sqrt(np.mean(block**2)))
        spec = abs(np.fft.rfft(block, 16384))
        p = find_peaks(spec[: int(1550 * 16384 / sr)], height=spec.max() * 0.045)[0]
        p = p[p * sr / 16384 > 38]
        a, b, c = spec[p - 1], spec[p], spec[p + 1]
        f = (p + 0.5 * (a - c) / (a - 2 * b + c - 1e-14)) * sr / 16384
        note = 69 + 12 * np.log2(f / 440)
        idx = np.rint(note).astype(int) % 12
        weight = b**0.7 * np.exp(-3 * (note - np.rint(note)) ** 2)
        rows.append(np.bincount(idx, weight, minlength=12))
        low.append(
            np.bincount(idx, weight * (f < 215) * (100 / f) ** 1.8, minlength=12)
        )

    def norm(arr):
        v = gaussian_filter1d(np.array(arr), 2, axis=0)
        return v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-9)

    return norm(rows), norm(low), np.array(volume)


def infer(y, sr=16000, rich=False):
    if not len(y):
        raise ValueError("Empty audio")
    x, b, v = features(y, sr)
    keys = []
    labels = []
    masks = []
    costs = []
    for r, n in enumerate(NAMES):
        for k, steps in KINDS.items():
            if not rich and k not in ("", "m"):
                continue
            notes = [(r + t) % 12 for t in steps]
            mask = np.zeros(12)
            mask[notes] = 1
            labels.append(n + k)
            keys.append(r)
            masks.append(mask)
            costs.append(
                0
                if k in ("", "m")
                else 0.055
                if len(notes) == 3
                else 0.12
                if len(notes) <= 4
                else 0.20
            )
    keys = np.array(keys)
    m = np.array(masks)
    s = (
        x @ (m / np.linalg.norm(m, axis=1)[:, None]).T
        + 0.06 * b[:, keys]
        + 0.06 * (b @ m.T)
        - costs
    )
    quiet = v < max(1e-5, np.percentile(v, 95) * 0.025)
    s[quiet] = -10
    s = np.column_stack([s, np.where(quiet, 2.0, 0.36)])
    labels.append("N")
    best = s[0]
    history = []
    for row in s[1:]:
        leader = best.argmax()
        switch = best[leader] - 0.64
        history.append(np.where(best >= switch, np.arange(len(best)), leader))
        best = row + np.maximum(best, switch)
    path = [int(best.argmax())]
    for h in reversed(history):
        path.append(int(h[path[-1]]))
    path = np.array(path[::-1])
    edges = np.r_[0, np.flatnonzero(np.diff(path)) + 1, len(path)]
    out = []
    for i, j in zip(edges, edges[1:]):
        id = path[i]
        name = labels[id]
        avg = s[i:j].mean(0)
        alt = [labels[t] for t in np.argsort(-avg) if t != id and labels[t] != "N"][:2]
        if name != "N":
            bass = b[i:j].mean(0)
            z = bass.argmax()
            if (
                z != keys[id]
                and m[id, z]
                and bass[z] > 0.52
                and (b[i:j, z] > 0.5).mean() > 0.52
                and bass[z] > bass[keys[id]] + 0.24
            ):
                name += "/" + NAMES[z]
        out.append(
            dict(
                start=round(i * 0.1, 3),
                end=round(min(j * 0.1, len(y) / sr), 4),
                chord=name,
                review=bool(
                    name != "N"
                    and (avg[id] - np.delete(avg, id).max() < 0.055 or j - i < 5)
                ),
                alternatives=alt if name != "N" else [],
            )
        )
    return out, estimate(x[~quiet])


def estimate(x):
    if not len(x):
        return None
    a = x.mean(0)
    a -= a.mean()
    if np.linalg.norm(a) < 1e-7:
        return None
    scores = []
    for suffix, p in [
        ("", [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]),
        ("m", [6.33, 2.68, 3.52, 5.38, 2.6, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]),
    ]:
        for i, n in enumerate(NAMES):
            scores.append((np.corrcoef(a, np.roll(p, i))[0, 1], n + suffix))
    return max(scores)[1]
