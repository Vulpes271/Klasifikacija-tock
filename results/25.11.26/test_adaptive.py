"""Controller recovery and independent, causal multi-object evidence checks."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import unittest
from unittest.mock import Mock
import numpy as np
from scipy.spatial import cKDTree
from common import read,D
from adaptive import AdaptiveTracker,FixedEvidence

def outcome(pose,margin=.1):return dict(accepted=True,pose=pose,reason='accepted',score=.8,margin=margin,matched=700,inconsistent=100,unknown=11)
class AdaptiveTests(unittest.TestCase):
    def tracker(self,evidence=None):
        cfg=read(D/'protocol.json');t=AdaptiveTracker(Mock(),cfg['tracking'],np.zeros((1,3)),cfg['confirmation'],cfg['controller'],evidence);t.pose=np.zeros(3);t.last_lidar=0.;t.current_odom=np.zeros(3);return t
    def test_weak_match_prefers_odometry_then_recovers_after_five(self):
        t=self.tracker();t.local.match=Mock(side_effect=lambda p,pts:outcome(p+[1,0,0],margin=.005));r=t.step(0.,np.zeros((811,2)),np.zeros(3));self.assertAlmostEqual(r['pose'][0],.1);self.assertAlmostEqual(r['odometry_weight'],.9);self.assertTrue(r['uncertain'])
        t.local.match=Mock(side_effect=lambda p,pts:outcome(p+[.05,0,0]))
        for i in range(1,6):
            r=t.step(i*.067,np.zeros((811,2)),np.zeros(3))
            if i<5:self.assertTrue(r['uncertain'])
        self.assertAlmostEqual(r['lidar_weight'],.8);self.assertFalse(r['uncertain']);self.assertTrue(r['known_area'])
    def test_one_fixed_object_does_not_claim_known_area(self):
        e=Mock();e.score.return_value=(1,False,.01,0.);t=self.tracker(e);t.local.match=Mock(side_effect=lambda p,pts:outcome(p))
        for i in range(8):r=t.step(i*.067,np.zeros((811,2)),np.zeros(3))
        self.assertTrue(r['uncertain']);self.assertEqual(r['strong_streak'],0)
    def test_wheel_motion_matches_frozen_baseline_hash(self):
        import hashlib
        from run import wheel_motion,ROOT
        raw=np.load(ROOT/'data/lilocbench-filtered-map/static_0/raw.npz')
        motion=wheel_motion(raw['odom']);self.assertEqual(np.count_nonzero(motion),26892)
        self.assertEqual(hashlib.sha256(motion.tobytes()).hexdigest(),'3cb3e20e63265064d14162337de283bfb6f6f557e30fdf95a7d6b4d37e8d41b8')
    def test_evidence_causality_episode_reset_and_no_double_count(self):
        e=FixedEvidence.__new__(FixedEvidence);e.cfg=read(D/'protocol.json')['controller'];e.frames=[dict(timestamp=5.,available_at=5.3,odom=np.zeros(3),odom_valid=True,objects=[dict(**{'class':'door'},local_xy=[0,0]),dict(**{'class':'door'},local_xy=[2,0])])];e.available=np.array([5.3]);xy=np.array([[0.,0.],[2.,0.]]);e.index={'door':([dict(id='a'),dict(id='b')],xy,cKDTree(xy))}
        self.assertEqual(e.score(5.2,np.zeros(3),np.zeros(3),0)[0],0)
        self.assertTrue(e.score(5.3,np.zeros(3),np.zeros(3),0)[1])
        self.assertEqual(e.score(5.3,np.zeros(3),np.zeros(3),5.1)[0],0)
        self.assertEqual(e.score(7.,np.zeros(3),np.zeros(3),0)[0],0)
        e.frames[0]['objects'][1]['local_xy']=[.1,0];self.assertFalse(e.score(5.3,np.zeros(3),np.zeros(3),0)[1])
if __name__=='__main__':unittest.main()
