# T-039 — ENGINEERING_TEST (corrective for T-037, mock only)
No network (sockets patched to raise), no keys, no state.db/config writes. T-037 files unchanged (SHA256SUMS verified OK).
Fixes: (1) cancel() queries exchange and journals executedQty; (2) balance_check = opening + BUY - SELL, any mismatch hard-halts intent/submit until Risk clears; (3) -2013 on UNKNOWN/SUBMITTING -> bounded re-query (N=3, injected interval), exhausted -> UNKNOWN_HOLD + Risk escalation; only Risk may set NOT_PLACED; never auto-resubmit.
Acceptance map: A=test_A, B=test_B, C=test_C/C2, D=test_D/D2, E=test_E/E2, F=T-037 12/12 on untouched module, G=test_G + socket patch, H=new folder only.
Known delta: T-037 cases 07b/08 assert the old defect (single -2013 -> NOT_PLACED); against v2 they now yield UNKNOWN_HOLD by design.
