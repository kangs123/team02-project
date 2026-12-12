import unittest
from model import Plan

class TestPlan(unittest.TestCase):
    def test_week(self):
        p=Plan()
        self.assertEqual([p.scenario(days=d)['gain'] for d in range(1,6)],[-1373200,-906400,-439600,27200,494000])
    def test_cutoff(self):
        self.assertEqual(Plan().result()['limit'],356800)
        self.assertEqual(Plan(rent=356800).result()['winner'],'동점')
        self.assertEqual(Plan(rent=356801).result()['winner'],'통학')
    def test_cash(self):
        self.assertEqual(Plan(value=0).result()['gain'],-1624000)
    def test_same(self):
        self.assertEqual(Plan(room=90).result()['gain'],-1624000)
    def test_setup(self):
        self.assertEqual(Plan(setup=100000).result()['limit'],331800)
    def test_spread(self):
        for d in range(1,8):
            for m in range(1,13):
                for rent in (0, 280000, 350000, 600000):
                    p=Plan(days=d,months=m,rent=rent)
                    r=p.result()
                    self.assertAlmostEqual(r['gain'],(r['limit']-rent)*m)
                    self.assertEqual(r['gain'],d*30*(1800+80*172)-(rent+110000)*m)
