# T-046 Pre-registration r2: experiment #7 (negative-funding BTC spot long)
Author: Quant Researcher. r2 written 2026-10-22 (UTC+7), revision round 1 of 2, still BEFORE any data
file was downloaded or viewed. Supersedes r1 (prereg_r1.md, sha 36059bfc...7355e). Status: PRE-REGISTERED. NO TRADE.

## Hypothesis
H1: When the most recently published BTCUSDT perpetual funding rate is < 0, a spot BTCUSDT long entered
at the open of the first 1h bar starting after the funding timestamp in the Vision file has positive
mean net return after costs. H0: mean net return per trade <= 0.
Not price-only (T-026). One primary test. ETHUSDT is descriptive only and not part of the verdict.
Disclosure: this is experiment #7 of the programme. Report raw p and Holm/Bonferroni-adjusted p (m = 7).

## Data (Risk conditions)
- Binance Vision only: BTCUSDT/ETHUSDT funding-rate files and spot 1h klines. Owner confirmed personal
  non-production research (2026-10-22 00:57). sha256 for every file.
- Funding API NOT used. PIT: archive.org snapshot comparison with % coverage reported; unverifiable
  periods labelled PIT_UNVERIFIED and the verdict is capped at PROVISIONAL.
- Range 2020-01-01 to 2026-09-30. Holdout after 2026-09-30 never loaded.
- IS 2020-01-01 to 2024-06-30; OOS 2024-07-01 to 2026-09-30.
- Timestamp units: spot files from 2025-01-01 use microseconds (Binance README line 11, Scout, VERIFIED);
  detect unit per file by digit count and normalise to ms. Fail closed on duplicate, out-of-order or
  missing bars; a test spans the 2024-12 to 2025-01 boundary and asserts a contiguous 1h series.
- Research scripts only. Never wired into paperbot, risk config or testnet. Results of this test may
  NOT be used to send any testnet order automatically; that needs a separate owner decision.

## Rules (fixed)
- Entry: open of the first 1h bar whose open_time is strictly after the funding timestamp. A test
  asserts this on every trade. One position at a time.
- Exit: stop-loss 1.2% or time exit after 8h, whichever first.
- Size: $21 notional. Worst case at stress costs: 21 x (1.2% + 1.0%) = $0.462, under the $0.50 cap.
- Costs: base 0.80% (0.60% fees + 0.20% slippage, ASSUMED); stress 1.00%.
- Gap through stop: filled at the actual next open, never rounded to the stop; any loss above $0.50
  is counted and reported as a loss-cap breach, not just an anomaly.

## Statistics and verdict
- Metric: mean net return per trade, base costs, OOS.
- One-sided t-test alpha 0.05, plus block bootstrap (24-trade blocks, 10,000 resamples).
- Power: n = ((z_alpha + z_beta) x sigma / delta)^2 = ((1.645 + 0.84) x 1.5 / 0.30)^2 ~ 155 OOS trades
  for 80% power. Fewer than 155 means INSUFFICIENT_SAMPLE, not NO EDGE. (r1's 96 gave ~50% power.)
- Baseline: 1,000 random-entry seeds with the same exits/costs; report the percentile.
- PASS candidate only if: OOS raw p < 0.05 AND Holm-adjusted p reported, mean > 0 at stress costs,
  IS mean > 0, above the 95th baseline percentile, zero loss-cap breaches, and the price/funding-signal
  no-lookahead perturbation test passes. Otherwise NO EDGE; unusable data means DATA BLOCKED.
- The Validator and Risk give the final verdict. Quant does not self-certify.

## Limitations
Slippage is assumed. Funding history may be revised; PIT check is partial. Gap risk is real.
