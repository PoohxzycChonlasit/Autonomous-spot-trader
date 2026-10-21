import unittest,sys,os,copy,numpy as np
D=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));sys.path.insert(0,D);os.chdir(D)
import run_t046 as R
K=R.load_klines("BTCUSDT");F=R.load_funding("BTCUSDT")
class T(unittest.TestCase):
    def test_unit_detection(self):
        self.assertEqual(R.unit_to_ms("1735689600000"),1735689600000)
        self.assertEqual(R.unit_to_ms("1735689600000000"),1735689600000)
        for bad in ["17356896000","17356896000000"]:
            with self.assertRaises(ValueError): R.unit_to_ms(bad)
        with self.assertRaises(ValueError):
            R.parse_klines_lines(["1735689600000,1,1,1,1","1735693200000000,1,1,1,1"])
    def test_boundary_contiguous(self):
        t=K[:,0].astype(np.int64);a=R.ms(R.dt.datetime(2024,12,1,tzinfo=R.dt.timezone.utc));b=R.ms(R.dt.datetime(2025,2,1,tzinfo=R.dt.timezone.utc))
        s=t[(t>=a)&(t<b)];self.assertEqual(len(s),(b-a)//R.H);self.assertTrue((np.diff(s)==R.H).all())
    def test_oos_contiguous(self):
        t=K[:,0].astype(np.int64);s=t[t>=R.OOS_START];self.assertTrue((np.diff(s)==R.H).all())
    def test_validate_fail_closed(self):
        with self.assertRaises(ValueError): R.validate(np.array([0,R.H,R.H]))
        with self.assertRaises(ValueError): R.validate(np.array([0,2*R.H,R.H]))
    def test_entry_after_funding(self):
        tr,_,_=R.backtest(K,F);self.assertGreater(len(tr),0)
        for x in tr: self.assertGreater(x["entry_time"],x["funding_time"]);self.assertLessEqual(x["entry_time"]-x["funding_time"],R.H)
    def test_no_lookahead(self):
        base,sig,_=R.backtest(K,F)
        for tcut in [R.OOS_START+200*86400000,R.OOS_START-300*86400000]:
            rng=np.random.default_rng(1);K2=K.copy();F2=F.copy()
            m=K2[:,0]>=tcut;n=m.sum();p=rng.uniform(1e3,2e5,(n,4))
            K2[m,1]=p[:,0];K2[m,2]=p.max(1);K2[m,3]=p.min(1);K2[m,4]=p[:,3]
            fm=F2[:,0]>=tcut;F2[fm,1]=rng.normal(0,1e-3,fm.sum())
            pert,sig2,_=R.backtest(K2,F2)
            a=[repr(sorted(x.items())) for x in base if x["exit_time"]<=tcut]
            b=[repr(sorted(x.items())) for x in pert if x["exit_time"]<=tcut]
            self.assertGreater(len(a),10);self.assertEqual("".join(a).encode(),"".join(b).encode())
            self.assertEqual(repr([s for s in sig if s[0]<tcut-9*R.H]),repr([s for s in sig2 if s[0]<tcut-9*R.H]))
    def test_gap_stop_fill_at_open(self):
        t=np.arange(10)*R.H;o=np.full(10,100.);h=o+1;l=o-0.1;c=o.copy();o[2]=95;l[2]=94
        x=R.sim_entry(0,t,o,h,l,c);self.assertEqual(x["reason"],"gap_stop");self.assertEqual(x["exit"],95)
        o[2]=100;l[2]=98;x=R.sim_entry(0,t,o,h,l,c);self.assertEqual(x["reason"],"stop");self.assertAlmostEqual(x["exit"],98.8)
if __name__=="__main__": unittest.main()
