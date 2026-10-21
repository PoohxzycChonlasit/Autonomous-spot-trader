# T-043 — incident LEDGER_PARTIAL_FILL_LOSS, repair round 1 of 2 (mock only)
Bug (found by Risk, verified by Validator): T-041 virtual_ledger_r2 checked the 0.50 max loss per SELL fill. ETHUSDT $27 at a 1% stop, closed in two halves at 2940 (-0.310 each incl. fees, -0.620 total), did not halt.
Fix (virtual_ledger_r3.py = r2 + fix): realized PnL for each exit fill (price PnL - exit fee - pro-rata entry fee) is accumulated per position, keyed by entry_cid, in persisted position_pnl. When cumulative < -0.50 the ledger halts immediately: halted, halt_reason, and one breach per position with entry_cid/fill_pnl/cum_pnl, all persisted to the ledger JSON.
No bound relaxed: 0.50 max loss, notional 20.00-27.00 (cap is a constant), stop 1.0-1.7%, 1 position, aggregate 0.66, ROUND_DOWN, sizing 0.60% fees + 0.2% slippage (ASSUMED). test_C7 asserts these values.
Superseded: T-041 virtual_ledger.py (round 1) and virtual_ledger_r2.py. Both are left untouched as historical evidence.
## Acceptance criteria / results (results.txt)
- test_t043 vs r2: 7 run, 5 FAIL (C1 two halves at 2940, C2 Risk scenario 0.593 excl. fees at 2934.12, C3 three sells, C5 restart, C6 cumulative across restart). C4 (stays within the limit, no halt) and C7 (bounds) pass on r2 as expected.
- test_t043 vs r3: 7/7 PASS.
- UNMODIFIED T-041 test_t041_r2.py vs r3 (temp copy, only the default import changed; diff shown): 23/23 PASS.
- v4 tests (T-041 test_repro + test_t041.V4): 9/9 PASS.
- sha256sum -c of every SHA256SUMS* in T-037..T-041, before and after: all OK (29/29 each time).
## Constraints
No network (socket patched), no keys, no config/state.db. unittest is used because pytest is unavailable offline. Not testnet-ready.
