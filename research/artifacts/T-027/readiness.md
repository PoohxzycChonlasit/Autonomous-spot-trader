# T-027 Binance Spot Testnet readiness (credential-free) — 2026-10-15 ICT
Status legend: VERIFIED = checked via public API; DOCS = per official API docs, must be confirmed in smoke test; DESIGN = our design.

## Checks
1. Endpoint: https://testnet.binance.vision/api (REST), ping 200 — VERIFIED. Mainnet endpoints never configured (hard-coded allowlist).
2. Symbols: 502 USDT pairs TRADING; scope limited to BTCUSDT, ETHUSDT per T-024 v1.2 — VERIFIED.
3. Filters: tick 0.01; step BTC 0.00001 / ETH 0.0001; minNotional $5 incl. market; maxNumAlgoOrders 5; PERCENT_PRICE_BY_SIDE — VERIFIED (exinfo.json).
4. Order types: LIMIT, LIMIT_MAKER, MARKET, STOP_LOSS, STOP_LOSS_LIMIT, TP; OCO/OTO/cancelReplace allowed — VERIFIED.
5. Protective order: exchange-native STOP_LOSS resting on book = primary protection; OTO with FOK working leg — DOCS (workingTimeInForce FOK to confirm).
6. Precision: floor qty to step after fee deduction; round prices to tick; pre-check notional >= $5 — DESIGN.
7. Duplicate protection: deterministic newClientOrderId = <task>-<signal_id>-<leg>; before any retry query order by origClientOrderId; exchange rejects duplicate open clientOrderId — DOCS.
8. Ack: newOrderRespType=FULL; store orderId, clientOrderId, transactTime, fills, commission — DOCS.
9. Reconciliation: pre/post GET account balances, openOrders, myTrades; compare to state.db (qty, fees, stop present). Mismatch => EMERGENCY_STOP — DESIGN.
10. Incidents: append-only table incidents(ts, type, order ids, detail); types: STOP_MISSING, SELL_REJECTED, RECON_MISMATCH, API_ERRx3, STALE_DATA, LOSS_GT_2X, DUST — DESIGN.
11. Recovery: on reconnect/restart, rebuild from exchange (openOrders + myTrades) before any new action; never resend without clientOrderId lookup — DESIGN.

## Watchdog (required by T-024)
- Separate always-on process on the cloud box (systemd, auto-restart), NOT the 30-min chat routine.
- Inputs: user-data stream (executionReport/balance events) + REST poll every 5s fallback.
- Rules: position without resting STOP_LOSS >10s => place stop, else market sell; price data stale >5min, 3 consecutive API errors, recon mismatch, daily loss >$2, DD 10% => EMERGENCY_STOP (cancel entries, keep stops, block entries, log).
- Limitation: box uptime is not guaranteed; exchange-native stop is the real protection, watchdog only detects/repairs. Heartbeat file checked by CIO routine; missing heartbeat => no new entries.

## Two separate tests
- ENGINEERING SMOKE TEST (T-013): one BTCUSDT ~$5 testnet order + stop + cancelReplace exit + forced-reject path. Evidence = mechanics only.
- STRATEGY PAPER TEST: only after Validator PASS + Risk clearance in state.db. Testnet fills/spread never used as live cost evidence.

## Owner action (private chat with CIO only)
Log in at testnet.binance.vision with GitHub, Generate HMAC key, enable trading only (no withdrawal exists on testnet), send via CIO 1:1 secret form. Never in group chat.

## v1.1 additions (Validator MTM + Risk 4 conditions, 2026-10-15 16:00 ICT)
- Drawdown measured mark-to-market on every price update using latest bid; state transitions NORMAL/REDUCED/FAILED/EMERGENCY_STOP evaluated immediately; counter never reset.
- Watchdog is protective-only: may re-place stop, cancel pending entries, sell to close. It can NEVER open a position.
- Heartbeat stale >60s => EMERGENCY_STOP; order sender checks heartbeat freshness before every order.
- Reconciliation checks each open position has a resting STOP_LOSS whose qty equals held qty; mismatch => incident immediately.
- Price data stale >5min => no MTM on stale price; EMERGENCY_STOP instead.
