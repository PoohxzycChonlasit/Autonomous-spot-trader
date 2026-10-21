# T-060 addendum: duplicate rows, full-IS scan, threshold distributions (IS 2021-12-01..2024-06-30 only)
No P&L, no signals, no OOS data, nothing after 2024-06-30. Existing artifacts unmodified. One process: 3 download threads, strictly sequential processing.
Scripts: raw_check_0911_0913.py, scan_is_t060.py.
Outputs: eth_2022-09-11_13_dup_check.csv, is_dup_and_volume_scan.csv (1886 day-rows), is_threshold_distributions.json, is_scan_progress.jsonl.

## 1. ETH 2022-09-11/12/13 (VERIFIED: aggTrades and raw trades, both CHECKSUM-ok)
| day | agg rows | unique agg ids | exact dup rows | dup ratio | agg qty / dedup qty / raw trades qty | raw trades dups |
|---|---|---|---|---|---|---|
| 2022-09-11 | 2,028,646 | 1,014,323 | 1,014,323 | 0.50 | 7,818,990.6 / 3,909,495.3 / 3,909,495.3 | 0 |
| 2022-09-12 | 3,437,816 | 1,718,908 | 1,718,908 | 0.50 | 13,025,836.8 / 6,512,918.4 / 6,512,918.4 | 0 |
| 2022-09-13 | 4,813,446 | 2,406,723 | 2,406,723 | 0.50 | 19,321,722.8 / 9,660,861.4 / 9,660,861.4 | 0 |
- Every aggTrades row on these days appears exactly twice.
- After deduplication, quantity equals the raw trades file exactly.
- The raw trades files for these days contain no duplicates.
- BTCUSDT on the same days has no duplicate rows.

## 2. Full-IS duplicate scan (VERIFIED, every IS day, ETH 943 + BTC 943)
- 0 CHECKSUM failures.
- Exact-duplicate rows exist on **only** ETH 2022-09-11..13.
- There are 0 days with duplicate agg_trade_id rows that are not exact copies.
- Method note: an exact duplicate implies a duplicate agg_trade_id. The full-row check was therefore run only on days that had agg-id duplicates.

## 3. Full-IS distributions for future thresholds (after dedup; ETH+BTC pooled; no 2025-08 or other OOS observation used)
**Single trade_id skip size** (first_trade_id − previous last_trade_id − 1, positive gaps only): 533,414 gaps in total.

| skip size bin | count | cumulative |
|---|---|---|
| 1 | 354,717 | 0.665 |
| 2 | 91,356 | 0.836 |
| 3–4 | 56,729 | 0.943 |
| 5–9 | 25,445 | 0.990 |
| 10–19 | 4,667 | 0.9991 |
| 20–49 | 486 | 0.99997 |
| 50–99 | 12 | 0.999996 |
| 100–9,999 | 0 | |
| ≥10,000 | 2 | 1.0 |

- Maximum ordinary skip is 85 (BTC 2023-01-14).
- The only two skips above 100 are both on **2022-09-06**: ETH 228,014 ids and BTC 85,320 ids.
- On that same day the aggTrades rows are absent from 4–5 5m bars per symbol where klines show volume (relative diff 1.0).
- This is one venue-wide event. Reading it as an outage or maintenance window is an INFERENCE; the cause is UNKNOWN.
- A threshold of **> 100 ids** isolates exactly this event in IS.

**Per-5m-bar |sum aggTrades qty − kline volume| / kline volume:** 543,119 bars, 0 kline-missing bars.

| bin | count | cumulative |
|---|---|---|
| < 1e-6 | 451,922 | 0.832 |
| 1e-6 – 1e-4 | 56,743 | 0.937 |
| 1e-4 – 0.1% | 25,934 | 0.984 |
| 0.1–0.2% | 4,041 | 0.9918 |
| 0.2–0.5% | 2,943 | 0.9972 |
| 0.5–1% | 951 | 0.9989 |
| 1–2% | 382 | 0.99963 |
| 2–5% | 162 | 0.99992 |
| 5–10% | 33 | 0.99999 |
| 10–50% | 4 | |
| ≥ 100% | 4 | 1.0 |

- **1,536 bars exceed 0.5%** after dedup, which is 0.28% of IS bars. Before dedup the count is 2,400; the difference is the 3 duplicated ETH days.
- By year: 2021: 37, 2022: 388, 2023: 613, 2024: 498.
- Extreme bars occur on BTC 2023-11-10 (5.07×, one bar) and on the 2022-09-06 event.
- If a future prereg adopts the 0.5% per-bar threshold together with a 30-minute window, the skip share is estimated at about 1–2% of decisions. That is an INFERENCE, not measured on decisions.
- Proposed locking: threshold set A = {single skip > 100 ids; bar volume relative diff > 0.5%}.
  - Its basis is is_threshold_distributions.json; see SHA256SUMS for that file's sha.
  - It still needs Validator approval in a future prereg.

## 4. Did other artifacts use the 2022-09-11..13 aggTrades?
- **T-053 r4 (and r3): NO (VERIFIED).**
  - Its input manifest data_manifest_r3_inputs.csv lists only fundingRate, klines_5m, markPriceKlines_5m, metrics and premiumIndexKlines_1h.
  - No script in T-053 run_r3 or run_r4 references aggTrades.
  - No errata is needed.
- **T-056 coverage report (/workspace/artifacts/T-056): listing-level only (VERIFIED).**
  - It counted these days as present and "good" by file existence and a size heuristic. It notes that row completeness is UNKNOWN unless sampled.
  - It did not open these files. Its 2022-09 aggTrades "good" status is therefore wrong about content.
  - See ERRATA_T-056.md.
- **T-055 run_v3: YES.** See ERRATA_T-055.md.

## Limitations
- The cause of the gaps (RPI, STP, liquidation handling, outage) remains UNKNOWN.
- The decision-level skip share is not computed.
- The kline volume used is Vision klines, which is also a Binance-derived source and not independent.
- The OOS behaviour, including the rise from 2025-08, is deliberately unexamined.
- The first scan attempt stalled on downloads and was restarted with a resume log. Days were not double-counted: the final CSV has 1,886 unique (symbol, day) rows.
