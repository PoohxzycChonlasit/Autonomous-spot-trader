"""Pre-registered #1 (part): copied core modules are byte-identical to the approved artifacts."""
import hashlib, os, unittest
import paperbot.core as core

CORE = os.path.dirname(core.__file__)


class TestHashes(unittest.TestCase):
    def test_core_hashes(self):
        for name, sha in core.EXPECTED_SHA256.items():
            with open(os.path.join(CORE, name), "rb") as f:
                self.assertEqual(hashlib.sha256(f.read()).hexdigest(), sha, name)

    def test_no_other_core_modules(self):
        py = sorted(f for f in os.listdir(CORE) if f.endswith(".py"))
        self.assertEqual(py, ["__init__.py", "lifecycle_v3.py", "lifecycle_v4.py", "virtual_ledger_r3.py"])
