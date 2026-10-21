# T-037 — Mock Order Lifecycle Regression (ENGINEERING_TEST)
Owner: Execution Trader. Provenance: ENGINEERING_TEST — not strategy evidence, not paper-trade evidence.
Scope: in-memory MockExchange only. Network sockets are disabled in the test harness (any socket call fails the test). No keys, no exchange, no state.db, no Quant-Trading-Vault code, no config changes.

Run: `python3 test_lifecycle.py` → 12/12 OK (see results.txt).

| # | Case | Test |
|---|------|------|
|1|Order intent journaled before submit|test_01|
|2|Acknowledgement|test_02|
|3|Partial fill|test_03|
|4|Complete fill|test_04|
|5|Cancel, and cancel-after-fill resolves to FILLED|test_05|
|6|Duplicate clientOrderId: no second order, even on forced replay|test_06|
|7|Unknown status (lost ack / timeout) → reconcile by query, no resubmit|test_07, test_07b|
|8|Restart recovery from journal, no blind resubmit|test_08|
|9|Balance/position reconciliation detects drift|test_09|
|10|Exchange errors (min notional, rate limit)|test_10|
|11|Safe shutdown cancels open orders and blocks new intents|test_11|

Key rule: an order in UNKNOWN/SUBMITTING is only ever resolved by querying the exchange; if absent it becomes NOT_PLACED and re-entry is a separate decision. The code has no automatic resubmit path.

Limitations:
- MockExchange semantics are my model of Binance spot, not verified against the real testnet. Error codes (-2010, -2011, -2013, -1013, -1003) are taken from Binance docs as I understand them and are UNVERIFIED here.
- No OTO/OCO, stop legs, cancelReplace, fees, or price-filter rounding are modelled; those belong in T-038/T-013.
- Single-process journal; no concurrency or multi-writer tests.
- Rate-limit is treated as REJECTED with no retry; backoff policy is not tested.
