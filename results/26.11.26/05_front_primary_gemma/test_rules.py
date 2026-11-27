from base import *
import unittest
class Rules(unittest.TestCase):
 def test_front_fixed_wins_over_confirmed_side(self):
  self.assertFalse(allow_side(dict(front_fixed=True,confirmed_at=1.),5.));self.assertTrue(allow_side(dict(front_fixed=False,confirmed_at=1.),5.))
 def test_real_second_position_required_and_no_early_removal(self):
  a=dict(timestamp=1.,robot_xy=[0,0],label='movable',independent=True);b=dict(a,timestamp=2.);self.assertIsNone(confirmed_at([a,b]));b=dict(b,robot_xy=[.4,0],independent=False);self.assertIsNone(confirmed_at([a,b]));b['independent']=True;self.assertEqual(confirmed_at([a,b]),2.);obj=dict(front_fixed=False,confirmed_at=2.);self.assertFalse(allow_side(obj,1.99));self.assertTrue(allow_side(obj,2.))
 def test_foreground_group_keeps_wall_behind(self):
  ranges=np.array([1.,1.01,1.02,4.,4.01,4.02]);self.assertEqual(cluster_hits(ranges,np.ones(6,bool)),[0,1,2])
if __name__=='__main__':unittest.main()
