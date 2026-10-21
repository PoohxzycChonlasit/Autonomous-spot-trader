# H1-SPOT Backtest — RESEARCH_ONLY / NOT_EXECUTABLE (until Risk paper clearance)

## Verdict: **REJECT**
Reasons: OOS mean net <= 0; CI lower <= 0; not > random p95 (pct=54.7)
Rule: REJECT if OOS mean<=0 or CI lower<=0 or not beating random 95th pct; UNKNOWN if OOS n<100; else CANDIDATE pending Risk

> Test #2 on related BTC 1H data (H1 futures REJECTed); higher significance bar applies.

## Data
- Binance SPOT BTCUSDT 1H, 32856 bars, 2023-01-01 00:00 UTC .. 2026-10-01 00:00 UTC; gaps: [('2023-03-24 12:00 UTC', '2023-03-24 14:00 UTC')]
- Fills: signal on close; entry next open; exit next open on close<min(low prior 20) or stop entry-2*ATR14(Wilder, at signal bar) with gap-through fill at open; long-only, unit notional, one position
- Costs: fee 0.100%/side + slip 0.050%/side (0.30% RT, provisional VIP0), no funding

## Frozen params (params.json, unmodified)
```json
{"donchian_n": 20, "atr_n": 14, "stop_atr_mult": 2.0}
```

## IS 2023-01-01..2024-12-31
- n=228 mean=0.1045% median=-1.1383% win=25.4386% total=23.8186% maxDD=46.6400%

## OOS 2025-01-01..2026-09-30
- n=209 mean=-0.3100% median=-1.0093% win=26.7943% total=-64.7944% maxDD=84.6091%
- 95% CI mean (block bootstrap ~10 trades, 5000): [-0.5439%, -0.0358%]

## Sensitivity (OOS)
- fee_0.075pct: n=209 mean=-0.2600% median=-0.9593% win=27.2727% total=-54.3444% maxDD=75.0091% CI=[-0.4939%, 0.0142%]
- fee_0.100pct: n=209 mean=-0.3100% median=-1.0093% win=26.7943% total=-64.7944% maxDD=84.6091% CI=[-0.5439%, -0.0358%]
- fee_0.125pct: n=209 mean=-0.3600% median=-1.0593% win=25.3589% total=-75.2444% maxDD=94.2091% CI=[-0.5939%, -0.0858%]
- stop_slip_2x: n=209 mean=-0.3387% median=-1.0434% win=26.7943% total=-70.7944% maxDD=90.1591%
- IS_fee_0.075pct: n=228 mean=0.1545% median=-1.0883% win=26.3158% total=35.2186% maxDD=43.3400%
- IS_fee_0.125pct: n=228 mean=0.0545% median=-1.1883% win=25.0000% total=12.4186% maxDD=49.9400%

## Walk-forward 6m blocks (OOS)
- 2025-01-01..2025-06-30: n=58 mean=-0.4223% median=-1.1214% win=29.3103% total=-24.4942% maxDD=33.3100%
- 2025-07-01..2025-12-31: n=69 mean=-0.5331% median=-0.9934% win=21.7391% total=-36.7833% maxDD=37.3847%
- 2026-01-01..2026-06-30: n=52 mean=-0.3168% median=-0.9625% win=26.9231% total=-16.4732% maxDD=21.1281%
- 2026-07-01..2026-09-30 (partial 3m): n=30 mean=0.4319% median=-0.7532% win=33.3333% total=12.9563% maxDD=7.5688%

## Walk-forward 6m blocks (IS, reference)
- 2023-01-01..2023-06-30: n=53 mean=0.6290% median=-0.9749% win=28.3019% total=33.3396% maxDD=19.0055%
- 2023-07-01..2023-12-31: n=56 mean=0.0056% median=-0.9773% win=14.2857% total=0.3141% maxDD=32.7486%
- 2024-01-01..2024-06-30: n=60 mean=-0.2040% median=-1.2790% win=28.3333% total=-12.2387% maxDD=19.8802%
- 2024-07-01..2024-12-31: n=59 mean=0.0407% median=-1.4802% win=30.5085% total=2.4035% maxDD=17.0044%

## $100 account sim (OOS; risk<=$2, cap $100, min $5)
- base: {"start_usd": 100.0, "trades_taken": 209, "skipped_below_min": 0, "median_notional": 100.0, "min_notional": 47.26265994084867, "end_pnl_usd": -61.616173204032656, "max_dd_usd": 81.43079288936906, "within_15_halt": false, "halt_hit_trade_index": 14, "note": "non-compounding, fixed $100 account sizing; halt not enforced in path (reported only)"}
- stop_slip_2x: {"start_usd": 100.0, "trades_taken": 209, "skipped_below_min": 0, "median_notional": 100.0, "min_notional": 47.26265994084867, "end_pnl_usd": -67.54298788851155, "max_dd_usd": 86.90760757384793, "within_15_halt": false, "halt_hit_trade_index": 14, "note": "non-compounding, fixed $100 account sizing; halt not enforced in path (reported only)"}
- OOS net mean/trade -0.3100% vs +0.30% bar: FAILS

## Baselines
- Buy&hold OOS: gross=-10.6356% net=-10.9356% (vs H1-SPOT OOS additive total -64.7944%)
- Random long entries (1000 sims, n=209): mean=-0.3201% p5=-0.5025% p50=-0.3221% p95=-0.1261%; H1-SPOT percentile=54.7; beats p95=False

## Files
- /workspace/h1-spot/{backtest.py,klines.json,results.json,report.md,oos_trades.csv,baselines.json,params.json,variants_tried.json}
- /workspace/autonomous-ai-trading-team/artifacts/T-H1SPOT/{results.json,report.md}

No trading, no accounts. Variants run: 1 (H1-SPOT-v0, frozen).
Generated 2026-10-14 22:06 ICT