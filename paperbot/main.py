"""CLI: python -m paperbot --mode REPLAY --db run.sqlite --state-dir run/ [--data f.csv | --synthetic-seed N]
REPLAY/PAPER only. Default: strategy trading disabled (no signal). --signal NOT_A_STRATEGY enables the
test signal. Synthetic data by default; no network."""
import argparse, json, sys
from .clock import ManualClock
from .data import load_csv, synthetic_bars
from .engine import Engine, run_replay
from .perf import report
from .strategy import load_strategy


def main(argv=None):
    ap = argparse.ArgumentParser(prog="paperbot")
    ap.add_argument("--mode", required=True)
    ap.add_argument("--db", required=True)
    ap.add_argument("--state-dir", required=True)
    ap.add_argument("--data")
    ap.add_argument("--synthetic-seed", type=int, default=7)
    ap.add_argument("--bars", type=int, default=500)
    ap.add_argument("--signal")
    ap.add_argument("--interval", type=int, default=60)
    a = ap.parse_args(argv)
    if a.mode != "REPLAY":
        print("only REPLAY is runnable from the CLI in M-PAPER-001", file=sys.stderr)
        return 2
    bars = load_csv(a.data) if a.data else synthetic_bars(a.synthetic_seed, a.bars, interval=a.interval)
    sig = load_strategy(a.signal, a.mode) if a.signal else None
    clock = ManualClock()
    e = Engine(a.mode, a.db, a.state_dir, clock, signal=sig, interval=a.interval)
    run_replay(e, bars, clock)
    print(json.dumps(report(e.db), indent=1, sort_keys=True, default=str))
    e.close()
    return 0
