"""paperbot: M-PAPER-001 paper-only vertical slice (REPLAY/PAPER). Stdlib + sqlite3 only.
No network code, no keys, no live/testnet paths. Importing paperbot installs an import ban for the
superseded ledgers (T-041 virtual_ledger r1/r2) and futures research modules."""
import importlib.abc, sys

BANNED_MODULES = ("virtual_ledger", "virtual_ledger_r2", "paperbot.core.virtual_ledger",
                  "paperbot.core.virtual_ledger_r2", "research.futures_sim", "futures_sim")


class BannedImport(ImportError):
    pass


class _BanFinder(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        for b in BANNED_MODULES:
            if fullname == b or fullname.startswith(b + "."):
                raise BannedImport("module %r is banned in paperbot (superseded/unsafe)" % fullname)
        return None


if not any(isinstance(f, _BanFinder) for f in sys.meta_path):
    sys.meta_path.insert(0, _BanFinder())
for _b in BANNED_MODULES:
    sys.modules.pop(_b, None)
