# T-053 r3 results -- **DATA BLOCKED**
prereg_r3.md sha256 851bc6e4cfdc65e5b96aabed1832af5ab3b03cb7229f748565594e769bf09d17 (verified before run).
Run 2026-10-22 ~01:35-01:45 (UTC+7). Binance Vision (data.binance.vision) only; no fapi/live API, no keys, no orders.
Nothing after 2026-09-30 was downloaded or read.

## Verdict
**DATA BLOCKED** (Validator binding pre-run check (a)). Daily metrics file `ETHUSDT-metrics-2024-02-16` (IS period)
has 163 rows, first 2024-02-16 00:00 UTC, last **13:30 UTC** (should be 23:55). Per the rule, the run stopped before
any signal computation. No IS thresholds were computed, no signals, no trades, no returns, no p-values,
no CIs, no baseline, no perturbation test. trades.csv is header-only. Holm family is not evaluated (r3 hypotheses
have no p-values; they are charged to the counter as run-but-blocked).
Every other timestamp/structure check passed (below), so only this one file triggered the block.

## Pre-run checks (timestamps/structure only)
| check | result |
|---|---|
| download | 1997/1997 files, all match Vision .CHECKSUM (data_manifest.csv: sha256 of every input) |
| (a) metrics first row 00:00 and last row 23:55 UTC of filename date | 1764/1765 pass; **FAIL: 2024-02-16 (last 13:30, 163 rows)** |
| (b) duplicate timestamps dropped (metrics, after sort) | 0 in every file, 0 total |
| metrics missing days, OOS 2024-07-01..2026-09-30 | 0/822 (0%), under the 5% limit |
| metrics missing 5m rows | 140 total (incl. 2024-02-16 afternoon); 5 of 236,736 in OOS |
| timestamp units (13=ms, 16=us) | klines 5m, markPrice 5m, premiumIndex 1h, fundingRate: 58/58 files each, all 13-digit ms, none mixed |
| 2024-12/2025-01 boundary (5m klines, 23:00-01:00) | 25 bars, contiguous |
| 5m kline gaps / dups 2021-12..2026-09 | 0 / 0 |
| fundingRate columns | exactly calc_time, funding_interval_hours, last_funding_rate (fail-closed check). 5295 rows |
| funding_interval_hours checked row by row against calc_time spacing | all 8h, 0 mismatches |
Skip rate, funding per trade, loss-cap breaches, gap-throughs >1.5%: not computed (blocked before trades).

## Prior family p-values collected for Holm (family_pvalues.json; not applied)
#1 H1 0.93*, #2 H1-SPOT 0.99*, #3 H2-MR4H 0.9998, #4 H4-D1 0.32*, #5 H5 (shelved) 1, #6 H6-NR7BO 0.99*, #7 T-046 1.0,
T-049 1, T-053 r1 1. (*Prior reports give no p-value. These are normal approximations from the reported 95% CI and mean.)
Note: this list has 9 prior entries, and adding r3 1h/4h makes 11. That conflicts with the prereg's m=9. The Validator needs to settle the count.

## Code changes made during the run (before any signal computation)
1. Pre-2022 kline files have no header row, so a fail-closed headerless parser was added (12 columns, numeric first cell).
2. Fixed the metrics epoch conversion (pandas datetime resolution) to explicit ms; found by the missing-rows count.
Neither change touches signal, threshold or exit logic.

## Limitations
- Metrics create_time is a string. Its UTC basis is UNVERIFIED beyond the first/last-row boundary check.
- The pre-2026 funding interval is taken from the files' funding_interval_hours, not independently verified.
- PIT_UNVERIFIED (metrics publication latency) would cap any label at PROVISIONAL.
- bookTicker/bookDepth spread/slippage (descriptive only in the prereg) was not downloaded, because the run was blocked first.
- The step size 0.001 ETH is still an unverified assumption.

## Options for Validator (not taken)
Any rerun needs a new prereg revision (e.g. a rule for partial metrics days, such as masking decisions whose required
rows are missing). That would be a post-hoc rule change and must count as a new test or be explicitly approved.
