#!/bin/sh
export PYTHONDONTWRITEBYTECODE=1
H=$(cd "$(dirname "$0")" && pwd); A="$H/.."
echo "== integrity: T-037..T-040 and round-1 T-041 files =="
for t in T-037 T-038 T-039 T-040 T-041; do (cd "$A/$t" && sha256sum -c SHA256SUMS 2>&1 | sed "s|^|$t/|"); done
echo; echo "== RUN 1: R2Repro vs OLD virtual_ledger.py (expected FAIL) =="
(cd "$H" && LEDGER_MODULE=virtual_ledger python3 -m unittest -v test_t041_r2.R2Repro 2>&1)
echo; echo "== RUN 2: full test_t041_r2 vs virtual_ledger_r2 (R2Repro + L1-L13 + v4 V1-V6) =="
(cd "$H" && LEDGER_MODULE=virtual_ledger_r2 python3 -m unittest -v test_t041_r2 2>&1)
echo; echo "== RUN 3: round-1 v4 suites re-run (test_repro v4, test_t041 V4, T-040 tests vs v4) =="
(cd "$H" && LIFECYCLE_MODULE=lifecycle_v4 python3 -m unittest -v test_repro test_t041.V4 2>&1)
S=$(mktemp -d); cp "$A/T-040/test_t040.py" "$A/T-040/test_repro.py" "$H/lifecycle_v4.py" "$S/"; sed -i 's/lifecycle_v3/lifecycle_v4/g' "$S/test_t040.py" "$S/test_repro.py"
(cd "$S" && LIFECYCLE_MODULE=lifecycle_v4 python3 -m unittest test_t040 test_repro 2>&1 | tail -3); rm -rf "$S"
