# T-049 Pre-registration: experiment #8 -- RECOMMENDATION: NO CANDIDATE
Author: Quant Researcher. Written 2026-10-22 (UTC+7), BEFORE any data file was downloaded or viewed.
Inputs read: T-046 prereg.md and results.md only. Status: NO CANDIDATE PROPOSED. NO TRADE. NO TEST RUN.

## Why no hypothesis is pre-registered
The Validator requires an a-priori, mechanism- or literature-based argument that GROSS edge per trade
can plausibly exceed ~1% under these constraints: BTCUSDT spot, long-only, enter and exit the same UTC
day (flat by 23:59 UTC), one position, stop 1.0-1.7%, signal from Binance Vision non-price data.
I cannot make that argument honestly:

1. Scale. BTC's typical intraday range is a few percent; a conditional mean of +1% per same-day trade
   would be a large fraction of a full day's standard deviation. Non-price signals in public data
   (funding, premium index, OI, long/short ratios, taker flow) are watched by many participants and,
   where documented, tend to be associated with small conditional mean returns (tenths of a percent at
   most), not whole-percent drifts. T-046 is our own direct evidence: funding<0 gave +0.062% gross OOS.
2. Exit geometry. A wide take-profit (e.g. +2.5%) plus a 1.0-1.7% stop and end-of-day exit does NOT
   create gross edge; it reshapes the payoff distribution. Under a driftless price it lowers hit rate
   to match, and expected gross stays ~0 minus stop/gap asymmetry. Gross >1% requires the signal itself
   to predict >1% drift, which brings us back to point 1.
3. Long-only + same-day removes the two mechanisms most plausibly able to earn large per-trade moves
   (short side of crowded longs; multi-day carry/trend holds).
4. Selecting a "best" signal among taker flow / OI / ratios without data would be a guess; selecting it
   with data would be peeking. Either way it would be experiment #8 of a family with m=8 Holm
   correction, making a false CANDIDATE the most likely "success".
No literature is cited: I did not verify any source that claims >1% gross same-day BTC long edge from
these signals, and I will not cite unverified references.

## Recommendation
- Record experiment #8 as NO CANDIDATE (no test run; m stays charged at 8 for disclosure honesty).
- Do not loosen costs, the 0.80% base assumption, or the T-026 ban to manufacture a candidate.
- Options for the owner (each needs a separate decision, none taken here): (a) cut round-trip cost
  (maker fees / BNB discount) so a smaller edge could matter; (b) relax the same-day constraint
  to allow multi-day holds; (c) pause the search.

## If the Validator nevertheless wants a test (fallback spec, NOT recommended, fixed now)
- H1: BTCUSDT spot long entered at the 1h open after a UTC hour whose futures aggTrades taker-buy
  share > IS 90th percentile AND open interest (metrics 5m) rose over that hour; mean net > 0.
- Exit: take-profit +3.0%, stop 1.5%, or time exit at 23:00-23:59 bar close; no entry after 20:00 UTC.
- Size $20: 20 x (1.5% + 1.0%) = $0.50 cap respected. Costs base 0.80%, stress 1.00%.
- Data: Vision only, nothing after 2026-09-30. metrics files start later than 2020 (coverage to be
  measured and reported; IS start = first full month of metrics coverage, stated honestly).
  Per-file timestamp unit detection (13 digits ms / 16 us, fail closed) + 2024-12/2025-01 boundary test.
- IS ..2024-06-30, OOS 2024-07-01..2026-09-30. Holm/Bonferroni m=8.
- Power: n = ((1.645+0.84) x sigma / delta)^2 with sigma 1.8% (ASSUMED for the TP/stop/EOD payoff)
  and delta 0.30% net: (2.485 x 6)^2 ~ 223 OOS trades minimum, else INSUFFICIENT_SAMPLE.
- Gates: raw p<0.05 and Holm reported, stress mean>0, IS mean>0, > 95th pct of 1000 random-entry
  seeds, no-lookahead perturbation pass, zero loss-cap breaches; PIT_UNVERIFIED caps at PROVISIONAL.
- Expected outcome a priori: NO EDGE.
