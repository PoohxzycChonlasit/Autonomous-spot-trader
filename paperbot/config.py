"""Modes. LIVE has no code path at all; TESTNET is not implemented in M-PAPER-001."""
from enum import Enum


class Mode(str, Enum):
    REPLAY = "REPLAY"
    PAPER = "PAPER"
    TESTNET = "TESTNET"
    LIVE_DISABLED = "LIVE_DISABLED"


SIM_MODES = frozenset({Mode.REPLAY, Mode.PAPER})
STRATEGY_TRADING_ENABLED_DEFAULT = False   # no strategy trades at startup


class ModeRefused(RuntimeError):
    pass


class TestnetNotImplemented(ModeRefused, NotImplementedError):
    pass


def require_sim_mode(mode):
    m = Mode(mode)
    if m is Mode.TESTNET:
        raise TestnetNotImplemented("TESTNET is not implemented in M-PAPER-001")
    if m not in SIM_MODES:
        raise ModeRefused("mode %s refused: only REPLAY/PAPER" % m.value)
    return m
