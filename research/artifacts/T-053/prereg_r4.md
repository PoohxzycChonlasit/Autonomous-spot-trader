# T-053 r4 Pre-registration (Validator-approved revision of r3, NOT a new test; Holm family m=11) -- symmetric crowding-reversal, ETHUSDT perp
Author: Quant Researcher. Written 2026-10-22 ~01:40 (UTC+7). The r3 run (run_r3/) downloaded the data and ran
timestamp/structure checks only. It was DATA BLOCKED before any signal, threshold or return was computed, and
none has been computed since.
r4 = r3 (prereg_r3.md, sha256 851bc6e4cfdc65e5b96aabed1832af5ab3b03cb7229f748565594e769bf09d17, unmodified)
plus the Validator-approved changes in the changelog. r3 in turn superseded r2 (prereg_r2.md, sha256 5caf41eeef146cd11bcccf9026f3f3753034439a533518ed6a873a84ff3650cd) and r1 (prereg.md,
sha256 49cc0193...55a0); both unmodified. Copy of r2 plus binding Risk/Validator changes (see changelog at end).
Inputs: r1, T-046 prereg.md/results.md; Vision S3 directory LISTINGS only (from r1; no file contents).
Status: DRAFT. NOT YET RUN (r3 run blocked pre-signal). NO TRADE. No live API (fapi), no keys, no orders, no testnet, no repo changes.

## Product / constraints
Binance USD-M perpetual ETHUSDT, intraday, LONG and SHORT, 1x isolated, one position at a time, holds 1h/4h,
flat by 23:55 UTC. Max loss $0.50/position incl. fees, spread/slippage, gap and funding.

## Hypothesis (3 lines)
H1: When one side of ETHUSDT perp positioning is crowded (funding, premium, OI growth, top-trader L/S all extreme
in the same direction) and that side's aggressive taker flow is fading, the crowded side unwinds; trade AGAINST it
(SHORT when longs crowded, LONG when shorts crowded) at the next 5m open; OOS mean net return at 0.40% stress > 0.

## Gross-edge rationale (honest)
- Mechanism: crowded leveraged positioning is (a) paying carry (funding) to the other side, (b) liquidation fuel
  near-price, (c) a sign that marginal buyers/sellers are already in. When taker flow on the crowded side fades,
  no new aggressor absorbs unwinds; stop/liquidation cascades push price against the crowd. Symmetric by
  construction (no directional market beta assumption), satisfying the LONG/SHORT requirement.
- Hurdle now: gross must beat 0.40% RT stress + net funding over the hold. Funding over <=4h = 0 or 1 print;
  the contrarian side usually RECEIVES funding (crowded side pays), a small tailwind (~0.01-0.05%), computed
  separately, never assumed.
- Scale check: ETH 1h sigma ~0.7-1.0%, 4h ~1.5-2% (prior knowledge, not inspected data). 0.40% gross conditional
  drift is ~0.2-0.5 sigma per trade from public, widely watched signals. Plausible only in tail-crowding regimes;
  T-046 (funding-only, 8h, BTC) showed +0.062% gross -> single-variable funding is NOT enough. Prior: the multi-
  condition conjunction might reach 0.1-0.3% gross; reaching >0.40% is doubtful.
- Verdict on candidacy: marginally credible enough to run as a pre-registered test (hurdle halved vs r1), but the
  a-priori expected label remains NO EDGE. If the Validator judges this insufficient, record NO CANDIDATE.
- No literature cited; no unverified URLs.

## Costs (binding)
Per round trip on ACTUAL notional (entry N; exit N x exit/entry):
- BASE 0.20% = taker 0.05%/leg x2 (VERIFIED by Validator) + 0.10% spread/slippage.
- STRESS 0.40% (binding; PASS requires positive OOS mean net at stress).
- No BNB discount, no maker fees.
- Funding separately at actual rates: for each settlement inside the hold, q x mark x rate (rate>0: long pays,
  short receives; rate<0 reverse). Reported as its own column; net = gross - cost - funding_paid.
- Info: measured spread from bookTicker (2023-05-16..2024-03-30 only) and bookDepth slippage at N~$21 reported
  descriptively; not used to replace base/stress.

## Size / stop / loss-cap arithmetic (pre-trade, worst case)
Rule (Risk-unified 0.95% sizing buffer): N x (stop + 0.40% stress + 0.50% gap reserve + 0.05% funding reserve) <= $0.50.
The 0.95% buffer is used ONLY in this pre-trade sizing check. P&L and every PASS criterion use exactly the r3
definitions: deduct 0.20% (base) or 0.40% (stress) round trip on actual notional, plus ACTUAL accumulated funding.
Gap effects come only from real fill prices (gap-through fill = bar open +/- 0.40% adverse). The 0.50% and 0.05%
reserves are NEVER deducted in P&L. No PASS definition is changed from r3.
- Stop FIXED at 1.0% for every trade (no per-trade adjustment): N x (1.0% + 0.95%) = N x 1.95% <= 0.50
  -> N_max = 0.50/0.0195 = $25.64 -> cap N <= $25.6.
- Worst case: 25.6 x 1.95% = $0.499 <= $0.50. Typical: 24 x 1.95% = $0.468.
- SHORT stop at entry x 1.010 (bar high), LONG stop at entry x 0.990 (bar low); if bar opens beyond stop,
  fill at that open moved a further 0.40% adverse (Validator run-time condition). Every trade that gaps through the stop
  by > 1.5% is listed separately.
- BTCUSDT: min notional 50 USDT (VERIFIED): 50 x 1.95% = $0.975 > $0.50; any stop requires
  50 x (0.95% + s) <= 0.50 -> s <= 0.05% -> INFEASIBLE. BTC EXCLUDED (descriptive only, no label, no m slot).
- Liquidation: 1x isolated, MMR 0.40% tier 1 (VERIFIED) -> liquidation ~99% adverse (plus 1.25% clearance fee,
  VERIFIED) >> 1.0% stop. OK.

## Quantity / min notional
- ETH min notional 20 USDT (VERIFIED by Validator). Lot step 0.001 ETH is an ASSUMPTION (UNVERIFIED).
- Rule: q = smallest multiple of step with q x entry_price >= $20; require q x entry_price <= $25.6; else SKIP.
  With step 0.001, one step = 0.001 x P, so the rule always fits while P <= ~$5,600 (step <= $5.6 window).
- Skip count and skip rate reported per period and hold. GATE: skip rate > 5% of signals -> FAIL.
- Realised notional is sized at the entry fill price (next 5m open).

## Funding (E2, actual)
- Accumulate ACTUAL funding per trade for each settlement inside the hold: q x mark x rate (rate>0: long pays,
  short receives). Included in realised net and $ P&L. The 0.05% reserve is ONLY a pre-trade sizing check,
  never a substitute for actual funding.
- Report separately every trade whose realised loss incl. actual funding, fees (0.05%/leg taker, VERIFIED) and
  stress slippage exceeds $0.50. GATE: zero such trades.

## Data (Vision only; nothing after 2026-09-30; holdout not loaded)
Listing facts (from r1 listing 2026-10-22 01:13-01:14 UTC+7 + Scout):
- ETHUSDT metrics daily 2021-12-01..2026-10-20; fundingRate, klines/markPrice/premiumIndex klines monthly to 2026-09.
- bookTicker 2023-05-16..2024-03-30 only (spread proxy; zero OOS coverage).
- bookDepth 2023-01-01..2026-10-20 minus 3-4 days; TRUNCATED at 2026-09-30.
- IS 2021-12-01..2024-06-30; OOS 2024-07-01..2026-09-30 (by entry time).
- DATA BLOCKED if checksum failure, unit detection failure, funding column/interval failure, or excluded days > 5%
  of OOS calendar days (see missing-data rule).
- Every metrics file is sorted by time, and duplicate timestamps are dropped. Counts are reported per file and in total.
  r3's first/last-row (00:00/23:55) file check is REPLACED by the per-row missing-data rule below.

## Missing-data rule (applied identically to IS, OOS and the random baseline)
- Expected grid: metrics 288 rows/day (5m); 5m klines and 5m mark price 288 bars/day; premiumIndex 24 bars/day.
- A UTC day with > 5% of its expected metrics rows missing (> 14 of 288) is EXCLUDED entirely: no entries on that
  day, and any hold that would touch it is not opened. Partial day 2024-02-16 (163/288 rows = 43% missing) falls under this.
- Any other decision whose required rows are missing is SKIPPED. Required rows are: the metrics row at t-5m; the
  48 rows of the OI 4h change and the 12+48 rows of the taker 1h/prior-4h means; the premium 1h bar; and the 5m
  klines for entry through exit (plus the mark bar at each funding time). This covers the 140 missing 5m metrics rows.
- No imputation, and no forward-fill beyond the +5m PIT lag. Funding uses the last settled calc_time only, as in r3.
- IS percentile thresholds use only non-skipped decision times on non-excluded days.
- Report per period (IS, OOS): excluded days, skipped decisions (missing data), and size skips. Missing-data skips are
  NOT part of the size skip rate (the gate stays: size skips > 5% of signals = FAIL). The random baseline draws only
  from eligible (non-excluded, non-skipped) entry bars.
- If excluded days > 5% of OOS days (> 41 of 822), the run is DATA BLOCKED.
- Timestamp units: per-file digit-count detection (13=ms, 16=us), fail closed on mixed/unknown; explicit
  2024-12/2025-01 boundary contiguity test.
- PIT: metrics publication latency unknown -> PIT_UNVERIFIED -> label capped at PROVISIONAL. Conservative lag:
  a metrics row stamped T is usable only at decisions t >= T + 5m (one full extra 5m bar); funding uses last
  SETTLED rate; premium-index uses last CLOSED 1h bar ending <= t - 5m.

## Signal (fixed now; thresholds from IS percentiles ONLY, frozen before OOS is touched)
At each 5m close t, entries 00:00-19:55 UTC (4h hold) / 00:00-22:55 (1h hold), all exits by 23:55 UTC:
LONGS CROWDED -> SHORT if all: funding > IS p80; premium 1h close > IS p80; OI change last 4h > IS p80;
  top-trader L/S account ratio > IS p80; taker buy/sell vol ratio last 1h < its own prior-4h mean.
SHORTS CROWDED -> LONG if all: funding < IS p20; premium < IS p20; OI change last 4h > IS p80;
  top-trader L/S ratio < IS p20; taker buy/sell ratio last 1h > its prior-4h mean.
Entry next 5m open. Exit: fixed stop 1.0% or time exit at H. One position at a time; signals while in position ignored.
Both sides pooled into one test per hold; per-side results reported descriptively.

## Holds and multiplicity
H = 1h and 4h only, both reported, no selection. Holm family m = 11, listed exactly as in
run_r3/family_pvalues.json (sha256 3fa9c343caa089a5485f62d741921ec198272fe39b01f6411e98f584fa5c1bba) plus the two r4 holds:
#1 H1 0.93 (est.), #2 H1-SPOT 0.99 (est.), #3 H2-MR4H 0.9998, #4 H4-D1 0.32 (est.), #5 H5 shelved 1.0,
#6 H6-NR7BO 0.99 (est.), #7 T-046 1.0, T-049 1.0 (not run), T-053 r1 1.0 (not run), T-053 r4 1h, T-053 r4 4h.
CANDIDATE needs raw p<0.05 AND Holm-adjusted p<0.05 at m=11. r3 (blocked pre-signal) and r4 are the same test (no extra slot).

## Power / sample
n = ((1.645+0.84) x sigma/delta)^2; sigma 1.2% per trade (ASSUMED, unchanged; a 1.0% stop truncates losses so
realised sigma should be <= this, i.e. conservative; T-046 realised 1.197%), delta 0.30% net at stress: (2.485 x 4)^2 = 98.8 -> n_min = 99 OOS traded (non-skipped) trades per hold (unchanged).
Below 99 -> INSUFFICIENT_SAMPLE. (delta 0.15% -> n=395, context only.)

## Gates for CANDIDATE (all required, per hold)
1. OOS mean net at STRESS 0.40% (funding included) > 0, Holm p<0.05 (moving-block bootstrap, 24-trade blocks,
   10,000 resamples, seed 53, mean-centred).
2. IS mean net at STRESS > 0.
3. OOS mean > 95th pct of 1000-seed random-entry baseline (seeds 0..999, same n, same side mix, exits, costs,
   funding, skip rule, non-overlapping).
4. No-lookahead perturbation: shifting all signal inputs +1 bar later must not materially improve results;
   truncation at 2 cut points must give byte-identical earlier decisions.
5. Zero loss-cap breaches (realised $ loss incl. ACTUAL funding, fees, stress slippage > $0.50), incl. short gap-through-stop
   (report worst adverse open beyond stop, both sides).
6. n >= 99 per hold (else INSUFFICIENT_SAMPLE only; conditions never relaxed afterwards); size skip rate <= 5% of
   signals (else FAIL); unit/boundary tests pass; excluded days <= 5% of OOS days.
Labels: NO EDGE / PROVISIONAL / CANDIDATE / INSUFFICIENT_SAMPLE / DATA BLOCKED / NO CANDIDATE.
PIT_UNVERIFIED caps at PROVISIONAL. Validator decides final label.

## Doubts
- 0.40% gross hurdle from public crowding signals is still large; expected NO EDGE.
- Five-condition AND may push OOS n < 99 (INSUFFICIENT_SAMPLE likely).
- 1.0% stop is tighter vs ETH 1-4h noise: more stop-outs, may cut gross edge.
- p20/p80, 4h OI window, 1h/4h holds are judgment calls (researcher degrees of freedom), fixed here.
- IS thresholds from 2021-24 regimes may not transfer (funding levels shifted with interval changes).
- Lot step unverified (if larger than 0.001, skip rate may exceed 5% -> FAIL); gap reserve 0.5% may fail in crash bars; spread proxy has no OOS coverage.
- p-values of H1, H1-SPOT, H4-D1 and H6 were ESTIMATED from their reported 95% CIs and means (normal approximation);
  the original reports give none. Because these are well above the r4 p-values that could matter, the estimate cannot
  lower an r4 adjusted p unless one of them is < 0.05.
- Metrics create_time UTC basis is unverified beyond structure checks; the pre-2026 funding interval is taken from the files.
- Metrics PIT unknown; +5m lag may be insufficient if publication is delayed longer.

## Changelog vs r3
1. Holm family m=11, listed as in run_r3/family_pvalues.json. CI-estimated p-values (H1, H1-SPOT, H4-D1, H6) recorded as a limitation.
2. Missing-data rule (skip decisions with missing rows; exclude days with > 5% rows missing; no imputation/ffill beyond
   the +5m lag; identical for IS/OOS/baseline). Replaces r3's first/last-row file check; sort+dedup kept.
   DATA BLOCKED if excluded days > 5% of OOS days.
3. Costs made explicit: the 0.95% buffer is for sizing only ($20-25.6, stop 1.0%). P&L/PASS same as r3 (0.20%/0.40% RT +
   actual funding; gap from real fills; open +0.40% on gap-through). Validator run-time conditions written into the prereg.
4. Appendix A: the two r3 script fixes with tests (no signal code changes).

## Changelog vs r2
1. Stop fixed 1.0% every trade (was 1.2%); no per-trade adjustment.
2. Sizing: smallest step multiple with notional >= $20, cap <= $25.6 (=0.50/1.95%); $21.2 cap removed; round-down rule replaced.
3. Step 0.001 ETH stated as UNVERIFIED assumption; skip rate > 5% of signals = FAIL (new gate).
4. Multiplicity counter m=9 (was m=8); Holm with m=9.
5. Actual funding accumulated per trade (E2); 0.05% reserve pre-trade only; separate report of trades with realised loss > $0.50 (gate zero).
6. Facts VERIFIED by Validator: taker 0.05%, min notional ETH 20 / BTC 50, MMR 0.40% tier 1 (ETH, BTC), liquidation clearance fee 1.25%. Min n unchanged at 99 (sigma 1.2% kept, conservative).

## Appendix A -- r3 script fixes (run_r3/run_t053r3.py, sha256 ed790d4abce462160fb50a09859325bd57548b43d2887783029cff794780e88f)
Both fixes were made during the r3 run before any signal computation, and neither touches signal, threshold or exit logic.
Fix 1 (headerless kline parser; pre-2022 Vision kline files have no header row):
```diff
-        f=rd(p);
-        if "open_time" not in f.columns: raise Blocked("no header "+p)
+        f=rd(p)
+        if "open_time" not in f.columns:
+            KC=["open_time","open","high","low","close","volume","close_time","quote_volume","count","taker_buy_volume","taker_buy_quote_volume","ignore"]
+            z=zipfile.ZipFile(p); f=pd.read_csv(io.BytesIO(z.read(z.namelist()[0])),header=None)
+            if f.shape[1]!=12 or not str(f.iloc[0,0]).isdigit(): raise Blocked("unrecognised kline layout "+p)
+            f.columns=KC
```
Fix 2 (explicit ms conversion of metrics create_time; the previous astype("int64") depended on pandas datetime resolution):
```diff
-    m=pd.concat(out).sort_values("t").drop_duplicates("t"); m["ts"]=(m.t.astype("int64")//1_000_000)
+    m=pd.concat(out).sort_values("t").drop_duplicates("t"); m["ts"]=((m.t-pd.Timestamp(0,tz="UTC"))//pd.Timedelta(milliseconds=1)).astype("int64")
```
Tests: artifacts/T-053/r4_fix_tests/test_fixes.py (sha256 5ef401d4fb728a9d27c82b6987ab87b9e9078a1c937565ce4f86fcbf8cd11fd4), synthetic data only:
- test_headerless_kline: a headerless file and a headered file both parse to 13-digit ms open_time (PASS)
- test_headerless_bad_layout_fails_closed: a 3-column headerless file raises Blocked (PASS)
- test_metrics_ms: create_time "2024-07-01 00:00:00" maps to 1719792000000 ms; sort + dedup drops 1 duplicate (PASS)
Run 2026-10-22 ~01:38 (UTC+7): 3/3 OK. The existing run_r3/tests/test_t053r3.py also passes 5/5 OK. run_r3 is unmodified (SHA256SUMS all OK).
Before the r4 run, the missing-data rule above must be implemented in a NEW r4 script (run_r4/). That code change
will be diffed against run_t053r3.py and reported. No signal, threshold or exit definitions change.
