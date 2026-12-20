import unittest
from score import layout, normalize


class TestPhrases(unittest.TestCase):
    def test_timed(self):
        text = "Here is a very long English phrase with many words"
        words = [dict(text=t, start=i, end=i+1, newline=i==0)
                 for i,t in enumerate(text.split())]
        rows = [dict(start=i,end=i+2,chord="G") for i in range(0,len(words),2)]
        lines = layout(rows, words)
        self.assertEqual(len(lines),1)
        self.assertEqual("".join(u["text"] for u in lines[0]),text)
        self.assertEqual(sum(bool(u["chord"]) for u in lines[0]),len(rows))

    def test_asr(self):
        words = normalize([dict(text=t, start=i,end=i+1,segment=i in (0,2))
                           for i,t in enumerate(["Look"," up","we"," sing","Again"])])
        self.assertEqual(["".join(u["text"] for u in l) for l in layout([],words)],
                         ["Look up","we sing","Again"])
