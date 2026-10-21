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
