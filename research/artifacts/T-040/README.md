# T-040 — ENGINEERING_TEST (pre-T-013 halt fix, mock only)
Base: copy of T-039 lifecycle_v2 -> lifecycle_v3 (T-039/T-037 files untouched; integrity checks in results.txt). No network (socket patched), no keys, no orders, no state.db/config; approvals live in a temp test SQLite file per test.
Changes:
1. halted / halt_reason / halt_id / halted_at / escalations / consumed_approvals persisted atomically to <journal>.halt.json and reloaded on start. UNKNOWN_HOLD escalations persisted too.
2. clear_halt(approval_id) and risk_resolve_hold(client_id, approval_id) require a risk_approvals row read via a mode=ro connection with: role='Risk Officer', matching task_id, scope, halt_id/hold_id and reason, ts not earlier than the halt; each approval is consumed once (persisted). String approvers are rejected. Execution code contains no INSERT/UPDATE on approvals.
Tests (8/8): unauthorized clear denied; forged role / wrong task / wrong halt / wrong reason / wrong scope / stale ts denied; old approval reuse on new halt denied; restart while halted stays halted with zero new submits; valid approval after restart clears, consumption survives restart, orders resume; ro connection cannot write; hold resolution needs matching approval; socket blocked.
Regression: T-039 9/9 pass on untouched lifecycle_v2. Against v3, test_E errors by design: it resolves UNKNOWN_HOLD with the string "Risk Officer", which v3 now rejects (the exact finding T-040 fixes); replacement coverage is test_7.
Limitation: the approval store is a mock. For testnet, Risk's real writer and table location must be set up and approved separately. Not testnet-ready.

## Repair round 1 (incident PRE_T013_CONDITIONS, 1 of max 2)
Added test_repro.py: R1 halt survives restart, R2 reason/escalations survive, R3 string approver cannot clear. v2: 3/3 FAIL (defects reproduced). v3: 3/3 PASS. Code unchanged in round 1. Round-0 hashes (superseded for results.txt/README.md):
    d8c143d36ee3f979867bfc751b2eaf1d3a3042d6523e21cde1268ae40cce365b  lifecycle_v3.py
    83942b95b511de7699863e3893dc8f3599180fa3d6e2e067baefdf3febdf5b83  test_t040.py
    52a03463a2748408d398efec89a2a4eec134a5af8ca231098b0da30c08d42b8c  results.txt
    25542bdf2788f0f7036911d0d20987ead4ef6c47512d0d64c96e0a72f3baca46  README.md
