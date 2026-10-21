# T-053 r2 Pre-registration: experiment #8 (test #8, family m=8) -- symmetric crowding-reversal, ETHUSDT perp
Author: Quant Researcher. Written 2026-10-22 ~01:25 (UTC+7), BEFORE any price/return/signal data was downloaded or viewed.
Supersedes r1 (prereg.md, sha256 49cc0193bbaeb64b186ea59f82726f8acb21a798a9cc71bba758fff4c9dc55a0, unmodified) on the
binding changes set by Risk and passed by Validator. Template: r1 + T-046 prereg/results.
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
- BASE 0.20% = taker 0.05%/leg x2 (verified) + 0.10% spread/slippage.
- STRESS 0.40% (binding; PASS requires positive OOS mean net at stress).
- No BNB discount, no maker fees.
- Funding separately at actual rates: for each settlement inside the hold, q x mark x rate (rate>0: long pays,
  short receives; rate<0 reverse). Reported as its own column; net = gross - cost - funding_paid.
- Info: measured spread from bookTicker (2023-05-16..2024-03-30 only) and bookDepth slippage at N~$21 reported
  descriptively; not used to replace base/stress.

## Size / stop / loss-cap arithmetic (pre-trade, worst case)
Rule: N x (stop + 0.40% + 0.50% gap reserve + 0.05% funding reserve) <= $0.50, i.e. N x (stop + 0.95%) <= 0.50.
- ETH max N = $21.2: stop_max = 0.50/21.2 - 0.95% = 2.358% - 0.95% = 1.408% (~1.41%).
- Allowed stop band 1.0-1.7% intersected with formula -> 1.0-1.41%. CHOSEN fixed stop s = 1.2%.
- Check: 21.2 x (1.20% + 0.95%) = 21.2 x 2.15% = $0.4558 <= $0.50 (slack $0.044). At N=20: $0.430.
- Stop symmetric: SHORT stop at entry x 1.012 (bar high), LONG stop at entry x 0.988 (bar low); if bar opens
  beyond stop, fill at that open (gap-through).
- BTCUSDT: min notional 50 USDT (REPORTED): 50 x (0.95% + s) <= 0.50 -> s <= 0.05% -> INFEASIBLE. BTC EXCLUDED
  from the test; may be shown descriptively only (no label, no multiplicity slot).
- Liquidation at 1x isolated ~100% adverse >> 1.2% stop. OK.

## Quantity / min notional (UNVERIFIED inputs)
- ETH min notional 20 USDT REPORTED/UNVERIFIED; lot step 0.001 ETH assumed, UNVERIFIED.
- Rule: q = floor((21.2/entry_price)/step) x step (round DOWN only); if q x price < 20 -> SKIP (never round up).
- Note: one step = 0.001 x P (e.g. $2 at P=2000, $3 at P=3000, $4 at P=4000), wider than the $20-21.2 window,
  so many signals will be skipped by price alone (rough expected skip ~40-70% depending on price level).
  Skip count and skip rate reported per period and per hold; skips are not signals for random baseline n.
- Sensitivity (descriptive only): results with step 0.0001 hypothetical, not used for the label.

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
Entry next 5m open. Exit: stop 1.2% or time exit at H. One position at a time; signals while in position ignored.
Both sides pooled into one test per hold; per-side results reported descriptively.

## Holds and multiplicity
H = 1h and 4h only, both reported, no selection. Holm across the 2 holds within family m=8; CANDIDATE needs
raw p<0.05 AND Holm-adjusted significance at the m=8 family level.

## Power / sample
n = ((1.645+0.84) x sigma/delta)^2; sigma 1.2% per trade (ASSUMED, 1-4h ETH with 1.2% stop; T-046 realized
1.197%), delta 0.30% net at stress: (2.485 x 4)^2 = 98.8 -> n_min = 99 OOS traded (non-skipped) trades per hold.
Below 99 -> INSUFFICIENT_SAMPLE. (delta 0.15% -> n=395, context only.)

## Gates for CANDIDATE (all required, per hold)
1. OOS mean net at STRESS 0.40% (funding included) > 0, Holm p<0.05 (moving-block bootstrap, 24-trade blocks,
   10,000 resamples, seed 53, mean-centred).
2. IS mean net at STRESS > 0.
3. OOS mean > 95th pct of 1000-seed random-entry baseline (seeds 0..999, same n, same side mix, exits, costs,
   funding, skip rule, non-overlapping).
4. No-lookahead perturbation: shifting all signal inputs +1 bar later must not materially improve results;
   truncation at 2 cut points must give byte-identical earlier decisions.
5. Zero loss-cap breaches (realized $ loss incl. stress cost + funding > $0.50), incl. short gap-through-stop
   (report worst adverse open beyond stop, both sides).
6. n >= 99; unit/boundary tests pass; metrics gaps <= 5% OOS days.
Labels: NO EDGE / PROVISIONAL / CANDIDATE / INSUFFICIENT_SAMPLE / DATA BLOCKED / NO CANDIDATE.
PIT_UNVERIFIED caps at PROVISIONAL. Validator decides final label.

## Doubts
- 0.40% gross hurdle from public crowding signals is still large; expected NO EDGE.
- Five-condition AND plus 40-70% min-notional skips may push OOS n < 99 (INSUFFICIENT_SAMPLE likely).
- p20/p80, 4h OI window, 1h/4h holds are judgment calls (researcher degrees of freedom), fixed here.
- IS thresholds from 2021-24 regimes may not transfer (funding levels shifted with interval changes).
- Lot step, min notional unverified; gap reserve 0.5% may fail in crash bars; spread proxy has no OOS coverage.
- Metrics PIT unknown; +5m lag may be insufficient if publication is delayed longer.
