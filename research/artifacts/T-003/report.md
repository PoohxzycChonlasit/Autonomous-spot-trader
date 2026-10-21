# H1 Backtest Report — RESEARCH_ONLY / NOT_EXECUTABLE_AT_$30

## Verdict
**REJECT**

Rule: REJECT if OOS mean net<=0 or CI lower<=0 or not beating random at 95th pct; UNKNOWN if OOS trades<100; else CANDIDATE

## Data
- Klines: Binance USDT-M BTCUSDT 1H, 32857 bars, 2023-01-01 00:00:00 UTC .. 2026-10-01 00:00:00 UTC
- Funding: AVAILABLE 2023-05-12 00:00:00 UTC .. 2026-10-14 14:00:00 UTC (29469 hourly pts). Hours without HL data treated as 0 funding. HL BTC funding history begins ~2023-05-12 (no earlier pts).
- HL vs Binance close: {"n_overlap_hours": 4676, "mean_abs_close_diff_bps": 1.7095655678892827, "median_abs_close_diff_bps": 1.096294034448205, "note": "HL candleSnapshot only serves ~recent 5000 candles; earlier windows returned 0. Overlap = most recent available hours up to 2026-10-01."}

## Frozen params
```json
{
  "strategy": "H1",
  "lookback": 20,
  "atr_period": 14,
  "stop_atr_mult": 2.0,
  "taker_fee_per_side": 0.00045,
  "slippage_per_side": 0.00025,
  "round_trip_cost": 0.0014,
  "stop_exit_slip_mult_sensitivity": 2.0,
  "IS": [
    "2023-01-01",
    "2024-12-31"
  ],
  "OOS": [
    "2025-01-01",
    "2026-09-30"
  ],
  "wf_block_months": 6,
  "bootstrap_block_trades": 10,
  "bootstrap_resamples": 5000,
  "random_sims": 1000,
  "seed": 12345,
  "label": "RESEARCH_ONLY / NOT_EXECUTABLE_AT_$30"
}
```

## In-sample (2023-01-01..2024-12-31)
- trades=432 mean=-0.1229% median=-1.0647% win=24.0741% total=-53.1055% maxDD_add=97.5045% funding_sum=-8.5752%

## Out-of-sample (2025-01-01..2026-09-30)
- trades=407 mean=-0.1648% median=-0.9486% win=26.0442% total=-67.0585% maxDD_add=85.9209% funding_sum=-0.8223%
- 95% CI (block bootstrap, block~10, 5000): [-0.3777%, 0.0604%]
- Sensitivity 2x stop slippage: mean=-0.1794% total=-73.0085% n=407

## Walk-forward 6m blocks
- 2023-01-01..2023-06-30: n=104 mean=0.0022% total=0.2258% win=23.0769% maxDD=37.1833%
- 2023-07-01..2023-12-31: n=107 mean=-0.2199% total=-23.5300% win=15.8879% maxDD=29.3524%
- 2024-01-01..2024-06-30: n=114 mean=-0.2652% total=-30.2329% win=28.9474% maxDD=33.0540%
- 2024-07-01..2024-12-31: n=107 mean=0.0040% total=0.4316% win=28.0374% maxDD=31.7608%
- 2025-01-01..2025-06-30: n=117 mean=-0.3597% total=-42.0883% win=27.3504% maxDD=54.8782%
- 2025-07-01..2025-12-31: n=125 mean=-0.2116% total=-26.4484% win=24.0000% maxDD=30.5884%
- 2026-01-01..2026-06-30: n=106 mean=0.0629% total=6.6691% win=28.3019% maxDD=32.5740%

## Baselines
- Buy&hold OOS gross=-10.6596% net_cost=-10.7996% net_cost_fund=-25.2162%
- Random entries: H1 percentile=40.2th; random mean_of_means=-0.1367%; p95=0.0429%; beats_95th=False

## Files
- `/workspace/autonomous-ai-trading-team/artifacts/T-003/results.json`
- `/workspace/autonomous-ai-trading-team/artifacts/T-003/report.md`
- `/workspace/autonomous-ai-trading-team/artifacts/T-003/backtest.py`
- `/workspace/h1/params.json`, `variants_tried.json`, `oos_trades.csv`, `baselines.json`

Generated: 2026-10-14 22:01:36 ICT