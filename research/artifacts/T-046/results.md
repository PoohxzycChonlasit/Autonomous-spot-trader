# T-046 results (negative-funding BTCUSDT spot long)
prereg.md sha256 055e3eddfe292ff03da501bfd4b278c08efcc2b40889a3f98068f1f3fc1488d2 (verified). Code: run_t046.py; tests: tests/test_t046.py.

## Data
Binance Vision only (no API, no keys). BTCUSDT+ETHUSDT UM funding monthly + spot 1h klines, 2020-01..2026-09.
324/324 files downloaded, 324/324 .CHECKSUM match (data_manifest.csv). Coverage 100% of months. Holdout (>2026-09-30) not loaded.
Funding timestamp column: `calc_time` (file columns: calc_time, funding_interval_hours, last_funding_rate). BTC funding rows 7395; BTC 1h bars 59129.
Units: per-file digit count (13=ms,16=us); files from 2025-01 are us, normalised to ms; no mixed/unknown units, no duplicates, no out-of-order.
Spot 1h gaps (Binance exchange-side, identical in BTC & ETH, all IS, none in OOS):
- 2020-02-09 01:00 -> 2020-02-09 03:00 (1 missing bars)
- 2020-02-19 11:00 -> 2020-02-19 17:00 (5 missing bars)
- 2020-03-04 09:00 -> 2020-03-04 11:00 (1 missing bars)
- 2020-04-25 01:00 -> 2020-04-25 04:00 (2 missing bars)
- 2020-06-28 01:00 -> 2020-06-28 05:00 (3 missing bars)
- 2020-11-30 05:00 -> 2020-11-30 07:00 (1 missing bars)
- 2020-12-21 14:00 -> 2020-12-21 18:00 (3 missing bars)
- 2020-12-25 01:00 -> 2020-12-25 03:00 (1 missing bars)
- 2021-02-11 03:00 -> 2021-02-11 05:00 (1 missing bars)
- 2021-03-06 01:00 -> 2021-03-06 03:00 (1 missing bars)
- 2021-04-20 01:00 -> 2021-04-20 04:00 (2 missing bars)
- 2021-04-25 04:00 -> 2021-04-25 08:00 (3 missing bars)
- 2021-08-13 01:00 -> 2021-08-13 06:00 (4 missing bars)
- 2021-09-29 06:00 -> 2021-09-29 09:00 (2 missing bars)
- 2023-03-24 12:00 -> 2023-03-24 14:00 (1 missing bars)
Handling (fail closed, no fill): a signal whose entry bar is >1h after funding or whose 8h window contains a gap is not traded. Count of signals affected: 0. OOS series asserted contiguous (script aborts otherwise).

## Method
Signal: funding rate <0 at calc_time. Entry: open of first 1h bar with open_time > calc_time. One position at a time. Exit: stop 1.2% below entry (bar low; if bar open < stop, fill at open) or time exit at close of 8th bar. $21 size. Net = gross - cost (base 0.80%, stress 1.00%, info 0.50%). Breach = $ loss > $0.50.
IS 2020-01-01..2024-06-30, OOS 2024-07-01..2026-09-30 by entry time. Bootstrap: moving 24-trade blocks, 10,000 resamples on mean-centred returns, seed 46. Baseline: seeds 0..999, random OOS entry bars, same n/exits/costs, non-overlapping.

## Results (BTCUSDT)
Trades: 1036 (IS 604, OOS 432). Signals skipped in position: 0.
| OOS | mean net/trade | sd | t | p (t, 1-sided) | p (block boot) | Bonferroni/Holm m=7 |
|---|---|---|---|---|---|---|
| base 0.80% | -0.7378% | 1.1974% | -12.81 | 1.0000 | 1.0000 | 1.0000 |
| stress 1.00% | -0.9378% | 1.1974% | -16.28 | 1.0000 | 1.0000 | 1.0000 |
| info 0.50% | -0.4378% | 1.1974% | -7.60 | 1.0000 | 1.0000 | n/a |
OOS gross mean 0.0622%. IS mean net base -0.6630%, stress -0.8630%.
Power (delta 0.30%, actual sigma 1.197%, n=432): 0.9998; n for 80% power at actual sigma: 98.
Baseline: mean of random means -0.8045%, 95th pct -0.7179%; strategy percentile 91.0.
Exits OOS: {'time': 315, 'stop': 117, 'gap_stop': 0}. Loss-cap breaches: 0 (worst stress loss $-0.462).
ETH (descriptive): OOS n 468, mean base -0.7852%; IS mean -0.8417%.

## Tests
7/7 unittest pass: unit detection, 2024-12/2025-01 contiguity, OOS contiguity, fail-closed validation, entry>funding on every trade, no-lookahead perturbation (2 cut points, byte-identical trades/decisions), gap-stop fill at open.

## PIT
PIT_UNVERIFIED: archive.org CDX queries (binance.com/en/futures/funding-history*, bapi funding-rate-history*) timed out/returned nothing within 40s; 0% PIT coverage. Verdict capped at PROVISIONAL.

## Limitations
Slippage assumed; funding history may be revised (not PIT verified); IS gaps excluded rather than filled; time-exit at bar close (= next open).

## Verdict
n=432 >= 155. OOS raw p=1.0000 (not <0.05), stress mean <0, IS mean <0, baseline percentile 91.0 (<95), breaches 0, no-lookahead pass.
**NO EDGE (PROVISIONAL, PIT_UNVERIFIED) - candidate label only; Validator decides**
