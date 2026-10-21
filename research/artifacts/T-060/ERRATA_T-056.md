# ERRATA for T-056 feature_coverage_by_date (written in T-060; T-056 files not modified)
- T-056 marked ETHUSDT aggTrades 2022-09-11, 2022-09-12 and 2022-09-13 as present and "good". The basis was listing and size, with contents unsampled; T-056 labelled row completeness UNKNOWN.
- VERIFIED in T-060: those files contain every row exactly twice (dup ratio 0.50). Their content is defective even though existence and size looked normal. The duplication makes them larger, so a small-size heuristic could not catch it.
- VERIFIED in T-060: ETH and BTC aggTrades on 2022-09-06 lack rows in 4–5 5m bars where klines show volume, with single trade_id skips of 228,014 and 85,320 ids. Content is incomplete for part of that day.
- No other IS aggTrades day (ETH or BTC, 2021-12..2024-06) has duplicate rows. OOS coverage was not re-checked.
- Recommended future coverage rule: content checks (dedup count, aggTrades vs kline volume) rather than listing/size only.
