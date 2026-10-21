# H2-MR4H Backtest — RESEARCH_ONLY

Verdict (Test #3): **REJECT**. Risk paper bar (>= +0.30%/trade): **FAIL**.

Data: 8214 Binance SPOT BTCUSDT 4H bars, 2023-01-01T00:00:00+00:00 to 2026-09-30T20:00:00+00:00, 0 gaps. Fresh pull from data-api.binance.vision. Params unchanged from params.json (v0).

Conventions: atr: Wilder RMA of true range, 14; sma: simple 20 of close; signal: bar i close incl. bar i (completed); entry o[i+1]; ATR_at_entry = ATR at bar i; tp_gap_up: filled at TP price (conservative, no gap improvement); time_stop: exit at open of bar entry+12; cost: entry px*(1+slip), exit px*(1-slip), minus 2*fee; split_by: entry time; dollar_risk: notional*stop_dist_frac, excludes costs and gap slippage

| Split | n | mean | median | win% | sum | maxDD(sum ret) | P&L USD (sized) | maxDD USD | $15 halt |
|---|---|---|---|---|---|---|---|---|---|
| IS | 150 | -0.379% | -1.148% | 44.7 | -56.860% | +59.983% | -59.75 | 62.56 | trade #27 @ 2023-05-12T16:00:00+00:00 |
| OOS | 181 | -0.437% | -1.266% | 45.3 | -79.040% | +83.169% | -77.81 | 81.49 | trade #14 @ 2025-02-03T00:00:00+00:00 |

Exit reasons: IS {'tp': 65, 'stop': 79, 'stop_both': 2, 'stop_gap': 0, 'time': 4}; OOS {'tp': 81, 'stop': 92, 'stop_both': 5, 'stop_gap': 0, 'time': 3}
Sizing: dollar_risk <= $2 on all trades = True (risk = distance to stop, before costs/gaps). Notional changes per trade, so this is not a flat $100 path.

OOS block bootstrap (block 10, 5000 resamples): 95% CI [-0.669%, -0.200%], so the whole CI is below 0.

## OOS 6-month blocks (all reported)
- 2025H1: n=51 mean=-0.480% win=43.1% P&L=$-23.71
- 2025H2: n=58 mean=-0.288% win=50.0% P&L=$-17.98
- 2026H1: n=66 mean=-0.606% win=39.4% P&L=$-38.28
- 2026Q3_partial: n=6 mean=+0.362% win=83.3% P&L=$+2.17

## Sensitivity (OOS)
- fee_0.075: mean=-0.387% CI=[-0.619%, -0.150%]
- stop_slip_2x: mean=-0.463% CI=[-0.698%, -0.224%]
- fee_0.075_and_stop_slip_2x: mean=-0.413% CI=[-0.648%, -0.174%]

## Baselines
- Buy & hold OOS: gross -10.636%, net -10.925%
- 1000 random portfolios (n=181): mean -0.337%, p95 -0.163%; H2 sits at the 16.3th percentile, so it does not beat p95
- 1000 random single entries: mean -0.387%; H2 mean is at the 51.8th percentile

No trading was performed. Research only.
