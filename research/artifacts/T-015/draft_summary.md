# T-015 H5 draft summary (room 2026-10-15 ~00:28 ICT)

## Option A — H5-FUND (Quant recommend; Risk prefers)
- Signal: sum of last 3 settled funding prints; trigger if below causal 10th pct of prior 365d window
- Entry: next daily open after funding settlement
- Exit: 5d hold or STOP_LOSS at entry - 2×ATR14; ≤$2 risk/trade; no take-profit
- Cost: 0.30% round-trip
- Assets: BTC and ETH evaluated separately
- Risk: may be sparse; OOS <30 trades/asset → INSUFFICIENT_DATA (not PASS)

## Option B — H5-XSMOM
- Universe: top-30 by then-available 30d volume incl. delisted; no today-spread selection
- Rank 28d return; hold top 2 above SMA50 else cash; weekly rebalance
- ≤$2 risk/coin, STOP 2×ATR14, ≤$100 total
- Cost: vol rank 1–10 = 0.30% RT; 11–30 = 0.60%; also stress 2× costs
- Heavier compute; ~90 OOS rebalances

## Room constraints (not formal PASS/REJECT)
- Validator: causal funding only; next-bar entry; volume-based universe (not today spread); OOS ≥30 trades or INSUFFICIENT_DATA; testnet = mechanics only
- Risk: prefers funding spot path; multi-coin max 2 positions, ≤$2 each, exchange STOP_LOSS; per-coin costs if alts
- Execution: Spot Testnet ~502 USDT pairs; testnet spreads not live-realistic
- Holdout post-2026-09-30 remains sealed under Validator

## CIO decision (2026-10-15 cycle)
- Select **A (H5-FUND)**
- Approve IS-only signal frequency count (counts only, no PnL) as T-016
