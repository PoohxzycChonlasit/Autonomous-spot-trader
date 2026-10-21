"""Strategy loading gate. Strategy trading is OFF by default. A real strategy loads only with a
Validator PASS verdict record; none are registered in M-PAPER-001. The NOT_A_STRATEGY test signal is
the only loadable signal and only in REPLAY/PAPER."""
from .config import require_sim_mode, STRATEGY_TRADING_ENABLED_DEFAULT
from .signal_test import NotAStrategySignal, LABEL

REGISTERED = {}   # name -> class; intentionally empty


class StrategyRefused(RuntimeError):
    pass


def has_validator_pass(name, verdicts):
    return any(v.get("strategy") == name and v.get("role") == "Validator" and v.get("verdict") == "PASS"
               for v in verdicts or ())


def load_strategy(name, mode, verdicts=(), enabled=STRATEGY_TRADING_ENABLED_DEFAULT):
    require_sim_mode(mode)
    if name == LABEL:
        return NotAStrategySignal(mode)
    if not enabled:
        raise StrategyRefused("strategy trading disabled")
    if not has_validator_pass(name, verdicts):
        raise StrategyRefused("no Validator verdict record for %r" % name)
    if name not in REGISTERED:
        raise StrategyRefused("strategy %r not registered" % name)
    return REGISTERED[name](mode)
