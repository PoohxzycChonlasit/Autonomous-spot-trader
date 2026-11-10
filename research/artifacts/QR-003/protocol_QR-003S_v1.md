# QR-003-OFI-15m protocol QR-003S-v1

Status: SEALED prospective research protocol. No observations are included. No capture, socket, backtest, or order is authorized by this file.

This file consolidates QR-003R and QR-003F and is the sole statement of the study. QR-003F left Account S as a report. Before any observation, this seal restores Account S as a mandatory 0.40% stress acceptance gate. The primary hypothesis test remains Account P. The random baseline stays descriptive.

```json
{
  "protocol_id": "QR-003-OFI-15m",
  "protocol_version": "QR-003S-v1",
  "seal_timestamp_utc": "2026-11-10T04:10:49Z",
  "capture_start_utc": "2026-11-11T04:10:49Z",
  "capture_delay": "24h",
  "random_sign_seed": 1700100315,
  "random_sign_lcg": "state_{k+1} = (1103515245 * state_k + 12345) mod 2147483648",
  "bootstrap_seed": 1700100316,
  "bootstrap_lcg": "same modulus and multipliers, separate state",
  "L": 32,
  "n_min": 960,
  "n_max": 2000,
  "calendar_days": 90,
  "B": 10000,
  "alpha": 0.05,
  "coverage_limit": 0.05,
  "N_entry_usd": 20,
  "taker_fee_rate": 0.0005,
  "stress_rt": 0.004,
  "observations_at_seal": 0
}
```

## 1. Locks

ETHUSDT USD-M perpetual only. Paper bankroll $100. Leverage cap 1x. Target 10x inactive. Maximum Account P loss per scored trade $0.50. `edge_factor` 0. Research entry notional $20, inside the locked band $20–$25.60. Options flow deferred. Adaptive bankroll deferred. No order and no strategy activation.

The historical Holm family stays closed at m = 13 as recorded in `research/artifacts/T-055/run_v3/results.json`. This seal adds prospective family member 1 of a new family. It does not renumber, reopen, or recompute the closed family. Material timestamped on or after 2026-10-01 in the existing forward archive stays unread. The open interval from 2026-10-01 until capture start stays empty.

The product horizon for later work remains 1-minute and 5-minute entries with 15-minute and 1-hour context. This study’s hold is 15 minutes only.

## 2. Window

Seal timestamp: 2026-11-10T04:10:49Z. Capture start: 2026-11-11T04:10:49Z. The first stored exchange transaction time `T` must be strictly later than capture start. Collection for this hypothesis stops at the earlier of 90 UTC days after capture start and 2,000 scored strategy trades. The analysis runs once at that stop. The window is not extended because a result looks favorable or because the sample is short.

Decision times are the UTC 15-minute marks from 01:00 through 22:45 that fall after capture start. A path is flat by 23:00 UTC. The existing 23:55 flat rule remains satisfied. Health monitoring may show disconnects and coverage. It must not show a mean, a hit rate, or a p-value before the stop.

## 3. One position on each path

Two simulated paths exist. The strategy path and the random path do not share a position.

At each decision time `te`, on one path, in this order:

1. If that path has an open position whose exit is due, book the exit first.
2. If that path is flat, it may attempt one new entry.
3. If that path is not flat, it attempts no entry.

A stop can flatten a path between decision times. The next decision time can then open a new position. A path never holds two positions, never scales in, and never reverses while open.

## 4. Book, clocks, and features

The future collector, which this seal does not start, may use only:

- `wss://fstream.binance.com/public/ws/ethusdt@bookTicker`
- `wss://fstream.binance.com/market/ws/ethusdt@markPrice@1s` for prediction logs

Each event stores exchange transaction time `T`, exchange event time `E`, and local receipt time `R`. The collector writes the feature-seal time `S_te` when the collector clock first reaches `te`.

A message is available at the seal only when `R <= S_te`. Features use available messages with `T < te`, a valid book, symbol ETHUSDT, and `st = 1` when `st` is present. A message with `T < te` and `R > S_te` is late. If its `T` lies inside the bucket, the bucket is UNKNOWN and produces no trade.

`u` is the bookTicker order-book updateId. The public catalog does not promise unit steps in `u`. A non-unit gap is not a missed event. Diff-depth `pu` rules are not used. A decrease in `u` on one connection, a crossed or non-positive book, or a price off the verified 0.01 tick makes the bucket UNKNOWN.

The USD-M websocket connection page states a ping every 3 minutes, a disconnect when no pong arrives within 10 minutes, and a connection life of 24 hours. Any grid bucket that overlaps a gap in `R` is UNKNOWN.

Protocol clock tolerances, not exchange guarantees: a message with `R + 5000 ms < T` is invalid. If `S_te - te > 60 s`, the decision is late and is not traded. The feature book is stale unless an available quote has `T >= te - 60 s`.

OFI is the Cont–Kukanov–Stoikov best-quote sum on accepted events inside a continuous bucket. The anchor is the last valid quote with `T <= te - 15m` that was already received at that earlier seal. A hole inside the bucket makes the bucket ineligible. An ineligible bucket is not coded as OFI = 0. Micro-price may be stored and is not tested. Strategy side = sign(OFI). Zero OFI opens no strategy position.

Eligible set `U` is the decision grid inside the capture window that passes coverage, clock, and staleness rules. Membership in `U` does not depend on OFI or on either path’s fill.

## 5. Fills are displayed quotes, not executions

No price in this study is an execution report. Displayed size can disappear before a match.

Research quantity is fixed at that path’s entry and is carried to the exit, both fees, and funding:

`q = 20 / entry_touch`

The entry touch is the ask for a long and the bid for a short. `q` is not an exchange quantity. `step_size` is UNVERIFIED, so `q_executable` is UNKNOWN. The liquidity screen compares displayed touch size with `q`. Passing the screen does not authorize an order.

Entry screen, all required:

1. The fill message is the first valid book with `R > S_te`, `T >= te`, `R - S_te <= 60 s`, and `T - te <= 60 s`, whose displayed touch size is at least `q`.
2. If none qualifies, the attempt is MISSING_ENTRY or UNFILLED_DEPTH. Nothing is imputed.
3. Adverse gap versus the last pre-seal touch: a long is refused when `fill_ask >= last_ask * 1.01`. A short is refused when `fill_bid <= last_bid * 0.99`. The attempt is ADVERSE_GAP. The jump is not charged again as slippage.

The exit price is the next valid message after the message or seal that creates the exit decision, within 60 seconds, with displayed size at least `q`. A long stop is detected when a post-entry bid is at or below `entry_ask * 0.99`, and the exit sells at a later bid. A short stop is detected when a post-entry ask is at or above `entry_bid * 1.01`, and the exit buys at a later ask. A missing exit makes that lifecycle UNSCORABLE.

## 6. Account P, the primary ledger

`side` is +1 for a long and -1 for a short. `exit_touch` is the bid for a long and the ask for a short.

`price_pnl = side * q * (exit_touch - entry_touch)`

`entry_notional = q * entry_touch = 20`

`exit_notional = q * exit_touch`

`fee = 0.0005 * (entry_notional + exit_notional)`

`funding_pnl = sum over confirmed rows of (-side * mark_row * q * rate_row)`

`P = price_pnl - fee + funding_pnl`

`r = P / 20`

The touch-to-touch price P&L already contains the spread, the move, the delay from the signal touch to the fill touch, and the adverse selection of crossing. Those items are not subtracted again. The maker fee 0.0002 is unused. The 0.95% sizing stack is not a P&L line. The taker rate 0.0005 is the fixture value verified by the 2026-10-21 screenshot review. If a later public schedule disagrees, fee P&L for the sample is UNKNOWN.

A positive confirmed funding rate is paid by the long and received by the short. If the exchange sentence attached at collector setup contradicts that direction, the run is BLOCKED. The sign is not reinterpreted from the sample.

## 7. Account S, the mandatory stress gate

Account S uses the same `q`, the same two messages’ mids, and the same funding rows. It is not derived from `P`.

`mid_pnl = side * q * (exit_mid - entry_mid)`

`S = mid_pnl - 0.08 + funding_pnl`

`s = S / 20`

The charge 0.08 is the existing 0.40% round-trip stress benchmark applied once to the $20 entry notional. Account S includes no taker fee. Account P includes no 0.40% charge. The two ledgers are never added.

## 8. Confirmed funding

The only charge source is a prospective public query whose `startTime` is at least capture start:

`GET https://fapi.binance.com/fapi/v1/fundingRate?symbol=ETHUSDT&startTime={capture_start}&endTime={fetch_time}&limit=1000`

A row counts when `symbol` is ETHUSDT, `fundingTime` is an integer at or after capture start and at or before the fetch time, `fundingRate` is finite, `markPrice` is a positive decimal, and `rateType` is `Regular` or `Special`. The match is exact `fundingTime` inside `(entry_T, exit_T]`. No 8-hour grid is assumed. `fundingInfo` absence does not prove an interval.

Mark-price stream fields `r` and `T`, and `premiumIndex` fields `lastFundingRate`, `nextFundingTime`, and `estimatedSettlePrice`, are predictions. They never enter `funding_pnl`. If a predicted next-funding time falls inside the hold and no confirmed row has that exact time by the analysis freeze, the lifecycle is UNSCORABLE.

Each Regular or Special row contributes its own term. Conflicting duplicates of the same `rateType` and time make the lifecycle UNSCORABLE. Vision files, the T-061 tree, and the rate 0.0001 are not sources. A request with `startTime` before capture start BLOCKS the run.

## 9. What is scored

A scored strategy trade has an entry screen pass, an exit screen pass, and resolved funding. Resolved means no settlement time falls inside the hold, or every such time has an exact confirmed match.

These attempts stay out of the primary mean: stale book, late decision, zero OFI, missing entry, unfilled depth, adverse gap, missing exit, unresolved funding. No-position attempts are not coded as a zero return inside the primary mean.

Coverage limits, fixed before observations:

- UNKNOWN, invalid, or stale grid buckets above 5% of the 01:00–22:45 grid in the capture window: DATA BLOCKED.
- Among non-zero OFI attempts, the share that is missing entry, unfilled depth, adverse gap, missing exit, or unresolved funding above 5%: DATA BLOCKED.

An Account P loss worse than $0.50 on a scored trade ends the study NO-GO.

## 10. Primary test and stress gate

Let `r_1 … r_n` be the scored strategy returns in time order. `T_obs = mean(r)`.

H0: mean of `r` <= 0, tested at the boundary 0. H1: that mean > 0. The boundary claim assumes a finite variance. It is an assumption.

Null-centered circular moving-block bootstrap:

1. `c_i = r_i - T_obs`.
2. Block length L = 32 on the circle.
3. Bootstrap stream: `b_0 = 1700100316`, then `b_{k+1} = (1103515245 * b_k + 12345) mod 2147483648`.
4. For replicate `b = 1 … 10000`, draw `ceil(n / 32)` starts. Each start is the next state modulo `n`. Concatenate the length-32 circular blocks and truncate to `n`.
5. `m*_b` is the mean of that centered sample.
6. `p_P = (1 + count of m*_b >= T_obs) / 10001`.

The two-sided 95% basic interval of the uncentered block means is reported. It is not a second acceptance rule. The one-sided basic lower bound restates `p_P < 0.05` and is not a second test.

The same procedure, with the bootstrap stream restarted at `1700100316`, is applied to `s_1 … s_n` of those same scored trades. Its one-sided p-value is `p_S`.

ESS uses the Bartlett kernel truncated at lag 31 and is printed for `r`. It cannot move L, n, B, or 0.05, and it cannot see dependence beyond the block.

`L = 32` and `n_min = 960` are operational thresholds. They give the bootstrap at least 30 non-overlapping blocks of 32 scored trades. Thirty-two trades equal eight hours of consecutive 15-minute holdings, taken from the project’s funding-allowance cycle. They are not an estimated autocorrelation and they are not a power calculation. `B = 10000` does not create 10,000 independent market observations. Finite-sample coverage of this bootstrap is UNKNOWN. Power at 960 trades is UNKNOWN.

## 11. Acceptance

RESEARCH PASS requires every item below. All of them were fixed before observations.

1. Coverage is inside the section 9 limits, and every scored trade has resolved funding and the locked taker rate.
2. `960 <= n <= 2000`.
3. `p_P < 0.05`.
4. `p_S < 0.05`.
5. No scored Account P loss exceeds $0.50.

Account P is the primary hypothesis test. Account S is the mandatory stress acceptance gate on the same trades. The historical family is unchanged.

Any other completed window is NO-GO. A calendar end below 960 scored trades is INSUFFICIENT_SAMPLE. A coverage breach is DATA BLOCKED. An archive read, a backfill, a pre-start funding query, a bypassed regional or API error, a paid book, or any order is BLOCKED.

A pass is a written result about hypothetical displayed quotes. It does not set `edge_factor`, leverage, or an order flag.

## 12. Random baseline, descriptive only

Random signs use a separate stream. `g_0 = 1700100315`, then `g_{k+1} = (1103515245 * g_k + 12345) mod 2147483648`. Times in `U` are ordered by `te`. The next state is consumed for every time, including a time at which the random path is not flat. Bit 1 (state mod 2 = 1) means long. Bit 0 means short.

The random path applies section 3, section 5, section 6, and section 8 to its own side and its own `q`. It does not copy the strategy fill.

Contribution at a time in `U`:

| Outcome | Dollars |
|---|---|
| No position opened | 0 |
| Scored lifecycle | That path’s Account P dollars |
| Missing exit or unresolved funding | UNSCORABLE |

The paired set `C` contains times where both contributions are numbers. A zero stays in `C`. A fill paired with the other path’s zero stays in `C`. An UNSCORABLE lifecycle removes that time from `C` and is not imputed. A scored strategy trade remains in the primary mean even when the paired time leaves `C`.

The report is the mean of `P_strategy - P_random` on `C`, with the counts of zeros, fills, and exclusions. This report has no p-value threshold and no acceptance role.

## 13. Normative arithmetic

Taker rate 0.0005. Stress charge 0.08. These figures are checks on the formulas.

Long. Entry book 1998.00 / 2000.00. `q = 0.01`. Exit book 2020.00 / 2022.00.

- Price P&L = `0.01 * (2020 - 2000) = 0.20`
- Fees = `0.0005 * 20 + 0.0005 * 20.20 = 0.0201`
- Account P = `0.1799`
- Return = `0.008995`
- Mid P&L = `0.01 * (2021 - 1999) = 0.22`
- Account S = `0.14`

Short. Entry book 2000.00 / 2002.00. `q = 0.01`. Exit book 1968.00 / 1970.00.

- Price P&L = `0.01 * (2000 - 1970) = 0.30`
- Fees = `0.0005 * 20 + 0.0005 * 19.70 = 0.01985`
- Account P = `0.28015`
- Mid P&L = `0.32`
- Account S = `0.24`

Funding-crossing long. Entry book 2498.00 / 2500.00. `q = 0.008`. Exit book 2500.00 / 2502.00. One confirmed row, mark 2505, rate 0.0001.

- Price P&L = `0`
- Fees = `0.02`
- Funding = `-1 * 2505 * 0.008 * 0.0001 = -0.002004`
- Account P = `-0.022004`
- Mid P&L = `0.016`
- Account S = `-0.066004`

`q = 0.008` remains a research quantity. The executable step is UNKNOWN.

## 14. Collector boundary

This seal does not start a collector. A later collector is outside this file until a separate mission accepts it. Any such collector must refuse orders, refuse leverage changes, refuse `edge_factor` changes, refuse `startTime` before capture start, refuse the sealed archive, and stop on a regional or API error. Raw-book retention remains unauthorized if the terms current at collector setup forbid it.

## 15. Seal statement

Protocol version QR-003S-v1 was sealed at 2026-11-10T04:10:49Z with zero observations. The random-sign seed 1700100315 and the bootstrap seed 1700100316 are part of this text. Capture may not start before 2026-11-11T04:10:49Z. The SHA-256 of this file is recorded beside it and is not written inside this file.
