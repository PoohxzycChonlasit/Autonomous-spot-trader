# paperbot — M-PAPER-001 paper-only vertical slice (task T-045)

ENGINEERING TEST ONLY. No strategy exists. Nothing here is strategy or performance evidence.
Modes: REPLAY and PAPER only. TESTNET raises (not implemented); LIVE has no code path. No network code,
no keys, no signed requests, no exchange endpoints (enforced by `tests/test_live_unreachable.py`).
Runtime: Python stdlib + sqlite3. Target 3.12; tested only on 3.13.5 (box). Windows/3.12 is still UNKNOWN.
Data: synthetic (seeded) or a user CSV (`ts,open,high,low,close,volume`). No Binance data is pulled.

## Pipeline
bar -> `validate` (fail closed: stale > 2x interval, future/incomplete bar, duplicate ts, out-of-order,
missing bar, bad OHLC, misaligned -> persisted halt) -> `signal_test.NotAStrategySignal` (label
NOT_A_STRATEGY, REPLAY/PAPER only; strategy trading is OFF by default) -> `risk.approve` (r3 bounds unchanged:
notional 20 to 27.00 cap constant, stop 1.0-1.7% [paperbot r3 constants; futures/risk_config.json now max_notional_usd 25.6, stop 1.0%], 1 position, aggregate 0.66, net per-position loss 0.50 ->
halt, qty rounded down, sizing fees 0.60% + 0.2% slippage ASSUMED; limit set sha256-checksummed and compared
with r3 constants at startup) -> `lifecycle_v4.OrderManager` (deterministic cid, per-intent lock) on
`SimExchange` -> `virtual_ledger_r3` -> SQLite log (`decisions`, `intents`, `fills`, `halts`, `anomalies`,
`perf`, `meta`) -> restart recovery (journal reconcile; an unresolved order -> UNKNOWN_HOLD + halt).

- Timing: a signal on bar t's close executes at bar t+1's open; stops are checked intrabar.
- Intent dedupe on `intent_id` (SQLite PRIMARY KEY), because the venue accepts a reused cid after a fill (T-044).
- Anomaly `SELL_WORSE_THAN_STOP_PLUS_SLIPPAGE` when a sell fill < stop x (1 - 0.2%) (audit 159).
- Clock is injected (`clock.ManualClock`). REPLAY sets it to each bar's close.
- Halts are cleared only with a matching, unused, newer Risk approval (v3/v4 provenance). Ledger RISK_BREACH halts cannot be cleared.

## Layout
`paperbot/core/` holds byte copies, hash-checked: lifecycle_v3.py (T-040, d8c143d3...), lifecycle_v4.py
(T-041, df1cab8b...), virtual_ledger_r3.py (T-043, 4e7ad168...). Importing `paperbot` bans
`virtual_ledger` (r1), `virtual_ledger_r2` and futures research modules.
Other modules: config, clock, data, validate, signal_test, strategy, risk, sim_broker, journal, engine, perf, main.

## Run
    python3 -m unittest discover -s tests -t . -v
    python3 -m paperbot --mode REPLAY --db run.sqlite --state-dir run/ --synthetic-seed 7 --bars 500 --signal NOT_A_STRATEGY

## Tests: pre-registered (report §4) vs additions
| # | Pre-registered test | Implemented as |
|---|---|---|
| 1 | 63 existing T-040/T-041/T-043 tests on copied core | `test_legacy_suites.test_63_legacy_tests_pass_on_copied_core` (+ `test_hashes.*`) |
| 2 | filled, then same intent resubmitted: no send | `test_engine.test_filled_then_same_intent_resubmit_no_send` |
| 3 | multi-exit cumulative loss halt | `test_engine.test_multi_exit_cumulative_loss` |
| 4 | sell worse than stop+slip logs anomaly | `test_engine.test_sell_worse_than_stop_plus_slip_logs_anomaly` |
| 5 | stale data fail-closed; gap/bad OHLC rejected | `test_data_validation.test_stale_data_fail_closed`, `test_gap_or_bad_ohlc_rejected` |
| 6 | crash recovery | `test_engine.test_crash_recovery` |
| 7 | NOT_A_STRATEGY mode guard, no PnL claims | `test_signal_strategy.test_not_a_strategy_mode_guard` |
| 8 | risk limits | `test_risk.test_risk_limits` |
| 9 | no network | `test_replay.test_no_network` |
| 10 | baselines pre-registered | `test_replay.test_baselines_preregistered` |
| 11 | banned imports | `test_banned_imports.*` |
| 12 | deterministic DB hash | `test_replay.test_deterministic_db_hash` |

Additions (requested by Risk, the Validator and the parent; not pre-registered):
`test_engine.test_unauthorized_halt_clear_fails`, `test_risk.test_risk_config_checksum_fail_closed`,
`test_live_unreachable.test_live_unreachable`, `test_live_unreachable.test_no_wall_clock_in_core`,
`test_replay.test_no_lookahead`, data ordering checks (`test_data_validation.test_duplicate_timestamp`,
`test_out_of_order`, `test_future_incomplete_bar`, `test_misaligned`, `test_clean_series_ok`,
`test_synthetic_deterministic`, `test_engine.test_engine_fails_closed_on_bad_data`), timestamp-recorded
determinism (inside #12), `test_replay.test_multi_seed_random_entry_baseline` (1000 seeds),
`test_replay.test_unattended_full_replay`, `test_replay.test_cli_replay_subprocess`,
`test_engine.test_restart_mid_replay_matches_single_run`, `test_engine.test_modes_refused`, and
#16 `test_signal_strategy.test_strategy_disabled_by_default`.

## Deviations from the report's design
- SQLite runs with journal_mode=DELETE, not WAL, so the closed DB file is byte-deterministic (#12).
- Lifecycle and ledger state stay in the copied modules' own JSON files (orders.json, ledger.json).
  The SQLite log is the decision/performance record. The copies still call time.time()/uuid for halt and hold
  metadata in those JSON files (they are unmodified by mandate). No wall-clock value reaches SQLite.
- #1: T-041's legacy suites import the banned r1/r2 ledgers. The harness copies them from the artifacts dir
  into a temp dir for that subprocess only. They are never in paperbot/ and stay banned there.
- `Engine._halt` calls v4's private `OrderManager._halt` so that halts persist with v4's approval provenance.

## G-07 runtime (`paperbot/runtime/`, T-058 design v4)
Standalone event-driven paper/replay runtime, ETHUSDT default (BTC INFEASIBLE, G8). No sessions, no loss-count shutdown:
MONITOR (marks, stops, journal, heartbeat) always runs; ORDER_PERMISSION = AND of G1-G11 + G8b blocks new entries only.
- `journal.py`: SQLite hash chain (seq +1, deterministic event_id, prev_hash/hash), state only by fold, atomic snapshot;
  seq gap / hash break / replay != snapshot -> G5 HALT on start. Halts and approvals live in this chain (no separate store).
- Locked configs (sha256-checked, mismatch refuses start): `futures/risk_config.json`, `runtime_config.json`
  (risk_pct 0.5%, daily $1.00, DD 2%/4%, health thresholds), `strategy_T055_v3.json` (G2 01:00-22:55, flat 23:55 UTC).
- `clear_halt(approval_id)` needs a record in `<state_dir>/approvals.json` (approver, reason, halt_id); writes APPROVAL
  (approver, ts_utc, reason, halt_id) into the chain. DD-4% halt: owner only. Daily halt: expires at 00:00 UTC only. HTTP 451: terminal.
- `validation.py` runs on every loaded day: duplicate rows dropped; dup ratio > 1% -> DATA BLOCKED (G3 closed that day).
- `LiveSource` and LIVE/TESTNET modes raise `ModeRefused`. edge_factor 0 by default -> every entry SKIPs.
- Costs: fills, P&L and G4 charge the STRESS round trip (`futures/risk_config.json` stress_rt_pct 0.40% = 0.20%/side)
  plus funding. Base 0.20% RT is journaled per fill (`base_cost_info`) and in the daily report (`cost_base_020_info`)
  as information only. The 0.95% buffer is sizing only, never charged. Funding: actual prints via `on_funding(rate)`
  (rate>0: LONG pays, SHORT receives); in replay without data, an ASSUMED 0.01%/8h x notional at each 00/08/16 UTC
  funding time crossed while open, charged as PAID for both sides (conservative), journaled `mode=assumed_replay`.
- Funding source (shipped): `actual_vision` = T-061 ETHUSDT fundingRate (2021-12..2026-09, 5,295 rows, Validator PASS),
  read-only from `/workspace/artifacts/T-061/raw` via `paperbot/runtime/funding_vision.py` (SHA256SUMS digest + every zip
  verified; calc_time floored to 8h; rows >= 2026-10-01 never used; not copied into the repo). A funding time without data
  -> `assumed_replay` fallback with `fallback=true` (or `funding_fallback=stop` -> G5 halt); never interpolated.
  Daily reports show `funding_actual_vision` and `funding_assumed_replay` / `realized_net_assumed_replay` side by side,
  labelled SIDE_BY_SIDE_NOT_COMPARABLE_AS_EDGE_EVIDENCE.
- Gaps: missed funding times are charged once on their own UTC day; charged at the pre-gap mark they carry
  `mark_source=last_known`. If a gap skipped 23:55 UTC with a position open, the first bar after it closes the position
  at that bar's open plus stress cost (`late_flat`). Silence alone (no bar) past 23:55 flattens at the last-known mark:
  reason `late_flat_stale_mark`, `exit_source=last_known_mark`, `price_estimated=true`. Such trades are excluded from
  main stats/expectancy in `Runtime.summary()` (reported separately: count, P&L) and set run status `DATA_DEGRADED`
  (journal `RUN_STATUS`, summary, daily report `stale_mark_trades` / `stale_mark_net` / `run_status`).
- Limits: one source of truth `futures/risk_config.json` (notional, fixed stop min==max, $0.50 cap, buffer, leverage);
  start also requires `paperbot.risk.verify_risk_config()`; aggregate risk uses r3 `AGG_RISK_CAP` (0.66).
Tests: `tests/runtime/test_runtime.py` (scenarios 1-15 + invariants), `tests/runtime/test_costs_limits.py`.
Scenario 6b uses real id structure and empty bars from 2022-09-06; prices synthetic.
Owner decision 2026-10-22: G4/G6 and the $90 ruin floor (G12) disabled by locked flags in PAPER/REPLAY only (floor removal
confirmed by the owner 04:30 ICT; sizing stops entries at ~$78 equity, worst case ~$22-23, gaps can exceed); see
`docs/ADDENDUM_owner_decision_2026-10-22.md`. Per-trade `TRADE_METRICS` carry the counterfactual fields.
History note: commit b6041f9 on its own fails the runtime tests (runtime.py lands in 715246d); history not rewritten. Time-compressed replay is NOT evidence of 24h uptime.

## Soak tooling (REPLAY only, not launched)
- `tools/soak_replay.py`: sole wall-clock reader; 1x pacing of a ManualClock; SocketGuard (0 network); refuses start
  without `--confirm-no-heavy-jobs`, if `/workspace/.heavy_jobs.lock` exists, on a tty, non-empty state dir, or data
  >= 2026-10. Writes START.json (pid, boot id, isatty, git HEAD, manifest, plan sha256) / END.json; plan sha also in
  the journal START `run_meta`. Soak config is the committed `tools/soak_runtime_config.json` (= runtime_config + `unknown_order_terminal=true`), pinned in SHA256SUMS; runner refuses on drift, START.json records pinned + used sha, verifier FAILs on mismatch.
- `tools/soak_heartbeat.py`: hash-chained 60 s heartbeat (pid, boot id, UTC+ICT, min equity + ts).
- `tools/soak_verify.py RUN_DIR`: offline verdict. PASS statement is only "runtime ran replay 24h wall-clock once on
  this machine"; labels ENGINEERING_TEST / UNVALIDATED_SIGNAL, edge factor 1. No 24/7 live-feed claim.
