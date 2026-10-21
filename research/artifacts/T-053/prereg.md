# T-053 Pre-registration: experiment #8 (test #8) -- RECOMMENDATION: NO CANDIDATE (fallback spec fixed below)
Author: Quant Researcher. Written 2026-10-22 01:14 (UTC+7), BEFORE any price/return/signal data was downloaded or viewed.
Inputs read: T-046 prereg.md + results.md, T-049 prereg.md; Vision S3 directory LISTINGS only (no file contents).
Status: DRAFT. NO TEST RUN. NO TRADE. No live API (fapi), no keys, no orders, no testnet, no repo changes.

## Product / constraints
Binance USD-M perpetuals, intraday, LONG and SHORT allowed, 1x isolated, one position at a time,
holding minutes-hours, flat by 00:00 UTC daily cutoff. Max loss $0.50/position incl. fees, slippage, funding.

## Hypothesis (3 lines) -- fallback only
H1: When ETHUSDT longs are crowded (funding, premium index, OI and top-trader long/short all elevated) and
aggressive buying is fading (taker-buy share falling), forced/voluntary long de-leveraging produces a
negative drift over the next hours; SHORT ETHUSDT at the next 5m open; mean net return > 0.

## Gross-edge rationale and why I still recommend NO CANDIDATE
- Mechanism (a priori, not data-mined): crowded leveraged longs pay funding and are liquidation fuel; when
  marginal taker buying dries up, unwinds cascade. Short side also RECEIVES positive funding.
- Scale problem: under binding stress cost 0.80% round trip, the trade needs gross well above 0.80% per
  trade over <= 4h with a 1.0% stop. That is roughly a full intraday sigma of conditional drift per trade
  from public, widely watched signals. I cannot credibly argue that. T-046 (funding<0, 8h) produced
  +0.062% gross; T-049 already concluded NO CANDIDATE on the same scale argument.
- Funding received on a short over <=4h is ~0-1 funding prints (~0.01-0.05%), immaterial vs 0.80%.
- At REPORTED costs (taker 0.05%/leg = 0.10% + spread + funding) a gross edge of ~0.2-0.3% might matter,
  but REPORTED fees are not Risk-verified, so the 0.80% stress is binding.
=> Recommendation: record test #8 as NO CANDIDATE. Fallback below exists only if the Validator insists;
   a-priori expected label under stress cost: NO EDGE.
No literature cited: I verified no source showing such per-trade gross edge; no unverified URLs given.

## Instrument / size / stop feasibility (cost c = 0.80% stress, loss L = notional x (stop + c + gap reserve))
- BTCUSDT min notional 50 USDT (REPORTED): 50 x (s + 0.80%) <= 0.50 -> s <= 0.20%. Stop of 0.2% sits inside
  normal 5m noise and leaves zero gap reserve -> INFEASIBLE. BTC excluded.
- ETHUSDT min notional 20 USDT (REPORTED): stop 1.0%, gap reserve 0.5%: L = N x 2.3% <= 0.50 -> N <= 21.73.
  Chosen: N = 20.0-21.7 USDT (smallest qty step giving >= 20 USDT at entry; skip trade if rounding pushes
  N > 21.7). At N=21.7: 21.7 x 2.3% = $0.499. FEASIBLE, with little slack.
- Short gap-through-stop worst case: report the max adverse open beyond stop observed in OOS 5m bars and
  the $ loss it implies; any $ loss > 0.50 = breach (gate: zero breaches). Gap > 0.5% beyond stop breaches.
- Liquidation: 1x isolated short liquidates near +100% adverse move (minus maint. margin) >> 1.0% stop. OK.
- Fees charged on actual fill notional per leg (entry N, exit N x exit/entry price).

## Data (Vision only, nothing after 2026-09-30; holdout not loaded)
Listing results (data.binance.vision S3, futures/um, listed 2026-10-22 01:13-01:14 UTC+7; matches Scout):
| dataset | BTCUSDT | ETHUSDT |
|---|---|---|
| bookTicker daily | 2023-05-16..2024-03-30 (320 files) | 2023-05-16..2024-03-30 (320) |
| bookTicker monthly | 2023-05..2024-04 | 2023-05..2024-04 |
| metrics daily (OI, LS ratios, taker vol) | 2020-09-01..2026-10-20 (2241) | 2021-12-01..2026-10-20 (1785) |
| fundingRate monthly | 2020-01..2026-09 | 2020-01..2026-09 |
| aggTrades monthly | 2020-01..2026-09 | 2020-01..2026-09 |
| klines / markPriceKlines / premiumIndexKlines monthly 1h | 2020-01..2026-09 | 2020-01..2026-09 |
| bookDepth daily (per Scout, not re-listed by me) | 2023-01-01..2026-10-20, 3-4 missing days | same |
Missing-day counts for metrics to be measured (count != calendar days in BTC range; gaps reported, fail closed).
- Signal needs metrics -> ETHUSDT coverage start 2021-12-01. IS 2021-12-01..2024-06-30, OOS 2024-07-01..2026-09-30.
- LIMITATION (costs): bookTicker covers only 2023-05-16..2024-03-30 (inside IS; ZERO OOS coverage). Spread is
  measured there (median and 90th pct of (ask-bid)/mid at entry/exit timestamps) and applied as a constant
  proxy to all other periods. bookDepth (2023-01..2026-09) used for a slippage/depth estimate at N~$21 and
  to sanity-check spread drift across OOS; days missing in bookDepth use the bookTicker proxy. Pre-2023 IS
  periods use the proxy. Stress 0.80% is unaffected by this limitation and is the binding gate.
- Timestamp units: per-file digit-count detection (13=ms, 16=us), fail closed on mixed/unknown; explicit
  2024-12/2025-01 boundary test; metrics create_time PIT check (if publication latency unverifiable ->
  PIT_UNVERIFIED, caps label at PROVISIONAL). Signal uses only metrics/funding/premium rows with timestamp
  <= decision time minus one 5m bar.

## Signal (fixed now; thresholds from IS percentiles only)
At each 5m close t (00:00-20:00 UTC entries only): all of
funding (last settled) > IS p80; premium index 1h close > IS p80; OI change over last 4h > IS p80;
top-trader long/short account ratio > IS p80; taker buy/sell vol ratio last 1h < its prior 4h mean.
Entry: SHORT at next 5m open. Exit: stop +1.0% (bar high; if open beyond stop, fill at open), or time exit.

## Holding values (pre-specified, ALL reported, no selection)
H = 1h and 4h (2 values), each forced flat at 23:55 UTC at latest. Multiplicity: Holm across the 2 holds
inside family m = 8 (experiment #8) -> Holm/Bonferroni with m=8 x 2 hypotheses reported; CANDIDATE requires
both raw p<0.05 and corrected significance.

## Costs reported
(1) STRESS 0.80% RT (binding). (2) REPORTED: 0.05%/leg taker on actual notional + measured half-spread per
leg (proxy as above) + bookDepth slippage + funding q x mark x rate for each settlement inside the hold
(positive rate: long pays, short receives).

## Power / sample
n = ((1.645+0.84) x sigma / delta)^2. Assumptions: sigma per-trade 1.2% (ASSUMED for 1-4h ETH with 1% stop),
delta 0.30% net: (2.485 x 4)^2 = 98.8 -> n_min = 99 OOS trades per hold value; fewer -> INSUFFICIENT_SAMPLE.
(At delta 0.15%: n = 395; stated for context.)

## Gates for CANDIDATE (all required)
stress mean net > 0 with Holm-corrected p<0.05 (block bootstrap, 24-trade blocks, 10,000 resamples, seed 53);
IS mean net > 0; OOS mean > 95th pct of 1000-seed random-entry baseline (seeds 0..999, same n, side, exits,
costs, non-overlapping); no-lookahead perturbation pass (shift all signal inputs +1 bar later: result must not
improve materially; shift earlier must not be used); zero loss-cap breaches; n >= 99.
Labels: NO EDGE / PROVISIONAL / CANDIDATE / INSUFFICIENT_SAMPLE / DATA BLOCKED / NO CANDIDATE.
DATA BLOCKED if checksums fail, unit detection fails, or metrics gaps > 5% of OOS days.

## Doubts
- Five-condition AND filter may yield < 99 OOS trades (INSUFFICIENT_SAMPLE likely).
- p80 thresholds and 1h/4h holds are judgment, not data-derived; still a researcher degree of freedom.
- Spread proxy from a 10.5-month 2023-24 window may misstate OOS spread (bookDepth cross-check only).
- REPORTED min notional/fees unverified; gap reserve 0.5% may be insufficient in crash bars.
- Metrics publication latency (PIT) unknown -> likely PROVISIONAL cap at best.
