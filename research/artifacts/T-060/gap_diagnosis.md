# T-060: Why trade_id gaps occur in Binance Vision USD-M aggTrades (ETHUSDT, BTCUSDT). IS only.
Status: diagnosis only. No P&L, no signals and no strategy outputs were computed or read. Nothing on or after 2024-07-01 was loaded.
run_v3 and the prereg files are unmodified. Concurrency was 1.

## Data and method
- **Sample:** 20 IS days, 10 per symbol, spread over 2021-12..2024-06 (see sample_day_summary.csv).
  - Some days were picked deliberately: the highest-gap days in the IS gap_counts and a few known stress days.
  - The rest were picked as ordinary days.
  - The sample is therefore biased toward extreme days.
- **Files:** for each sample day, the daily aggTrades and the daily raw trades files from data.binance.vision, both CHECKSUM-verified (sample_manifest.csv).
- **Context:** IS-only monthly aggregates from T-055/run_v3/gap_counts.csv, read-only (is_monthly_gap_counts.csv).
- **Checks** (diag_t060.py):
  - agg_trade_id continuity;
  - first_trade_id[k] vs last_trade_id[k-1]+1;
  - whether ids missing from aggTrades appear in the raw trades file;
  - the raw file's own id gaps;
  - raw ids not covered by any agg range;
  - total quantity in aggTrades vs raw trades;
  - gap sizes, hour-of-day, and ms since the previous agg row.

## Findings
1. **(a) The detector uses the right ids. VERIFIED.**
   - agg_trade_id has 0 gaps on 19 of 20 days.
   - The gaps are in trade_id (first_trade_id vs the previous row's last_trade_id+1), which is what the T-055 rule specifies.
   - The detector is not mistaking normal agg compression for gaps, because compression stays inside one row's [first, last] range.
   - It reproduces the prereg figure of 51 gaps on ETH 2024-03-01.
2. **(b) The missing ids are absent from the raw trades file too. VERIFIED.**
   - Across all 20 days, 1 of about 137k checked missing ids was found in raw trades.
   - The raw trades file has its own id gaps. Every agg gap coincides with a raw gap (agg_gaps_matching_raw_gap equals tid_gaps).
   - Further raw gaps sit inside agg rows (raw_gaps_inside_agg_rows), so agg ranges span unpublished ids as well.
   - Total quantity in aggTrades equals raw trades to within float error on most days.
   - On a few days, raw has 1–11 trades outside any agg range, a small difference.
   - So these ids were never published in either dataset. The public trade tape is not missing volume relative to raw trades.
3. **The extreme ETH days 2022-09-11..13 are a different problem. VERIFIED.**
   - The aggTrades file for 2022-09-12 contains every row exactly twice: 3,437,816 rows, 1,718,908 unique agg ids, and every (first_trade_id, last_trade_id) pair duplicated.
   - The about 1.7M "gaps" that day are duplicate rows, which show up as negative gap sizes. They are not missing trades.
   - The quantity summed from aggTrades is double the raw quantity.
   - 2022-09-11 and 2022-09-13 have the same gap pattern. That they are also duplicated is an INFERENCE; their files were not opened.
   - Impact on T-055 (informational, not re-run): the 5m buy/sell volumes in run_v3/agg are doubled on these IS days.
4. **(d) Distribution. VERIFIED on the sample.**
   - Gap sizes, excluding the duplicate day: median 1 id, 75th percentile 2, maximum 42.
   - Median time from the previous agg row is 4 ms; the 75th percentile is 10 ms.
   - Gaps cluster hard in event hours. For example:
     - 2023-08-17 21h UTC (crash): about 4.2–4.7k per symbol in that hour;
     - 2022-11-08 19h and 04h;
     - 2021-12-04 04–05h;
     - 2022-05-11 12h.
   - Quiet days have about 8–200 gaps per day.
   - Gap rate scales with burst activity, not with session or clock time.
5. **(c) What the skipped ids are. UNKNOWN / INFERENCE.**
   - The pattern looks like this: small skips of 1–5 ids, inside fast bursts, in both files.
   - That fits ids consumed by matching-engine events that are not published as public trades.
   - Candidates include self-trade-prevention expiries, liquidation or insurance-fund handling, and RPI or other non-public fills.
   - These data cannot tell those causes apart, and Binance documentation was not consulted.
   - Venue maintenance does not explain it: gaps sit in active bursts, not in quiet windows.
6. **OOS growth. UNKNOWN, not examined by design.** T-055 recorded about 10x more gaps from 2025-08 onward. Explaining that would need OOS data, which this task forbids.

## Proposed candidate gap rule (for a FUTURE prereg only; not applied to any result)
1. Before aggregation, drop exact duplicate aggTrades rows. Count and report them per day. If more than 1% of a day's rows are duplicates, flag the day DUP_SUSPECT and exclude it.
2. Integrity gate per decision window [t-30m, t]:
   - agg_trade_id is contiguous;
   - no 5m bar has zero agg rows;
   - in each 5m bar, the summed aggTrades quantity matches kline volume within 0.5%.
   If any check fails, SKIP the decision.
3. trade_id gaps (first_trade_id != previous last_trade_id + 1) become a reported statistic only, not a skip trigger. The exception is a large single skip, with a threshold fixed on IS (for example a gap above 100 ids, the IS 99.99th percentile, to be locked).
4. Keep the 5% DATA BLOCKED gate, applied to the skips produced by rule 2.
5. Before adoption, verify rule 2's thresholds on IS only and lock them. Validator approval is required. This rule changes T-055's skip logic, so any re-test is a new preregistration with an m increment.

## Limitations
- 20 days is a small sample, biased toward extreme days.
- Only 2022-09-12 was checked for duplicate rows; the other duplicate days are inferred.
- The cause in (c) is UNKNOWN.
- The kline-volume cross-check in rule 2 was not computed here.
- OOS behaviour is unexamined.
