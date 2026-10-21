"""Data validation stage that runs BEFORE the engine on every loaded day.
Drops duplicate rows (same open_time; first kept). Day duplicate ratio > dup_block_ratio -> DATA BLOCKED."""


def validate_day(rows, block_ratio):
    seen, out, dups = set(), [], 0
    for r in rows:
        k = r["open_time"]
        if k in seen:
            dups += 1; continue
        seen.add(k); out.append(r)
    ratio = dups / len(rows) if rows else 0.0
    return {"bars": out, "dups": dups, "rows": len(rows), "ratio": ratio, "blocked": ratio > block_ratio}
