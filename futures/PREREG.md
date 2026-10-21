# T-051 PREREG — offline USD-M perpetual futures simulator (ENGINE only, not EDGE)

Scope: new paths `futures/`, `tests/futures/` only. Stdlib only, offline, injected clock, synthetic data.
No network modules, no endpoints, no keys, no signing (enforced by tests/futures/test_futures.py::test_15).

## Binding formulas
- LONG PnL = q*(exit-entry); SHORT PnL = q*(entry-exit). Unrealized uses MARK; realized uses FILL price.
- Funding = q*mark*rate. rate>0: LONG pays, SHORT receives; rate<0: reverse.
- Fee per fill = taker_rate * (fill_qty * fill_price) (actual fill notional, never balance).
- Liquidation price is an ESTIMATE (UNVERIFIED). Source: Binance public docs, isolated one-way formula
  LP = (WB + cumB - side*q*EP) / (q*MMR - side*q), side=+1 LONG / -1 SHORT, WB = q*EP/leverage, cumB = 0.
  At 1x: LONG LP = 0; SHORT LP = 2*EP/(1+MMR). MMR is a config parameter `mmr_UNVERIFIED` (0.004), not fetched.
  Fees already paid are ignored in LP (simplification; makes LP slightly optimistic).
- Daily PnL day boundary = UTC midnight.

## Risk limits (futures/risk_config.json, sha256 in risk_config.json.sha256; mismatch -> persistent halt)
1. leverage <= 1x
2. notional <= allocated equity
3. max loss per position $0.50 incl. fees+slippage+funding, aggregated across fills by entry_cid, mark-based
   (pre-trade worst case: q*|entry-stop| + notional*(gap_allowance 0.5% + stress_rt 0.80% + funding_allowance 0.05%) <= 0.50; live: mark-based loss incl. est. exit fee >= cap -> force exit; realized > cap -> halt)
4. stop mandatory at open, on the protective side, and liquidation estimate must be beyond stop (else reject)
5. exits reduce-only (cannot increase or flip)
6. no adding to a position / no adding to losers / no martingale (after a loss, next notional <= previous notional)
7. stress cost 0.80% round trip applied in pre-trade worst case
8. halt on unknown order state, stale/missing data, HTTP 429/418, regime transition; halts persist in SQLite journal

9. (steering, binding) qty is rounded DOWN to lot step, never up; if rounded notional < min notional -> reject.
10. (steering, binding) hand-calc: SHORT ETH notional 21.7, stop 1.0%, gap 0.5%, cost 0.80%, funding 0.05%
    -> 21.7*2.35% = 0.50995 > 0.50 REJECT; notional 21.2 -> 0.4982 ACCEPT.

Note: with these allowances BTCUSDT (min notional 50) can never pass: 50*1.35% = 0.675 > 0.50 even with zero stop distance.

## Fixture
`futures/exchange_fixture.json`: BTCUSDT min notional 50, ETHUSDT 20, taker 0.05% — REPORTED/UNVERIFIED, lot step unknown.
Fixture status for these (T-052) values = PENDING_VALIDATOR. Any status other than exactly "VERIFIED", or any missing value -> refuse to open; no defaults. Hence the shipped fixture can never open a
position; tests use the test-only SYNTHETIC fixture tests/futures/fixture_synthetic_VERIFIED.json.
(Amendment A2 per steering, registered before implementation.)

## Tests (tests/futures/test_futures.py) — 15 groups, hand-calculated expectations in the test bodies.
Commit A = tests + this doc (expected failing), B = implementation, C = SHA256SUMS.

## Repair round 1 (R1) — supersedes the fixture/liquidation text above where they conflict
- Fixture is per-field `{value, status}`. Engine uses: min_notional, step_size, min_qty, tick_size, taker_fee,
  liquidation_fee, maintenance_margin_rate; refuses to open unless every one is exactly VERIFIED with a value.
  Current labels (Validator, T-052 screenshots): VERIFIED taker 0.05%, maker 0.02%, min_qty 0.001, tick 0.10 BTC /
  0.01 ETH, liquidation fee 1.25%, min_notional 50/20, ETH MMR tier1 0.40% (maint amount 0). UNVERIFIED: step_size
  (value unknown, separate from min_qty), BTC MMR. => shipped fixture still refuses to open (step_size).
- Liquidation ESTIMATE incl. liquidation fee: LP = EP*(1 - side/L)/(1 - side*(MMR+LF)).
  1x ETH: LONG LP = 0 (100% away); SHORT LP = 2*EP/1.0165 (96.7536% away) -> any stop 1.0-1.7% precedes LP.
- [REMOVED in R1c] Cost profile `futures_r1` (DISABLED): base 0.20%, stress 0.40%; worst = q*|EP-stop| + notional*(0.40+0.5+0.05)%.
  Active/default stays stress 0.80%. enable_profile() refused unless all used fields of all fixture symbols VERIFIED.
  Hand-calc (0.01 ETH @2120 = 21.2): stop 1.41% -> 21.2*2.36% = 0.50032 reject; on 0.01 tick stop 2149.89 gives exact
  0.2989+0.2014 = 0.5003 reject; stop 1.40% (2149.68) -> 0.2968+0.2014 = 0.4982 accept.
- E7: apply_funding with stale/missing mark -> persisted halt `funding_stale_data`, returns None (not 0.0).

## Limitations
- Stops fill at the observed mark (gap-through), no order book/slippage model beyond stress/gap allowances.
- Money is float (assertions at 1e-9), not Decimal; step/tick checks use Decimal.
- Liquidation estimate: includes MMR + liquidation fee, maint amount 0, ignores fees already paid and funding
  accrued (slightly optimistic), single tier only; at 1x LONG it is 0 by construction.
- Funding is applied only when called; no 8h schedule. Daily drawdown measured from first in-day equity snapshot.

## R1b label update
BTC MMR tier1 0.40% (maint amount 0) now VERIFIED. Only step_size remains UNVERIFIED/UNKNOWN for BTC and ETH; engine still refuses to open.

## R1c (Risk mandatory items)
- `futures_r1` cost profile REMOVED entirely (cost changes need separate Risk approval). Only stress_rt_pct 0.80.
- risk_config.json bounds enforced at open: min_notional_usd 20, max_notional_usd 27, stop_min_pct 1.0, stop_max_pct 1.7
  (missing key -> config_invalid halt). Note: with the $0.50 cap and 0.80% stress + 0.5% gap + 0.05% funding,
  worst = notional*(stop%+1.35%), so the feasible set is notional <= 0.50/(stop%+1.35%): 21.28 at 1.0%, 16.39 at 1.7%
  (below min 20). Practically only ~20-21.28 notional with stop ~1.0-1.15% can open; 27 and 1.7% are reachable only
  in tests with a widened cap.
- Gap through stop (LONG and SHORT): realized loss incl. fees+funding > $0.50 -> persisted halt `loss_cap_breach`
  (SQLite), survives restart, all new opens refused.

## Risk directive (2026-10-22): stress_rt_pct 0.80 -> 0.40
Worst case = q*|EP-stop| + notional*(0.40 stress + 0.5 gap + 0.05 funding)% = notional*(stop% + 0.95%) <= $0.50 (cap unchanged).
Supersedes the R1c feasibility note. Feasible range: notional $20-25.6 (25.6*1.95% = 0.4992 ok; 25.7 -> 0.50115 reject);
stop up to ~1.55% at notional 20 (1.54% -> 0.498 ok; 1.55% -> exactly 0.50, accepted by <= rule; 1.56% -> 0.502 reject).
max_notional_usd 27 is unreachable under the cap (27*1.95% = 0.5265). BTC infeasible: 50*0.95% = 0.475 add-on alone,
+ >=1.0% stop = 0.975 > 0.50, and 50 > max_notional_usd 27.

## Owner-approved limits (2026-10-22): max_notional_usd 27 -> 25.6, stop_max_pct 1.7 -> 1.0
Shipped bounds now notional $20-25.6, stop exactly 1.0% (stop_min_pct = stop_max_pct = 1.0). Worst case at the edge:
25.6*1.95% = 0.4992 <= $0.50. Bound check now rejects 25.61 and 1.01% before the cap. Lines above that cite 27 / 1.7%
describe the earlier R1c/directive state. Cap $0.50, stress 0.40, gap 0.5, funding 0.05, leverage 1 unchanged.
