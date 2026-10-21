# ERRATA for T-055 run_v3 (written in T-060; run_v3 not modified, nothing re-run, no P&L inspected)
**Defect (VERIFIED, T-060):** the Vision ETHUSDT aggTrades files for 2022-09-11, 2022-09-12 and 2022-09-13, all IS days, contain every row exactly twice. Ratio 0.50; 1.01M, 1.72M and 2.41M duplicate rows.
run_v3/fetch_v3.py did not deduplicate them. It recorded the duplicates in agg_id_dups, which run_v3/gap_counts.csv shows, but did not act on them.

**Affected fields (qualitative):**
1. **agg/ETHUSDT_2022-09-1{1,2,3}.npz buy/sell:** 5m taker buy and sell volumes are doubled, so delta and CVD6 are doubled on those days.
2. **trade_id gap counts:** each duplicate row registers as a gap, giving about 1.0M, 1.7M and 2.4M on those days. The real gap counts after dedup are 31, 43 and 1,074.
   - run_v3 gap_counts.csv and the IS gap totals in results.json are inflated. ETH 2022-09 shows about 5.1M gaps against about 1.1k real.
   - As a result, every IS decision on these 3 days was trade_id-gap-skipped for both A0 and A1.
3. **IS threshold selection (thresholds_locked.json sha 22b2d5a0…688b):**
   - The IS mean-net-at-stress grid evaluation excluded all decisions on these 3 days. That is about 0.3% of IS days, and the days are inside a volatile period (ETH Merge week).
   - The |slope| percentile thresholds do not depend on aggTrades and are **unaffected**.
   - The A1 z-score std window (288 bars) spans the doubled bars. z values on 2022-09-14 decisions (the next 288 bars) are distorted, since the doubled CVD6 inflates the std and biases z toward 0.
   - The direction and size of the effect on the selected grid cell are UNKNOWN; this errata does not re-run the selection.
4. **OOS:** whether any OOS day has duplicate rows was NOT checked here (OOS out of scope; UNKNOWN). The DATA BLOCKED label is driven by OOS gap-skips.
   - In addition, T-060 finds that ordinary trade_id gaps are ids never published in either aggTrades or raw trades, so the skip rule was over-strict by construction.
   - Neither point changes run_v3 numbers. Any re-test needs a new prereg (dedup + T-060 threshold set A) with an m increment.

Status of run_v3 numbers: unchanged and not re-run; IS threshold provenance is CONTAMINATED (minor, 3 days). The Validator decides.
