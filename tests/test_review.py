from neural import DT, inspect_segments,labels
import unittest
import numpy as np

class Review(unittest.TestCase):
    def check_piece(self,change=False,bass=False):
        rows=[dict(start=14.,end=26.,chord="Em/G",review=False)]
        s=np.full((300,170),-5.)
        s[:,labels.index('Em')]=6.
        if change:s[215:,labels.index('Em7')]=12.
        c=np.zeros((300,144)); c[:,38]=1
        if bass:c[215:,38]=0;c[215:,32]=1
        inspect_segments(rows,s,c)
        self.assertEqual(rows[0]['chord'],'Em/G')
        return rows[0].get('hints',[])
    def test_hold(self):
        self.assertFalse(self.check_piece())
    def test_added_seventh(self):
        h=self.check_piece(change=True)[0]
        self.assertAlmostEqual(h['at'],20,delta=.25)
        self.assertEqual(h['right'].split('/')[0],'Em7')
    def test_inversion(self):
        h=self.check_piece(bass=True)[0]
        self.assertEqual((h['left'],h['right']),('Em/G','Em'))

class Reprise(unittest.TestCase):
    def test_relative_major(self):
        from neural import recover_returns
        # Transposed example: C -> Am7 -> C -> Am7.
        scores=np.full((200,170),-9.)
        scores[:,labels.index("Am7")]=2
        scores[:80,labels.index("C")]=6
        scores[120:160,labels.index("C")]=1.9
        rows=[dict(start=0,end=80*DT,chord="C",alternatives=[]),dict(start=80*DT,end=200*DT,chord="Am",alternatives=[])]
        spec=np.zeros((200,144))
        spec[:,42]=2
        spec[:80,48]=3
        spec[120:160,48]=3
        self.assertEqual(recover_returns(rows,scores,spec),rows)
        spec[:80,42]=0
        spec[120:160,42]=0
        out=recover_returns(rows,scores,spec)
        self.assertEqual([r["chord"] for r in out],["C","Am7","C","Am7"])
