# T-033 Free non-price daily data sources (Market Scout, read-only)
Checked: 2026-10-16 21:01 ICT. Raw responses: *.out in this folder. No state.db writes.

| Source | Data | Free/reachable | Terms | Point-in-time | Release time (ICT) | Verdict |
|---|---|---|---|---|---|---|
| Binance USD-M public API /fapi/v1/fundingRate | BTCUSDT funding rate, 8h | VERIFIED (200) | Terms page unreadable (202) -> UNKNOWN | Likely PIT: each value carries a settled fundingTime timestamp (INFERENCE) | 07:00/15:00/23:00 | CONDITIONAL; note H5-FUND already SHELVED |
| DefiLlama stablecoins API | Total stablecoin supply, daily | VERIFIED (200) | Licence is "personal, non-commercial"; official public API allowed; clause 8 also bans "automated means... for any purpose" -> AMBIGUOUS | Not PIT; history may be backfilled (INFERENCE) | 07:00 daily snapshot (INFERENCE) | NEEDS TERMS CLARIFICATION |
| Coin Metrics Community API | On-chain (active addresses etc.), daily | VERIFIED (200) | Terms page now redirects to talos.com -> UNKNOWN | Revisions possible (INFERENCE) | Day D available D+1 (INFERENCE) | UNKNOWN |
| Blockchain.com charts API | BTC tx count, daily | VERIFIED (200) | Terms not parsed -> UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |
| alternative.me Fear & Greed API | Sentiment index, daily | VERIFIED (200) | Not checked | Values timestamped daily | 07:00 | REJECT: index is mostly price/volatility-derived (T-026) |

Conclusion: no source passes all four checks (free, permitted, PIT, release time) as VERIFIED. No experiment opened; counter stays 6.
