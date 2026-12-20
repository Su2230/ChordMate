FROM python:3.11-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/* && useradd -m -u 10001 cm
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY models/ models/
COPY studio.py lyriclib.py neural.py engine.py score.py server.py ./
COPY web/ web/
COPY mini/lib/ mini/lib/
RUN mkdir cache && chown cm cache
USER cm
EXPOSE 8766
CMD ["python","-m","uvicorn","server:app","--host","0.0.0.0","--port","8766","--no-access-log"]
