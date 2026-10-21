# T-041 — ENGINEERING_TEST (mission M-100-001), mock only
Incident PRE_T013_CONDITIONS — repair round 1 of 2 (no round 2 needed).

## Gap analysis (CIO scope check, done before writing v4)
Existing coverage only proves "no resubmit of the SAME client id": T-039/test_t039.py::test_D_timeout_then_2013_then_found_bounded_no_resubmit,
test_D2_never_not_placed_before_bound, test_E_exhausted_goes_unknown_hold_and_escalates, test_E2_crash_mid_submit_recover_holds;
T-040/test_t040.py::test_7_hold_resolution_needs_matching_approval_once. All pass on v3 (except T-039 test_E, which errors on v3 by design: string approver).
Not covered, and a real gap: v3 has no intent identity. While order a1 is UNKNOWN / UNKNOWN_HOLD, a new client id for the same trade
(same symbol/side/qty/price) is sent to the exchange -> 2 live orders. test_repro.py R1-R3 reproduce this: 3/3 FAIL on v3, 3/3 PASS on v4.

## lifecycle_v4.py (copy of T-040 lifecycle_v3 + additions; all v3 behaviour kept)
- client_order_id(intent_id, symbol, side, qty, price): "i41-" + sha256[:32] (36 chars). Decimal-normalised, so 0.000250 == 0.00025.
- place(intent_id, ...): derives the id, journals, submits. Repeat place -> same id -> journal returns existing record, no exchange call.
- intent(..., intent_id=None): records intent_key ("id:<intent_id>", or fallback "px:symbol|side|qty|price").
- Per-intent lock: submit() raises IntentBlocked (no exchange call) if any other order of the same intent is SUBMITTING/UNKNOWN/UNKNOWN_HOLD.
  The lock comes from the persisted journal, so it survives restart. It is released only when reconcile (query by client id) finds a state, or when risk_resolve_hold moves it to NOT_PLACED. Nothing is retried automatically. A new submit needs an explicit call.
## virtual_ledger.py (isolated $100, own JSON file at a caller-given temp path; record of truth, not testnet balance)
Rules in code: max 1 open position; aggregate open risk <= 0.66; stop 1.0%-1.7%; requested and rounded notional must be >= 20 and
<= min(27.78, 0.50/(stop+fees+slip)) (slip 0.5%, so 27.77 at 1% and 20.00 at 1.7%); risk/trade = notional*(stop+fees+slip) <= 0.50;
fees 0.30% round trip (0.15%/side), stressed option 0.60%; qty ROUND_DOWN to step (BTC 0.00001, ETH 0.0001); exchange minNotional 5;
realized loss > 0.50 (gap past stop) is logged in breaches and sets a persisted halt (pretrade raises LedgerHalted). reconcile(journal) applies only executedQty deltas per client id, so it is idempotent. mark(prices) returns unrealized/realized/fees/equity.

## Acceptance (all met, see results.txt)
v3 repro 3 FAIL; v4 repro 3 PASS; test_t041 19/19; T-040 test_t040+test_repro vs v4 11/11; T-039 vs v4 8/9, where test_E errors by design and also errors on v3 (RUN 6).
## Constraints honoured
No network (socket patched in every test), no keys, no real exchange, no config/state.db (approvals in a temp test sqlite). T-037..T-040 not modified (sha256sum -c OK in results.txt). Regression runs use temp copies with the import name rewritten.
## Deviations
pytest is not installed and pip would need network, so tests run with stdlib unittest -v (run_all.sh). The fallback intent key (by params, used when no intent_id) also blocks a deliberately identical second order while the first is ambiguous. That is intentional. Steering asked for $20-$27: the code cap is 27.78 per spec, but at 1% stop the formula limit 27.77 applies, and BTC rounding gives 27.00 in tests. Mock only, not testnet-ready.
