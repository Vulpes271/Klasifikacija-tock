"""Strict joint thresholds, stable confirmation time and entry-bias-free drift."""
from pathlib import Path
import sys,unittest
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from report import summary_error,stable_time,drift
class MetricTests(unittest.TestCase):
    def test_missing_estimate_fails_joint_denominator(self):
        gt=np.zeros((3,3));est=np.array([[np.nan,np.nan,np.nan],[.09,0,np.deg2rad(3.9)],[0,0,0.]])
        s,_,_,_=summary_error(est,gt,np.array([True,True,False]));self.assertEqual((s['n'],s['N'],s['missing']),(1,2,1));self.assertAlmostEqual(s['rmse_position_cm'],9.)
    def test_stability_uses_joint_strict_errors_and_confirmation_end(self):
        gt=np.zeros((5,3));rows=[]
        for i,t in enumerate([0,.5,1.,1.5,2.]):rows.append(dict(scan_index=i,elapsed_s=t,x=.1 if i==1 else 0,y=0,yaw_rad=0,uncertain='True'))
        self.assertEqual(stable_time(rows,gt,np.ones(5,bool)),(1.,2.));self.assertEqual(stable_time(rows,gt,np.ones(5,bool),True),(None,None))
    def test_relative_drift_does_not_count_entry_pose_bias(self):
        gt=np.array([[0.,0,0],[1.,0,0],[2.,0,0]]);est=np.array([[10+i*np.cos(.4),10+i*np.sin(.4),.4] for i in range(3)]);odom=np.array([[100+i*np.cos(1.),50+i*np.sin(1.),1.] for i in range(3)])
        rows=drift(est,gt,odom,np.ones(3,bool),np.array([False,True,True]),'test','test');self.assertEqual(len(rows),1);self.assertLess(rows[0]['wheel_drift_m'],1e-12);self.assertLess(rows[0]['relative_estimate_drift_m'],1e-12)
if __name__=='__main__':unittest.main()
