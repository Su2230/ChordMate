from unittest import TestCase
import numpy as np
from studio import refine,DT,second
from neural import labels
from lyriclib import enhanced,vocal_timing

class StudioTests(TestCase):
    def test_three_changes(self):
        s=np.full((48,170),-10.)
        s[:,labels.index('C')]=3
        s[18:27,labels.index('G')]=6
        r=np.zeros((48,13));r[:,0]=1
        rows=[dict(chord="C",start=0,end=48*DT)]
        a,_=refine(rows,s,r,np.array([]),'C',True)
        self.assertEqual(len(a),1)
        r[18:27,0]=0;r[18:27,7]=1
        a,_=refine(rows,s,r,np.array([1.70,2.5]),'C',True)
        self.assertEqual([x['chord'] for x in a],['C','G','C'])
        self.assertEqual(a[0]['end'],1.70)
        self.assertEqual(a[1]['start'],a[0]['end'])
    def test_word_timing(self):
        w=enhanced('[00:01.00]<00:01.00>好<00:02.50>梦',4)
        self.assertEqual([x['start'] for x in w],[1.,2.5])
        v=vocal_timing(w,np.r_[np.zeros(44100),np.ones(44100)])
        self.assertGreater(v[1]['start'],2)
        self.assertEqual(v[0]['end'],v[1]['start'])
    def test_second_model(self):
        r=second(np.zeros(22050,dtype='f'),11)
        self.assertEqual(r.shape,(11,13))
        np.testing.assert_allclose(r.sum(1),1.,atol=1e-5)
