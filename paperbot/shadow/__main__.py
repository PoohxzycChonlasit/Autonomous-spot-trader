"""Launch the shadow runner on an already permitted source.

    python -m paperbot.shadow run --source offline-fake --events events.jsonl --state-dir DIR

Live sources exit 2 before any socket or journal is opened.
"""

import argparse
import json
import os
import sys

import time

from paperbot.clock import ManualClock
from research.qr004.synthetic_collector import Blocked

from .pace import WallClock, run_paced
from .permits import BLOCKER, LiveIngestionDisabled
from .session import JournalHalt, ShadowSession, ShadowStopped
from .transport import load_jsonl


def _repo_root():
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _print(payload):
    print(json.dumps(payload, sort_keys=True))


def run_command(args):
    try:
        from .permits import resolve_permit
        resolve_permit(args.source)
    except LiveIngestionDisabled as exc:
        _print({"status": "LIVE_INGESTION_DISABLED", "reason": str(exc)})
        return 2
    try:
        events = load_jsonl(args.events)
    except (Blocked, OSError, json.JSONDecodeError) as exc:
        _print({"status": "REFUSED", "reason": str(exc)})
        return 2
    last = 0
    for event in events:
        last = max(last, int(event.get("receipt_ts_ms", 0)) // 1000)
    clock = ManualClock(last)
    try:
        session = ShadowSession(
            args.state_dir, clock, args.source,
            seal_root=args.seal_root or os.path.join(_repo_root(), "research", "artifacts", "QR-003"),
        )
    except LiveIngestionDisabled as exc:
        _print({"status": "LIVE_INGESTION_DISABLED", "reason": str(exc)})
        return 2
    for event in events:
        session.ingest(event)
        if event.get("decision_te_ms") is not None and event.get("seal_ts_ms") is not None:
            session.feature_seal(event["decision_te_ms"], event["seal_ts_ms"])
    if args.window_start is not None and args.window_end is not None and args.decisions:
        decisions = [int(item) for item in args.decisions.split(",")]
        report = session.evaluate(decisions, int(args.window_start), int(args.window_end))
        _print(report)
    session.stop()
    payload = {"status": "STOPPED", "infrastructure": session.infrastructure()}
    session.close()
    _print(payload)
    return 0


def pace_command(args):
    try:
        from .permits import resolve_permit
        resolve_permit(args.source)
        events = load_jsonl(args.events)
    except (LiveIngestionDisabled, Blocked, OSError, json.JSONDecodeError, ValueError) as exc:
        _print({"status": "REFUSED", "reason": str(exc), "blocker": BLOCKER})
        return 2
    session = ShadowSession(
        args.state_dir, WallClock(), args.source,
        seal_root=args.seal_root or os.path.join(_repo_root(), "research", "artifacts", "QR-003"),
    )
    try:
        health = run_paced(
            session, events,
            heartbeat_s=float(args.heartbeat_s),
            now=time.time,
            sleep=time.sleep,
            max_runtime_s=float(args.max_runtime_s),
        )
    except (ValueError, ShadowStopped) as exc:
        if not session.state["stopped"]:
            session.stop()
        health = {"status": "REFUSED", "reason": str(exc)}
        session.close()
        _print(health)
        return 2
    session.close()
    _print({"status": "STOPPED", "infrastructure": health})
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Forward shadow paper. Live ingestion is disabled.")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run")
    run.add_argument("--source", required=True)
    run.add_argument("--events", required=True)
    run.add_argument("--state-dir", required=True)
    run.add_argument("--seal-root", default=None)
    run.add_argument("--decisions", default="")
    run.add_argument("--window-start", default=None)
    run.add_argument("--window-end", default=None)
    status = sub.add_parser("status")
    status.add_argument("--state-dir", required=True)
    status.add_argument("--source", default="offline-fake")
    pace = sub.add_parser("pace")
    pace.add_argument("--source", required=True)
    pace.add_argument("--events", required=True)
    pace.add_argument("--state-dir", required=True)
    pace.add_argument("--seal-root", default=None)
    pace.add_argument("--heartbeat-s", type=float, default=1.0)
    pace.add_argument("--max-runtime-s", type=float, default=2.0)
    args = parser.parse_args(argv)
    if args.command == "status":
        path = os.path.join(args.state_dir, "shadow_status.json")
        if not os.path.exists(path):
            _print({"status": "NO_STATUS", "live_ingestion": "DISABLED", "blocker": BLOCKER})
            return 2
        with open(path, encoding="utf-8") as handle:
            print(handle.read())
        return 0
    if args.command == "pace":
        return pace_command(args)
    try:
        return run_command(args)
    except (LiveIngestionDisabled, JournalHalt) as exc:
        _print({"status": "REFUSED", "reason": str(exc), "blocker": BLOCKER})
        return 2


if __name__ == "__main__":
    sys.exit(main())
