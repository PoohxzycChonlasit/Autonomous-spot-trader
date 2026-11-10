"""In-memory synthetic collector for the sealed QR-003S-v1 protocol.

The harness reads the seal files only to verify them. Market events, funding
rows, and disconnects are supplied by the caller. Synthetic results are not
evidence of a trading edge.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

PROTOCOL_ID = "QR-003-OFI-15m"
PROTOCOL_VERSION = "QR-003S-v1"
RANDOM_SIGN_SEED = 1700100315
BOOTSTRAP_SEED = 1700100316
LCG_A = 1103515245
LCG_C = 12345
LCG_MOD = 2147483648
BLOCK_LENGTH = 32
N_MIN = 960
N_MAX = 2000
BOOTSTRAP_REPLICATES = 10000
CAPTURE_START_UTC = "2026-11-11T04:10:49Z"
SEAL_TIMESTAMP_UTC = "2026-11-10T04:10:49Z"
TAKER_RATE = Decimal("0.0005")
STRESS_CHARGE = Decimal("0.08")
ENTRY_NOTIONAL = Decimal("20")
TICK = Decimal("0.01")
LOSS_CAP = Decimal("0.50")
MS_15M = 900_000
MS_60S = 60_000
MS_5S = 5_000
MS_DAY = 86_400_000
COLLECTION_DAYS = 90

EXPECTED_SHA256 = {
    "protocol_QR-003S_v1.md": "e609181ea26aa285da8667f890d90335925f529bc46732d7c623d3fe4171f8a3",
    "seal.json": "f42d62b440a3a56f2191650b41136c93c06abb424f9dc151707b9ccbac51733d",
    "SHA256SUMS": "adb322a8640152e05c9d5eefaae8ff55214b7fbdbbbdcecb1a32fff32bec801a",
    "SHA256SUMS.sha256": "a181724ec46e750e27fcec072011a977d9bf61f260917da26e64eb9dd42221cd",
}

FORBIDDEN_PATH_MARKERS = (
    "t-061",
    "data.binance.vision",
    "binance-public-data",
    "funding_vision",
)


class IntegrityError(RuntimeError):
    """Seal bytes do not match the QR-003S manifest."""


class Blocked(RuntimeError):
    """The prototype refuses an archive, a pre-start funding query, or an order."""


def D(value):
    if isinstance(value, float):
        raise TypeError("numeric inputs must be Decimal or str")
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def sha256_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def refuse_market_path(path):
    text = str(path).replace("\\", "/").lower()
    for marker in FORBIDDEN_PATH_MARKERS:
        if marker in text:
            raise Blocked("market archive access is outside QR-004: %s" % path)
    raise Blocked("QR-004 accepts in-memory events only, not a market path")


def verify_seal(root):
    """Hash the four seal files and check the seeds. Does not write."""
    root = Path(root)
    digests = {}
    for name, expected in EXPECTED_SHA256.items():
        path = root / name
        if not path.is_file():
            raise IntegrityError("missing seal file: %s" % name)
        actual = sha256_file(path)
        if actual != expected:
            raise IntegrityError("%s sha256 %s != %s" % (name, actual, expected))
        digests[name] = actual
    sums_text = (root / "SHA256SUMS").read_text(encoding="utf-8")
    listed = {}
    for line in sums_text.splitlines():
        if not line.strip():
            continue
        digest, name = line.split("  ", 1)
        listed[name] = digest
        if digests.get(name) != digest:
            raise IntegrityError("SHA256SUMS line does not match %s" % name)
    sums_digest = hashlib.sha256(sums_text.encode("utf-8")).hexdigest()
    recorded = (root / "SHA256SUMS.sha256").read_text(encoding="utf-8").strip()
    if recorded != sums_digest or recorded != EXPECTED_SHA256["SHA256SUMS"]:
        raise IntegrityError("SHA256SUMS.sha256 does not match SHA256SUMS")
    seal = json.loads((root / "seal.json").read_text(encoding="utf-8"))
    expected_seal = {
        "protocol_id": PROTOCOL_ID,
        "protocol_version": PROTOCOL_VERSION,
        "protocol_sha256": EXPECTED_SHA256["protocol_QR-003S_v1.md"],
        "seal_timestamp_utc": SEAL_TIMESTAMP_UTC,
        "capture_start_utc": CAPTURE_START_UTC,
        "random_sign_seed": RANDOM_SIGN_SEED,
        "bootstrap_seed": BOOTSTRAP_SEED,
        "L": BLOCK_LENGTH,
        "n_min": N_MIN,
        "observations_at_seal": 0,
        "status": "SEALED_PROSPECTIVE_NOT_CAPTURED",
    }
    for key, value in expected_seal.items():
        if seal.get(key) != value:
            raise IntegrityError("seal.json %s is %r" % (key, seal.get(key)))
    opened = datetime.strptime(seal["seal_timestamp_utc"], "%Y-%m-%dT%H:%M:%SZ")
    starts = datetime.strptime(seal["capture_start_utc"], "%Y-%m-%dT%H:%M:%SZ")
    if (starts - opened).total_seconds() != 24 * 3600:
        raise IntegrityError("capture start is not 24 hours after the seal")
    return seal


def utc_ms(stamp):
    if isinstance(stamp, int):
        return stamp
    text = str(stamp).replace("Z", "+00:00")
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return int(parsed.timestamp() * 1000)


def is_decision_boundary(te_ms):
    if te_ms % MS_15M != 0:
        return False
    clock = datetime.fromtimestamp(te_ms / 1000, tz=timezone.utc)
    minutes = clock.hour * 60 + clock.minute
    return 60 <= minutes <= 22 * 60 + 45


def study_calendar(capture_start):
    """Session marks from the sealed capture start through the 90-day boundary.

    The caller does not choose the start. The last included mark is strictly
    before capture start plus 90 UTC days.
    """
    stop = capture_start + COLLECTION_DAYS * MS_DAY
    return scheduled_grid(capture_start, capture_start + 1, stop - 1)


def study_stop_mark(scored_times, calendar, limit):
    """Exact ending mark of a study calendar.

    scored_times is the ordered list of scored strategy decision times.
    When at least `limit` scores exist, the ending mark is that score.
    Otherwise the ending mark is the last calendar mark. Production calls
    this with the sealed N_MAX.
    """
    if not calendar:
        raise Blocked("study calendar is empty")
    if limit < 1:
        raise Blocked("study score limit is below 1")
    if list(scored_times) != sorted(scored_times):
        raise Blocked("scored timestamps are not in time order")
    if len(scored_times) >= limit:
        return scored_times[limit - 1]
    return calendar[-1]


def presentation_label(role, statistical_label):
    """A diagnostic slice cannot wear the study acceptance label."""
    if role not in ("SLICE", "FINAL_STUDY"):
        raise Blocked("unknown research role")
    if role == "SLICE" and statistical_label == "RESEARCH_PASS":
        return "SLICE"
    return statistical_label


def scheduled_grid(capture_start, window_start, window_end):
    """15-minute UTC session marks inside an explicit window.

    The marks run from 01:00 through 22:45 and must be strictly after capture
    start and strictly before capture start plus 90 UTC days. The caller list
    is not an input.
    """
    if window_end < window_start:
        raise Blocked("decision window end is before start")
    stop = capture_start + COLLECTION_DAYS * MS_DAY
    if window_start % MS_15M == 0:
        te = window_start
    else:
        te = window_start + (MS_15M - window_start % MS_15M)
    slots = []
    while te <= window_end:
        if capture_start < te < stop and is_decision_boundary(te):
            slots.append(te)
        te += MS_15M
    return slots


class LCG:
    """The sealed linear congruential stream. Each call returns the new state."""

    def __init__(self, seed):
        self.state = int(seed)

    def next(self):
        self.state = (LCG_A * self.state + LCG_C) % LCG_MOD
        return self.state


@dataclass(frozen=True)
class Quote:
    T: int
    E: int
    R: int
    u: int
    bid: Decimal
    ask: Decimal
    bid_qty: Decimal
    ask_qty: Decimal
    connection: int = 0
    symbol: str = "ETHUSDT"

    @property
    def mid(self):
        return (self.bid + self.ask) / Decimal("2")


@dataclass(frozen=True)
class Disconnect:
    r_lo: int
    r_hi: int


@dataclass(frozen=True)
class FundingRow:
    funding_time: int
    rate: Decimal
    mark: Decimal
    rate_type: str
    symbol: str = "ETHUSDT"


@dataclass(frozen=True)
class Attempt:
    te: int
    path: str
    status: str
    side: int = 0
    q: Decimal | None = None
    entry_touch: Decimal | None = None
    exit_touch: Decimal | None = None
    entry_notional: Decimal | None = None
    exit_notional: Decimal | None = None
    fee: Decimal | None = None
    funding_pnl: Decimal | None = None
    price_pnl: Decimal | None = None
    P: Decimal | None = None
    S: Decimal | None = None
    r: Decimal | None = None
    s: Decimal | None = None
    reason: str = ""


@dataclass
class SliceResult:
    attempts: list
    eligible: list
    random_sides: dict
    contributions: dict
    baseline_mean: Decimal | None
    baseline_counts: dict
    scored_strategy: list
    p_P: Decimal | None
    p_S: Decimal | None
    acceptance_label: str
    diagnoses: dict
    ofi: dict = field(default_factory=dict)
    coverage_unknown: int = 0
    coverage_considered: int = 0
    attempt_failures: int = 0
    attempt_total: int = 0
    failure_blocked: bool = False
    alpha_evidence: bool = False
    note: str = "synthetic fixture; not alpha evidence"
    max_open: dict = field(default_factory=dict)
    scheduled: list = field(default_factory=list)
    omitted: list = field(default_factory=list)
    role: str = "SLICE"
    stop_reason: str = "SLICE"
    stop_time: int | None = None


def parse_quote(raw):
    if not isinstance(raw, dict):
        raise TypeError("quote must be a dict")
    bid = raw["bid"] if "bid" in raw else raw["b"]
    ask = raw["ask"] if "ask" in raw else raw["a"]
    bid_qty = raw["bid_qty"] if "bid_qty" in raw else raw["B"]
    ask_qty = raw["ask_qty"] if "ask_qty" in raw else raw["A"]
    return Quote(
        T=int(raw["T"]),
        E=int(raw["E"]),
        R=int(raw["R"]),
        u=int(raw["u"]),
        bid=D(bid),
        ask=D(ask),
        bid_qty=D(bid_qty),
        ask_qty=D(ask_qty),
        connection=int(raw.get("connection", 0)),
        symbol=str(raw.get("symbol", raw.get("s", "ETHUSDT"))),
    )


def quote_defect(quote):
    if quote.symbol != "ETHUSDT":
        return "symbol"
    if quote.bid <= 0 or quote.ask <= 0 or quote.bid_qty <= 0 or quote.ask_qty <= 0:
        return "non_positive"
    if quote.bid >= quote.ask:
        return "crossed"
    if quote.bid % TICK != 0 or quote.ask % TICK != 0:
        return "tick"
    if quote.R + MS_5S < quote.T:
        return "clock"
    return ""


def _ordered(quotes):
    return sorted(quotes, key=lambda q: (q.T, q.R, q.E, q.u, q.connection))


def ofi_increment(prev, cur):
    increment = Decimal("0")
    if cur.bid >= prev.bid:
        increment += cur.bid_qty
    if cur.bid <= prev.bid:
        increment -= prev.bid_qty
    if cur.ask <= prev.ask:
        increment -= cur.ask_qty
    if cur.ask >= prev.ask:
        increment += prev.ask_qty
    return increment


def best_level_ofi(anchor, events):
    total = Decimal("0")
    prev = anchor
    for cur in events:
        total += ofi_increment(prev, cur)
        prev = cur
    return total


def _u_reversal(sequence):
    last = {}
    for quote in sequence:
        prior = last.get(quote.connection)
        if prior is not None and quote.u < prior:
            return True
        last[quote.connection] = quote.u
    return False


def bucket_diagnosis(te, quotes, disconnects, seal_at):
    """Return (status, anchor, events, last_pre_seal). status OK is tradable."""
    s_te = seal_at.get(te, te)
    if s_te - te > MS_60S:
        return "LATE", None, [], None
    window_lo = te - MS_15M
    defects = []
    late = False
    for quote in quotes:
        inside = window_lo < quote.T < te
        if not inside:
            continue
        defect = quote_defect(quote)
        if defect:
            defects.append(defect)
        if quote.R > s_te:
            late = True
    if defects:
        return "INVALID", None, [], None
    if late:
        return "LATE_MESSAGE", None, [], None
    for gap in disconnects:
        if gap.r_lo < te and gap.r_hi > window_lo:
            return "DISCONNECT", None, [], None
    available = [q for q in quotes if q.R <= s_te and q.T < te and not quote_defect(q)]
    anchors = [q for q in available if q.T <= window_lo and q.R <= window_lo]
    if not anchors:
        return "NO_ANCHOR", None, [], None
    anchor = _ordered(anchors)[-1]
    events = [q for q in available if window_lo < q.T < te]
    events = _ordered(events)
    if _u_reversal([anchor] + events):
        return "U_REVERSAL", None, [], None
    fresh = [q for q in available if q.T >= te - MS_60S]
    if not fresh:
        return "STALE", None, [], None
    last_pre = _ordered(available)[-1]
    return "OK", anchor, events, last_pre


def _accounts(side, entry, exit_quote, funding_pnl):
    entry_touch = entry.ask if side == 1 else entry.bid
    exit_touch = exit_quote.bid if side == 1 else exit_quote.ask
    q = ENTRY_NOTIONAL / entry_touch
    entry_notional = q * entry_touch
    exit_notional = q * exit_touch
    fee = TAKER_RATE * (entry_notional + exit_notional)
    price_pnl = side * q * (exit_touch - entry_touch)
    p_dollars = price_pnl - fee + funding_pnl
    mid_pnl = side * q * (exit_quote.mid - entry.mid)
    s_dollars = mid_pnl - STRESS_CHARGE + funding_pnl
    return {
        "q": q,
        "entry_touch": entry_touch,
        "exit_touch": exit_touch,
        "entry_notional": entry_notional,
        "exit_notional": exit_notional,
        "fee": fee,
        "price_pnl": price_pnl,
        "funding_pnl": funding_pnl,
        "P": p_dollars,
        "S": s_dollars,
        "r": p_dollars / ENTRY_NOTIONAL,
        "s": s_dollars / ENTRY_NOTIONAL,
    }


def accounts_from_books(side, entry_bid, entry_ask, exit_bid, exit_ask, funding_terms=()):
    """Ledger check used by the sealed numeric examples. funding_terms are (mark, rate)."""
    entry = Quote(0, 0, 0, 0, D(entry_bid), D(entry_ask), Decimal("1"), Decimal("1"))
    exit_quote = Quote(1, 1, 1, 1, D(exit_bid), D(exit_ask), Decimal("1"), Decimal("1"))
    q = ENTRY_NOTIONAL / (entry.ask if side == 1 else entry.bid)
    funding = Decimal("0")
    for mark, rate in funding_terms:
        funding += -side * D(mark) * q * D(rate)
    return _accounts(side, entry, exit_quote, funding)


def resolve_funding(side, q, entry_t, exit_t, rows, predictions, query_start, fetch_time, capture_start):
    if query_start < capture_start:
        raise Blocked("funding query startTime is before capture start")
    inside = []
    for row in rows:
        if row.symbol != "ETHUSDT":
            raise Blocked("funding row is not ETHUSDT")
        if row.funding_time < capture_start or row.funding_time > fetch_time:
            continue
        if row.rate_type not in ("Regular", "Special"):
            return None
        if entry_t < row.funding_time <= exit_t:
            inside.append(row)
    grouped = {}
    for row in inside:
        grouped.setdefault((row.funding_time, row.rate_type), []).append(row)
    for group in grouped.values():
        marks = {item.mark for item in group}
        rates = {item.rate for item in group}
        if len(marks) != 1 or len(rates) != 1:
            return None
    required = set()
    for predicted in predictions:
        if entry_t < predicted <= exit_t:
            required.add(predicted)
    confirmed_times = {row.funding_time for row in inside}
    if not required.issubset(confirmed_times):
        return None
    total = Decimal("0")
    seen = set()
    for row in inside:
        key = (row.funding_time, row.rate_type)
        if key in seen:
            continue
        seen.add(key)
        total += -side * row.mark * q * row.rate
    return total


def _first_entry(quotes, te, s_te, side, last_pre):
    window = [
        q for q in quotes
        if not quote_defect(q)
        and q.R > s_te
        and q.T >= te
        and q.R - s_te <= MS_60S
        and q.T - te <= MS_60S
    ]
    window = _ordered(window)
    if not window:
        return "MISSING_ENTRY", None
    for quote in window:
        touch = quote.ask if side == 1 else quote.bid
        q_qty = ENTRY_NOTIONAL / touch
        shown = quote.ask_qty if side == 1 else quote.bid_qty
        if shown < q_qty:
            continue
        if side == 1 and quote.ask >= last_pre.ask * Decimal("1.01"):
            return "ADVERSE_GAP", None
        if side == -1 and quote.bid <= last_pre.bid * Decimal("0.99"):
            return "ADVERSE_GAP", None
        return "ENTRY", quote
    return "UNFILLED_DEPTH", None


def _exit_quote(quotes, te, side, entry, q_qty):
    horizon = te + MS_15M
    later = [
        q for q in quotes
        if not quote_defect(q) and q.R > entry.R and (q.T > entry.T or q.R > entry.R)
    ]
    later = _ordered(later)
    detection = None
    for quote in later:
        if quote.R > horizon:
            break
        if side == 1 and quote.bid <= entry.ask * Decimal("0.99"):
            detection = quote
            break
        if side == -1 and quote.ask >= entry.bid * Decimal("1.01"):
            detection = quote
            break
    if detection is not None:
        fills = [
            q for q in later
            if q.R > detection.R and q.R - detection.R <= MS_60S
        ]
        shown_of = (lambda q: q.bid_qty) if side == 1 else (lambda q: q.ask_qty)
        for quote in fills:
            if shown_of(quote) >= q_qty:
                return quote
        return None
    fills = [
        q for q in quotes
        if not quote_defect(q)
        and q.R > horizon
        and q.T >= horizon
        and q.R - horizon <= MS_60S
        and q.T - horizon <= MS_60S
    ]
    fills = _ordered(fills)
    shown_of = (lambda q: q.bid_qty) if side == 1 else (lambda q: q.ask_qty)
    for quote in fills:
        if shown_of(quote) >= q_qty:
            return quote
    return None


def _funding_inputs(raw_rows):
    rows = []
    for raw in raw_rows:
        if isinstance(raw, FundingRow):
            rows.append(raw)
            continue
        rows.append(FundingRow(
            funding_time=int(raw["fundingTime"] if "fundingTime" in raw else raw["funding_time"]),
            rate=D(raw["fundingRate"] if "fundingRate" in raw else raw["rate"]),
            mark=D(raw["markPrice"] if "markPrice" in raw else raw["mark"]),
            rate_type=str(raw.get("rateType", raw.get("rate_type"))),
            symbol=str(raw.get("symbol", "ETHUSDT")),
        ))
    return rows


def _attempt(te, path, status, side=0, reason="", books=None):
    if books is None:
        return Attempt(te=te, path=path, status=status, side=side, reason=reason)
    return Attempt(te=te, path=path, status=status, side=side, reason=reason, **books)


def simulate_path(path, eligible, side_at, quotes, rows, predictions, query_start, fetch_time, capture_start, seal_at, score_limit=None):
    """One position. side_at returns +1, -1, or 0. Zero opens nothing.

    score_limit stops the walk after that many SCORED attempts on this path.
    The scoring decision itself remains in the result.
    """
    attempts = []
    contrib = {}
    open_until = None
    stuck = False
    open_count = 0
    max_open = 0
    scored_n = 0
    for te in eligible:
        if stuck or (open_until is not None and te < open_until):
            attempts.append(_attempt(te, path, "ONE_POSITION", reason="position already open"))
            contrib[te] = ("number", Decimal("0"))
            continue
        side = side_at(te)
        if side == 0:
            attempts.append(_attempt(te, path, "NO_TRADE", reason="zero signal"))
            contrib[te] = ("number", Decimal("0"))
            continue
        status, _anchor, _events, last_pre = bucket_diagnosis(te, quotes, [], seal_at)
        if status != "OK" or last_pre is None:
            attempts.append(_attempt(te, path, status, side=side))
            contrib[te] = ("number", Decimal("0"))
            continue
        entry_status, entry = _first_entry(quotes, te, seal_at.get(te, te), side, last_pre)
        if entry is None:
            attempts.append(_attempt(te, path, entry_status, side=side))
            contrib[te] = ("number", Decimal("0"))
            continue
        q_qty = ENTRY_NOTIONAL / (entry.ask if side == 1 else entry.bid)
        open_count = 1
        max_open = max(max_open, open_count)
        exit_quote = _exit_quote(quotes, te, side, entry, q_qty)
        if exit_quote is None:
            stuck = True
            open_count = 1
            attempts.append(_attempt(te, path, "UNSCORABLE", side=side, reason="missing exit"))
            contrib[te] = ("unscorable", None)
            continue
        funding = resolve_funding(
            side, q_qty, entry.T, exit_quote.T, rows, predictions,
            query_start, fetch_time, capture_start,
        )
        if funding is None:
            attempts.append(_attempt(te, path, "UNSCORABLE", side=side, reason="funding"))
            contrib[te] = ("unscorable", None)
            open_until = te + MS_15M
            open_count = 0
            continue
        books = _accounts(side, entry, exit_quote, funding)
        attempts.append(_attempt(te, path, "SCORED", side=side, books=books))
        contrib[te] = ("number", books["P"])
        open_until = te + MS_15M
        open_count = 0
        scored_n += 1
        if score_limit is not None and scored_n >= score_limit:
            break
    return attempts, contrib, max_open


def null_centered_p(values, seed=BOOTSTRAP_SEED, replicates=BOOTSTRAP_REPLICATES, block=BLOCK_LENGTH):
    """One-sided null-centered circular block bootstrap. None when n is 0."""
    n = len(values)
    if n == 0:
        return None
    observed = sum(values, Decimal("0")) / Decimal(n)
    centered = [value - observed for value in values]
    rng = LCG(seed)
    extreme = 0
    draws = (n + block - 1) // block
    for _ in range(replicates):
        sample = []
        for _start in range(draws):
            start = rng.next() % n
            for offset in range(block):
                sample.append(centered[(start + offset) % n])
                if len(sample) == n:
                    break
            if len(sample) == n:
                break
        mean = sum(sample, Decimal("0")) / Decimal(n)
        if mean >= observed:
            extreme += 1
    return Decimal(1 + extreme) / Decimal(replicates + 1)


def acceptance_label(n, p_p, p_s, coverage_blocked, loss_breach):
    if coverage_blocked:
        return "DATA_BLOCKED"
    if loss_breach:
        return "NO_GO"
    if n < N_MIN:
        return "INSUFFICIENT_SAMPLE"
    if n > N_MAX:
        return "NO_GO"
    if p_p is None or p_s is None:
        return "NO_GO"
    if p_p < Decimal("0.05") and p_s < Decimal("0.05"):
        return "RESEARCH_PASS"
    return "NO_GO"


def _verify_stop_claim(claimed_scored, claimed_stop_time, scored_n, stop_time, stop_reason):
    """A caller sentence is checked after the tape. It cannot set the stop."""
    if claimed_scored is None and claimed_stop_time is None:
        return
    if claimed_scored is not None:
        if isinstance(claimed_scored, bool) or not isinstance(claimed_scored, int):
            raise Blocked("claimed scored count is not evidenced")
        if claimed_scored != scored_n or (claimed_scored == N_MAX and stop_reason != "SCORED_2000"):
            raise Blocked("claimed scored count is not evidenced")
    if claimed_stop_time is not None and utc_ms(claimed_stop_time) != stop_time:
        raise Blocked("claimed stop time is not evidenced")


def _diagnose_grid(scheduled, supplied, quotes, gaps, seals, capture_start):
    scheduled_set = set(scheduled)
    supplied_set = set(supplied)
    diagnoses = {}
    for te in supplied:
        if te in scheduled_set:
            continue
        if te <= capture_start or not is_decision_boundary(te):
            diagnoses[te] = "OFF_GRID"
        else:
            diagnoses[te] = "OUT_OF_WINDOW"
    eligible = []
    ofi = {}
    for te in scheduled:
        if te not in supplied_set:
            diagnoses[te] = "MISSING_DECISION"
            continue
        status, anchor, events_in, _last = bucket_diagnosis(te, quotes, gaps, seals)
        diagnoses[te] = status
        if status != "OK":
            continue
        ofi[te] = best_level_ofi(anchor, events_in)
        eligible.append(te)
    return diagnoses, ofi, eligible


def _coverage_counts(scheduled, diagnoses):
    unknown = 0
    omitted = []
    for te in scheduled:
        status = diagnoses[te]
        if status == "MISSING_DECISION":
            omitted.append(te)
        if status != "OK":
            unknown += 1
    return unknown, len(scheduled), omitted


def _decision_records(decision_times):
    supplied = [utc_ms(item) for item in decision_times]
    if len(supplied) != len(set(supplied)):
        raise Blocked("duplicate decision record")
    if supplied != sorted(supplied):
        raise Blocked("decision records are not in increasing time order")
    return supplied


def run_slice(root, events, decision_times, funding_rows=(), predictions=(), disconnects=(),
              query_start=None, fetch_time=None, seal_at=None, window_start=None, window_end=None):
    """Run both paths on an in-memory tape. root is used only for the seal check.

    The coverage denominator is the scheduled UTC grid for the explicit window.
    Decision records that skip a scheduled slot stay in that denominator as
    MISSING_DECISION. No quote or OFI value is created for them.
    """
    seal = verify_seal(root)
    capture_start = utc_ms(seal["capture_start_utc"])
    if window_start is None or window_end is None:
        raise Blocked("decision window boundaries are required")
    window_lo = utc_ms(window_start)
    window_hi = utc_ms(window_end)
    supplied = _decision_records(decision_times)
    if query_start is None:
        query_start = capture_start
    if fetch_time is None:
        fetch_time = max(supplied + [capture_start]) + MS_15M + MS_60S
    quotes = [parse_quote(item) if isinstance(item, dict) else item for item in events]
    rows = _funding_inputs(funding_rows)
    gaps = [item if isinstance(item, Disconnect) else Disconnect(int(item["r_lo"]), int(item["r_hi"]))
            for item in disconnects]
    seals = dict(seal_at or {})
    scheduled = scheduled_grid(capture_start, window_lo, window_hi)
    diagnoses, ofi, eligible = _diagnose_grid(
        scheduled, supplied, quotes, gaps, seals, capture_start,
    )
    unknown, considered, omitted = _coverage_counts(scheduled, diagnoses)
    coverage_blocked = considered > 0 and Decimal(unknown) / Decimal(considered) > Decimal("0.05")

    def strategy_side(te):
        level = ofi[te]
        if level > 0:
            return 1
        if level < 0:
            return -1
        return 0

    rng = LCG(seal["random_sign_seed"])
    random_sides = {}
    for te in eligible:
        state = rng.next()
        random_sides[te] = 1 if state % 2 == 1 else -1

    strategy_attempts, strategy_contrib, strategy_open = simulate_path(
        "strategy", eligible, strategy_side, quotes, rows, predictions,
        query_start, fetch_time, capture_start, seals,
    )
    random_attempts, random_contrib, random_open = simulate_path(
        "random", eligible, lambda te: random_sides[te], quotes, rows, predictions,
        query_start, fetch_time, capture_start, seals,
    )
    counts = {"zeros": 0, "fills": 0, "excluded": 0, "paired": 0}
    paired = []
    for te in eligible:
        left = strategy_contrib[te]
        right = random_contrib[te]
        if left[0] != "number" or right[0] != "number":
            counts["excluded"] += 1
            continue
        counts["paired"] += 1
        if left[1] == 0:
            counts["zeros"] += 1
        else:
            counts["fills"] += 1
        if right[1] == 0:
            counts["zeros"] += 1
        else:
            counts["fills"] += 1
        paired.append(left[1] - right[1])
    baseline = None
    if paired:
        baseline = sum(paired, Decimal("0")) / Decimal(len(paired))
    scored = [item for item in strategy_attempts if item.status == "SCORED"]
    loss_breach = any(item.P < -LOSS_CAP for item in scored)
    opened = [
        item for item in strategy_attempts
        if item.side != 0 and item.status != "ONE_POSITION"
    ]
    failed = [
        item for item in opened
        if item.status in ("MISSING_ENTRY", "UNFILLED_DEPTH", "ADVERSE_GAP", "UNSCORABLE")
    ]
    failure_blocked = len(opened) > 0 and Decimal(len(failed)) / Decimal(len(opened)) > Decimal("0.05")
    p_p = null_centered_p([item.r for item in scored], seed=seal["bootstrap_seed"])
    p_s = null_centered_p([item.s for item in scored], seed=seal["bootstrap_seed"])
    statistical = acceptance_label(
        len(scored), p_p, p_s, coverage_blocked or failure_blocked, loss_breach,
    )
    label = presentation_label("SLICE", statistical)
    return SliceResult(
        attempts=strategy_attempts + random_attempts,
        eligible=eligible,
        random_sides=random_sides,
        contributions={"strategy": strategy_contrib, "random": random_contrib},
        baseline_mean=baseline,
        baseline_counts=counts,
        scored_strategy=scored,
        p_P=p_p,
        p_S=p_s,
        acceptance_label=label,
        diagnoses=diagnoses,
        ofi=ofi,
        coverage_unknown=unknown,
        coverage_considered=considered,
        attempt_failures=len(failed),
        attempt_total=len(opened),
        failure_blocked=failure_blocked,
        alpha_evidence=False,
        max_open={"strategy": strategy_open, "random": random_open},
        scheduled=scheduled,
        omitted=omitted,
        role="SLICE",
        stop_reason="SLICE",
        stop_time=None,
    )


def run_study(root, events, decision_times, funding_rows=(), predictions=(), disconnects=(),
              query_start=None, fetch_time=None, seal_at=None,
              claimed_scored=None, claimed_stop_time=None,
              window_start=None, window_end=None):
    """FINAL_STUDY. The start is the sealed capture time.

    The stop is the earlier of the 90-day boundary and the decision that
    books the 2,000th scored strategy trade. A claimed stop is accepted only
    when that tape evidence matches it.
    """
    if window_start is not None or window_end is not None:
        raise Blocked("study start is read from the sealed manifest")
    seal = verify_seal(root)
    capture_start = utc_ms(seal["capture_start_utc"])
    supplied = _decision_records(decision_times)
    if query_start is None:
        query_start = capture_start
    quotes = [parse_quote(item) if isinstance(item, dict) else item for item in events]
    rows = _funding_inputs(funding_rows)
    gaps = [item if isinstance(item, Disconnect) else Disconnect(int(item["r_lo"]), int(item["r_hi"]))
            for item in disconnects]
    seals = dict(seal_at or {})
    calendar = study_calendar(capture_start)
    if not calendar:
        raise Blocked("study calendar is empty")
    diagnoses, ofi, eligible = _diagnose_grid(
        calendar, supplied, quotes, gaps, seals, capture_start,
    )
    if fetch_time is None:
        fetch_time = max(supplied + [capture_start]) + MS_15M + MS_60S
    strategy_attempts, strategy_contrib, strategy_open = simulate_path(
        "strategy", eligible, lambda te: _side_of(ofi[te]), quotes, rows, predictions,
        query_start, fetch_time, capture_start, seals, score_limit=N_MAX,
    )
    scored_preview = [item for item in strategy_attempts if item.status == "SCORED"]
    stop_time = study_stop_mark(
        [item.te for item in scored_preview], calendar, N_MAX,
    )
    if len(scored_preview) >= N_MAX:
        stop_reason = "SCORED_2000"
    else:
        stop_reason = "CALENDAR"
    _verify_stop_claim(claimed_scored, claimed_stop_time, len(scored_preview), stop_time, stop_reason)
    study_marks = [te for te in calendar if te <= stop_time]
    eligible = [te for te in eligible if te <= stop_time]
    ofi = {te: level for te, level in ofi.items() if te <= stop_time}
    supplied_set = set(supplied)
    for te in calendar:
        if te <= stop_time:
            continue
        if te in supplied_set:
            diagnoses[te] = "OUT_OF_WINDOW"
        else:
            diagnoses.pop(te, None)
    unknown, considered, omitted = _coverage_counts(study_marks, diagnoses)
    coverage_blocked = considered > 0 and Decimal(unknown) / Decimal(considered) > Decimal("0.05")

    rng = LCG(seal["random_sign_seed"])
    random_sides = {}
    for te in eligible:
        state = rng.next()
        random_sides[te] = 1 if state % 2 == 1 else -1
    random_attempts, random_contrib, random_open = simulate_path(
        "random", eligible, lambda te: random_sides[te], quotes, rows, predictions,
        query_start, fetch_time, capture_start, seals,
    )
    counts = {"zeros": 0, "fills": 0, "excluded": 0, "paired": 0}
    paired = []
    for te in eligible:
        left = strategy_contrib[te]
        right = random_contrib[te]
        if left[0] != "number" or right[0] != "number":
            counts["excluded"] += 1
            continue
        counts["paired"] += 1
        if left[1] == 0:
            counts["zeros"] += 1
        else:
            counts["fills"] += 1
        if right[1] == 0:
            counts["zeros"] += 1
        else:
            counts["fills"] += 1
        paired.append(left[1] - right[1])
    baseline = None
    if paired:
        baseline = sum(paired, Decimal("0")) / Decimal(len(paired))
    scored = [item for item in strategy_attempts if item.status == "SCORED"]
    loss_breach = any(item.P < -LOSS_CAP for item in scored)
    opened = [
        item for item in strategy_attempts
        if item.side != 0 and item.status != "ONE_POSITION"
    ]
    failed = [
        item for item in opened
        if item.status in ("MISSING_ENTRY", "UNFILLED_DEPTH", "ADVERSE_GAP", "UNSCORABLE")
    ]
    failure_blocked = len(opened) > 0 and Decimal(len(failed)) / Decimal(len(opened)) > Decimal("0.05")
    p_p = null_centered_p([item.r for item in scored], seed=seal["bootstrap_seed"])
    p_s = null_centered_p([item.s for item in scored], seed=seal["bootstrap_seed"])
    label = presentation_label("FINAL_STUDY", acceptance_label(
        len(scored), p_p, p_s, coverage_blocked or failure_blocked, loss_breach,
    ))
    return SliceResult(
        attempts=strategy_attempts + random_attempts,
        eligible=eligible,
        random_sides=random_sides,
        contributions={"strategy": strategy_contrib, "random": random_contrib},
        baseline_mean=baseline,
        baseline_counts=counts,
        scored_strategy=scored,
        p_P=p_p,
        p_S=p_s,
        acceptance_label=label,
        diagnoses=diagnoses,
        ofi=ofi,
        coverage_unknown=unknown,
        coverage_considered=considered,
        attempt_failures=len(failed),
        attempt_total=len(opened),
        failure_blocked=failure_blocked,
        alpha_evidence=False,
        max_open={"strategy": strategy_open, "random": random_open},
        scheduled=study_marks,
        omitted=omitted,
        role="FINAL_STUDY",
        stop_reason=stop_reason,
        stop_time=stop_time,
    )


def _side_of(level):
    if level > 0:
        return 1
    if level < 0:
        return -1
    return 0
