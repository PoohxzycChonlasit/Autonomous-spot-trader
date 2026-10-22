"""START.json/END.json manifest keys are repo-relative POSIX paths ('/') on every OS. Simulates Windows separators
(os.sep='\\\\' and relpath returning backslashes) so the Linux run exercises the Windows code path."""
import os, unittest
from unittest import mock
import tools.soak_replay as m


class M(unittest.TestCase):
    def test_M1_manifest_keys_posix_under_windows_separators(self):
        real = os.path.relpath
        with mock.patch.object(m.os, "sep", "\\"), \
             mock.patch.object(m.os.path, "relpath", side_effect=lambda p, s: real(p, s).replace("/", "\\")):
            man = m.manifest()
        self.assertIn("paperbot/runtime/runtime.py", man)
        self.assertEqual([k for k in man if "\\" in k], [])

    def test_M2_linux_keys_unchanged(self):
        man = m.manifest()
        self.assertIn("paperbot/runtime/runtime.py", man)
        self.assertEqual([k for k in man if "\\" in k], [])


if __name__ == "__main__":
    unittest.main()
