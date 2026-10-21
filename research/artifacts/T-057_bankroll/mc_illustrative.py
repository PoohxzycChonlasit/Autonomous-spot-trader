"""T-057 illustrative bankroll Monte Carlo. NOT A PROFIT FORECAST.
Offline, seeded, single process. Reads only artifacts/T-053/run_r4/trades.csv (data ends 2026-05-06, < 2026-09-30).
r4 returns = ILLUSTRATIVE NEGATIVE-EDGE EXAMPLE ONLY (a different hypothesis from A); never used to select/tune a policy.
Synthetic edges are ASSUMED. No orders, no keys, no network."""
import numpy as np, pandas as pd, os
SEED=57; P=5000; T=500; E0=100.0
CAP=0.50; RES=0.0095; STOP=0.01; MINN=20.0; PX=2500.0; STEP=0.001  # PX = ASSUMED ETH price for qty rounding
NCAP=CAP/(STOP+RES)  # 25.64
here=os.path.dirname(os.path.abspath(__file__))
d=pd.read_csv(os.path.join(here,'..','T-053','run_r4','trades.csv'))
d=d[(d.hold=='1h')&(d.exit_ms<1790700000000)]  # guard: < 2026-09-30
r4=d.net_stress_pct.to_numpy()  # fraction of notional, net at 0.40% stress RT + funding
rng=np.random.default_rng(SEED)
def mbb(x,block=10):
    n=len(x); nb=-(-T//block); s=rng.integers(0,n,(P,nb))
    idx=(s[:,:,None]+np.arange(block))%n
    return x[idx.reshape(P,-1)[:,:T]]
sd=r4.std(ddof=1)
def synth(mu): return np.maximum(rng.normal(mu,sd,(P,T)),-(STOP+0.004+0.0005))  # ASSUMED; stop-floor clip, gaps ignored
scen={'r4_1h_stress_ILLUSTRATIVE_NEG_EDGE':mbb(r4),'ASSUMED_mu+0.05pct':synth(0.0005),'ASSUMED_mu+0.15pct':synth(0.0015)}
def rb_fixed_dollar(E): return np.full_like(E,CAP)
def rb_ff(E): return 0.005*E
def rb_tier(E): return np.select([E<150,E<400],[0.005*E,0.004*E],0.003*E)  # breakpoints NOT VALIDATED
def rb_cont(E): return 0.005*E*(E0/np.maximum(E,1e-9))**0.3
pol={'fixed_dollar':rb_fixed_dollar,'fixed_fractional_0.5pct':rb_ff,'tiered_NOT_VALIDATED':rb_tier,'continuous_g0.3':rb_cont}
def notional(E,rb,L=1):
    N=np.minimum.reduce([rb/(STOP+RES),np.full_like(E,NCAP),np.maximum(E,0)*L])
    N=np.floor(N/PX/STEP)*STEP*PX
    return np.where(N<MINN,0.0,N)
def run(R,rbf,mult=1.0,L=1,liq=None):
    E=np.full(P,E0); H=E.copy(); mdd=np.zeros(P); ruin=np.zeros(P,bool); stuck=np.zeros(P,bool); lg=[]; path=np.empty((P,T))
    for t in range(T):
        N=notional(E,rbf(E))*mult; N[ruin]=0
        stuck|=(N==0)&~ruin
        pnl=N*R[:,t]
        if liq is not None:  # equal-margin: loss beyond liq distance => lose margin (+fees)
            m=N/L; pnl=np.where(R[:,t]<=-liq,-(m+N*0.004),pnl)
        En=E+pnl; lg.append(np.log(np.maximum(En,1e-9)/E)[N>0]); E=En
        ruin|=(E<50)|(N==0); H=np.maximum(H,E); mdd=np.maximum(mdd,(H-E)/H); path[:,t]=E
    l=np.concatenate(lg) if lg else np.array([0.]); q=np.quantile(l,0.025)
    return dict(median_end=np.median(E),P5_end=np.quantile(E,.05),P95_end=np.quantile(E,.95),
        mean_log_growth_per_trade=l.mean(),ES97_5_log_per_trade=l[l<=q].mean(),P_ruin=ruin.mean(),
        P_unable_min_notional=stuck.mean(),maxDD_median=np.median(mdd),maxDD_P95=np.quantile(mdd,.95)),path
rows=[];fan={}
for sn,R in scen.items():
    for pn,f in pol.items():
        m,p=run(R,f); rows.append(dict(scenario=sn,policy=pn,mode='1x',**m)); fan[(sn,pn)]=p
    for L,liqd in [(5,.18),(10,.084),(20,.034)]:
        m,_=run(R,rb_fixed_dollar); rows.append(dict(scenario=sn,policy='fixed_dollar',mode=f'{L}x_equal_notional margin=${NCAP/L:.2f} liq_headroom={liqd-STOP-0.005:.3f}',**m))
        m,_=run(R,rb_fixed_dollar,mult=L,L=L,liq=liqd-0.0125); rows.append(dict(scenario=sn,policy='fixed_dollar',mode=f'{L}x_equal_margin OUTSIDE_RISK_LIMITS',**m))
df=pd.DataFrame(rows); df.to_csv(os.path.join(here,'results.csv'),index=False)
with open(os.path.join(here,'results.md'),'w') as fh:
    fh.write(f'# T-057 illustrative MC results — NOT A PROFIT FORECAST\n\nSeed {SEED}, {P} paths x {T} trades, moving-block bootstrap (block 10) for r4; Normal(mu, sd={sd:.4%}) clipped at -1.45% for ASSUMED scenarios. r4 n={len(r4)}, mean={r4.mean():.4%}. r4 = a different hypothesis from A; illustrative only, never used to select/tune. P_ruin = equity<$50 OR unable to meet $20 min notional. Equal-margin rows breach the $0.50 cap: OUTSIDE_RISK_LIMITS.\n\n## Table — NOT A PROFIT FORECAST\n\n')
    fh.write('| '+' | '.join(df.columns)+' |\n|'+'---|'*len(df.columns)+'\n'+''.join('| '+' | '.join(f'{v:.4f}' if isinstance(v,float) else str(v) for v in r)+' |\n' for r in df.itertuples(index=False)))
    fh.write('\n\n## Equity fan (P5/P50/P95 at trades 100..500) — NOT A PROFIT FORECAST\n\n')
    for (sn,pn),p in fan.items():
        fh.write(f'- {sn} / {pn}: '+'; '.join(f't{t}: {np.quantile(p[:,t-1],.05):.1f}/{np.median(p[:,t-1]):.1f}/{np.quantile(p[:,t-1],.95):.1f}' for t in (100,250,500))+'\n')
print(df.to_string())
