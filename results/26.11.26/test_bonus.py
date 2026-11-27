"""Regressions: semantic evidence is optional; rejected fits never move the pose."""
from common import *
from adaptive import AdaptiveTracker
from unittest.mock import Mock,patch
import unittest

def outcome(pose,accepted=True,margin=.1):return dict(accepted=accepted,pose=pose,reason='accepted' if accepted else 'rejected',score=.8,margin=margin,matched=700,inconsistent=100,unknown=11)
class BonusTests(unittest.TestCase):
 def tracker(self,matches=0,strong=False):
  cfg=read(D/'protocol.json');e=Mock();e.score.return_value=(matches,strong,.01,0.);t=AdaptiveTracker(Mock(),cfg['tracking'],np.zeros((1,3)),cfg['confirmation'],cfg['controller'],e,bonus=True);t.pose=np.zeros(3);t.last_lidar=0.;t.current_odom=np.zeros(3);return t
 def test_lidar_recovers_without_fixed_objects_after_five(self):
  t=self.tracker();t.local.match=Mock(side_effect=lambda p,pts:outcome(p+[.05,0,0]))
  for i in range(5):
   r=t.step(i*.067,np.zeros((811,2)),np.zeros(3));self.assertAlmostEqual(r['lidar_weight'],.8 if i==4 else .1)
  self.assertFalse(r['uncertain']);self.assertTrue(r['known_area']);self.assertEqual(r['semantic_matches'],0)
  # Existing strong proposals count during confirmation too; rejection only
  # prevents application, it must not silently introduce another support gate.
  t=self.tracker();base=dict(pose=np.array([.05,0,0]),score=.8,margin=.1,matched=700,unknown=11,pending=True,state='confirming',uncertain=True,match_accepted=False)
  with patch('adaptive.ConfirmingTracker.step',side_effect=[dict(base) for _ in range(4)]+[dict(base,match_accepted=True,pending=False)]):
   for i in range(5):
    r=t.step(i*.067,np.zeros((811,2)),np.zeros(3));self.assertEqual(r['strong_streak'],i+1);self.assertEqual(r['lidar_weight'],.8 if i==4 else 0.)
 def test_semantic_bonus_requires_accepted_strong_fit(self):
  t=self.tracker(2,True);t.local.match=Mock(side_effect=lambda p,pts:outcome(p+[.05,0,0]));r=t.step(0.,np.zeros((811,2)),np.zeros(3));self.assertAlmostEqual(r['lidar_weight'],.3);self.assertAlmostEqual(r['pose'][0],.015);self.assertTrue(r['uncertain'])
  t.local.match=Mock(side_effect=lambda p,pts:outcome(p+[.05,0,0],margin=.001));r=t.step(.067,np.zeros((811,2)),np.zeros(3));self.assertAlmostEqual(r['lidar_weight'],.1);self.assertEqual(r['strong_streak'],0)
  t.local.match=Mock(side_effect=lambda p,pts:outcome(p+[9,0,0],False));t._global=Mock(return_value=outcome(None,False));before=t.pose.copy();r=t.step(.134,np.zeros((811,2)),np.array([.02,0,0]));self.assertEqual(r['lidar_weight'],0.);self.assertAlmostEqual(r['pose'][0],before[0]+.02);self.assertTrue(r['uncertain'])
if __name__=='__main__':unittest.main()
