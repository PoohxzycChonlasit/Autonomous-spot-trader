# Autonomous Spot Trader · Paperbot

> **📍 Offline replay · Simulated orders**

A Python and SQLite engineering prototype for replaying bars, simulating order lifecycle events, and recovering state after a restart. The entry fixture is deliberately labelled NOT_A_STRATEGY.

[Workflow](#workflow) · [What to know](#what-to-know) · [Start here](#start-here) · [Document index](#document-index)

---

## Workflow

Documented flow; scope and evidence limits are listed below.

```mermaid
flowchart TD
    A["Synthetic or local CSV bars"]
    B["Validate and fail closed"]
    C["Fixture signal and risk checks"]
    D["Simulated order manager"]
    E["SQLite journal and recovery"]
    A --> B --> C --> D --> E
```

**In order:** Synthetic or local CSV bars → Validate and fail closed → Fixture signal and risk checks → Simulated order manager → SQLite journal and recovery.

## What to know

- **Validation:** Rejects stale, duplicate, out-of-order, incomplete, or malformed bars.
- **Order lifecycle:** Journals decisions and intents, deduplicates known work, and halts if restart reconciliation leaves an unresolved order.
- **Paper runtime:** The later G-07 addendum records PAPER/REPLAY-specific disabled controls. Do not assume every baseline risk control runs in that mode.
- **Platform evidence:** Historical checks name Python 3.13.5 in the test environment; Windows with the 3.12 target remains unverified.

## Start here

Begin with the archived README for the exact fixture and test commands. Compare the deterministic SQLite journal and crash/recovery tests before changing behavior. This project does not need exchange keys or network access, and the documented scope excludes testnet and live orders.

## Document index

| Open | File |
| --- | --- |
| G-07 PAPER/REPLAY control decisions | [`docs/ADDENDUM_owner_decision_2026-10-22.md`](docs/ADDENDUM_owner_decision_2026-10-22.md) |
| Paper runtime configuration | [`paperbot/runtime/runtime_config.json`](paperbot/runtime/runtime_config.json) |
| Previous README (immutable reference) | [View at `b99a7d2`](https://github.com/PoohxzycChonlasit/Autonomous-spot-trader/blob/b99a7d237cbdca7f4d2fa8473abcda2dfba28150/README.md) |
