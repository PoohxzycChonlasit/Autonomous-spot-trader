# T-012 Venue/Timeframe Move-vs-Cost Scan — RESEARCH_ONLY
Descriptive stats only. No signals, no direction, no P&L. A large move does NOT mean there is an edge. Cost being small next to the median |move| only means costs don't rule a cell out by themselves.

Data: Binance spot klines (BTC 1h/4h reused from h1-spot/h2-mr4h; the rest fetched), 2023-01-01..2026-10-01 UTC. HL perp candleSnapshot: 1h coverage only from 2026-03-20 (so IS is UNKNOWN), 4h from 2024-07-03, 1d full. HL fundingHistory from 2023-05-12 (29,142 hourly rows per coin).
IS = 2023-2024, OOS = 2025-01..2026-09.

Costs: Binance spot 0.30% RT (0.10% fee + 0.05% slippage per side); spread is negligible (Scout live check, 22:15 ICT). HL 1x 0.19% RT (0.045% taker + 0.05% slippage per side) plus a funding-drag estimate = mean |hourly funding| (BTC 0.00196%/h, ETH 0.00204%/h) x hold hours. HL live impact spread is about 0.007% for BTC and 0.014% for ETH, so it is inside the 0.05% slippage base. HL testnet is not realistic (about 10x the spread, funding off), so it was not used for any cost input.
Signed funding, mean hourly: BTC IS +0.00238%, OOS +0.00094%; ETH IS +0.00253%, OOS +0.00084%. Positive means longs pay and shorts receive. The `sigFundLong` column shows longs paying this per hold; shorts get the same amount. It matters only for holds of 1d or longer, e.g. 12 days ≈ +0.69/0.73% (IS), +0.24/0.27% (OOS).
Gross edge needed = 2x RT (spot 0.60%; HL 0.38% + 2x funding). Minimum order: spot $5 = 5%, HL $10 = 10%. Both pass the 20% limit.
Sizing: notional = clamp(2/ATR%, 5, 100), stop = 1x ATR14. Cost is RT excluding funding.

Columns per k: median|move|% / RT cost% / cost as % of median / ratio (needed ÷ median) / fraction of windows above the edge needed / signed funding paid by longs %.
```
FUND BTC {'n': 29142, 'from': '2023-05-12', 'med_abs_hourly': 1.25e-05, 'mean_abs_hourly': 1.9616454306499213e-05, 'mean_signed_hourly': 1.6230566755884976e-05, 'mean_signed_hourly_IS': 2.3776177498192336e-05, 'mean_signed_hourly_OOS': 9.415271786833857e-06}
FUND ETH {'n': 29142, 'from': '2023-05-12', 'med_abs_hourly': 1.25e-05, 'mean_abs_hourly': 2.0376290165397023e-05, 'mean_signed_hourly': 1.6417115441630636e-05, 'mean_signed_hourly_IS': 2.5304337866955893e-05, 'mean_signed_hourly_OOS': 8.39005913662487e-06}
venue asset tf per n from medBar medRange ATR% | k: medAbs rtCost costPctMed ratioNeed fracGtNeed sigFundLong | notional $cost %risk
bin BTC 1h IS 17543 2023-01-01 0.20 0.52 0.63 | k1:0.20/0.300/152%/3.03/0.14/+0.000 k3:0.34/0.300/89%/1.79/0.30/+0.000 k6:0.48/0.300/63%/1.25/0.43/+0.000 k12:0.73/0.300/41%/0.82/0.56/+0.000 | $100 $0.300 15.0%
bin BTC 1h OOS 15312 2025-01-01 0.20 0.49 0.57 | k1:0.20/0.300/152%/3.04/0.13/+0.000 k3:0.34/0.300/88%/1.76/0.30/+0.000 k6:0.50/0.300/60%/1.21/0.44/+0.000 k12:0.76/0.300/39%/0.79/0.58/+0.000 | $100 $0.300 15.0%
bin BTC 4h IS 4386 2023-01-01 0.39 1.13 1.34 | k1:0.39/0.300/77%/1.55/0.36/+0.000 k3:0.75/0.300/40%/0.80/0.57/+0.000 k6:1.17/0.300/26%/0.51/0.69/+0.000 k12:1.73/0.300/17%/0.35/0.79/+0.000 | $100 $0.300 15.0%
bin BTC 4h OOS 3828 2025-01-01 0.41 1.04 1.17 | k1:0.41/0.300/74%/1.47/0.35/+0.000 k3:0.77/0.300/39%/0.78/0.58/+0.000 k6:1.15/0.300/26%/0.52/0.70/+0.000 k12:1.70/0.300/18%/0.35/0.80/+0.000 | $100 $0.300 15.0%
bin BTC 1d IS 731 2023-01-01 1.18 3.25 3.49 | k1:1.18/0.300/25%/0.51/0.69/+0.000 k3:2.28/0.300/13%/0.26/0.83/+0.000 k6:3.51/0.300/9%/0.17/0.89/+0.000 k12:5.18/0.300/6%/0.12/0.94/+0.000 | $57 $0.172 8.6%
bin BTC 1d OOS 638 2025-01-01 1.16 2.92 3.19 | k1:1.16/0.300/26%/0.52/0.68/+0.000 k3:2.13/0.300/14%/0.28/0.86/+0.000 k6:2.95/0.300/10%/0.20/0.88/+0.000 k12:4.18/0.300/7%/0.14/0.92/+0.000 | $63 $0.188 9.4%
bin ETH 1h IS 17543 2023-01-01 0.23 0.62 0.74 | k1:0.23/0.300/128%/2.56/0.17/+0.000 k3:0.40/0.300/75%/1.51/0.36/+0.000 k6:0.59/0.300/51%/1.02/0.49/+0.000 k12:0.89/0.300/34%/0.67/0.63/+0.000 | $100 $0.300 15.0%
bin ETH 1h OOS 15312 2025-01-01 0.29 0.76 0.89 | k1:0.29/0.300/104%/2.07/0.23/+0.000 k3:0.52/0.300/58%/1.16/0.45/+0.000 k6:0.77/0.300/39%/0.78/0.58/+0.000 k12:1.16/0.300/26%/0.52/0.70/+0.000 | $100 $0.300 15.0%
bin ETH 4h IS 4386 2023-01-01 0.47 1.35 1.60 | k1:0.47/0.300/64%/1.27/0.42/+0.000 k3:0.90/0.300/33%/0.67/0.64/+0.000 k6:1.36/0.300/22%/0.44/0.73/+0.000 k12:2.02/0.300/15%/0.30/0.82/+0.000 | $100 $0.300 15.0%
bin ETH 4h OOS 3828 2025-01-01 0.58 1.64 1.90 | k1:0.59/0.300/51%/1.03/0.49/+0.000 k3:1.14/0.300/26%/0.53/0.70/+0.000 k6:1.75/0.300/17%/0.34/0.78/+0.000 k12:2.54/0.300/12%/0.24/0.86/+0.000 | $100 $0.300 15.0%
bin ETH 1d IS 731 2023-01-01 1.40 3.82 4.20 | k1:1.40/0.300/21%/0.43/0.76/+0.000 k3:2.72/0.300/11%/0.22/0.85/+0.000 k6:4.02/0.300/7%/0.15/0.93/+0.000 k12:6.13/0.300/5%/0.10/0.94/+0.000 | $48 $0.143 7.1%
bin ETH 1d OOS 638 2025-01-01 1.75 4.52 5.27 | k1:1.75/0.300/17%/0.34/0.76/+0.000 k3:3.37/0.300/9%/0.18/0.89/+0.000 k6:4.30/0.300/7%/0.14/0.91/+0.000 k12:6.88/0.300/4%/0.09/0.95/+0.000 | $38 $0.114 5.7%
hl_perp BTC 1h IS UNKNOWN (insufficient data)
hl_ BTC 1h OOS 4676 2026-03-20 0.18 0.45 0.54 | k1:0.18/0.192/107%/2.15/0.21/+0.001 k3:0.31/0.196/64%/1.28/0.41/+0.003 k6:0.45/0.202/45%/0.89/0.54/+0.006 k12:0.67/0.214/32%/0.64/0.65/+0.011 | $100 $0.190 9.5%
hl_ BTC 4h IS 1090 2024-07-03 0.53 1.33 1.53 | k1:0.53/0.198/37%/0.75/0.60/+0.010 k3:1.00/0.214/21%/0.43/0.75/+0.029 k6:1.44/0.237/16%/0.33/0.81/+0.057 k12:2.35/0.284/12%/0.24/0.88/+0.114 | $100 $0.190 9.5%
hl_ BTC 4h OOS 3829 2025-01-01 0.41 1.05 1.20 | k1:0.41/0.198/48%/0.96/0.51/+0.004 k3:0.77/0.214/28%/0.56/0.68/+0.011 k6:1.15/0.237/21%/0.41/0.76/+0.023 k12:1.70/0.284/17%/0.33/0.81/+0.045 | $100 $0.190 9.5%
hl_ BTC 1d IS 731 2023-01-01 1.19 3.24 3.50 | k1:1.19/0.237/20%/0.40/0.74/+0.057 k3:2.31/0.331/14%/0.29/0.82/+0.171 k6:3.49/0.472/14%/0.27/0.85/+0.342 k12:5.25/0.755/14%/0.29/0.83/+0.685 | $57 $0.109 5.4%
hl_ BTC 1d OOS 639 2025-01-01 1.16 2.96 3.21 | k1:1.16/0.237/20%/0.41/0.75/+0.023 k3:2.12/0.331/16%/0.31/0.85/+0.068 k6:2.93/0.472/16%/0.32/0.80/+0.136 k12:4.18/0.755/18%/0.36/0.80/+0.271 | $62 $0.118 5.9%
hl_perp ETH 1h IS UNKNOWN (insufficient data)
hl_ ETH 1h OOS 4676 2026-03-20 0.22 0.59 0.71 | k1:0.22/0.192/87%/1.75/0.29/+0.001 k3:0.39/0.196/50%/1.01/0.50/+0.003 k6:0.58/0.202/35%/0.69/0.62/+0.005 k12:0.85/0.214/25%/0.51/0.71/+0.010 | $100 $0.190 9.5%
hl_ ETH 4h IS 1090 2024-07-03 0.67 1.70 1.87 | k1:0.67/0.198/30%/0.59/0.67/+0.010 k3:1.22/0.214/18%/0.35/0.81/+0.030 k6:1.72/0.239/14%/0.28/0.84/+0.061 k12:2.65/0.288/11%/0.22/0.88/+0.121 | $100 $0.190 9.5%
hl_ ETH 4h OOS 3829 2025-01-01 0.58 1.64 1.90 | k1:0.58/0.198/34%/0.68/0.63/+0.003 k3:1.15/0.214/19%/0.37/0.77/+0.010 k6:1.75/0.239/14%/0.27/0.83/+0.020 k12:2.55/0.288/11%/0.23/0.87/+0.040 | $100 $0.190 9.5%
hl_ ETH 1d IS 731 2023-01-01 1.38 3.91 4.25 | k1:1.38/0.239/17%/0.35/0.80/+0.061 k3:2.75/0.337/12%/0.25/0.83/+0.182 k6:4.03/0.483/12%/0.24/0.88/+0.364 k12:6.16/0.777/13%/0.25/0.85/+0.729 | $47 $0.089 4.5%
hl_ ETH 1d OOS 639 2025-01-01 1.73 4.54 5.31 | k1:1.72/0.239/14%/0.28/0.82/+0.020 k3:3.35/0.337/10%/0.20/0.88/+0.060 k6:4.32/0.483/11%/0.22/0.87/+0.121 k12:6.90/0.777/11%/0.23/0.87/+0.242 | $38 $0.072 3.6%
```
## Readout (cost vs typical move, no directional claim)
- Cost below 10-20% of the median |move|: only the 1d cells (k≥3 for spot; k≥1 for ETH) and the 4h cells at k=12 (spot BTC 17-18%, ETH 12-15%; HL 11-17%). On HL 1d, funding drag stops the ratio improving past k=3, holding at about 11-18%.
- 1h is ruled out by cost at k≤3: cost is 50-150% of the median move. Spot 1h k=1 needs 2.6-3x the median move.
- At a $2 risk budget, 1h/4h hit the $100 cap. Cost then takes 15% (spot) or 9.5% (HL) of the risk budget per trade. On 1d, notional is $38-63 and cost is 3.6-9.4% of the risk budget.
- OOS ETH is more volatile than IS. BTC is stable across the two periods.
Reminder: these are unconditional absolute moves. They say nothing about whether direction can be predicted.
