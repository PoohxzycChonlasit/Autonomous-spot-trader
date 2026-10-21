# T-021 H6-NR7BO gate (IS 2023-01-01..2024-12-31, counts/moves only, no PnL)
Data: data.binance.vision spot monthly 1h+15m, 2022-12..2024-12 (Dec-2022 for NR7 lookback only). Script gate.py -> T-021_gate.json.
| symbol | NR7 days | entries | no breakout | last-hour breakout skipped | stop/time exits | mean |move| | median | exp OOS (x21/24) | gate |
|---|---|---|---|---|---|---|---|---|---|
| BTCUSDT | 102 | 54 | 46 | 2 | 12/42 | 1.217% | 0.741% | 47.2 | PASS |
| ETHUSDT | 97 | 47 | 50 | 0 | 9/38 | 1.402% | 0.983% | 41.1 | PASS |
Conventions: NR7 = prev UTC day range <= min of last 7 daily ranges (incl. itself), daily bars aggregated from 1h. Signal = first 1h close > prev-day high; fill = max(next 1h open, close of 2nd 15m candle after signal close); stop monitoring on 15m bars from fill time (signal+30m); stop exit = min(stop, bar open) on gaps; time exit = last 15m close before 00:00 UTC next day. A breakout on the 23:00 bar has no fill before the time exit -> skipped. Mean abs move is a magnitude measure only, not PnL, and costs are not included.

## T-022 H6-NR7BO v0 backtest (paper only) — params sha c7dea44bae4f1b1fd3e41983a08ac70e74acee0a289f4e7bd6ced354ced45653
Data max ts: {'BTCUSDT': '2026-09-30 23:45:00', 'ETHUSDT': '2026-09-30 23:45:00'} (holdout untouched). Script: run_oos.py; full output results.json.

### IS
|sym|n|gross%|net%|median net%|95% CI net%|baseline pctile|2x cost net%|worst-fill net%|cost % of $0.50|capped|<$5 skip|verdict|
|-|-|-|-|-|-|-|-|-|-|-|-|-|
|BTCUSDT|54|-0.028|-0.328|-0.390|[-0.679, 0.021]|29.7|-0.628|-0.351|20.2%|0%|0%|FAIL NOT ROBUST|
|ETHUSDT|47|0.141|-0.159|-0.476|[-0.556, 0.329]|77.0|-0.459|-0.200|13.6%|0%|0%|FAIL NOT ROBUST|
|COMBINED|99|0.039|-0.261|-0.427|[-0.636, 0.111]|54.7|-0.561|-0.293|16.8%|0%|0%|n/a |
Same-day conflicts skipped: {'base': 2, 'x2': 2, 'worst': 3}
Combined $ risk (base): {"total_pnl_usd": -8.259844739315662, "max_loss_per_trade_usd": 0.7546188299817201, "n_trades_loss_gt_1usd": 0, "max_drawdown_usd": 10.263417959488502, "halt_15usd_hit(drawdown>=15 or cum<=-15)": false, "min_cum_pnl_usd": -9.30018854471884, "any_utc_day_loss_gt_2usd": false, "worst_day_usd": -1.193864805456056}
Combined $ risk (2x cost): {"total_pnl_usd": -16.587468891698727, "max_loss_per_trade_usd": 1.0092376599634374, "n_trades_loss_gt_1usd": 1, "max_drawdown_usd": 17.0763223757273, "halt_15usd_hit(drawdown>=15 or cum<=-15)": true, "min_cum_pnl_usd": -16.902069117115985, "any_utc_day_loss_gt_2usd": false, "worst_day_usd": -1.387729610912114}
Combined $ risk (worst fill): {"total_pnl_usd": -8.429564495412082, "max_loss_per_trade_usd": 0.7693324889373491, "n_trades_loss_gt_1usd": 0, "max_drawdown_usd": 10.774160815086471, "halt_15usd_hit(drawdown>=15 or cum<=-15)": false, "min_cum_pnl_usd": -9.494710273327776, "any_utc_day_loss_gt_2usd": false, "worst_day_usd": -1.2093231732279115}

### OOS
|sym|n|gross%|net%|median net%|95% CI net%|baseline pctile|2x cost net%|worst-fill net%|cost % of $0.50|capped|<$5 skip|verdict|
|-|-|-|-|-|-|-|-|-|-|-|-|-|
|BTCUSDT|55|-0.189|-0.489|-0.516|[-0.811, -0.143]|31.8|-0.789|-0.515|21.4%|0%|0%|FAIL NOT ROBUST|
|ETHUSDT|61|-0.500|-0.800|-1.060|[-1.375, -0.270]|11.7|-1.100|-0.857|12.5%|0%|0%|FAIL NOT ROBUST|
|COMBINED|114|-0.347|-0.647|-0.813|[-1.062, -0.253]|9.1|-0.947|-0.679|16.2%|0%|0%|n/a |
Same-day conflicts skipped: {'base': 2, 'x2': 2, 'worst': 4}
Combined $ risk (base): {"total_pnl_usd": -14.691959334741284, "max_loss_per_trade_usd": 0.7790882352941166, "n_trades_loss_gt_1usd": 0, "max_drawdown_usd": 15.028230080706459, "halt_15usd_hit(drawdown>=15 or cum<=-15)": true, "min_cum_pnl_usd": -14.691959334741282, "any_utc_day_loss_gt_2usd": false, "worst_day_usd": -1.2592614145271983}
Combined $ risk (2x cost): {"total_pnl_usd": -23.920537782608815, "max_loss_per_trade_usd": 1.0581764705882344, "n_trades_loss_gt_1usd": 1, "max_drawdown_usd": 24.19213887550497, "halt_15usd_hit(drawdown>=15 or cum<=-15)": true, "min_cum_pnl_usd": -23.920537782608797, "any_utc_day_loss_gt_2usd": false, "worst_day_usd": -1.5185228290543975}
Combined $ risk (worst fill): {"total_pnl_usd": -14.266550895268857, "max_loss_per_trade_usd": 0.7929961587323394, "n_trades_loss_gt_1usd": 0, "max_drawdown_usd": 14.501551621444714, "halt_15usd_hit(drawdown>=15 or cum<=-15)": false, "min_cum_pnl_usd": -14.266550895268864, "any_utc_day_loss_gt_2usd": false, "worst_day_usd": -1.2356613006145878}

**OOS verdict: FAIL** (both symbols fail mean, bootstrap and baseline rules; NOT ROBUST).
Notes: fill<=stop -> notional set to $100 cap (never occurred). Halt flag = drawdown>=$15 or cum<=-$15. Combined baseline pools both symbols' non-NR7 days without conflict rule.
