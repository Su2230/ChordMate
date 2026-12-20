"""LRCLIB metadata lookup; no audio leaves the local service."""

import json, re, unicodedata
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import numpy as np

stamp = re.compile(r"\[(\d{1,3}):([0-5]\d(?:[.:]\d{1,3})?)\]")


def lines(text):
    rows = []
    offset = re.search(r"\[offset:([+-]?\d+)\]", text, re.I)
    delta = int(offset[1]) / 1000 if offset else 0
    for raw in text.splitlines():
        content = re.sub(r"<\d+:\d+(?:\.\d+)?>", "", stamp.sub("", raw)).strip()
        if not content:
            continue
        for m, s in stamp.findall(raw):
            rows.append((60 * int(m) + float(s.replace(":", ".")) + delta, content))
    return sorted(rows, key=lambda r: r[0])


def timed(rows, shift, duration):
    words = []
    for i, (t, line) in enumerate(rows):
        start = t + shift
        if start >= duration:
            break
        stop = rows[i + 1][0] + shift if i + 1 < len(rows) else start + 4
        if stop <= 0:
            continue
        # Approximate within-line positions; only the line onset is annotated.
        tokens = re.findall(r" *[A-Za-z0-9'’]+| *[^\s]", line)
        if not tokens:
            continue
        step = min(max(0.12, stop - start), max(1.2, len(tokens) * 0.65)) / len(tokens)
        for k, w in enumerate(tokens):
            a = start + k * step
            if a < 0 or a >= duration:
                continue
            words.append(
                dict(
                    text=w,
                    start=round(a, 3),
                    end=round(min(duration, a + step), 3),
                    newline=k == 0,
                )
            )
    return words


def onset(y):
    block = 2205
    x = y[: len(y) // block * block].reshape(-1, block)
    power = np.sqrt((x * x).mean(axis=1))
    a = np.flatnonzero(power > max(0.0001, np.percentile(power, 95) * 0.025))
    return float(a[0]) / 10 if len(a) else 0.0


def norm(s):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", s or "").casefold())


def lookup(title, artist, duration):
    query = urlencode(dict(track_name=title, artist_name=artist))
    req = Request(
        "https://lrclib.net/api/search?" + query,
        headers={"User-Agent": "ChordMate/3.1 (personal desktop chord viewer)"},
    )
    with urlopen(req, timeout=8) as r:
        hits = json.loads(r.read(2_000_000))
    ranked = []
    for h in hits:
        if norm(title) != norm(h.get("trackName")) or norm(artist) != norm(
            h.get("artistName")
        ):
            continue
        delta = abs(float(h.get("duration") or 0) - duration)
        if delta > 2:
            continue
        data = lines(h.get("syncedLyrics") or "")
        if not data or len(data) > 1500:
            continue
        ranked.append((delta, data, h))
    if not ranked:
        return [], ""
    _, data, h = min(ranked, key=lambda t: t[0])
    return (
        data,
        f"LRCLIB · {h.get('albumName', '')} · {round(h['duration'], 1)} 秒 · #{h.get('id', '')}",
    )


def vocal_timing(words, voice, sr=22050):
    """Use vocal envelope to distribute text inside each LRC line. Not phoneme alignment."""
    if not words:
        return []
    step = round(0.02 * sr)
    n = len(voice) // step
    if n < 3:
        return words
    energy = np.sqrt((voice[: n * step].reshape(n, step) ** 2).mean(1))
    from scipy.ndimage import gaussian_filter1d

    energy = gaussian_filter1d(energy, 2)
    splits = (
        [0] + [i for i, w in enumerate(words) if i and w.get("newline")] + [len(words)]
    )
    out = [dict(w) for w in words]
    for a, b in zip(splits, splits[1:]):
        left = words[a]["start"]
        right = words[b - 1]["end"]
        if b - a < 2 or right - left < 0.35:
            continue
        env = energy[round(left / 0.02) : round(right / 0.02)]
        if not len(env) or env.max() < 0.0005:
            continue
        weight = np.minimum(env / (np.percentile(env, 80) + 1e-6), 1.0) + 0.18
        times = np.linspace(left, right, len(env) + 1)
        accum = np.r_[0, weight.cumsum()]
        mass = np.r_[
            0,
            np.cumsum(
                [min(3, max(1, len(w["text"].strip()) * 0.6)) for w in words[a:b]]
            ),
        ]
        bounds = np.interp(mass / mass[-1], accum / accum[-1], times)
        for j in range(b - a):
            out[a + j].update(
                start=round(float(bounds[j]), 3), end=round(float(bounds[j + 1]), 3)
            )
    return out


def enhanced(text, duration, shift=0):
    """Enhanced LRC: [mm:ss.xx]<mm:ss.xx>token<mm:ss.xx>token..."""
    tag = re.compile(r"<(\d{1,3}):([0-5]\d(?:\.\d{1,3})?)>")
    entries = []
    for raw in text.splitlines():
        if not stamp.search(raw):
            continue
        tokens = list(tag.finditer(raw))
        if not tokens:
            if stamp.sub("", raw).strip():
                return []
            continue
        if stamp.sub("", raw[: tokens[0].start()]).strip():
            return []
        for i, m in enumerate(tokens):
            t = int(m[1]) * 60 + float(m[2]) + shift
            word = raw[m.end() : tokens[i + 1].start() if i + 1 < len(tokens) else None]
            if word.strip():
                entries.append((t, word, i == 0))
    entries.sort()
    return [
        dict(
            start=t,
            end=min(duration, entries[k + 1][0] if k + 1 < len(entries) else t + 1),
            text=w,
            newline=nl,
        )
        for k, (t, w, nl) in enumerate(entries)
        if 0 <= t < duration
    ]
