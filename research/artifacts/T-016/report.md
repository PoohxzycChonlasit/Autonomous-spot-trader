# T-016 H5-FUND signal count (IS only, no PnL)

- BTC: {"funding_records": 3288, "first": 1640995200006, "last": 1735660800000, "raw_signal_settlements": 177, "raw_2023": 73, "raw_2024": 104, "trades": 32, "trades_2023": 16, "trades_2024": 16, "trades_per_month": 1.333, "extrapolated_oos_21m": 28.0, "likely_ge_30": false}
- ETH: {"funding_records": 3288, "first": 1640995200006, "last": 1735660800000, "raw_signal_settlements": 92, "raw_2023": 10, "raw_2024": 82, "trades": 15, "trades_2023": 4, "trades_2024": 11, "trades_per_month": 0.625, "extrapolated_oos_21m": 13.1, "likely_ge_30": false}

Notes: thresholds point-in-time from prior 365d S values (>=300d history), linear-interp 10th pct; entry next 00:00 UTC; 5d hold no overlap; no prices/returns used. Data fetched 2022-01-01..2024-12-31 only.