# T-026 Failure taxonomy H1–H6 (read-only evidence review)

Generated 2026-10-15 ICT. Categories: no predictive edge, transaction costs, weak sample size, data limitations, overfitting, selection bias, execution constraints, risk incompatibility.

| ID | Primary | Secondary | OOS n | OOS gross | OOS net | Verdict |
|-|-|-|-|-|-|-|
| H1 | no predictive edge | transaction costs | 407 | OOS -0.023% | OOS -0.165% | REJECT — VALIDATOR (state.db verdicts id 5); RISK VETO_EXECUTION (id 1) |
| H1-SPOT | no predictive edge | overfitting | 209 | OOS -0.010% | OOS -0.310% | REJECT — VALIDATOR (id 6, task T-007); RISK DENY_PAPER (id 7) |
| H2-MR4H | no predictive edge | risk incompatibility | 181 | OOS -0.137% (mean of gross_ret, derived) | OOS -0.437% | REJECT — VALIDATOR (id 12, task T-011); RISK DENY_PAPER (id 11) |
| H4-D1-TSMOM | weak sample size | risk incompatibility | BTC 37 / ETH 37 | OOS BTC +0.52%, ETH +1.08% (derived exit/entry-1 from trade csv) | OOS BTC +0.22%, ETH +0.77% | REJECT — VALIDATOR (id 16); RISK DENY_PAPER (id 17) |
| H5-FUND | weak sample size | NOT DETERMINABLE (no PnL evidence) | NOT FOUND (not run; extrapolated BTC 28.0 / ETH 13.1) | NOT FOUND (pnl_computed=false) | NOT FOUND | Shelved on signal count only (no verdicts row for T-016 found); recorded in H5-XSMOM params test_number_note |
| H5-XSMOM | execution constraints | weak sample size | NOT FOUND (not run; expected 6.1 / 29.8) | NOT FOUND (no_pnl) | NOT FOUND | RISK_BLOCKED — RISK (id 27, T-022); VALIDATOR ACCEPT_CLOSE (id 28) |
| H6-NR7BO | no predictive edge | transaction costs | BTC 55 / ETH 61 / comb 114 | OOS BTC -0.189%, ETH -0.500%, comb -0.347% | OOS BTC -0.489%, ETH -0.800%, comb -0.647% | REJECT — VALIDATOR (id 29, T-H6); RISK DENY_PAPER (id 30) |

## H1
- Hypothesis: Donchian-20 1H breakout, 2xATR14 stop (long/short perp) — `/workspace/h1/params.json`
- Market/timeframe: Binance USDT-M BTCUSDT perp proxy (HL funding), 1H — `/workspace/h1/report.md`
- IS n: 432; OOS n: 407 — `/workspace/h1/results.json`
- Gross mean/trade: IS +0.037% / OOS -0.023%
- Net mean/trade: IS -0.123% / OOS -0.165% — `/workspace/h1/results.json`
- 95% CI (OOS net mean): OOS [-0.378%, +0.060%] — `/workspace/h1/results.json`
- Random-baseline percentile: 40.2 (beats p95: false) — `/workspace/h1/baselines.json`
- Cost assumption: 0.14% RT (0.045% taker + 0.025% slip /side) + funding — `/workspace/h1/params.json`
- Final verdict / by: REJECT — VALIDATOR (state.db verdicts id 5); RISK VETO_EXECUTION (id 1) — `/workspace/autonomous-ai-trading-team/state.db`
- Cause: primary **no predictive edge**, secondary **transaction costs** — OOS gross <0; IS gross +0.037% turned net -0.123% after 0.14% RT+funding

## H1-SPOT
- Hypothesis: Long-only Donchian-20 1H breakout, exit 20-low or 2xATR14 stop — `/workspace/h1-spot/params.json`
- Market/timeframe: Binance spot BTCUSDT, 1H — `/workspace/h1-spot/params.json`
- IS n: 228; OOS n: 209 — `/workspace/h1-spot/results.json`
- Gross mean/trade: IS +0.404% / OOS -0.010%
- Net mean/trade: IS +0.104% / OOS -0.310% — `/workspace/h1-spot/results.json`
- 95% CI (OOS net mean): OOS [-0.544%, -0.036%] — `/workspace/h1-spot/results.json`
- Random-baseline percentile: 54.7 (beats p95: false) — `/workspace/h1-spot/baselines.json`
- Cost assumption: 0.30% RT (0.10% fee + 0.05% slip /side), VIP0 provisional — `/workspace/h1-spot/params.json`
- Final verdict / by: REJECT — VALIDATOR (id 6, task T-007); RISK DENY_PAPER (id 7) — `/workspace/autonomous-ai-trading-team/state.db`
- Cause: primary **no predictive edge**, secondary **overfitting** — IS gross/net positive collapsed to OOS gross ~0 (IS->OOS decay; test #2 on same BTC 1H data, multiple-testing note in results.json)

## H2-MR4H
- Hypothesis: Long when close < SMA20 - 2xATR14; TP +1ATR, stop -1ATR, 12-bar time stop — `/workspace/h2-mr4h/params.json`
- Market/timeframe: Binance spot BTCUSDT, 4H — `/workspace/h2-mr4h/params.json`
- IS n: 150; OOS n: 181 — `/workspace/h2-mr4h/results.json`
- Gross mean/trade: IS NOT FOUND / OOS -0.137% (mean of gross_ret, derived)
- Net mean/trade: IS -0.379% / OOS -0.437% — `/workspace/h2-mr4h/results.json; gross: /workspace/autonomous-ai-trading-team/artifacts/T-H2-MR4H/oos_trades.csv`
- 95% CI (OOS net mean): OOS [-0.669%, -0.200%] — `/workspace/h2-mr4h/results.json`
- Random-baseline percentile: 16.3 vs random portfolios (beats p95: false) — `/workspace/h2-mr4h/baselines.json`
- Cost assumption: 0.30% RT (0.10% fee + 0.05% slip /side) — `/workspace/h2-mr4h/params.json`
- Final verdict / by: REJECT — VALIDATOR (id 12, task T-011); RISK DENY_PAPER (id 11) — `/workspace/autonomous-ai-trading-team/state.db`
- Cause: primary **no predictive edge**, secondary **risk incompatibility** — OOS gross <0, whole CI <0; $15 halt hit by OOS trade #14

## H4-D1-TSMOM
- Hypothesis: Long on daily close crossing above SMA20; exit close<SMA20 or fixed 2xATR14 stop — `/workspace/h4-d1/params.json`
- Market/timeframe: Binance spot BTCUSDT + ETHUSDT, 1D — `/workspace/h4-d1/params.json`
- IS n: BTC 44 / ETH 36; OOS n: BTC 37 / ETH 37 — `/workspace/h4-d1/results.json`
- Gross mean/trade: IS NOT FOUND / OOS BTC +0.52%, ETH +1.08% (derived exit/entry-1 from trade csv)
- Net mean/trade: IS BTC +2.47%, ETH +1.65% / OOS BTC +0.22%, ETH +0.77% — `/workspace/h4-d1/results.json; gross: /workspace/autonomous-ai-trading-team/artifacts/T-H4-D1/oos_trades_{BTC,ETH}.csv`
- 95% CI (OOS net mean): OOS BTC [-1.86%, +1.78%]; ETH [-2.21%, +4.29%] — `/workspace/h4-d1/results.json`
- Random-baseline percentile: BTC 73.6 / ETH 68.9 — `/workspace/h4-d1/results.json`
- Cost assumption: 0.30% RT — `/workspace/h4-d1/params.json`
- Final verdict / by: REJECT — VALIDATOR (id 16); RISK DENY_PAPER (id 17) — `/workspace/autonomous-ai-trading-team/state.db`
- Cause: primary **weak sample size**, secondary **risk incompatibility** — net >0 but n=37/asset gives CI spanning 0; combined OOS maxDD $19.54 > $15 halt

## H5-FUND
- Hypothesis: Spot long after causal 3-print funding sum below prior-365d 10th pct; 5d hold — `/workspace/autonomous-ai-trading-team/state.db (tasks T-016 objective); /workspace/h5-fund/report.md`
- Market/timeframe: BTC, ETH (funding signal; spot entry), daily 00:00 UTC entry — `/workspace/h5-fund/report.md`
- IS n: BTC 32 / ETH 15 (signal count only); OOS n: NOT FOUND (not run; extrapolated BTC 28.0 / ETH 13.1) — `/workspace/h5-fund/T-016_signal_count.json`
- Gross mean/trade: NOT FOUND (pnl_computed=false)
- Net mean/trade: NOT FOUND — `/workspace/h5-fund/T-016_signal_count.json`
- 95% CI (OOS net mean): NOT FOUND — `-`
- Random-baseline percentile: NOT FOUND — `-`
- Cost assumption: NOT FOUND — `-`
- Final verdict / by: Shelved on signal count only (no verdicts row for T-016 found); recorded in H5-XSMOM params test_number_note — `/workspace/h5-xsmom/params.json`
- Cause: primary **weak sample size**, secondary **NOT DETERMINABLE (no PnL evidence)** — extrapolated OOS trades <30 for both assets

## H5-XSMOM
- Hypothesis: Weekly top-2 by 28d return among top-30 volume USDT spot coins with close>SMA50; 2xATR14 stop — `/workspace/h5-xsmom/params.json`
- Market/timeframe: Binance spot alt USDT pairs (survivorship-safe), 1D / weekly rebalance — `/workspace/h5-xsmom/report.md`
- IS n: 111 entries unsized; 7 @ $0.50 risk, 34 @ $1.00 risk; OOS n: NOT FOUND (not run; expected 6.1 / 29.8) — `/workspace/h5-xsmom/T-017_signal_count.json; /workspace/h5-xsmom/report_v1.md`
- Gross mean/trade: NOT FOUND (no_pnl)
- Net mean/trade: NOT FOUND — `/workspace/h5-xsmom/report_v1.md`
- 95% CI (OOS net mean): NOT FOUND — `-`
- Random-baseline percentile: NOT FOUND — `-`
- Cost assumption: 0.30% RT vol-rank 1-10, 0.60% rank 11-30 (planned) — `/workspace/h5-xsmom/params.json`
- Final verdict / by: RISK_BLOCKED — RISK (id 27, T-022); VALIDATOR ACCEPT_CLOSE (id 28) — `/workspace/autonomous-ai-trading-team/state.db`
- Cause: primary **execution constraints**, secondary **weak sample size** — 2xATR stops 12-76% -> notional < $5 min; 198/206 signals skipped at $0.50; <30 OOS trades even at $1

## H6-NR7BO
- Hypothesis: After NR7 day, long on first 1h close > prior-day high; stop, exit before 00:00 UTC — `/workspace/h6-nr7bo/params.json`
- Market/timeframe: Binance spot BTCUSDT + ETHUSDT, 1h signal / 15m fills, intraday — `/workspace/h6-nr7bo/params.json`
- IS n: BTC 54 / ETH 47 / comb 99; OOS n: BTC 55 / ETH 61 / comb 114 — `/workspace/h6-nr7bo/results.json`
- Gross mean/trade: IS comb +0.039% / OOS BTC -0.189%, ETH -0.500%, comb -0.347%
- Net mean/trade: IS comb -0.261% / OOS BTC -0.489%, ETH -0.800%, comb -0.647% — `/workspace/h6-nr7bo/results.json`
- 95% CI (OOS net mean): OOS BTC [-0.811%, -0.143%]; ETH [-1.375%, -0.270%]; comb [-1.062%, -0.253%] — `/workspace/h6-nr7bo/report.md`
- Random-baseline percentile: OOS BTC 31.8 / ETH 11.7 / comb 9.1 — `/workspace/h6-nr7bo/report.md`
- Cost assumption: 0.30% RT base, 0.60% stress — `/workspace/h6-nr7bo/params.json`
- Final verdict / by: REJECT — VALIDATOR (id 29, T-H6); RISK DENY_PAPER (id 30) — `/workspace/autonomous-ai-trading-team/state.db`
- Cause: primary **no predictive edge**, secondary **transaction costs** — OOS gross <0 both assets; IS gross ~+0.04% wiped by 0.30% RT (cost ~16% of $0.50 risk)

## Notes
- Window: no file content after 2026-09-30 opened; all numbers from existing artifacts, no reruns.
- Derived (not reported in summaries): H2 OOS gross = mean(gross_ret) of T-H2-MR4H/oos_trades.csv; H4 OOS gross = mean(exit_px/entry_px-1) of T-H4-D1/oos_trades_*.csv (approx; ignores partial-scale costs).
- Artifact dirs T-016/T-017 exist; T-021 artifact dir NOT FOUND under artifacts/ (evidence read from /workspace/h6-nr7bo/T-021_gate.json).
- H5-FUND: no state.db verdict row found for T-016; cost assumption NOT FOUND.
