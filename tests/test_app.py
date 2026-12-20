import io, time, unittest
import numpy as np
from scipy.io.wavfile import write
from fastapi.testclient import TestClient
from server import app
from engine import infer
from score import align, layout


def song():
    y = [np.zeros(16000)]
    for notes, d in zip(
        [[60, 64, 67], [57, 60, 64], [53, 57, 60], [55, 59, 62]], [1.3, 2.7, 1.8, 2.2]
    ):
        t = np.arange(round(16000 * d)) / 16000
        y.append(
            sum(0.2 * np.sin(2 * np.pi * 440 * 2 ** ((n - 69) / 12) * t) for n in notes)
        )
    return np.concatenate(y)


class Test(unittest.TestCase):
    def test_audio(self):
        for rich in (True, False):
            rows, _ = infer(song(), rich=rich)
            self.assertEqual([r["chord"] for r in rows], ["N", "C", "Am", "F", "G"])
            np.testing.assert_allclose(
                [r["start"] for r in rows], [0, 1, 2.3, 5, 6.8], atol=0.2
            )

    def test_quiet(self):
        self.assertEqual(infer(np.zeros(16000))[1], None)

    def test_alignment(self):
        words = [dict(text=w, start=i, end=i + 1) for i, w in enumerate("云走过桥")]
        rows = [dict(chord="D", start=0, end=2), dict(chord="G", start=2, end=4)]
        lines = layout(rows, align(words, "云飘\n过桥"))
        self.assertEqual([[w["text"] for w in l] for l in lines], [["云飘"], ["过桥"]])
        self.assertEqual(lines[1][0]["chord"], "G")

    def test_job(self):
        with TestClient(app) as c:
            f = io.BytesIO()
            write(f, 16000, song().astype("float32"))
            r = c.post(
                "/api/jobs?lyrics=false&mode=template", files={"file": ("test.wav", f.getvalue())}
            )
            url = "/api/jobs/" + r.json()["id"]
            for _ in range(100):
                d = c.get(url).json()
                if d["status"] in ("done", "error"):
                    break
                time.sleep(0.05)
            self.assertEqual(d["status"], "done")
            self.assertEqual(d["result"]["rows"][1]["chord"], "C")
            c.delete(url)
            self.assertEqual(c.get(url).status_code, 404)
