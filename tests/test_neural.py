import unittest
import numpy as np
from neural import decode_scores, labels, analyze, predict,DT

class Neural(unittest.TestCase):
    def test_silent(self):
        rows,key=analyze(np.zeros(22050,dtype='f'))
        self.assertIsNone(key)
        self.assertEqual(rows[0]['chord'],'N')
    def test_context(self):
        # An isolated classification spike should not become a chord change.
        scores=np.zeros((40,170))
        scores[:20,labels.index('G#m7')]=10
        scores[20:,labels.index('F#')]=10
        scores[10,labels.index('D')]=14
        c=np.zeros((40,144))
        c[20:,44]=5
        for simple,expected in [(True,'G#m'),(False,'G#m7')]:
            rows,key=decode_scores(scores,c,40*DT,simple)
            self.assertEqual([r['chord'] for r in rows],[expected,'F#/A#'])
            self.assertEqual(rows[0]['end'],rows[1]['start'])
    def test_model(self):
        t=np.arange(44100)/22050
        x=sum(.15*np.sin(2*np.pi*f*t) for f in (130.81,164.81,196))
        scores,_=predict(x.astype('f'))
        self.assertEqual(scores.shape,(22,170))
        self.assertTrue(np.isfinite(scores).all())
