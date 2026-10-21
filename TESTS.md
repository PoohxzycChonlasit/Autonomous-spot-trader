# TESTS.md: results

Run at 2026-10-22 00:51 ICT (UTC+7) on box, Python 3.13.5, code at commit 5efc284. Command: `python3 -W ignore -m unittest discover -s tests -t . -v`. Exit code: 0.

Summary: 34 unittest methods, all OK. #1 runs the 63 legacy tests in subprocesses: T-040 11, T-041 45, T-043 7. All pass on the copied core.

Pre-registered: #1-#12 (see README table). Everything else is an addition.

Baseline output is a machinery check (ENGINEERING_TEST_NOT_STRATEGY_EVIDENCE). NOT_A_STRATEGY results are not performance.

```
test_banned_even_if_on_path (test_banned_imports.TestBannedImports.test_banned_even_if_on_path) ... ok
test_r3_importable_and_no_banned_files (test_banned_imports.TestBannedImports.test_r3_importable_and_no_banned_files) ... ok
test_clean_series_ok (test_data_validation.TestValidation.test_clean_series_ok) ... ok
test_duplicate_timestamp (test_data_validation.TestValidation.test_duplicate_timestamp) ... ok
test_future_incomplete_bar (test_data_validation.TestValidation.test_future_incomplete_bar) ... ok
test_gap_or_bad_ohlc_rejected (test_data_validation.TestValidation.test_gap_or_bad_ohlc_rejected) ... ok
test_misaligned (test_data_validation.TestValidation.test_misaligned) ... ok
test_out_of_order (test_data_validation.TestValidation.test_out_of_order) ... ok
test_stale_data_fail_closed (test_data_validation.TestValidation.test_stale_data_fail_closed) ... ok
test_synthetic_deterministic (test_data_validation.TestValidation.test_synthetic_deterministic) ... ok
test_crash_recovery (test_engine.TestEngine.test_crash_recovery) ... ok
test_engine_fails_closed_on_bad_data (test_engine.TestEngine.test_engine_fails_closed_on_bad_data) ... ok
test_filled_then_same_intent_resubmit_no_send (test_engine.TestEngine.test_filled_then_same_intent_resubmit_no_send) ... ok
test_modes_refused (test_engine.TestEngine.test_modes_refused) ... ok
test_multi_exit_cumulative_loss (test_engine.TestEngine.test_multi_exit_cumulative_loss) ... ok
test_restart_mid_replay_matches_single_run (test_engine.TestEngine.test_restart_mid_replay_matches_single_run) ... ok
test_sell_worse_than_stop_plus_slip_logs_anomaly (test_engine.TestEngine.test_sell_worse_than_stop_plus_slip_logs_anomaly) ... ok
test_unauthorized_halt_clear_fails (test_engine.TestEngine.test_unauthorized_halt_clear_fails) ... ok
test_core_hashes (test_hashes.TestHashes.test_core_hashes) ... ok
test_no_other_core_modules (test_hashes.TestHashes.test_no_other_core_modules) ... ok
test_63_legacy_tests_pass_on_copied_core (test_legacy_suites.TestLegacySuites.test_63_legacy_tests_pass_on_copied_core) ... ok
test_live_unreachable (test_live_unreachable.TestLiveUnreachable.test_live_unreachable) ... ok
test_no_wall_clock_in_core (test_live_unreachable.TestLiveUnreachable.test_no_wall_clock_in_core)
Own modules use the injected clock only. paperbot/core/ copies are exempt (unmodified by mandate; ... ok
test_baselines_preregistered (test_replay.TestReplay.test_baselines_preregistered) ... ok
test_cli_replay_subprocess (test_replay.TestReplay.test_cli_replay_subprocess) ... ok
test_deterministic_db_hash (test_replay.TestReplay.test_deterministic_db_hash) ... ok
test_multi_seed_random_entry_baseline (test_replay.TestReplay.test_multi_seed_random_entry_baseline) ... 
[ENGINEERING_TEST_NOT_STRATEGY_EVIDENCE] random-entry 1000 seeds p05/p50/p95 = -0.2172/-0.1626/-0.1091; NOT_A_STRATEGY percentile = 17.3 (machinery check only)
ok
test_no_lookahead (test_replay.TestReplay.test_no_lookahead) ... ok
test_no_network (test_replay.TestReplay.test_no_network) ... ok
test_unattended_full_replay (test_replay.TestReplay.test_unattended_full_replay) ... ok
test_risk_config_checksum_fail_closed (test_risk.TestRisk.test_risk_config_checksum_fail_closed) ... ok
test_risk_limits (test_risk.TestRisk.test_risk_limits) ... ok
test_not_a_strategy_mode_guard (test_signal_strategy.TestSignalStrategy.test_not_a_strategy_mode_guard) ... ok
test_strategy_disabled_by_default (test_signal_strategy.TestSignalStrategy.test_strategy_disabled_by_default) ... ok

----------------------------------------------------------------------
Ran 34 tests in 4.031s

OK
```

Not tested: Windows 11, Python 3.12 (UNKNOWN until run there).
