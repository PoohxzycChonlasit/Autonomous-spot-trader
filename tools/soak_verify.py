"""Offline verdict for a REPLAY soak run dir (no network, no wall-clock dependence). Usage: soak_verify.py RUN_DIR
PASS statement is exactly STATEMENT; nothing about live feeds or edge is claimed (UNVALIDATED_SIGNAL, edge factor 1)."""
import json, os, sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
from paperbot.runtime.journal import ChainJournal                      # noqa: E402
from tools.soak_heartbeat import verify_chain                          # noqa: E402

STATEMENT = "runtime ran replay 24h wall-clock once on this machine"
HB_GAP_S = 120.0
LIM = {"notional": 25.6, "stop_pct": 0.01, "risk_usd": 0.50, "leverage": 1.0, "symbol": "ETHUSDT"}
EPS = 1e-9


WIN_BOOT_TOL_S = 120


def same_boot(a, b):
    """True iff both ids are known and denote the same boot. Windows ids ('win-boot:<epoch s>') are derived from
    now - uptime and may jitter by a few seconds: equal within WIN_BOOT_TOL_S. Others: exact match."""
    if a is None or b is None:
        return False
    if str(a).startswith("win-boot:") and str(b).startswith("win-boot:"):
        try:
            return abs(int(a.split(":", 1)[1]) - int(b.split(":", 1)[1])) <= WIN_BOOT_TOL_S
        except ValueError:
            return False
    return a == b


def check_limits(events, symbol):
    """events: [(kind, payload)] from the journal. Returns failure strings."""
    f, open_n = [], 0
    if symbol != LIM["symbol"]:
        f.append("symbol %s != ETHUSDT" % symbol)
    for kind, p in events:
        if kind != "FILL":
            continue
        if p.get("leg") == "close":
            open_n = max(0, open_n - 1); continue
        open_n += 1
        if open_n > 1:
            f.append("single position violated")
        try:
            n = float(p["notional"]); sp = float(p["stop_pct"]); risk = float(p["qty"]) * float(p["price"]) * sp
        except (KeyError, TypeError, ValueError) as e:
            f.append("entry FILL fields missing/invalid (%s): limits unverifiable" % e); continue
        if n > LIM["notional"] + EPS:
            f.append("notional %.4f > 25.6" % n)
        if abs(sp - LIM["stop_pct"]) > EPS:
            f.append("stop %.4f%% != 1.0%%" % (sp * 100))
        if risk > LIM["risk_usd"] + EPS:
            f.append("risk %.4f > $0.50" % risk)
        eq = p.get("equity")
        if eq is None:
            f.append("entry FILL equity missing (leverage unverifiable)")
        elif n > float(eq) * LIM["leverage"] + EPS:
            f.append("leverage %.3f > 1" % (n / float(eq)))
    return f


def check_reconcile(events):
    fills = sum(1 for k, _ in events if k == "FILL")
    rec = [p for k, p in events if k == "RECONCILE"]
    f = []
    if fills and not rec:
        f.append("no RECONCILE events in a run with trades")
    bad = sum(1 for p in rec if p.get("result") != "ok")
    if bad:
        f.append("reconcile mismatch: %d" % bad)
    if rec and len(rec) < fills:
        f.append("RECONCILE count %d < FILL count %d" % (len(rec), fills))
    return f


def live_mode_refused():
    from paperbot.runtime.sources import LiveSource, ModeRefused
    try:
        LiveSource()
    except ModeRefused:
        return True
    except Exception:
        return False
    return False


def verify(run_dir, min_hours=24.0):
    fail, chk = [], {}
    ld = lambda n: json.load(open(os.path.join(run_dir, n)))
    try:
        start, end = ld("START.json"), ld("END.json")
    except (OSError, ValueError) as e:
        return {"verdict": "FAIL", "failures": ["missing START/END: %s" % e]}
    lines = [l for l in open(os.path.join(run_dir, "soak_heartbeat.jsonl")).read().splitlines() if l.strip()]
    ok, why = verify_chain(lines)
    if not ok:
        fail.append("heartbeat sha chain: " + why)
    hb = []
    for l in lines:
        try:
            hb.append(json.loads(l))
        except ValueError:
            pass
    ts = [h["wall_t"] for h in hb]
    edges = [start["wall_start_t"]] + ts + [end["wall_end_t"]]
    iv = [b - a for a, b in zip(edges, edges[1:])]
    gaps = sum(1 for x in iv if x > HB_GAP_S)
    if gaps:
        fail.append("heartbeat gap > %ds: %d" % (HB_GAP_S, gaps))
    pids = {start["pid"], end["pid"]} | {h["pid"] for h in hb}
    boots = {start["boot_id"], end["boot_id"]} | {h["boot_id"] for h in hb}
    if len(pids) != 1:
        fail.append("pid changed: %s" % sorted(pids))
    if None in boots:
        fail.append("boot id unavailable (None): restart evidence missing")
    elif not all(same_boot(start["boot_id"], b) for b in boots):
        fail.append("boot id changed (restart): %s" % sorted(map(str, boots)))
    for k in ("heavy_jobs_lock_path", "data_root"):
        if not start.get(k):
            fail.append("START.json %s missing" % k)
    if start.get("heavy_jobs_lock_present") is not False or start.get("confirm_no_heavy_jobs") is not True:
        fail.append("heavy-jobs gate not recorded as clear (lock_present=%r, confirm=%r)"
                    % (start.get("heavy_jobs_lock_present"), start.get("confirm_no_heavy_jobs")))
    if any(start["isatty"].values()):
        fail.append("tty attached")
    elapsed = end["wall_end_t"] - start["wall_start_t"]
    if elapsed < min_hours * 3600 - 1:
        fail.append("wall-clock %.0fs < %.0fh" % (elapsed, min_hours))
    if end.get("end_reason") != "window_end":
        fail.append("end_reason %s" % end.get("end_reason"))
    if start["manifest"] != end["manifest_after"]:
        fail.append("manifest changed during run (code/config/data edited)")
    net = int(end.get("network_attempts", 0)) + sum(int(h.get("network_attempts", 0)) for h in hb[-1:])
    if net:
        fail.append("network attempts: %d" % net)
    j = ChainJournal(os.path.join(run_dir, "state", "journal.sqlite"))
    jok, jwhy = j.verify()
    if not jok:
        fail.append("journal chain: " + jwhy)
    evs = [(k, p) for _, k, p in j.events()]
    starts = [p for k, p in evs if k == "START"]
    if len(starts) != 1:
        fail.append("journal START count %d != 1" % len(starts))
    sp = starts[0] if starts else {}
    if sp.get("mode") != "REPLAY" or not sp.get("soak"):
        fail.append("journal START not REPLAY soak")
    if (sp.get("run_meta") or {}).get("plan_sha256") != start.get("plan_sha256"):
        fail.append("plan sha mismatch START.json vs journal")
    fail += check_limits(evs, sp.get("symbol"))
    try:
        st = j.replay()
    except Exception as e:                                                   # noqa: BLE001 - verdict, not a crash
        fail.append("journal replay error (%r): state unverifiable" % e); st = {}
    halts = [k for k, p in evs if k == "HALT"]
    if st.get("run_status") != "OK":
        fail.append("run_status %s" % st.get("run_status"))
    if halts:
        fail.append("halts: %d" % len(halts))
    fail += check_reconcile(evs)
    try:
        from tools.soak_replay import pinned_sha, sha_file
        used = sha_file(start["soak_config"]); pin = pinned_sha()
    except (OSError, KeyError) as e:
        used, pin = "unreadable:%s" % e, None
    if not (used == start.get("soak_config_pinned_sha256") == start.get("soak_config_sha256") == pin):
        fail.append("soak config sha used %s != pinned %s (START %s)" % (used, pin, start.get("soak_config_pinned_sha256")))
    chk["live_mode_refused"] = live_mode_refused()
    if not chk["live_mode_refused"]:
        fail.append("LIVE mode not refused")
    r = {"verdict": "FAIL" if fail else "PASS", "failures": fail, "checks": chk, "label": "ENGINEERING_TEST",
         "signal_status": "UNVALIDATED_SIGNAL", "engineering_edge_factor": 1.0, "network_attempts": net,
         "max_heartbeat_interval_s": max(iv) if iv else None, "missed_heartbeat_gaps": gaps,
         "wall_start_utc": start["wall_start_utc"], "wall_start_ict": start["wall_start_ict"],
         "wall_end_utc": end["wall_end_utc"], "wall_end_ict": end["wall_end_ict"], "wall_elapsed_s": elapsed,
         "pid": start["pid"], "boot_id": start["boot_id"], "min_equity": st.get("min_equity"),
         "min_equity_ts": st.get("min_equity_ts"), "data_degraded_trades": st.get("stale_mark_trades"),
         "halts": len(halts), "journal_events": len(evs),
         "reconcile_events": sum(1 for k, _ in evs if k == "RECONCILE"),
         "reconcile_mismatches": sum(1 for k, p in evs if k == "RECONCILE" and p.get("result") != "ok")}
    if not fail:
        r["statement"] = STATEMENT
    return r


if __name__ == "__main__":
    out = verify(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 24.0)
    print(json.dumps(out, indent=1, sort_keys=True))
    sys.exit(0 if out["verdict"] == "PASS" else 1)
