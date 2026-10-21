# T-017 — H5-XSMOM IS signal count (research only)

- Params: params.json frozen 2026-10-15T01:36:44+07:00 (Asia/Bangkok), sha256 03b7e640eda0bcd2d24e3b81be04b1124bdea92881c5aacfe583ba589b7cb577 (re-verified before the count). test_number=5 (H5-FUND shelved on signal count only).
- Data: Binance Vision monthly spot 1d klines, 2022-09..2024-12. 683 candidate USDT symbols from the S3 listing (incl. delisted; stablecoin/leveraged excluded) -> 447 had data in that window; 9,862 zip files, all pass integrity check. Max date loaded 2024-12-31.
- Method: every Monday 2023-01-02..2024-12-30, using the close of the prior day (Sunday). Universe = top 30 by trailing 30d quote volume (needs a full 30 days of history). Holdings = top 2 by 28d return among those with close > SMA50. A trade = a symbol entering holdings. Stops ignored (upper bound).

## Counts (IS 2023-01-01..2024-12-31)
| metric | value |
|---|---|
| rebalances | 105 |
| weeks in cash | 0 (4 weeks held only 1 symbol) |
| distinct position entries | 111 |
| entries/month | 4.62 (range 1–7) |
| extrapolated OOS trades (21 mo) | ~97 -> >=30 likely |
| distinct symbols traded | 78 |
| distinct universe members | 157 |
| universe members delisted within IS | 12: AGIX, BOND, COCOS, FRONT, LOOM, MATIC, MULTI, RNDR, TOMO, UNFI, WAVES, YFII |

## Data issues / caveats
- In-IS delisting = data ends before 2024-12. Several of these are renames or migrations, not true delistings (MATIC->POL, RNDR->RENDER, AGIX->FET merge, TOMO->VIC). Later delistings (after 2024) were deliberately not checked, to avoid using post-2024 information.
- QIUSDT 2023-12 hit one SSL error and was re-downloaded successfully. The download was restarted several times; it skips existing files and every zip validated.
- The stablecoin exclusion list is in params; fiat/gold pairs (e.g. PAXG) are excluded too.
- With 0 cash weeks in 2023–24, the SMA50 filter barely bit in this mostly bull IS period.

No PnL, returns, win rate or price-outcome stats were computed. No data after 2024-12-31 was loaded; OOS and holdout were untouched.
