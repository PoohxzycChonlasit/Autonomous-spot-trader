# T-046 Pre-registration: experiment #7 (negative-funding BTC spot long)
Author: Quant Researcher. Written 2026-10-22 (UTC+7) BEFORE any data file was downloaded or viewed.
Status: PRE-REGISTERED. Not a result. NO TRADE.

## Hypothesis
H1: When the most recently settled BTCUSDT perpetual funding rate is < 0, the next spot BTCUSDT long
(entry at the next 1h bar open after settlement is published) has a positive mean net return after costs.
H0: mean net return per trade <= 0.
This is not price-only (T-026): the signal is a funding rate. One primary test only. ETHUSDT is a
secondary, descriptive-only check and does not count toward the primary verdict (no multiple-testing credit).

## Data (Risk conditions)
- Binance Vision only: BTCUSDT/ETHUSDT futures funding-rate files and spot 1h klines. Owner confirmed
  personal non-production research (2026-10-22 00:57). sha256 recorded for every file.
- Funding API NOT used. PIT check: compare against archive.org snapshots and report % coverage;
  unverifiable periods labelled PIT_UNVERIFIED and the verdict is capped at PROVISIONAL.
- Range: 2020-01-01 to 2026-09-30 inclusive. Holdout (after 2026-09-30) is never loaded.
- Split: in-sample 2020-01-01 to 2024-06-30; out-of-sample 2024-07-01 to 2026-09-30. Fixed now.
- Used only in research scripts; never wired into paperbot, risk config, or testnet.

## Rules (fixed, no tuning)
- Entry: next 1h open after a settlement with funding < 0 (strictly). No position open (one at a time).
- Exit: first of stop-loss 1.5% (inside Risk's 1.0 to 1.7% band), or time exit after 8h (at next settlement).
- Size: $25 notional (inside the $20 to $27 band). Max loss per position $0.50 incl. costs; any position
  that would exceed it is logged as an anomaly.
- Costs: 0.30% round trip fees + 0.20% slippage (ASSUMED) = 0.50% base; stress 0.60% fees + 0.20% = 0.80%.
- Stop fills modelled at stop price minus slippage; gaps through the stop filled at the bar open.

## Statistics and verdict
- Metric: mean net return per trade, base costs, OOS only.
- Test: one-sided t-test, alpha 0.05, plus a block bootstrap (block 24 trades, 10,000 resamples) as a check.
- Power: n ~ (1.96 x sigma / effect)^2 with sigma 1.5%, effect 0.30% gives about 96 OOS trades.
- Kill rule: fewer than 96 OOS trades means INSUFFICIENT_SAMPLE (not NO EDGE).
- Baseline: 1,000 random-entry seeds, same exits/costs; report the strategy's percentile.
- PASS candidate only if: OOS p < 0.05, mean > 0 under stress costs, IS mean > 0, and above the 95th
  baseline percentile. Otherwise NO EDGE. Missing or unusable data means DATA BLOCKED, not NO EDGE.
- No-lookahead: rerun the T-045 perturbation test with this price/funding signal (Validator condition).
- Final verdict belongs to the Validator and Risk. Quant does not self-certify.

## Limitations
Slippage is assumed, not measured. Funding history may be revised; PIT check is partial. Gap risk is real.
