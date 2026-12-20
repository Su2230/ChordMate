import unittest
from unittest.mock import patch
import json
from lyriclib import lookup, lines, timed

class TestLyrics(unittest.TestCase):
    def test_lrc(self):
        l=lines('[ar:demo]\n[00:01.50][00:05.50]花开\n[00:09.00]夜色')
        self.assertEqual([a for a,b in l],[1.5,5.5,9])
        words=timed(l,2.0,8)
        self.assertEqual(words[0]['start'],3.5)
        self.assertTrue(all(w['end']<=8 for w in words))
    @patch('lyriclib.urlopen')
    def test_selection(self,request):
        hit=dict(trackName='demo',artistName='band',duration=253,syncedLyrics='[00:01.50]星空',id=1)
        request.return_value.__enter__.return_value.read.return_value=json.dumps([hit,dict(hit,duration=251,id=2),dict(hit,duration=251,artistName="other",id=3)])
        self.assertIn('#2',lookup("demo","band",251)[1])
        self.assertEqual(lookup("demo","band",260)[0],[])
