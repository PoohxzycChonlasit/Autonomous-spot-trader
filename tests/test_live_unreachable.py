"""ADDED (Risk/Validator + steering): no live/testnet endpoints, signing, or network modules in paperbot/.
This file is outside paperbot/, so its own FORBIDDEN literal is excluded by construction."""
import os, re, unittest
import paperbot

ROOT = os.path.dirname(paperbot.__file__)
FORBIDDEN = ["api.binance.com", "api1.binance.com", "api2.binance.com", "api3.binance.com", "api4.binance.com",
             "api-gcp.binance.com", "testnet.binance.vision", "stream.binance.com", "ws-api.binance.com", "wss://",
             "data-api.binance.vision", "data.binance.vision", "x-mbx-apikey", "signature=", "hmac",
             "mainnet", "http://", "https://"]
NET_IMPORT = re.compile(r"^\s*(import|from)\s+(socket|ssl|urllib|http|requests|aiohttp|websocket|websockets|"
                        r"ccxt|hmac|asyncio)\b", re.M)


def sources():
    for dp, _, fs in os.walk(ROOT):
        for f in fs:
            if f.endswith(".py"):
                p = os.path.join(dp, f)
                with open(p, encoding="utf-8") as fh:
                    yield p, fh.read()


class TestLiveUnreachable(unittest.TestCase):
    def test_live_unreachable(self):
        n = 0
        for p, s in sources():
            n += 1
            low = s.lower()
            for f in FORBIDDEN:
                self.assertNotIn(f, low, "%s contains %r" % (p, f))
            self.assertIsNone(NET_IMPORT.search(s), p)
        self.assertGreater(n, 10)

    def test_no_wall_clock_in_core(self):
        """Own modules use the injected clock only. paperbot/core/ copies are exempt (unmodified by mandate;
        they stamp time.time()/uuid only into their JSON halt/hold metadata, never into the SQLite log)."""
        pat = re.compile(r"time\.time|time\.monotonic|datetime\.now|datetime\.utcnow|^\s*import time|uuid", re.M)
        for p, s in sources():
            if os.sep + "core" + os.sep in p:
                continue
            self.assertIsNone(pat.search(s), p)
