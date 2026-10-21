import sys,os,unittest,numpy as np,pandas as pd
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import run_t053r4 as R
class A: pass
def mk(o,h,l):
    a=A(); n=len(o); a.t=np.arange(n,dtype="int64")*R.M5; a.o=np.array(o,float); a.h=np.array(h,float); a.l=np.array(l,float); a.c=a.o.copy(); return a
F=pd.DataFrame(dict(calc_time=np.array([10**15],dtype="int64"),funding_interval_hours=[8],last_funding_rate=[0.0]))
class T(unittest.TestCase):
    def test_units(self):
        s,u=R.unit(pd.Series([1735689600000123]),"x"); self.assertEqual(u,16); self.assertEqual(int(s[0]),1735689600000)
        s,u=R.unit(pd.Series([1735689600000]),"x"); self.assertEqual(u,13)
        with self.assertRaises(R.Blocked): R.unit(pd.Series([1735689600000,1735689600000123]),"x")
    def test_gap_short(self):
        n=13; a=mk([2000]+[2030]*(n-1),[2000]+[2030]*(n-1),[2000]*n)
        r,_=R.trade(a,F,a,0,-1,R.H1); self.assertEqual(r["exit_type"],"gap_stop"); self.assertAlmostEqual(r["exit"],2030*1.004)
    def test_stop_long(self):
        n=13; a=mk([2000]*n,[2000]*n,[1970]+[2000]*(n-1))
        r,_=R.trade(a,F,a,0,1,R.H1); self.assertEqual(r["exit_type"],"stop"); self.assertAlmostEqual(r["exit"],1980)
    def test_size(self):
        n=13; a=mk([3000]*n,[3000]*n,[3000]*n); r,_=R.trade(a,F,a,0,1,R.H1); self.assertAlmostEqual(r["notional"],21.0); self.assertGreaterEqual(r["notional"],20)
        a=mk([13000]*n,[13000]*n,[13000]*n); r,w=R.trade(a,F,a,0,1,R.H1); self.assertIsNone(r); self.assertEqual(w,"size_skip")
    def test_holm(self):
        h=R.holm([("a",0.01),("b",0.04),("c",0.5)]); self.assertAlmostEqual(h["a"],0.03); self.assertAlmostEqual(h["b"],0.08)
if __name__=="__main__": unittest.main()
