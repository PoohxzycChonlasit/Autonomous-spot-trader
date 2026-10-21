# plain-python tests (pytest not installed): python3 tests/test_v3.py
import sys,os,numpy as np,pandas as pd
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import run_t055_v3 as R
def mkC(o,h,l,c,slope=0.01):
    n=len(o); G=dict(o=np.array(o,float),h=np.array(h,float),l=np.array(l,float),c=np.array(c,float),t=R.T0+3600000+np.arange(n)*R.M5)
    F=dict(t=G["t"],vw=np.full(n,90.0),atr=np.full(n,1.0),slope=np.full(n,slope))
    return dict(G=G,F=F,fund=pd.DataFrame(dict(calc_time=np.array([],dtype=np.int64),last_funding_rate=[])),mark=np.full(n,100.0))
def t_size():
    assert R.size(1000)==(0.02,20.0); q,N=R.size(3000); assert q==0.007 and abs(N-21)<1e-9; assert R.size(30000)[0] is None
def t_unit():
    s,d=R.unit(pd.Series([1638316800000123,1638316800300123]),"x"); assert d==16 and s.iloc[0]==1638316800000
    try: R.unit(pd.Series([1638316800000,1638316800000123]),"x"); assert False
    except R.Blocked: pass
def t_stop_intrabar():
    n=20; o=[100]*n; h=[100.5]*n; l=[99.5]*n; c=[100]*n; l[3]=98.9
    r,_=R.sim(mkC(o,h,l,c),0,1,0.0); assert r["exit_type"]=="stop" and abs(r["exit"]-99.0)<1e-9
def t_gap_through():
    n=20; o=[100]*n; h=[100.5]*n; l=[99.5]*n; c=[100]*n; o[4]=97; l[4]=96.5; h[4]=97.5
    r,_=R.sim(mkC(o,h,l,c),0,1,0.0); assert r["exit_type"]=="gap_stop" and abs(r["exit"]-97*0.996)<1e-9
def t_stop_priority():
    n=20; o=[100]*n; h=[100.5]*n; l=[99.5]*n; c=[100]*n; l[2]=98.5; c[2]=80   # thesis + stop same bar -> stop
    r,_=R.sim(mkC(o,h,l,c),0,1,0.0); assert r["exit_type"]=="stop"
def t_time_and_cost():
    n=20; o=[100]*n; h=[100.5]*n; l=[99.5]*n; c=[100]*n
    r,_=R.sim(mkC(o,h,l,c),0,1,0.0); assert r["exit_type"]=="time" and r["exit_ms"]-r["entry_ms"]==3600000
    assert abs(r["pnl_stress_usd"]+0.004*r["notional"])<1e-9 and abs(r["pnl_base_usd"]+0.002*r["notional"])<1e-9
def t_regime_lost():
    n=20; o=[100]*n; h=[100.5]*n; l=[99.5]*n; c=[100]*n; C=mkC(o,h,l,c); C["F"]["slope"][3]=-0.01
    r,_=R.sim(C,0,1,0.0); assert r["exit_type"]=="regime_lost" and r["exit_ms"]==C["G"]["t"][3]
def t_boot_holm():
    x=np.random.default_rng(1).normal(0,1,300); assert R.boot(x)==R.boot(x)
    h=R.holm([("a",0.01),("b",0.04),("c",0.03)]); assert abs(h["a"]-0.03)<1e-12 and abs(h["c"]-0.06)<1e-12 and abs(h["b"]-0.06)<1e-12
def t_guard():
    R.OOS_UNLOCKED=False
    try: R.guard(R.END); assert False
    except RuntimeError: pass
for k,f in list(globals().items()):
    if k.startswith("t_"): f(); print("PASS",k)
