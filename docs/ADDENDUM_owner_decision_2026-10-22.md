# ADDENDUM: owner decision 2026-10-22 (G-07 runtime, paper/replay only)

Status: implementation note. The binding originals are UNCHANGED and were not edited:
`/workspace/autonomous-ai-trading-team/artifacts/T-057/bankroll_risk_spec_v3.md` (sha256 ad55876ba8dc768da97c069663e194b4ac6c48a1eb93d04bce062268f606e04e)
and `/workspace/artifacts/T-058/runtime_24x7_design_v4.md` (sha256 73f450497dc3f98c81069bc337d66454d6c309a7c8063a9ce37f8ffe0f22e904).
This addendum records a deviation from them for PAPER/REPLAY runs only.

## Decision
Owner decision relayed by the CIO at 04:22 ICT on 2026-10-22 (21:22 UTC on 2026-10-21).
Scope: PAPER and REPLAY modes of `paperbot/runtime` only. No live, testnet or real-money effect.

## Controls DISABLED (locked flags in `paperbot/runtime/runtime_config.json`)
| flag | control | when false |
|---|---|---|
| `daily_loss_halt_enabled` | G4 daily realized-net loss halt ($1.00 / UTC day) | no halt; journal `DECISION g4_disabled_would_close` (once per day) |
| `dd_controls_enabled` | G6 DD 2% risk x0.5 and DD 4% halt | no reduction/halt; journal `dd_reduce_disabled_would_apply` / `dd_halt_disabled_would_halt` |
| `ruin_floor_enabled` | T-057 $90 ruin floor (gate G12) | no halt; journal `ruin_floor_disabled_would_halt`, `TRADE_METRICS.ruin_would_halt` |
Shipped: `daily_loss_halt_enabled=false`, `dd_controls_enabled=false`, `ruin_floor_enabled=false`.

## $90 ruin floor removed (owner confirmed)
Risk initially vetoed removing the floor (it was briefly shipped enabled). The owner confirmed removal at 04:30 ICT on
2026-10-22 (21:30 UTC on 2026-10-21) and Risk lifted the veto; `ruin_floor_enabled=false` is shipped.
With `ruin_floor_enabled=true` (tests only, temp config), equity < $90 -> G12 halt (owner-clearable, persists across
restart): no new entries, while monitoring, marks, stops, heartbeat and data processing continue.

Thresholds themselves ($1.00, 2%/4%, $90, risk_pct 0.5%) are unchanged in config.
If any of these flags is false and mode is not PAPER/REPLAY, the runtime refuses to start.
Flag=true runs reproduce the original T-057/T-058 behaviour (kept as tests).

## Controls KEPT (unchanged)
$0.50 per-trade cap (fixed dollars), risk_pct 0.5%, fixed 1.0% stop, notional $20-25.6 (SKIP below $20, never round up),
0.95% sizing buffer (sizing only), AGG_RISK_CAP 0.66, max 1 open position, max_leverage 1, ETHUSDT only (BTC infeasible),
G1 mode, G2 session window (01:00-22:55 entries, flat by 23:55 UTC), G3 data health/DATA BLOCKED, G5 reconciliation and
journal integrity, HTTP 451 terminal, G8/G8b/G9/G10/G11, edge_factor 0 by default, stress cost 0.40% RT + funding in P&L.

## Counterfactual record
Every closed trade writes `TRADE_METRICS`: trade_net, fees, funding, funding_modes, notional, side, dd_pct, day, day_net (UTC),
rolling_7d_net, consecutive_losses, equity, hwm, wallet, risk_mult, g4_would_close, g6_would_mult, ruin_would_halt, flags,
signal_status = UNVALIDATED_SIGNAL. Daily reports carry signal_status, flags and funding_modes (`actual` vs `assumed_replay`).
This is enough to recompute a "with halts" path offline.

## Risk Officer worst-case note (relayed, inferred, not measured)
- With G4 off, daily loss is bounded only by trades per day x per-trade loss: roughly ~$11/day inferred.
- Total loss before the sizing floor stops entries is roughly ~$22-23: entries stop near ~$78 equity, because
  0.5% x equity / 1.95% < $20 min notional below $78.
- Risk: "Without the floor, worst-case total loss ~ $22-23 because sizing stops entries at ~ $78 equity; price gaps can exceed this."
- The floor is removed, so the ~$78 sizing stop is the only equity-based limit on new entries.
- Gaps, slippage and outages can exceed the $0.50 per-trade cap (T-057 sec 4.3); none of these figures is guaranteed.

## Comparability
Results produced with these flags false are NOT comparable to runs under the prior limits (G4/G6 active, or the earlier
27 / 1.7% config). Label any such results accordingly. NOT A PROFIT FORECAST.
