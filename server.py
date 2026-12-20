from pathlib import Path
import os, tempfile, subprocess, secrets, threading, time, logging, shutil, sys
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

ROOT = Path(__file__).resolve().parent
STORE = Path(os.getenv("CM_CACHE", str(ROOT / "cache"))).resolve()
STORE.mkdir(exist_ok=True, parents=True)
os.environ["HF_HOME"] = str(STORE / "hf")
os.environ["HF_HUB_CACHE"] = str(STORE / "hf" / "hub")
os.environ["TORCH_HOME"] = str(STORE / "torch")
from fastapi import Form, FastAPI, UploadFile, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import numpy as np
from engine import infer
from score import layout, normalize

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
jobs = {}
lock = threading.RLock()
pool = ThreadPoolExecutor(1)
slots = threading.BoundedSemaphore(4)
CAP = 350 * 1024**2


@app.middleware("http")
async def headers(request, call_next):
    if request.method == "POST":
        n = request.headers.get("content-length", "")
        if not n.isdigit() or int(n) > CAP + 65536:
            from fastapi.responses import JSONResponse

            return JSONResponse({"detail": "请上传 350 MB 以内的音视频"}, 413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


def decode(path, seconds):
    exe = shutil.which("ffmpeg")
    if not exe:
        import imageio_ffmpeg

        exe = imageio_ffmpeg.get_ffmpeg_exe()
    p = subprocess.run(
        [
            exe,
            "-nostdin",
            "-v",
            "error",
            "-protocol_whitelist",
            "file,pipe",
            "-format_whitelist",
            "wav,mp3,flac,mov,mp4,m4a,3gp,3g2,mj2,ogg,aac,matroska,webm,avi",
            "-i",
            str(path),
            "-vn",
            "-t",
            str(40 if seconds == 30 else 600.2),
            "-ar",
            "22050",
            "-rematrix_maxval",
            "1.0",
            "-ac",
            "1",
            "-f",
            "f32le",
            "-",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=75,
    )
    y = np.frombuffer(p.stdout, "<f4")
    if p.returncode or len(y) < 8000 or not np.isfinite(y).all():
        raise ValueError("无法解码，请检查文件是否包含有效音轨。")
    if len(y) > seconds * 22050 and seconds == 600:
        raise ValueError("整曲模式最多 10 分钟，请先裁剪或试前 30 秒。")
    return np.clip(y, -1, 1)


@lru_cache(maxsize=1)
def model():
    from faster_whisper import WhisperModel

    return WhisperModel(
        os.getenv("CM_MODEL", "small"),
        device="cpu",
        compute_type="int8",
        download_root=os.getenv("CM_MODELS", str(STORE / "models")),
    )


def transcribe(y):
    v = np.sqrt((y[: len(y) // 1600 * 1600].reshape(-1, 1600) ** 2).mean(1))
    active = np.flatnonzero(v > max(0.0001, np.percentile(v, 95) * 0.025))
    if not len(active):
        return []
    offset = max(0, int(active[0]) - 5) * 1600
    segs, _ = model().transcribe(
        y[offset:],
        repetition_penalty=1.15,
        language=os.getenv("CM_LANG", "zh") or None,
        word_timestamps=True,
        beam_size=5,
        condition_on_previous_text=False,
        vad_filter=False,
        temperature=0,
    )
    words = []
    for seg in segs:
        if seg.no_speech_prob > 0.85 and seg.avg_logprob < -0.85:
            continue
        first = True
        for w in seg.words or []:
            w.start += offset / 16000
            w.end += offset / 16000
            i = max(0, int(w.start * 16000) - 800)
            j = int(w.end * 16000) + 800
            if not w.word.strip() or np.max(abs(y[i:j]), initial=0) < 0.001:
                continue
            words.append(
                dict(
                    start=round(w.start, 3),
                    end=round(w.end, 3),
                    text=w.word,
                    segment=first,
                    prob=round(w.probability, 3),
                )
            )
            first = False
    from collections import Counter

    if len(words) > 12 and max(
        Counter(w["text"].strip() for w in words).values()
    ) > 0.55 * len(words):
        return []
    return normalize(words)


def update(token, **data):
    with lock:
        if token not in jobs:
            return False
        jobs[token].update(data, ts=time.time())
        return True


def work(
    token, path, mode, lyrics, seconds, source, title, artist, length, local, fine, stem
):
    try:
        if not update(token, status="解码音频"):
            return
        y = decode(path, seconds)
        path.unlink(missing_ok=True)
        if not update(token, status="识别和弦与原调"):
            return
        from scipy.signal import resample_poly

        clip = y[: seconds * 22050]
        stats = {}
        voice = None
        if fine and mode != "template":
            from studio import process

            rows, key, stats, voice = process(
                y,
                seconds,
                mode == "simple",
                STORE,
                stem,
                lambda status: update(token, status=status),
            )
        elif mode == "template":
            rows, key = infer(resample_poly(clip, 320, 441), rich=True)
        else:
            from neural import analyze

            if not update(token, status="ChordNet 正在分析，首次初始化可能需要一分钟"):
                return
            rows, key = analyze(y, mode == "simple", seconds)
        from lyriclib import lookup, lines, timed, onset

        words = []
        synced = []
        shift = 0.0
        warning = ""
        origin = ""
        duration = len(clip) / 22050
        if source == "local":
            synced = lines(local)
            origin = "本地 LRC"
            if not synced:
                warning = "未找到有效的 LRC 时间戳。"
        elif source == "auto":
            if not update(token, status="正在匹配 LRCLIB 同步歌词"):
                return
            total = (
                len(y) / 22050 if seconds == 600 or len(y) < 39.99 * 22050 else length
            )
            if not title or not artist or not total:
                warning = "缺少歌名、歌手或整曲时长。"
            else:
                try:
                    synced, origin = lookup(title, artist, total)
                    if not synced:
                        warning = "未找到歌名、歌手和时长均匹配的同步歌词。"
                except Exception:
                    warning = "暂时无法访问歌词库。"
        exact = []
        if synced:
            first = onset(clip)
            if source == "auto" and synced[0][0] < 1 and 1.5 < first < 15:
                shift = round(first - synced[0][0], 3)
            words = timed(synced, shift, duration)
            warning = origin + "。逐行时间戳，行内换和弦位置为估算。"
            if source == "local":
                from lyriclib import enhanced

                exact = enhanced(local, len(y) / 22050)
            if exact:
                words = [
                    dict(w, end=min(w["end"], duration))
                    for w in exact
                    if w["start"] < duration
                ]
                warning = "本地逐字 LRC · 使用文件中的原始词时间戳。"
            elif voice is not None:
                from lyriclib import vocal_timing

                words = vocal_timing(words, voice)
                warning += " 已用人声能量微调字位。"
            if not words:
                warning += "当前片段没有歌词，请试整首。"
        elif (lyrics or source == "auto") and any(r["chord"] != "N" for r in rows):
            if not update(token, status=warning + "正在本地听写，首次需下载模型"):
                return
            try:
                words = transcribe(
                    resample_poly(
                        clip if voice is None else voice[: len(clip)], 320, 441
                    )
                )
                warning += "已使用 Whisper 听写。" if words else "未听到可用歌词。"
            except Exception:
                logging.exception("ASR failed")
                warning += "听写失败，已保留和弦。请检查模型下载。"
        if not words and not warning:
            warning = "仅显示和弦。"
        update(
            token,
            status="done",
            result=dict(
                rows=rows,
                key=key,
                words=words,
                lines=layout(rows, words),
                warning=warning,
                synced=synced,
                exact=exact,
                shift=shift,
                duration=len(clip) / 22050,
                mode=mode,
                stats=stats,
            ),
        )
    except Exception as err:
        logging.exception("Analysis failed")
        update(
            token,
            status="error",
            message=str(err)
            if isinstance(err, ValueError) and str(err).startswith(("无法", "整曲"))
            else "分析失败，请检查格式与服务日志。",
        )
    finally:
        try:
            path.unlink(missing_ok=True)
        finally:
            slots.release()


def cleanup():
    with lock:
        for k, v in list(jobs.items()):
            if time.time() - v["ts"] > 1800:
                jobs.pop(k, None)


def sweeper():
    while True:
        time.sleep(30)
        cleanup()


threading.Thread(target=sweeper, daemon=True).start()


@app.post("/api/jobs")
def create(
    file: UploadFile,
    mode: str = "simple",
    lyrics: bool = False,
    seconds: int = 30,
    source: str = Form("off"),
    title: str = Form("", max_length=160),
    artist: str = Form("", max_length=160),
    length: float = Form(0, ge=0, le=86400),
    fine: bool = Form(False),
    stem: bool = Form(False),
    local: str = Form("", max_length=60000),
):
    if seconds not in (30, 600) or mode not in ("rich", "simple", "template"):
        raise HTTPException(400, "分析选项错误")
    if not file.size or file.size > CAP:
        raise HTTPException(413, "文件为空或超过 350 MB")
    if not slots.acquire(False):
        raise HTTPException(429, "当前队列已满，请稍后重试")
    token = secrets.token_urlsafe(24)
    path = None
    try:
        with tempfile.NamedTemporaryFile(dir=STORE, delete=False) as tmp:
            path = Path(tmp.name)
            shutil.copyfileobj(file.file, tmp)
        with lock:
            jobs[token] = {"status": "排队中", "ts": time.time()}
        pool.submit(
            work,
            token,
            path,
            mode,
            lyrics,
            seconds,
            source,
            title.strip(),
            artist.strip(),
            length,
            local,
            fine,
            stem,
        )
    except Exception:
        slots.release()
        if path:
            path.unlink(missing_ok=True)
        with lock:
            jobs.pop(token, None)
        raise
    return {"id": token}


@app.get("/api/jobs/{token}")
def read(token: str):
    cleanup()
    with lock:
        if token not in jobs:
            raise HTTPException(404, "任务已过期，请重新分析")
        return dict(jobs[token])


@app.delete("/api/jobs/{token}")
def remove(token: str):
    with lock:
        jobs.pop(token, None)
    return {"ok": True}


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(ROOT / "web" / "index.html")


app.mount("/assets", StaticFiles(directory=ROOT / "web"))
app.mount("/lib", StaticFiles(directory=ROOT / "mini" / "lib")) if (
    ROOT / "mini" / "lib"
).exists() else None

from pydantic import BaseModel, Field


class Revision(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


@app.post("/api/jobs/{token}/align")
def realign(token: str, revision: Revision):
    from score import align

    result = read(token).get("result")
    if not result:
        raise HTTPException(409, "分析尚未完成")
    try:
        words = align(result["words"], revision.text)
    except ValueError as e:
        raise HTTPException(400, str(e))
    update(token, result=dict(result, words=words))
    return {"lines": layout(result["rows"], words), "words": words}


@app.post("/api/jobs/{token}/offset")
def offset(token: str, shift: float):
    from lyriclib import timed

    if not -600 <= shift <= 600:
        raise HTTPException(400, "时间偏移无效")
    d = read(token).get("result")
    if not d or not d["synced"]:
        raise HTTPException(400, "没有同步歌词")
    words = timed(d["synced"], shift, d["duration"])
    if d.get("exact"):
        words = [
            dict(w, start=w["start"] + shift, end=min(d["duration"], w["end"] + shift))
            for w in d["exact"]
            if 0 <= w["start"] + shift < d["duration"]
        ]
    if not words:
        raise HTTPException(400, "偏移后没有歌词落在当前片段")
    fresh = dict(d, words=words, shift=shift, lines=layout(d["rows"], words))
    update(token, result=fresh)
    return dict(words=words, lines=fresh["lines"], shift=shift)


class EditRow(BaseModel):
    start: float = Field(ge=0, le=600)
    end: float = Field(gt=0, le=600)
    chord: str = Field(min_length=1, max_length=18)
    review: bool = False


class Arrangement(BaseModel):
    rows: list[EditRow] = Field(min_length=1, max_length=4000)


@app.post("/api/jobs/{token}/layout")
def arrange(token: str, body: Arrangement):
    d = read(token).get("result")
    if not d:
        raise HTTPException(409, "分析尚未完成")
    rows = [r.model_dump() for r in body.rows]
    t = 0.0
    for r in rows:
        if abs(r["start"] - t) > 0.001 or r["end"] <= r["start"]:
            raise HTTPException(400, "区间不连续")
        t = r["end"]
    if abs(t - d["duration"]) > 0.001:
        raise HTTPException(400, "时长不一致")
    return {"lines": layout(rows, d["words"])}
