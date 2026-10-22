"""REPLAY soak runner (docs/SOAK_PLAN_REPLAY_24h.md). The ONLY module that reads the wall clock; the runtime sees a
ManualClock paced 1x: replay_t = window_start + (monotonic_now - monotonic_start). REPLAY mode, UNVALIDATED_SIGNAL,
engineering_edge_factor=1.0, no network (SocketGuard), no data >= 2026-10-01. Refuses start (exit 2) unless
--confirm-no-heavy-jobs is given, the heavy-job lock is absent, and stdin/stdout/stderr are not ttys."""
import argparse, calendar, hashlib, io, json, os, shutil, socket, subprocess, sys, time, zipfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
from paperbot.clock import ManualClock                                   # noqa: E402
from paperbot.data import read_klines, klines_to_bars                    # noqa: E402
from paperbot.runtime.runtime import Runtime, RUNTIME_CONFIG              # noqa: E402
from paperbot.runtime.journal import iso_utc                              # noqa: E402
from tools.soak_heartbeat import SoakHeartbeat, iso                       # noqa: E402

PLAN = os.path.join(REPO, "docs", "SOAK_PLAN_REPLAY_24h.md")
LINUX_LOCK = "/workspace/.heavy_jobs.lock"


def default_lock(platform=None, repo=REPO):
    """PAPERBOT_HEAVY_LOCK env wins; Linux: /workspace/.heavy_jobs.lock (unchanged); Windows: <work folder>\\.heavy_jobs.lock
    where the work folder is the parent of the repo (e.g. %USERPROFILE%\\paperbot-soak). --lock overrides all."""
    env = os.environ.get("PAPERBOT_HEAVY_LOCK")
    if env:
        return env
    platform = sys.platform if platform is None else platform
    if platform.startswith("win"):
        import ntpath
        return ntpath.join(ntpath.dirname(ntpath.normpath(repo)), ".heavy_jobs.lock")
    return LINUX_LOCK


DEFAULT_LOCK = LINUX_LOCK      # kept for back-compat; main() uses default_lock()
CUTOFF = calendar.timegm((2026, 10, 1, 0, 0, 0))
INTERVAL = 900
MANIFEST_DIRS = ("paperbot", "futures", "tools")
LABELS = {"label": "ENGINEERING_TEST", "signal_status": "UNVALIDATED_SIGNAL", "mode": "REPLAY",
          "engineering_edge_factor": 1.0}


class Refused(Exception):
    pass


class SocketGuard:
    """Blocks and counts every outbound network attempt (connect / create_connection / sendto), DNS lookup
    (getaddrinfo, gethostbyname, gethostbyname_ex, gethostbyaddr) and process spawn (subprocess.Popen and so
    subprocess.run/call/check_output, os.system, os.posix_spawn[p], os.exec*). attempts = total; by_kind per class."""

    NET = [(socket.socket, "connect"), (socket.socket, "connect_ex"), (socket.socket, "sendto"),
           (socket, "create_connection")]
    DNS = [(socket, "getaddrinfo"), (socket, "gethostbyname"), (socket, "gethostbyname_ex"), (socket, "gethostbyaddr")]
    SPAWN = [(subprocess, "Popen"), (os, "system"), (os, "posix_spawn"), (os, "posix_spawnp"), (os, "execv"),
             (os, "execve"), (os, "execvp"), (os, "execvpe"), (os, "startfile"),
             (os, "spawnl"), (os, "spawnle"), (os, "spawnlp"), (os, "spawnlpe"),
             (os, "spawnv"), (os, "spawnve"), (os, "spawnvp"), (os, "spawnvpe")]   # absent names are skipped

    def __init__(self):
        self.attempts = 0; self.by_kind = {}; self.saved = []

    def _denier(self, kind, name):
        def deny(*a, **k):
            self.attempts += 1; self.by_kind[kind] = self.by_kind.get(kind, 0) + 1
            raise PermissionError("soak guard: %s blocked (%s)" % (kind, name))
        return deny

    def install(self):
        if self.saved:
            return
        for kind, items in (("connect", self.NET), ("dns", self.DNS), ("spawn", self.SPAWN)):
            for obj, name in items:
                if hasattr(obj, name):
                    self.saved.append((obj, name, getattr(obj, name)))
                    d = self._denier(kind, name)
                    setattr(obj, name, (lambda f: (lambda s, *a, **k: f())) (d) if obj is socket.socket else d)

    def uninstall(self):
        for obj, name, orig in reversed(self.saved):
            setattr(obj, name, orig)
        self.saved = []


def sha_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def manifest(extra=()):
    """Keys: repo-relative POSIX paths ('/') on every OS; paths outside the repo stay absolute as given."""
    out = {}
    for d in MANIFEST_DIRS:
        for root, dirs, files in os.walk(os.path.join(REPO, d)):
            dirs[:] = sorted(x for x in dirs if x != "__pycache__")
            for fn in sorted(files):
                if not fn.endswith(".pyc"):
                    p = os.path.join(root, fn); out[os.path.relpath(p, REPO).replace(os.sep, "/")] = sha_file(p)
    for p in (PLAN,) + tuple(extra):
        out[os.path.relpath(p, REPO).replace(os.sep, "/") if p.startswith(REPO) else p] = sha_file(p)
    return out


def git_head(repo=REPO):
    """git rev-parse HEAD; if git is missing or repo is not a checkout (git-archive kit), read <repo>/COMMIT
    (must be 40 hex chars). None if neither works."""
    try:
        out = subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True, text=True, timeout=10)
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip()
    except Exception:
        pass
    try:
        c = open(os.path.join(repo, "COMMIT"), encoding="ascii").read().strip().lower()
    except (OSError, UnicodeDecodeError):
        return None
    return c if len(c) == 40 and all(ch in "0123456789abcdef" for ch in c) else None


_UNSET = object()


def _win_tick_ms():
    import ctypes
    k = ctypes.windll.kernel32; k.GetTickCount64.restype = ctypes.c_ulonglong
    return int(k.GetTickCount64())          # ms since boot, counts through sleep/hibernate


def read_boot_id(platform=None, tick_ms=_UNSET, now=None):
    """Linux: /proc/sys/kernel/random/boot_id. Windows: 'win-boot:<epoch s>' = wall now - GetTickCount64 (whole
    seconds; jitter of a few seconds is tolerated by soak_verify.same_boot). None if unavailable (verifier FAILs)."""
    platform = sys.platform if platform is None else platform
    if platform.startswith("win"):
        try:
            t = _win_tick_ms() if tick_ms is _UNSET else tick_ms
        except Exception:
            t = None
        if t is None:
            return None
        now = time.time() if now is None else now
        return "win-boot:%d" % int(now - t / 1000.0)
    try:
        return open("/proc/sys/kernel/random/boot_id").read().strip()
    except OSError:
        return None


def parse_utc(s):
    return calendar.timegm(time.strptime(s, "%Y-%m-%dT%H:%M:%SZ"))


def load_bars(zpath, tmpdir, ws, we):
    with zipfile.ZipFile(zpath) as z:
        names = [n for n in z.namelist() if n.endswith(".csv")]
        if len(names) != 1:
            raise Refused("bars zip must hold exactly one csv")
        p = os.path.join(tmpdir, "bars.csv"); open(p, "wb").write(z.read(names[0]))
    bars = klines_to_bars(read_klines(p)); os.remove(p)
    if any(b.ts >= CUTOFF for b in bars):
        raise Refused("bars contain data >= 2026-10-01 (forbidden)")
    return [{"open_time": int(b.ts), "open": float(b.open), "high": float(b.high), "low": float(b.low), "close": float(b.close),
             "volume": float(b.volume)}
            for b in bars if ws <= b.ts and b.ts + INTERVAL <= we]


SOAK_CONFIG = os.path.join(REPO, "tools", "soak_runtime_config.json")
SOAK_CONFIG_REL = "tools/soak_runtime_config.json"


def pinned_sha(rel=SOAK_CONFIG_REL):
    for line in open(os.path.join(REPO, "SHA256SUMS"), encoding="utf-8"):
        parts = line.split()
        if len(parts) == 2 and parts[1] == rel:
            return parts[0]
    return None


def soak_config(outdir):
    """Copy the committed, SHA256SUMS-pinned soak config into the run dir (the copy is what the runtime loads)."""
    pin, have = pinned_sha(), sha_file(SOAK_CONFIG)
    if pin is None or have != pin:
        raise Refused("soak config sha %s != pinned %s (SHA256SUMS)" % (have, pin))
    d = os.path.join(outdir, "config"); os.makedirs(d, exist_ok=True); p = os.path.join(d, "runtime_config_soak.json")
    shutil.copyfile(SOAK_CONFIG, p); open(p + ".sha256", "w").write(pin + "\n")
    return p, pin


def _data_root():
    from paperbot.runtime.funding_vision import default_data_root
    env = os.environ.get("PAPERBOT_DATA_ROOT")
    return (env, "--data-root" if getattr(_data_root, "cli", False) else "PAPERBOT_DATA_ROOT") if env \
        else (default_data_root(), "default")


def _resolved_funding_dir(cfgp):
    from paperbot.runtime.funding_vision import resolve_data_path
    return resolve_data_path(json.load(open(cfgp))["funding_vision_dir"])


def wjson(p, o):
    tmp = p + ".tmp"
    with open(tmp, "w") as f:
        json.dump(o, f, indent=1, sort_keys=True); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, p)


def main(argv=None, wall=time.time, mono=time.monotonic, sleep=time.sleep, isatty=os.isatty, boot_id=read_boot_id):
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", required=True); ap.add_argument("--window-start", required=True)
    ap.add_argument("--hours", type=float, default=28.0); ap.add_argument("--bars", required=True)
    ap.add_argument("--lock", default=None); ap.add_argument("--confirm-no-heavy-jobs", action="store_true")
    ap.add_argument("--heartbeat-s", type=float, default=60.0)
    ap.add_argument("--data-root", default=None, help="root for data-root-relative config paths (PAPERBOT_DATA_ROOT)")
    a = ap.parse_args(argv)
    if a.data_root:
        os.environ["PAPERBOT_DATA_ROOT"] = os.path.abspath(a.data_root); _data_root.cli = True
    else:
        _data_root.cli = False
    a.lock = a.lock or default_lock()
    tty = {n: bool(isatty(fd)) for n, fd in (("stdin", 0), ("stdout", 1), ("stderr", 2))}
    try:
        if not a.confirm_no_heavy_jobs:
            raise Refused("--confirm-no-heavy-jobs not given")
        if os.path.exists(a.lock):
            raise Refused("heavy-job lock present: %s" % a.lock)
        if any(tty.values()):
            raise Refused("attached to a tty %s (must be unattended: setsid nohup ... < /dev/null)" % tty)
        if os.path.exists(a.state) and os.listdir(a.state):
            raise Refused("state dir not empty (a soak is single-session)")
        ws = parse_utc(a.window_start); we = ws + int(round(a.hours * 3600))
        if we > CUTOFF:
            raise Refused("window runs into 2026-10")
        os.makedirs(a.state, exist_ok=True)
        bars = load_bars(a.bars, a.state, ws, we)
        a.cfg_path, a.cfg_pin = soak_config(a.state)
    except Refused as e:
        print("REFUSED: %s" % e, file=sys.stderr)
        return 2
    a.git_head = git_head()                         # only subprocess use; done BEFORE the guard is installed
    guard = SocketGuard(); guard.install()
    try:
        return _run(a, ws, we, bars, tty, guard, wall, mono, sleep, boot_id)
    finally:
        guard.uninstall()


def _run(a, ws, we, bars, tty, guard, wall, mono, sleep, boot_fn):
    boot = boot_fn()
    pid = os.getpid(); w0, m0 = wall(), mono()
    cfgp = a.cfg_path
    plan_sha = sha_file(PLAN); man = manifest(extra=(os.path.abspath(a.bars),))
    start = dict(LABELS, plan_sha256=plan_sha, pid=pid, ppid=os.getppid(), boot_id=boot, isatty=tty,
                 git_head=a.git_head, manifest=man, argv={k: v for k, v in vars(a).items() if not k.startswith("cfg_") and k != "git_head"},
                 wall_start_t=w0, wall_start_utc=iso(w0), wall_start_ict=iso(w0, 7), window_start_utc=iso_utc(ws),
                 window_end_utc=iso_utc(we), soak_config=cfgp, soak_config_sha256=sha_file(cfgp),
                 soak_config_pinned_sha256=a.cfg_pin,
                 heavy_jobs_lock_present=os.path.exists(a.lock), heavy_jobs_lock_path=a.lock,
                 data_root=_data_root()[0], data_root_source=_data_root()[1],
                 funding_vision_dir_resolved=_resolved_funding_dir(cfgp),
                 confirm_no_heavy_jobs=bool(a.confirm_no_heavy_jobs),
                 heavy_jobs_attestation=("operator self-attests via --confirm-no-heavy-jobs that no other heavy job runs; "
                                         "only the lock file absence was checked at launch; not independently verified"), cwd=os.getcwd())
    wjson(os.path.join(a.state, "START.json"), start)
    clock = ManualClock(ws)
    rt = Runtime(os.path.join(a.state, "state"), clock, mode="REPLAY", interval=INTERVAL, engineering_edge_factor=1.0,
                 runtime_config=cfgp, soak=True,
                 run_meta={k: start[k] for k in ("plan_sha256", "pid", "boot_id", "git_head", "wall_start_utc",
                                                 "wall_start_ict", "soak_config_sha256", "label")})
    hb = SoakHeartbeat(os.path.join(a.state, "soak_heartbeat.jsonl"), a.heartbeat_s, pid, boot)
    i, reason = 0, "window_end"
    while True:
        rt_now = ws + (mono() - m0)
        clock.set(int(rt_now))
        delivered = False
        while i < len(bars) and bars[i]["open_time"] + INTERVAL <= rt_now:
            rt.on_bar(bars[i]); i += 1; delivered = True
        if not delivered:
            rt.on_silence()
        s = rt.state
        hb.maybe_write(wall(), {"replay_ts": int(rt_now), "replay_ts_utc": iso_utc(int(rt_now)), "bars_delivered": i,
                                "equity": rt.equity(), "min_equity": s.get("min_equity"),
                                "min_equity_ts": s.get("min_equity_ts"), "run_status": s.get("run_status"),
                                "halts": sorted(rt.active_halts()), "journal_seq": rt.j.tail()[0],
                                "network_attempts": guard.attempts})
        if rt_now >= we:
            break
        if s.get("run_status") == "HALTED":
            reason = "halted"; break
        sleep(1.0)
    w1 = wall()
    summ = rt.summary(); wjson(os.path.join(a.state, "summary.json"), summ)
    end = {"wall_end_t": w1, "wall_end_utc": iso(w1), "wall_end_ict": iso(w1, 7), "wall_elapsed_s": w1 - w0,
           "bars_delivered": i, "end_reason": reason, "network_attempts": guard.attempts, "guard_by_kind": dict(guard.by_kind), "pid": os.getpid(),
           "boot_id": boot_fn(),
           "manifest_after": manifest(extra=(os.path.abspath(a.bars),)), "run_status": summ.get("run_status")}
    wjson(os.path.join(a.state, "END.json"), end)
    return 0 if reason == "window_end" else 3


if __name__ == "__main__":
    sys.exit(main())
