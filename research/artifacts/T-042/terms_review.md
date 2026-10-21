# T-042 — Binance Vision Dataset Terms Review
Mission: M-100-001 (owner-triggered). Author: Market Scout. No account, no key used.
Fetched: 2026-10-16T22:50:48+07:00 (see fetched_at.txt)
Source URL: https://raw.githubusercontent.com/binance/binance-public-data/master/TERMS_AND_CONDITIONS.md
(linked from README "Dataset Terms" section; repo https://github.com/binance/binance-public-data)
Terms version: "Version: 1.0", "Last Updated: August 26, 2026"

## VERDICT
- Historical personal non-production research (backtest) on funding rate + klines: **QUALIFIES** (VERIFIED, cl. 4.1)
- Live / production / automated order generation incl. API or live feed: **DOES NOT QUALIFY under these terms** (VERIFIED, cl. 4.2); API rights governed separately by Binance Terms of Use — UNKNOWN (T-036)
- Paper trading on testnet driven by these datasets: **UNCLEAR** (not addressed verbatim)

## Verbatim evidence
- 2.1 "Binance publishes historical market data, order book metrics, trade flow logs, and related indicators (the "Datasets") made available through data.binance.vision"
- 3.1 "Datasets are provided to you under the Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International Public License ("CC BY-NC-SA 4.0")"
- 3.4 "Commercial licensing is strictly excluded under this agreement"
- 4.1 "Permitted non-commercial uses are limited to academic research, non-monetized open educational projects, algorithmic historical backtesting for purely personal non-production research, and non-commercial open-source data science evaluations."
- 4.2 "You shall not use the Datasets for live proprietary trading execution, automated commercial order generation, or signal distribution to third parties for direct or indirect compensation."
- 4.5 redistributed derivative work must attribute Binance Vision and stay CC BY-NC-SA 4.0
- 1.2 terms are "supplemental to, form part of and are subject to the Binance Terms of Use"
- 5.2 "Third-party data may be subject to separate proprietary rights"
- 7.2 no scraping/continuous queries circumventing rate limits

## Data availability (VERIFIED, public S3 listing, no key)
- funding: prefix data/futures/um/monthly/fundingRate/BTCUSDT/ (from 2020-01) — funding_listing.xml
- klines: prefix data/spot/monthly/klines/BTCUSDT/1h/ — kline_listing.xml

## Caveats
- Clause 4.1 covers "Datasets"; funding rate and klines are listed under data.binance.vision, so INFERENCE that they are Datasets under 2.1.
- "purely personal": owner-run research for own account is INFERENCE; owner should confirm.
- Point-in-time: archive LastModified dates (e.g. 2023) post-date data periods; revisions possible — UNKNOWN, Validator to assess.
- Binance Terms of Use (1.2) not reviewed here.
