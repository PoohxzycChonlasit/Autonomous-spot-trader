# Windows-only test skips (branch soak-windows)

Rule: a test may be skipped on Windows only if it exercises a Linux-only mechanism or needs a tool absent from the
git-archive kit (git). Verifier, guard, risk, limits and G-gate tests are NEVER skipped (enforced by
tests/test_windows_skips.py::test_S2_forbidden_categories_never_skipped). Each skip carries the marker
`WINDOWS_SKIP` in its reason. This list comes from static review on Linux; it has not been run on Windows yet.
Any other Windows failure is a finding to report, not a reason to add a skip.

| test | condition | reason | coverage kept |
| --- | --- | --- | --- |
| tests/tools/test_win_boot.py::test_B1_linux_proc_boot_id | win32 | reads /proc/sys/kernel/random/boot_id (Linux-only) | B2-B4 (injected Windows path) + B5 (live Windows boot id, Windows-only) |
| tests/runtime/test_win_journal_fsync.py::test_F1_linux_keeps_dir_fsync | win32 | opens a directory with os.open, impossible on Windows | F2 (Windows: no dir fsync, file fsync + os.replace kept) |
| tests/runtime/test_win_datapaths.py::test_D2_only_two_lines_changed | win32 and no git | uses `git show fe45897:...` | D1/D3-D5 run; the 2-line config diff is verified on Linux and in the review |
| tests/tools/test_win_githead.py::test_H2_not_a_checkout_uses_commit_file | win32 and no git | needs a git binary to prove the non-checkout fallback | H1/H3 (git missing -> COMMIT file) |
| tests/tools/test_win_githead.py::test_H4_real_checkout_prefers_git | win32 and no git | needs git + a .git checkout; the kit is a git-archive | H1/H3 |

Pre-existing conditional skip (not Windows-specific, no marker): tests/test_legacy_suites.py skips when the
legacy artifacts dir (PAPERBOT_ARTIFACTS, default /workspace/autonomous-ai-trading-team/artifacts) is absent; the
kit does not ship those artifacts, so it will skip on Windows.

Not skipped, changed to be portable: tests/tools/test_soak_guard.py spawns `sys.executable -c 0` instead of `true`.
