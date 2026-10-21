# Tests for the two r3 script fixes (headerless kline parser, explicit ms conversion). Synthetic data only.
import sys,os,io,zipfile,tempfile,unittest
sys.path.insert(0,os.path.abspath(os.path.join(os.path.dirname(__file__),"../run_r3")))
sys.dont_write_bytecode=True
import run_t053r3 as R
def wz(d,name,text):
    with zipfile.ZipFile(os.path.join(d,name+".zip"),"w") as z: z.writestr(name+".csv",text)
class T(unittest.TestCase):
    def test_headerless_kline(self):
        d=tempfile.mkdtemp()+"/"; R.D=d
        rows="".join(f"{1638316800000+i*300000},1,2,0.5,1.5,10,{1638316800000+i*300000+299999},1,1,1,1,0\n" for i in range(3))
        wz(d,"klines_5m__ETHUSDT-5m-2021-12",rows)
        wz(d,"klines_5m__ETHUSDT-5m-2022-01","open_time,open,high,low,close,volume,close_time,quote_volume,count,taker_buy_volume,taker_buy_quote_volume,ignore\n1640995200000,1,2,0.5,1.5,10,1640995499999,1,1,1,1,0\n")
        K,u,nd=R.load_klines("klines_5m"); self.assertEqual(len(K),4); self.assertEqual(int(K.open_time.iloc[0]),1638316800000); self.assertEqual(set(u.values()),{13})
    def test_headerless_bad_layout_fails_closed(self):
        d=tempfile.mkdtemp()+"/"; R.D=d; wz(d,"klines_5m__ETHUSDT-5m-2021-12","1638316800000,1,2\n")
        with self.assertRaises(R.Blocked): R.load_klines("klines_5m")
    def test_metrics_ms(self):
        d=tempfile.mkdtemp()+"/"; R.D=d
        hdr="create_time,symbol,sum_open_interest,sum_open_interest_value,count_toptrader_long_short_ratio,sum_toptrader_long_short_ratio,count_long_short_ratio,sum_taker_long_short_vol_ratio\n"
        wz(d,"metrics__ETHUSDT-metrics-2024-07-01",hdr+"2024-07-01 00:05:00,ETHUSDT,1,1,1,1,1,1\n2024-07-01 00:00:00,ETHUSDT,1,1,1,1,1,1\n2024-07-01 00:00:00,ETHUSDT,1,1,1,1,1,1\n")
        M,chk,dups,_=R.load_metrics(); self.assertEqual(list(M.ts),[1719792000000,1719792300000]); self.assertEqual(dups,1)
if __name__=="__main__": unittest.main()
