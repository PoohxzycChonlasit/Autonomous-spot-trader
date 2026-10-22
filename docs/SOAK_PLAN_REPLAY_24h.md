# SOAK PLAN: >= 24h wall-clock unattended REPLAY soak (paperbot runtime @ 74bf7f2)

Status: PLAN ONLY. Nothing has been run. No daemon started. Launch needs explicit owner/CIO GO after the
prerequisites (sec 2) are committed and reviewed. Label on every output: **UNVALIDATED_SIGNAL**, **NOT A PROFIT FORECAST**.
Purpose: operational evidence (T-058 v4 sec 9 / Validator 9a.4): the runtime runs >= 24h unattended with contiguous
heartbeats. It is NOT strategy or performance evidence.

## 1. Scope and hard constraints
- Mode `REPLAY` only (`Runtime(mode="REPLAY")`); `LiveSource` never constructed; no network, no proxy, no fapi.
- Code under test: branch `soak-windows`, code at `3b9078f7b95f0685b1b405331e57e0bd6f3c5ef2` (loader header fix; the plan/SHA256SUMS commits follow it).
- Data: local, read-only, pre-2026-10 only.
  - Bars: `/workspace/artifacts/T-065-cksum/ETHUSDT-15m-2026-09.zip` (Binance Vision USD-M FUTURES klines, 2,880 rows + 1 header row,
    13-digit millisecond timestamps; header skipped by `paperbot/data.py`). sha256 `1dc572ea53979b37c55d950b2a8ad337eb3846cdcfd85864a609c70c526d934a`. The earlier file 88bb25ae (h6-nr7bo) is SPOT data and must not be used.
    (re-verified at launch). No 1m ETHUSDT bars exist locally; 15m is the finest full-day source. Interval = 900 s.
  - Funding: `funding_source=actual_vision` from `/workspace/artifacts/T-061` (SHA256SUMS sha `8c68f0c7...70b3`, loader-verified).
  - Any row with open_time >= 2026-10-01T00:00Z is rejected by the runner (assert) and by the funding loader cutoff.
- Shipped locked configs unchanged (G4/G6/floor flags false per owner addendum; limits from `futures/risk_config.json`).
- Signal: there is no validated strategy. To exercise fills/stops/funding/flat paths, the runner uses a deterministic
  placeholder signal (`soak_placeholder_v1`: LONG on the first fresh bar of each hour 01:00-22:00 UTC if flat, EXIT after
  4 bars) with `engineering_edge_factor=1.0`; every trade/report carries `signal_status=UNVALIDATED_SIGNAL` and
  `ENGINEERING_TEST`. Alternative (owner choice): edge_factor 0 (zero trades; pure uptime). Default in this plan: placeholder.

## 2. Prerequisites (separate, test-first commits; each reviewed before launch)
1. `tools/soak_replay.py` runner (outside `paperbot/`, the only place the wall clock is read):
   wall-paced clock (sec 3), loads bars via `read_klines`/`klines_to_bars`, calls `rt.on_bar` / `rt.on_silence`,
   writes the soak heartbeat (sec 4), never reads stdin.
2. Heartbeat hash chain: add `prev_sha256` and `sha256` (= sha256(prev_sha256 || canonical line)) to each
   `heartbeat.jsonl` line, plus `min_equity`, `min_equity_ts_utc`, `pid`, `boot_id`, `wall_ts_utc`, `wall_ts_ict`.
3. Min equity tracking: runtime keeps `min_equity` (mark-based total equity) and its UTC timestamp; journaled
   (`MIN_EQUITY` on each new low) and in heartbeat, daily report and `summary()`.
4. Terminal halts: HTTP 451 and any intent in state `UNKNOWN` => permanent halt (`clearable=never`), no retry, run
   status `HALTED`; runner records it and the soak verdict is FAIL/HALTED. (Today UNKNOWN only closes G11 and halts
   after `unknown_resolve_s`; for the soak runner it is made immediate-terminal via a soak-only locked config value
   `unknown_order_terminal=true`.)
5. `tools/soak_verify.py`: offline verifier producing `verdict.json` from the sealed artifacts (sec 9).

## 3. Window and pacing (1x wall clock, not accelerated)
- Replay window: **2026-09-27T22:00:00Z -> 2026-09-29T02:00:00Z (28 h, 112 bars of 15m)**.
  - Why: latest complete data before 2026-10; fully inside T-061 funding coverage (last 2026-09-30T16:00Z) so every
    funding time is `actual_vision` (no fallback); crosses two UTC midnights (09-28 00:00 and 09-29 00:00 rolls)
    -> 2 daily reports; crosses 4 funding times (09-28 00:00/08:00/16:00, 09-29 00:00); includes two
    23:55 force-flats (09-27 and 09-28) and entry-window edges (01:00, 22:55); first 2 h (22:00-00:00) are warm-up.
  - 28 h > 24 h gives 4 h margin for start-up/shutdown while still producing >= 24 h of steady wall time.
- Pacing: `replay_t = window_start + (wall_monotonic_now - wall_monotonic_start)`; a bar is delivered when
  `replay_t >= open_time + 900`; `ManualClock` is set to `replay_t` (integer s). Drift check each loop: |replay_t - expected| <= 2 s.
- Loop: every 1.0 s wall: deliver due bars, else `rt.on_silence()` (heartbeat cadence handled by sec 4). 15m bars mean
  silence between bars is normal: health thresholds (2x/10x interval) are not hit unless the runner stalls.

## 4. Heartbeat
- File `runtime/heartbeat.jsonl` (runtime) is bar/clock driven; the soak adds `soak/heartbeat.jsonl` written by the runner
  every **60 s wall** (fixed). Line fields: `seq`, `wall_ts_utc`, `wall_ts_ict`, `replay_ts_utc`, `pid`, `boot_id`
  (`/proc/sys/kernel/random/boot_id`), `monitor`, `closed_gates`, `equity`, `min_equity`, `min_equity_ts_utc`,
  `open_positions`, `halts`, `run_status`, `journal_seq`, `journal_tail_hash`, `rss_mb`, `disk_free_gb`,
  `prev_sha256`, `sha256`. Appended + flushed + fsync per line.
- Max allowed interval between consecutive lines: **120 s** (= 2 x 60 s, design sec 9).
- Gap counter: for consecutive lines i-1, i: `missed_i = max(0, round((wall_i - wall_{i-1}) / 60) - 1)`; a gap is any
  interval > 120 s. `gap_count` = number of such intervals; `missed_heartbeats` = sum of missed_i; `max_interval_s` reported.
  Computed by `soak_verify.py` from the file (not self-reported).

## 5. Launch (only after GO)
- cwd: `/workspace/paperbot-repo`; state dir: `/workspace/soak/run_<UTCSTAMP>/` (outside repo).
- Command (detached, no tty, no stdin):
  `setsid nohup python3 -W ignore tools/soak_replay.py --state /workspace/soak/run_<STAMP> --window-start 2026-09-27T22:00:00Z --hours 28 --bars /workspace/artifacts/T-065-cksum/ETHUSDT-15m-2026-09.zip < /dev/null > /workspace/soak/run_<STAMP>/stdout.log 2> /workspace/soak/run_<STAMP>/stderr.log &`
- Limits: `ulimit -v 2097152` (2 GiB), `nice -n 10`; abort if disk free < 5 GiB or state dir > 1 GiB
  (expected: journal ~10-20 MB, heartbeats ~1,700 lines ~1.5 MB).
- At start the runner writes `soak/START.json` once: pid, ppid, boot_id, wall start UTC+ICT, argv, `isatty(0/1/2)`
  (must be false), git HEAD + `git status --porcelain` (must be empty), sha256 of all code/config files (manifest_before).

## 6. Zero-human-intervention evidence
- stdin is `/dev/null`, no tty (START.json `isatty` all false); runner never reads input.
- Single process: START.json written exactly once; every heartbeat line has the same `pid` and `boot_id`.
- No restarts: journal contains exactly one `START` event and one `restart_complete`; runtime `stop_rearmed` count 0.
- No edits: `manifest_before` == `manifest_after` (sha256 of `paperbot/**`, `futures/**`, `tools/**`, configs, bars zip,
  T-061 SHA256SUMS); git HEAD unchanged; `git status --porcelain` empty at end.
- No approvals used: journal has 0 `APPROVAL` events; `approvals.json` absent.
- Box/host restart (boot_id change, pid change, or heartbeat gap) => **FAIL**; `restart_count` = number of distinct
  (boot_id, pid) pairs - 1, reported. No automatic relaunch.

## 7. Stop / abort criteria (runner exits non-zero, writes END.json)
- Normal stop: replay_t reaches window end (28 h wall).
- Abort (FAIL): HTTP 451 or UNKNOWN order (permanent halt, run_status HALTED, no retry); journal verify failure
  (seq gap / hash break / replay != snapshot); config/code sha change detected mid-run (checked every 10 min);
  disk/memory limit; unhandled exception; data row >= 2026-10; clock drift > 5 s.
- Other halts (G5 reconcile etc.) do NOT stop the process: monitoring continues; they are counted.

## 8. Pass / fail criteria
PASS requires all of:
1. Wall duration (END - START) >= 24 h 00 m; real start/end recorded in UTC and ICT.
2. Heartbeat: contiguous `seq`, hash chain verifies end-to-end, `max_interval_s` <= 120, `gap_count` = 0, `missed_heartbeats` = 0.
3. `restart_count` = 0; single pid/boot_id; manifest_before == manifest_after; 0 APPROVAL events.
4. Journal `verify()` ok and replay == snapshot at end; 0 reconcile mismatches (no G5 halts of any reason).
5. 0 HTTP 451, 0 UNKNOWN intents, 0 terminal halts; run_status != HALTED.
6. `DATA_DEGRADED` count (stale-mark trades) = 0 expected; > 0 => FAIL-conditional (reported, needs Validator ruling).
7. 0 unhandled exceptions (stderr empty except banner); 0 entries outside 01:00-22:55 UTC; flat at every 23:55.
8. All funding events `mode=actual_vision` (0 fallbacks expected for this window); no data >= 2026-10 used.
Reported (not pass/fail): trades, main net/expectancy, stale-mark trades, min_equity + timestamp, max DD, counterfactual
G4/G6 flags, RSS peak, disk used. Every number labelled UNVALIDATED_SIGNAL / NOT A PROFIT FORECAST.

## 9. Artifacts and sealing
- Run dir `/workspace/soak/run_<STAMP>/` -> sealed copy to a NEW folder `/workspace/artifacts/T-062-soak/run_<STAMP>/`
  (new folder only; existing artifacts untouched). Contents: START.json, END.json, soak/heartbeat.jsonl,
  runtime/heartbeat.jsonl, health.json, journal.sqlite + snapshot, summary.json (incl. min_equity), daily reports,
  stdout.log, stderr.log, manifest_before.txt, manifest_after.txt, verdict.json (from soak_verify.py).
- `SHA256SUMS` over every file in the folder, then `sha256sum SHA256SUMS` recorded in the report; folder made read-only (chmod a-w).
- Validator reviews the sealed folder; the 24/7 claim stands only after that review.

## 10. Risks / notes
- 15m bars: fewer events than 1m; health thresholds scale with interval (stale 30 min, dead 150 min).
- Placeholder signal means trades are engineering tests only; with flags off, losses are not halted (sizing stops ~$78).
- Wall clock is used only by the runner (paperbot/ remains clock-injected; `test_no_wall_clock_in_core` keeps passing).

## 11. Additional conditions (Risk + Validator, 2026-10-22)
- Min equity: runtime tracks mark-based `min_equity` and `min_equity_ts_utc`; both appear in every soak heartbeat line,
  in `summary()` and in `verdict.json`.
- HTTP 451 or any order in state UNKNOWN => permanent halt (`clearable=never`), no retry; `run_status=HALTED`; soak verdict FAIL.
  Enabled for the soak by the locked runtime config value `unknown_order_terminal=true` passed as a soak config copy
  (sha recorded in START.json); default shipped value stays false.
- START record: the runner passes `run_meta` into the journal `START` event, including the sha256 of this plan file
  (`plan_sha256`), git HEAD, pid, boot_id and wall start (UTC + ICT). This plan file is listed in the repo SHA256SUMS.
- Launch gate (CIO: wait for Quant's heavy jobs): the runner refuses to start unless `--confirm-no-heavy-jobs` is given
  AND the lock file `/workspace/.heavy_jobs.lock` does not exist (path overridable with `--heavy-lock`). Refusal = exit 2,
  nothing written.
- `tools/soak_verify.py` has failing-first tests proving it detects: a missing heartbeat (interval > 120 s), a pid change,
  and a broken sha chain.
- Wording: on PASS the verdict statement is exactly "runtime ran replay 24h wall-clock once on this machine".
  The verdict also states that it does NOT claim 24/7 live-feed capability. No other capability claims.
