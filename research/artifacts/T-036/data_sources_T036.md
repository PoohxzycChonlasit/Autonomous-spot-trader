# T-036 — Binance funding & Coin Metrics Community: usage rights / point-in-time
Owner: Market Scout | Fetched: see fetched_at.txt (ICT) | Read-only, no keys, no holdout access

## Binance /fapi/v1/fundingRate
- Access: HTTP 200, public, no key (VERIFIED, funding_sample.json). Fields: fundingTime, fundingRate, markPrice, rateType.
- Historical availability: endpoint paginates by startTime/endTime (REPORTED from Binance docs; docs page returned 202 JS challenge, not re-verified).
- Point-in-time: each record is a settled rate stamped at settlement time (8h). Settled values are not expected to be revised (INFERENCE; no revision log found). Publication = fundingTime, so a signal may only use rates with fundingTime < decision time.
- Usage rights: UNKNOWN. binance.com/en/terms returned 202 (bot challenge); not bypassed. HTTP 200 on the API is NOT a licence.
- Constraint (Quant): collecting funding requires a short; spot long-only can only use it as a signal. Ties to SHELVED H5-FUND.

## Coin Metrics Community
- GitHub data repo (coinmetrics/data): licence CC BY-NC 4.0 (VERIFIED, cm_license.txt, cm_readme.md). Non-commercial use with attribution.
- Community API (community-api.coinmetrics.io): HTTP 200, no key (VERIFIED, sample PriceUSD). API terms: UNKNOWN; coinmetrics.io/terms-of-use redirects to talos.com, and Talos /legals/terms was not reviewed in full.
- Point-in-time: NOT verified. Network metrics are recomputed and can be revised; the community data carries no as-of/vintage field (INFERENCE). Use would need its own snapshot vintages going forward.
- PriceUSD is price-derived (T-026 applies).

## Verdict
No source passes all four criteria. Binance funding: rights UNKNOWN, PIT likely. Coin Metrics: rights partially VERIFIED (CC BY-NC for repo data, whether our paper-trading research counts as "NonCommercial" is UNKNOWN), PIT NOT verified.
Result: NO_ELIGIBLE_SOURCE (unchanged). Experiment counter: 6. Status: NO TRADE.
Next safe step (owner decision): read Talos /legals/terms and Binance Terms manually in a browser, or confirm non-commercial status.
