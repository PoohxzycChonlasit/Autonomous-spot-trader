#!/bin/sh
# T-041 runner. pytest is not installed and network is forbidden -> stdlib unittest (verbose).
export PYTHONDONTWRITEBYTECODE=1
H=$(cd "$(dirname "$0")" && pwd); A="$H/.."
echo "== integrity of read-only inputs (T-037..T-040 SHA256SUMS) =="
for t in T-037 T-038 T-039 T-040; do (cd "$A/$t" && [ -f SHA256SUMS ] && sha256sum -c SHA256SUMS 2>&1 | sed "s|^|$t/|"); done
echo; echo "== RUN 1: test_repro.py vs T-040 lifecycle_v3 (expected FAIL) =="
(cd "$H" && LIFECYCLE_MODULE=lifecycle_v3 PYTHONPATH="$A/T-040" python3 -m unittest -v test_repro 2>&1)
echo; echo "== RUN 2: test_repro.py vs T-041 lifecycle_v4 (expected PASS) =="
(cd "$H" && LIFECYCLE_MODULE=lifecycle_v4 PYTHONPATH="$H" python3 -m unittest -v test_repro 2>&1)
echo; echo "== RUN 3: test_t041.py (ledger + v4 idempotency) =="
(cd "$H" && python3 -m unittest -v test_t041 2>&1)
S=$(mktemp -d); cp "$A/T-040/test_t040.py" "$A/T-040/test_repro.py" "$A/T-039/test_t039.py" "$H/lifecycle_v4.py" "$S/"
sed -i 's/lifecycle_v3/lifecycle_v4/g' "$S/test_t040.py" "$S/test_repro.py"; sed -i 's/lifecycle_v2/lifecycle_v4/g' "$S/test_t039.py"
echo; echo "== RUN 4: T-040 test_t040 + test_repro against v4 (copies in $S, originals untouched) =="
(cd "$S" && LIFECYCLE_MODULE=lifecycle_v4 python3 -m unittest -v test_t040 test_repro 2>&1)
echo; echo "== RUN 5: T-039 test_t039 against v4 (test_E errors by design, same as on v3) =="
(cd "$S" && python3 -m unittest -v test_t039 2>&1)
echo; echo "== RUN 6: baseline T-039 test_t039 against v3 for comparison =="
cp "$A/T-039/test_t039.py" "$S/b39.py"; sed -i 's/lifecycle_v2/lifecycle_v3/g' "$S/b39.py"
(cd "$S" && PYTHONPATH="$A/T-040" python3 -m unittest b39.T039.test_E_exhausted_goes_unknown_hold_and_escalates 2>&1 | tail -3)
rm -rf "$S"
