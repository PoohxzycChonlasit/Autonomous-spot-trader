"""Offline loader for T-061 ETHUSDT USD-M funding (Binance Vision monthly fundingRate zips, Validator PASS).
Read-only, local files only (no network). Verifies the SHA256SUMS file digest, then every zip against it.
calc_time (ms UTC) is FLOORED to the 8h boundary (rows are up to +31 ms late). Rows at/after end_exclusive
(2026-10-01) are dropped: never used. Missing timestamps are NOT interpolated (caller falls back, labelled)."""
import csv, hashlib, io, os, zipfile

EIGHT_H = 28800


def parse_rows(lines, end_exclusive):
    out = {}
    for r in csv.DictReader(lines):
        if int(r["funding_interval_hours"]) != 8:
            raise ValueError("funding_interval_hours != 8: %r" % r)
        ts = int(r["calc_time"]) // 1000 // EIGHT_H * EIGHT_H
        if ts >= end_exclusive:
            continue
        if ts in out:
            raise ValueError("duplicate funding time %d" % ts)
        out[ts] = float(r["last_funding_rate"])
    return out


REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def default_data_root(platform=None, repo=REPO):
    """Linux: /workspace (so relative config paths resolve to the original /workspace/artifacts/...).
    Windows: <work folder>\\data, the work folder being the parent of the repo."""
    import sys
    platform = sys.platform if platform is None else platform
    if platform.startswith("win"):
        import ntpath
        return ntpath.join(ntpath.dirname(ntpath.normpath(repo)), "data")
    return "/workspace"


def resolve_data_path(p):
    """Absolute paths unchanged; relative ones are joined to PAPERBOT_DATA_ROOT (set by --data-root) or the default."""
    if os.path.isabs(p):
        return p
    return os.path.join(os.environ.get("PAPERBOT_DATA_ROOT") or default_data_root(), p)


def load_vision_funding(raw_dir, sums_path, sums_sha256, end_exclusive):
    raw_dir, sums_path = resolve_data_path(raw_dir), resolve_data_path(sums_path)
    raw = open(sums_path, "rb").read()
    if hashlib.sha256(raw).hexdigest() != sums_sha256:
        raise ValueError("funding SHA256SUMS digest mismatch")
    base = os.path.dirname(sums_path); table, files = {}, 0
    for line in raw.decode().splitlines():
        want, name = line.split(None, 1); name = name.strip()
        if not (name.startswith("raw/") and name.endswith(".zip")):
            continue
        path = os.path.join(base, name)
        if os.path.dirname(os.path.abspath(path)) != os.path.abspath(raw_dir):
            continue
        data = open(path, "rb").read()
        if hashlib.sha256(data).hexdigest() != want:
            raise ValueError("funding zip sha256 mismatch: %s" % name)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for n in z.namelist():
                rows = parse_rows(io.TextIOWrapper(z.open(n), encoding="utf-8"), end_exclusive)
                if set(rows) & set(table):
                    raise ValueError("overlapping funding rows in %s" % name)
                table.update(rows)
        files += 1
    return table, {"files": files, "rows": len(table), "first": min(table) if table else None,
                   "last": max(table) if table else None, "sums_sha256": sums_sha256}
