#!/bin/sh
export PYTHONDONTWRITEBYTECODE=1
H=$(cd "$(dirname "$0")" && pwd); A="$H/.."
integ() { for t in T-037 T-038 T-039 T-040 T-041; do for f in "$A/$t"/SHA256SUMS*; do (cd "$A/$t" && sha256sum -c "$(basename "$f")" 2>&1 | sed "s|^|$t/$(basename "$f"): |"); done; done; }
echo "== integrity BEFORE =="; integ
echo; echo "== RUN 1: test_t043 vs T-041 virtual_ledger_r2 (expected FAIL) =="
(cd "$H" && LEDGER_MODULE=virtual_ledger_r2 PYTHONPATH="$A/T-041" python3 -m unittest -v test_t043 2>&1)
echo; echo "== RUN 2: test_t043 vs virtual_ledger_r3 (expected PASS) =="
(cd "$H" && LEDGER_MODULE=virtual_ledger_r3 python3 -m unittest -v test_t043 2>&1)
S=$(mktemp -d); cp "$A/T-041/test_t041_r2.py" "$A/T-041/lifecycle_v4.py" "$A/T-041/test_repro.py" "$A/T-041/test_t041.py" "$A/T-041/virtual_ledger.py" "$H/virtual_ledger_r3.py" "$S/"
sed -i 's/"virtual_ledger_r2")/"virtual_ledger_r3")/' "$S/test_t041_r2.py"
echo; echo "== RUN 3: UNMODIFIED T-041 test_t041_r2.py vs r3 (temp copy; only import target rewritten) =="
diff "$A/T-041/test_t041_r2.py" "$S/test_t041_r2.py"
(cd "$S" && python3 -m unittest -v test_t041_r2 2>&1)
echo; echo "== RUN 4: v4 tests (T-041 test_repro + test_t041.V4) =="
(cd "$S" && LIFECYCLE_MODULE=lifecycle_v4 python3 -m unittest -v test_repro test_t041.V4 2>&1)
rm -rf "$S"
echo; echo "== integrity AFTER =="; integ
