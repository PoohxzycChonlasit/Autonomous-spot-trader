# Windows-only test skips (branch soak-windows)

Rule: a test may be skipped on Windows only if it exercises a Linux-only mechanism or needs a tool absent from the
git-archive kit (git). Verifier, guard, risk, limits and G-gate tests are NEVER skipped (enforced by
tests/test_windows_skips.py::test_S2_forbidden_categories_never_skipped). Each skip carries the marker
`WINDOWS_SKIP` in its reason. First Windows run (1a95194): skipped=3 = B1, F1, K5 (H2 ran: git was on PATH, so D2/H4 were not skipped and failed).
Any other Windows failure is a finding to report, not a reason to add a skip.

| test | condition | reason | coverage kept |
| --- | --- | --- | --- |
| tests/tools/test_win_boot.py::test_B1_linux_proc_boot_id | win32 | reads /proc/sys/kernel/random/boot_id (Linux-only) | B2-B4 (injected Windows path) + B5 (live Windows boot id, Windows-only) |
| tests/runtime/test_win_journal_fsync.py::test_F1_linux_keeps_dir_fsync | win32 | opens a directory with os.open, impossible on Windows | F2 (Windows: no dir fsync, file fsync + os.replace kept) |
| tests/runtime/test_win_datapaths.py::test_D2_only_two_lines_changed | git binary missing OR repo root has no .git (any OS; always true for the git-archive kit) | uses `git show fe45897:...` | D1/D3-D5 run; the 2-line config diff is verified on Linux and in the review |
| tests/tools/test_win_githead.py::test_H2_not_a_checkout_uses_commit_file | win32 and no git | needs a git binary to prove the non-checkout fallback | H1/H3 (git missing -> COMMIT file) |
| tests/tools/test_win_githead.py::test_H4_real_checkout_prefers_git | git binary missing OR repo root has no .git (any OS; always true for the git-archive kit) | needs git + a .git checkout; the kit is a git-archive | H1/H3 + H5/H6 (real subprocess, no .git -> COMMIT file / None; never skipped) |

Conditional skips without the marker (host data, not Windows-specific):
- tests/test_legacy_suites.py::test_63_legacy_tests_pass_on_copied_core skips only when a required input is missing;
  the reason names every missing path. Inputs: tests/legacy/T-040,T-041,T-043/*.py (in the repo) and the banned
  T-041 ledgers under ARTIFACTS = PAPERBOT_ARTIFACTS, else /workspace/autonomous-ai-trading-team/artifacts (POSIX) or
  <data root>\artifacts (Windows): T-041/virtual_ledger.py d5b4b008...1d365, T-041/virtual_ledger_r2.py
  afde06e0...889ec9 (sha-pinned; a mismatch FAILS). Kit v5 must place them in data\artifacts\T-041\ (they can't be
  in the repo: tests/test_banned_imports.py forbids them). With them present, #63 RUNS on Windows (not a skip).
  The previous Windows failure was an ImportError: the embeddable Python ignores PYTHONPATH and cwd (._pth); the
  suites now put the temp dir on sys.path explicitly.
- tests/test_kline_header.py::test_K5_real_usdm_file_in_runner_window (skipUnless /workspace/artifacts/T-065-cksum/ETHUSDT-15m-2026-09.zip exists):
  always skips on Windows (pre-existing; one of the three skips in the first Windows run).

Expected Windows result on the owner host (git on PATH, kit not a checkout, T-041 ledgers in data\artifacts\T-041):
exactly 5 skips = B1, F1, D2, H4, K5 (kline_header). H2 additionally skips only if git is NOT on PATH (6).
Any other skip, failure or error = STOP.

Not skipped, changed to be portable: tests/tools/test_soak_guard.py spawns `sys.executable -c 0` instead of `true`.
