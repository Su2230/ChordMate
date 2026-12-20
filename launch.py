"""Open the browser only after the local service is listening."""

import socket
import threading
import time
import webbrowser
import uvicorn
from server import app


def open_page():
    for _ in range(120):
        try:
            with socket.create_connection(("127.0.0.1", 8766), timeout=0.2):
                webbrowser.open("http://127.0.0.1:8766/")
                return
        except OSError:
            time.sleep(0.25)


if __name__ == "__main__":
    threading.Thread(target=open_page, daemon=True).start()
    uvicorn.run(app, host="127.0.0.1", port=8766, access_log=False)
