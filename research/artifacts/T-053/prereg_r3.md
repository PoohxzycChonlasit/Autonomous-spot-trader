# T-053 r3 Pre-registration: experiment #8 (hypothesis counter m=9: 1h and 4h are two hypotheses) -- symmetric crowding-reversal, ETHUSDT perp
Author: Quant Researcher. Written 2026-10-22 ~01:27 (UTC+7), BEFORE any price/return/signal data was downloaded or viewed.
Supersedes r2 (prereg_r2.md, sha256 5caf41eeef146cd11bcccf9026f3f3753034439a533518ed6a873a84ff3650cd) and r1 (prereg.md,
sha256 49cc0193...55a0); both unmodified. Copy of r2 plus binding Risk/Validator changes (see changelog at end).
Inputs: r1, T-046 prereg.md/results.md; Vision S3 directory LISTINGS only (from r1; no file contents).
Status: DRAFT. NO TEST RUN. NO TRADE. No live API (fapi), no keys, no orders, no testnet, no repo changes.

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
Rule: N x (stop + 0.40% stress + 0.50% gap reserve + 0.05% funding reserve) <= $0.50.
- Stop FIXED at 1.0% for every trade (no per-trade adjustment): N x (1.0% + 0.95%) = N x 1.95% <= 0.50
  -> N_max = 0.50/0.0195 = $25.64 -> cap N <= $25.6.
- Worst case: 25.6 x 1.95% = $0.499 <= $0.50. Typical: 24 x 1.95% = $0.468.
- SHORT stop at entry x 1.010 (bar high), LONG stop at entry x 0.990 (bar low); if bar opens beyond stop,
  fill at that open (gap-through).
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
- DATA BLOCKED if metrics missing days > 5% of OOS calendar days, checksum failure, or unit detection failure.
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
H = 1h and 4h only, both reported, no selection. 1h and 4h are two hypotheses -> hypothesis counter m=9
(not 8). Holm with m=9; CANDIDATE needs raw p<0.05 AND Holm-adjusted significance at m=9.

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
6. n >= 99; skip rate <= 5% of signals; unit/boundary tests pass; metrics gaps <= 5% OOS days.
Labels: NO EDGE / PROVISIONAL / CANDIDATE / INSUFFICIENT_SAMPLE / DATA BLOCKED / NO CANDIDATE.
PIT_UNVERIFIED caps at PROVISIONAL. Validator decides final label.

## Doubts
- 0.40% gross hurdle from public crowding signals is still large; expected NO EDGE.
- Five-condition AND may push OOS n < 99 (INSUFFICIENT_SAMPLE likely).
- 1.0% stop is tighter vs ETH 1-4h noise: more stop-outs, may cut gross edge.
- p20/p80, 4h OI window, 1h/4h holds are judgment calls (researcher degrees of freedom), fixed here.
- IS thresholds from 2021-24 regimes may not transfer (funding levels shifted with interval changes).
- Lot step unverified (if larger than 0.001, skip rate may exceed 5% -> FAIL); gap reserve 0.5% may fail in crash bars; spread proxy has no OOS coverage.
- Metrics PIT unknown; +5m lag may be insufficient if publication is delayed longer.

## Changelog vs r2
1. Stop fixed 1.0% every trade (was 1.2%); no per-trade adjustment.
2. Sizing: smallest step multiple with notional >= $20, cap <= $25.6 (=0.50/1.95%); $21.2 cap removed; round-down rule replaced.
3. Step 0.001 ETH stated as UNVERIFIED assumption; skip rate > 5% of signals = FAIL (new gate).
4. Multiplicity counter m=9 (was m=8); Holm with m=9.
5. Actual funding accumulated per trade (E2); 0.05% reserve pre-trade only; separate report of trades with realised loss > $0.50 (gate zero).
6. Facts VERIFIED by Validator: taker 0.05%, min notional ETH 20 / BTC 50, MMR 0.40% tier 1 (ETH, BTC), liquidation clearance fee 1.25%. Min n unchanged at 99 (sigma 1.2% kept, conservative).
