# T-041 repair round 2 of 2 — incident PRE_T013_CONDITIONS
Finding: round 1 did not apply Risk's binding bounds (it used a 27.78 cap with 0.5% slippage). Round-1 files are unchanged (sha256sum -c OK in results_r2.txt). New files only.
## virtual_ledger_r2.py (copy of virtual_ledger.py with these changes)
- MAX_NOTIONAL_CAP = 27.00, a hard constant that is not derived from the formula. MIN 20.00.
- Sizing (risk_frac, max_notional, risk per trade) always uses SIZING_FEES_RT 0.60% RT (ASSUMED stressed) + SIZING_SLIPPAGE 0.2% (ASSUMED):
  max = min(27.00, 0.50/(stop+0.006+0.002)). Examples: 1.0% -> 27.00, 1.2% -> 25.00, 1.5% -> 21.73, 1.7% -> 20.00.
- Unchanged: stop 1.0-1.7%, 1 open position, aggregate_open_risk_usd 0.66, ROUND_DOWN only, minNotional 5, breach halt at loss > 0.50.
  Requested notional and rounded notional are both checked. Fill fees are still 0.30% by default and 0.60% when stressed_fees=True.
## Tests (test_t041_r2.py, LEDGER_MODULE selects the ledger)
- R2Repro on OLD virtual_ledger.py: 4 run, 3 fail (RR1: 27.50 at 1% accepted; RR2: cap 27.78; RR3: no ASSUMED sizing constants). RR4 (1.5% stop max 21.73) passes on both, because the old stop+0.003+0.005 also equals stop+0.008 numerically.
- On r2: 23/23 pass (R2Repro 4, L1-L13 adapted where bounds changed, marked "R2", V1-V6).
- v4 re-run: test_repro + test_t041.V4 9/9 pass; T-040 test_t040+test_repro vs v4 11/11 pass.
## Constraints
No network (socket patched), no keys, no config/state.db, T-037..T-040 and the round-1 T-041 files are unchanged. unittest is used because pytest is unavailable offline. Mock only, not testnet-ready. Repair rounds exhausted (2/2).
