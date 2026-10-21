"""Simulated exchange + fill pricing. In-process only; nothing here can reach a network.
SimExchange extends lifecycle_v4.MockExchange and, like the real venue per T-044, ACCEPTS a reused
client order id once the earlier order is FILLED. paperbot therefore dedupes on intent_id itself."""
from decimal import Decimal as D, ROUND_DOWN, ROUND_UP
from .core import lifecycle_v4 as L4
from .core.virtual_ledger_r3 import SLIPPAGE

CENT = D("0.01")


class SimExchange(L4.MockExchange):
    def new_order(self, client_id, symbol, side, qty, price):
        o = self.by_client.get(client_id)
        if o is not None and o["status"] == "FILLED":
            del self.by_client[client_id]     # venue accepts a reused cid after fill (T-044)
        return super().new_order(client_id, symbol, side, qty, price)


def fill_price(side, ref, slip=SLIPPAGE):
    ref = D(str(ref))
    if side == "BUY":
        return (ref * (1 + slip)).quantize(CENT, rounding=ROUND_UP)
    return (ref * (1 - slip)).quantize(CENT, rounding=ROUND_DOWN)


def stop_plus_slippage_floor(stop, slip=SLIPPAGE):
    """Worst acceptable sell fill for a stop exit. A sell below this is an anomaly (audit 159)."""
    return (D(str(stop)) * (1 - slip)).quantize(CENT, rounding=ROUND_DOWN)
