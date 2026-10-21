# T-053 r4 results -- 1h: NO EDGE (PROVISIONAL, PIT_UNVERIFIED); 4h: INSUFFICIENT_SAMPLE
prereg_r4.md sha256 72dd61af6991869eaaca36c800273923c35000ee4149748af26dad7484ab81c1 (verified before run).
Run 2026-10-22 ~01:45 (UTC+7), single job, 17 s. Binance Vision only; no fapi, keys or orders; nothing after 2026-09-30.
Inputs: the r3 downloads reused through a symlink data -> ../run_r3/data. All 1997 files re-hashed and matched against the
r3 data_manifest (0 mismatches); copy in data_manifest_r3_inputs.csv.
Script run_t053r4.py = a copy of run_t053r3.py; diff_vs_r3.patch contains only missing-data rule code (marked "MISSING-DATA RULE (r4)").
The internal prereg check in the script still verifies r3's sha (unchanged copied line). r4's sha was verified separately before the run.
In-code hypothesis labels "T-053r3_1h/4h" in results.json are the copied names; they mean T-053 r4.
Note (Validator condition 2): line 169 of prereg_r4.md ("m=9") is historical changelog-vs-r2 text. The binding value is m=11.

## Data checks
Units: all 13-digit ms (klines, mark, premium, funding). 2024-12/2025-01 boundary: contiguous. 5m kline gaps 0.
Metrics: sorted, 0 duplicates dropped in every file (0 total).
Funding: calc_time/funding_interval_hours/last_funding_rate, all 8h, 0 interval mismatches.
| period | excluded days (>5% rows missing) | decisions on excluded days | decisions skipped (missing inputs) |
|---|---|---|---|
| IS | 1 (2024-02-16) | 288 | 93,002 |
| OOS | 0 of 822 (0%) | 0 | 476 |
Most IS skips are rows that exist with blank field values, mainly top-trader L/S and taker ratio for 2022-01..2022-12.
So the IS thresholds come mostly from 2021-12, mid-2022 and 2023-24 decisions. Three premiumIndex days are missing
(24 h each on 2022-10-02, 2023-04-09 and 2026-06-29), and those decisions were skipped. No imputation was used anywhere.
Size skips: 0 (rate 0.0% for both holds; gate <= 5% PASS). Kline/mark data-gap skips: 0.

## IS thresholds (locked before OOS; thresholds_locked.json)
funding p80 0.0100%, p20 0.00341%; premium p80 0.000404, p20 -0.000495; OI 4h change p80 +1.075%; top-trader L/S p80 2.567, p20 1.267.

## Results (net includes actual funding; pct of entry notional)
| hold | period | n (short/long) | gross mean | net base 0.20% | net stress 0.40% | CI95 stress | p stress (block boot) | p base |
|---|---|---|---|---|---|---|---|---|
| 1h | IS | 162 (120/42) | +0.079% | -0.119% | -0.319% | [-0.500, -0.091]% | 1.000 | 0.856 |
| 1h | OOS | 124 (102/22) | +0.041% | -0.158% | **-0.358%** | [-0.472, -0.289]% | 1.000 | 0.999 |
| 4h | IS | 91 (62/29) | +0.201% | +0.008% | -0.192% | [-0.551, +0.192]% | 0.831 | 0.466 |
| 4h | OOS | 67 (51/16) | +0.132% | -0.062% | **-0.262%** | [-0.489, -0.186]% | 0.993 | 0.396 |
OOS exits: 1h time 99 / stop 25; 4h time 39 / stop 28. Gap-through-stop: 0 trades; >1.5% gaps: none. Max gap beyond stop: 0.
Funding per trade (USD, + = received): 1h OOS mean +$0.00033 (min -0.0013, max +0.0077); 4h OOS mean +$0.0012
(min -0.0013, max +0.0077). OOS totals: 1h +$0.041 over 12 trades with a settlement; 4h +$0.082 over 23. Per trade in trades.csv.
Trades losing > $0.50: **0** (worst stress loss: 1h -$0.327, 4h -$0.327; IS -$0.335).
Random baseline (OOS stress, seeds 0..999): 1h strategy pct 80.1 (p95 -0.313%); 4h pct 84.6 (p95 -0.178%). Both FAIL (<95).
No-lookahead: +1 bar lag OOS stress 1h -0.391% (n 125), 4h -0.301% (n 68), so no improvement (PASS). Truncation at
2025-01-01 and 2026-01-01: earlier decisions identical (PASS).
Holm m=11 (family_pvalues.json + r4 1h 1.000 + 4h 0.993): all adjusted p = 1.0.

## Verdict per prereg
- 1h: n 124 >= 99. OOS stress mean < 0, IS stress mean < 0, Holm p 1.0, baseline pct 80 < 95 -> **NO EDGE** (PROVISIONAL cap, PIT_UNVERIFIED).
- 4h: OOS n 67 < 99 -> **INSUFFICIENT_SAMPLE** (no conditions relaxed). Descriptively also negative at stress, with IS stress < 0.
- Gross edge (+0.04% / +0.13% OOS) is far below the 0.40% hurdle, which is in line with the prior "expected NO EDGE".
- Validator decides the final label.

## Doubts / limitations
- The 4h OOS base p (0.396) is below 0.5 even though the mean is negative. Moving-block bootstrap with 24-trade blocks and n=67
  gives a resample mean biased toward mid-sample trades; this is the prereg method, reported as-is, and does not affect the label.
- 208 metrics rows have OI = 0, so the OI change is +/-inf at 139 decisions. The rule treats them as data, not missing. 0 trades were taken at them.
  They may have entered the IS OI p80 sample.
- p-values of H1, H1-SPOT, H4-D1 and H6 in the family were estimated from CIs.
- Metrics create_time UTC basis is unverified beyond structure checks; the pre-2026 funding interval is taken from the files.
  PIT is unverified. Step 0.001 ETH is an assumption. bookTicker/bookDepth descriptive spread was not computed (not downloaded).
