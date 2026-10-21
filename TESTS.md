# TESTS.md: results

Run at 2026-10-22 01:05 ICT (UTC+7) on box, Python 3.13.5, code at commit 919e5d7. Command: `python3 -W ignore -m unittest discover -s tests -t . -v`. Exit code: 0.

Summary: 41 unittest methods, all OK (34 previous + 7 T-047 kline unit tests in tests/test_kline_units.py). #1 runs the 63 legacy tests in subprocesses: T-040 11, T-041 45, T-043 7. All pass on the copied core.

Pre-registered: #1-#12 (see README table). Everything else is an addition.

Baseline output is a machinery check (ENGINEERING_TEST_NOT_STRATEGY_EVIDENCE). NOT_A_STRATEGY results are not performance.

```
test_banned_even_if_on_path (tests.test_banned_imports.TestBannedImports.test_banned_even_if_on_path) ... ok
test_r3_importable_and_no_banned_files (tests.test_banned_imports.TestBannedImports.test_r3_importable_and_no_banned_files) ... ok
test_clean_series_ok (tests.test_data_validation.TestValidation.test_clean_series_ok) ... ok
test_duplicate_timestamp (tests.test_data_validation.TestValidation.test_duplicate_timestamp) ... ok
test_future_incomplete_bar (tests.test_data_validation.TestValidation.test_future_incomplete_bar) ... ok
test_gap_or_bad_ohlc_rejected (tests.test_data_validation.TestValidation.test_gap_or_bad_ohlc_rejected) ... ok
test_misaligned (tests.test_data_validation.TestValidation.test_misaligned) ... ok
test_out_of_order (tests.test_data_validation.TestValidation.test_out_of_order) ... ok
test_stale_data_fail_closed (tests.test_data_validation.TestValidation.test_stale_data_fail_closed) ... ok
test_synthetic_deterministic (tests.test_data_validation.TestValidation.test_synthetic_deterministic) ... ok
test_crash_recovery (tests.test_engine.TestEngine.test_crash_recovery) ... ok
test_engine_fails_closed_on_bad_data (tests.test_engine.TestEngine.test_engine_fails_closed_on_bad_data) ... ok
test_filled_then_same_intent_resubmit_no_send (tests.test_engine.TestEngine.test_filled_then_same_intent_resubmit_no_send) ... ok
test_modes_refused (tests.test_engine.TestEngine.test_modes_refused) ... ok
test_multi_exit_cumulative_loss (tests.test_engine.TestEngine.test_multi_exit_cumulative_loss) ... ok
test_restart_mid_replay_matches_single_run (tests.test_engine.TestEngine.test_restart_mid_replay_matches_single_run) ... ok
test_sell_worse_than_stop_plus_slip_logs_anomaly (tests.test_engine.TestEngine.test_sell_worse_than_stop_plus_slip_logs_anomaly) ... ok
test_unauthorized_halt_clear_fails (tests.test_engine.TestEngine.test_unauthorized_halt_clear_fails) ... ok
test_core_hashes (tests.test_hashes.TestHashes.test_core_hashes) ... ok
test_no_other_core_modules (tests.test_hashes.TestHashes.test_no_other_core_modules) ... ok
test_a2_millisecond_file_unchanged (tests.test_kline_units.TestKlineUnits.test_a2_millisecond_file_unchanged) ... ok
test_a_microsecond_file_converts_to_ms (tests.test_kline_units.TestKlineUnits.test_a_microsecond_file_converts_to_ms) ... ok
test_b_month_boundary_contiguous (tests.test_kline_units.TestKlineUnits.test_b_month_boundary_contiguous) ... ok
test_c_unknown_units_fail_closed (tests.test_kline_units.TestKlineUnits.test_c_unknown_units_fail_closed) ... ok
test_d_mixed_units_in_file_fail_closed (tests.test_kline_units.TestKlineUnits.test_d_mixed_units_in_file_fail_closed) ... ok
test_e_gap_and_order_still_fail_after_conversion (tests.test_kline_units.TestKlineUnits.test_e_gap_and_order_still_fail_after_conversion) ... ok
test_f_close_time_unit_consistent (tests.test_kline_units.TestKlineUnits.test_f_close_time_unit_consistent) ... ok
test_63_legacy_tests_pass_on_copied_core (tests.test_legacy_suites.TestLegacySuites.test_63_legacy_tests_pass_on_copied_core) ... ok
test_live_unreachable (tests.test_live_unreachable.TestLiveUnreachable.test_live_unreachable) ... ok
test_no_wall_clock_in_core (tests.test_live_unreachable.TestLiveUnreachable.test_no_wall_clock_in_core)
Own modules use the injected clock only. paperbot/core/ copies are exempt (unmodified by mandate; ... ok
test_baselines_preregistered (tests.test_replay.TestReplay.test_baselines_preregistered) ... ok
test_cli_replay_subprocess (tests.test_replay.TestReplay.test_cli_replay_subprocess) ... ok
test_deterministic_db_hash (tests.test_replay.TestReplay.test_deterministic_db_hash) ... ok
test_multi_seed_random_entry_baseline (tests.test_replay.TestReplay.test_multi_seed_random_entry_baseline) ... 
[ENGINEERING_TEST_NOT_STRATEGY_EVIDENCE] random-entry 1000 seeds p05/p50/p95 = -0.2172/-0.1626/-0.1091; NOT_A_STRATEGY percentile = 17.3 (machinery check only)
ok
test_no_lookahead (tests.test_replay.TestReplay.test_no_lookahead) ... ok
test_no_network (tests.test_replay.TestReplay.test_no_network) ... ok
test_unattended_full_replay (tests.test_replay.TestReplay.test_unattended_full_replay) ... ok
test_risk_config_checksum_fail_closed (tests.test_risk.TestRisk.test_risk_config_checksum_fail_closed) ... ok
test_risk_limits (tests.test_risk.TestRisk.test_risk_limits) ... ok
test_not_a_strategy_mode_guard (tests.test_signal_strategy.TestSignalStrategy.test_not_a_strategy_mode_guard) ... ok
test_strategy_disabled_by_default (tests.test_signal_strategy.TestSignalStrategy.test_strategy_disabled_by_default) ... ok

----------------------------------------------------------------------
Ran 41 tests in 3.647s

OK
```

Not tested: Windows 11, Python 3.12 (UNKNOWN until run there).

## G-07 runtime notes (2026-10-22)
- Suite: `python3 -W ignore -m unittest discover -s tests -t .` -> 162 tests OK (box, Python 3.13.5).
- Scenario 6b (`test_06b_stream_gap_real_2022_09_06`): real id structure and empty bars from 2022-09-06; prices synthetic.
- Commit b6041f9 alone fails the runtime tests (runtime.py added in 715246d); history intentionally not rewritten.
