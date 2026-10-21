# H4-D1-TSMOM — test #4 — RESEARCH_ONLY
Binance spot 1d klines (data-api.binance.vision), 2022-11-01..2026-09-30 UTC, 1430 bars per asset, no gaps. Parameters frozen (SMA20, ATR14 Wilder, 2xATR fixed stop); none changed.
sha256 params.json 7897c0e9…6776566 and variants_tried.json a763496a…486a1, both identical before and after the run. Note: params.json mtime is 22:45 ICT, later than amended_at 22:36; it was not modified by this run.

## OOS (2025-01-01..2026-09-30, by entry date), base costs 0.30% RT
| | BTC | ETH |
|---|---|---|
| n | 37 | 37 |
| mean / median net % | +0.22 / -1.83 | +0.77 / -3.03 |
| win % | 24.3 | 24.3 |
| sum net % / $ | +8.18 / +$3.35 | +28.65 / +$9.51 |
| time in market | 48.7% | 46.9% |
| maxDD $ (MTM / closed) | 11.14 / 9.97 | 10.08 / 8.03 |
| block-bootstrap 95% CI of mean (5-trade blocks, 5000) | [-1.86, +1.78] | [-2.21, +4.29] |
| random baseline percentile | 73.6 (p95 = +0.94%) | 68.9 (p95 = +2.27%) |
| B&H OOS / scaled by TIM | -10.9% / -5.3% | -19.8% / -9.3% |
| mean notional / $ risk | $32.1 / $2.00 | $20.6 / $2.00 |
| worst trade $ (all periods) | -2.13 | -2.10 |
| **verdict** | **REJECT** (CI includes 0, pct <95, mean <0.30%) | **REJECT** (CI includes 0, pct <95) |

**OVERALL: REJECT.** Risk veto at $4 was not hit.
Sensitivity OOS mean (BTC / ETH): fill at open x1.001 gives 0.13 / 0.68; fee 0.075% gives 0.27 / 0.82; 2x stop slip gives 0.22 / 0.77; all three together give 0.17 / 0.73.

## Combined $100 account (non-compounding, MTM at daily close)
FULL: maxDD $23.31 (2023-10-18), $15 halt first trips 2023-06-07, end P&L +$73.5. IS: maxDD $23.31, halt trips 2023-06-07. OOS: maxDD $19.54 (2026-04-06), halt trips 2026-01-20, P&L +$12.86. The halt was reported only, not enforced.
Scaling method: when one asset enters while the other is open and the combined notional is over $100, both are scaled by k = 100/sum. The open leg is partly sold at that open, with costs. It never triggered: the maximum overlapping notional was $91.55.

## Caveats
The random baseline uses permutations of H4's OOS durations, which exactly match the planned time in market. The random 2xATR stops cut holds short, so realized random time in market is about 36% versus H4's 47-49%. One trade per asset is still open at the end and is marked at the last close (eod_open). Fewer than 40 trades per asset means wide CIs.
