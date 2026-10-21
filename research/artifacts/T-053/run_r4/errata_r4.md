# T-053 r4 errata (new file; no existing file or SHA256SUMS modified)
Written 2026-10-22 ~01:50 (UTC+7) by the Quant Researcher. T-053 is CLOSED: 1h NO EDGE, 4h INSUFFICIENT_SAMPLE, no r5.
This errata was produced by reading existing outputs only. Nothing was re-run.

## E1. Hypothesis labels
In results.json the keys "T-053r3_1h" / "T-053r3_4h" (holds, holm_full_family) are names copied from the r3 script.
They denote **T-053 r4** 1h / 4h. These are the same family slots (r3 was blocked pre-signal, so r3 and r4 are one test).

## E2. Prereg sha check
run_t053r4.py lines 1 and 5 are copied unchanged from r3. They check prereg_r3.md, sha 851bc6e4...9d17, and results.json
"prereg_sha256" is therefore r3's sha. The governing prereg_r4.md (sha256 72dd61af6991869eaaca36c800273923c35000ee4149748af26dad7484ab81c1)
was verified separately before the run, as recorded in results.md line 2. r4 = r3 + changelog, so the r3 check confirms the
unmodified base only. It does not confirm r4.

## E3. Validator limitations (4)
1. **93,002 IS decisions skipped** for missing inputs (OOS 476). Most are rows that exist but have blank top-trader L/S and
   taker-ratio fields, mainly 2022-01..2022-12. IS thresholds therefore rest largely on 2021-12 and 2023-01..2024-06.
2. **OI = 0:** 208 metrics rows have OI = 0, which makes the 4h OI change +/-inf at 139 decisions. These were treated as data,
   not as missing. 0 trades were taken at them, but they may have entered the IS OI p80 sample (oi80 = +1.075%), so the
   threshold may be biased. The effect is UNQUANTIFIED.
3. **Trades skipped for a missing mark price at a funding time: 0** (both holds). Source: results.json holds.{1h,4h}.skips.data_gap = 0.
   That counter includes the mark-missing return in trade() (run_t053r4.py, "MISSING-DATA RULE (r4)"), so the count is 0 for that
   cause. The data_gap counter covers only trade-path gaps. Decision-level skips are the separate 93,002/476 counts.
4. **Label issue:** see E1 (r3 names mean r4) and E2 (embedded sha is r3's).

## Referenced file shas (read-only)
- results.json 90203c2a21d2c87372e2db9503fe84291d66522fd2c4a99b8057f0cf3e497ebd
- run_t053r4.py 2ab60f0a15595eec9fa3fd066855f02280368299f239c7610f1145fbc23c3d92
- results.md 2af9df27f019e96cefa6e209ee7848fdf977172fe315289fb19553b262ec7490
