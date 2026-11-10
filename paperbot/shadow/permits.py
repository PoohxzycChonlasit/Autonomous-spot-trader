"""Explicit source permits. No live market source is permitted."""


class LiveIngestionDisabled(RuntimeError):
    """The named source has no permission to feed the shadow runner."""


BLOCKER = (
    "Live ingestion is disabled. No written permission authorizes private "
    "recording or retention of the live USD-M fstream bookTicker feed. "
    "A public socket is not that permission. Binance Vision terms and "
    "Binance TH terms are not a substitute. The clarification in "
    "research/artifacts/QR-009/source_evidence.md section 6 is unsent."
)

# Synthetic events created by this repository. They are not an exchange feed.
_SYNTHETIC = {
    "source_id": "offline-fake",
    "kind": "synthetic",
    "live_socket": False,
    "retention": True,
    "note": "Deterministic local events. Not exchange market data and not alpha.",
}


def resolve_permit(source_id):
    """Return the permit dict, or raise when the source is not permitted."""
    if source_id == _SYNTHETIC["source_id"]:
        return dict(_SYNTHETIC)
    raise LiveIngestionDisabled("%s source %r is not permitted" % (BLOCKER, source_id))
