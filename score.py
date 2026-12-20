"""Time join. A chord is placed once, even in gaps and during held notes."""


import re


def phrases(words):
    """Respect timed or edited lines. Only infer boundaries for raw ASR."""
    fixed = any("newline" in w for w in words)
    out = []
    count = 0
    for word in words:
        w = dict(word)
        if not w["text"].strip():
            continue
        if out:
            previous = out[-1]
            gap = w["start"] - previous["end"]
            left, right = previous["text"].rstrip(), w["text"]
            capitals = re.match(r"[A-Z][a-z]", right.lstrip())
            if not fixed:
                w["newline"] = bool(
                    w.get("segment") or gap >= 0.72
                    or re.search(r"[。！？!?；;.]$", left)
                    or (count >= 3 and gap >= 0.32 and left.endswith((",", "，", "、")))
                    or (count >= 2 and capitals and re.search("[a-z]$", left)
                        and (gap >= 0.22 or not right.startswith(" ")))
                )
            if not w.get("newline") and re.search("[a-zA-Z0-9]$", previous["text"]) and re.match("[a-zA-Z0-9]", right):
                w["text"] = " " + right
        if not out or w.get("newline"):
            w["text"] = w["text"].lstrip()
            count = 0
        count += 1
        out.append(w)
    return out


def layout(rows, words):
    words = phrases(words)
    events = []
    for w in words:
        if w["text"].strip():
            events.append((w["start"], 1, w))
    for r in rows:
        if r["chord"] != "N":
            t = r["start"]
            near = [w["start"] for w in words if t - 0.26 <= w["start"] < t]
            events.append((max(near, default=t), 0, r))
    events.sort(key=lambda e: (e[0], e[1]))
    lines = []
    line = []
    last = -100
    pending = None

    def flush():
        nonlocal line
        if line:
            lines.append(line)
        line = []
    
    def put(r, word):
        nonlocal last
        text = word["text"] if word else "—"
        t = word["start"] if word else r["start"]
        if line and ((word and word.get("newline")) or
                     (not word and (t - last > 1.35 or len(line) >= 8))):
            flush()
        if (
            not r
            and line
            and word
            and len(line[-1]["text"]) < 8
            and line[-1]["text"] != "—"
        ):
            line[-1]["text"] += text
        else:
            line.append(
                dict(
                    text=text,
                    start=r["start"] if r else t,
                    chord=r["chord"] if r else "",
                    review=r.get("review", False) if r else False,
                    idx=r["idx"] if r else -1,
                )
            )
        last = word["end"] if word else t

    for t, k, e in events:
        if k == 0:
            if pending:
                put(pending, None)
            pending = dict(e, idx=rows.index(e))
        else:
            if pending and (
                (e.get("newline") and t - pending["start"] > 0.45)
                or t - pending["start"] > 1.0
                or t >= pending["end"]
            ):
                put(pending, None)
                pending = None
            put(pending, e)
            pending = None
    if pending:
        put(pending, None)
    flush()
    return lines


def normalize(words):
    from opencc import OpenCC
    import re

    convert = OpenCC("t2s").convert
    out = []
    for w in words:
        s = convert(w["text"])
        if (
            out
            and not w.get("segment")
            and not w.get("newline")
            and re.search("[A-Za-z]$", out[-1]["text"])
            and re.match("[a-z]", s)
            and w["start"] - out[-1]["end"] < 0.16
        ):
            out[-1]["text"] += s
            out[-1]["end"] = w["end"]
        else:
            out.append(dict(w, text=s))
    return out


def align(words, text):
    """Anchor equal tokens, then interpolate revised spans between matched words."""
    import re, difflib

    tokens = lambda s: re.findall(r" *[A-Za-z0-9']+|[^\s]", s)
    src = []
    dst = []
    for w in words:
        ts = tokens(w["text"])
        for i, t in enumerate(ts):
            src.append((t, w["start"] + (w["end"] - w["start"]) * i / len(ts)))
    for line in text.splitlines():
        for i, t in enumerate(tokens(line)):
            dst.append((t, i == 0))
    if not src or not dst:
        raise ValueError("请先开启听写，再粘贴相同片段的歌词")
    key = lambda a: [t.strip().lower() for t, _ in a]
    matcher = difflib.SequenceMatcher(None, key(src), key(dst), autojunk=False)
    if matcher.ratio() < 0.35:
        raise ValueError("匹配字词太少，请只粘贴本次识别范围内的歌词")
    anchors = {0: src[0][1], len(dst): words[-1]["end"]}
    for a, b, n in matcher.get_matching_blocks():
        for i in range(n):
            anchors[b + i] = src[a + i][1]
    import numpy as np

    idx = sorted(anchors)
    times = np.interp(range(len(dst) + 1), idx, [anchors[i] for i in idx])
    return [
        dict(
            text=t,
            start=round(float(times[i]), 3),
            end=round(float(times[i + 1]), 3),
            newline=nl,
        )
        for i, (t, nl) in enumerate(dst)
    ]
