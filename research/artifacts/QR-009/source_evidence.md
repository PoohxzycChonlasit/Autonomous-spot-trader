# QR-009 source evidence

Access date: 2026-11-10. This note is not part of the QR-003S seal.
No sealed file was modified. No exchange API was called. No message was sent.
Synthetic harness output is not alpha evidence.

The accounting constant `TAKER_RATE = 0.0005` is unchanged.
ETHUSDT `step_size` remains null and UNVERIFIED.
Private retention of the live USD-M fstream bookTicker feed remains BLOCKED.

## 1. Seal check

Re-read on 2026-11-10. Bytes and SHA-256 match the sealed manifest.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `protocol_QR-003S_v1.md` | 16008 | `e609181ea26aa285da8667f890d90335925f529bc46732d7c623d3fe4171f8a3` |
| `seal.json` | 472 | `f42d62b440a3a56f2191650b41136c93c06abb424f9dc151707b9ccbac51733d` |
| `SHA256SUMS` | 165 | `adb322a8640152e05c9d5eefaae8ff55214b7fbdbbbdcecb1a32fff32bec801a` |
| `SHA256SUMS.sha256` | 65 | `a181724ec46e750e27fcec072011a977d9bf61f260917da26e64eb9dd42221cd` |

## 2. Funding direction

Official Binance statement, global Binance Futures, not a Binance TH page:

- Page: Introduction to Binance Futures Funding Rates, FAQ `360033525031`.
- URL: https://www.binance.com/en-AE/support/faq/detail/360033525031
- Accessed: 2026-11-10.
- Scope: Binance Futures perpetual contracts. Binance says it only facilitates the payment and charges no service fee on it.
- Quoted rule: "When the market is bullish, the funding rate is usually positive. Traders with long positions will pay traders on the short side. Conversely, the funding rate will usually be negative when the market is bearish, and traders with short positions will pay traders on the long side."

The same direction is in the Binance Academy glossary "Funding Fees", updated 27 August 2026:

- URL: https://www.binance.com/en/academy/glossary/funding-fees
- Accessed: 2026-11-10.
- Quoted rule: "When the rate is positive, long position holders pay short position holders. When the rate is negative, short position holders pay long position holders."

A Binance Support fee article states the same grid. Funding Rate > 0: the long pays and the short receives. Funding Rate < 0: the long receives and the short pays.

- URL: https://www.binance.com/en-KZ/support/faq/detail/98488a516eb84e3eb34605683dffd554
- Accessed: 2026-11-10.
- Scope named on that page: USDⓈ-Margined notional is number of contracts times trade price. This is the peer payment, not the taker commission.

This matches the sealed formula `funding_pnl = -side * mark * q * rate` for a positive rate: side +1 pays. The sign is not changed. The pages describe the product rule. They are not a per-account funding contract executed for this repository.

## 3. Taker fee

Public USDⓈ-M fee table:

- URL: https://www.binance.com/en-AU/fee/futureFee
- Accessed: 2026-11-10.
- Scope: USDⓈ-M futures. The Regular User row for the USDT Maker/Taker column shows 0.0200% / 0.0500%.
- 0.0500% equals decimal 0.0005. That is the same number as the locked fixture and `TAKER_RATE`.

Conditions on that same table that are not the locked assumption:

- Regular User is under 5,000,000 USD 30-day futures volume, or at least 0 BNB. VIP 1 on that table still shows a 0.0500% USDT taker. VIP 2 shows 0.0400%. Higher VIP rows are lower.
- The USDT column with "BNB 10% off" shows a Regular taker of 0.0450%, which is 0.00045, not 0.0005.
- USDC and USD1 columns on the same row are different from the USDT column.
- The page also advertises a promotion: regular and VIP 1 to 9 users, 0 maker fee and up to 50% off taker fees on U-margined perpetuals during a promotion period. A promotion is not the standard Regular USDT cell.
- Maker rebates for liquidity-provider programs are a different schedule. Taker fees there are described as the standard VIP fees.

The locked constant stays 0.0005. This public Regular USDT cell matches that number. It does not prove the fee this account would be charged. VIP status, BNB payment, and a live promotion were not read from an account. If a later schedule for the actual account differs, the sealed protocol already says fee P&L for the sample is UNKNOWN. No accounting constant was edited.

## 4. Retention of the live fstream bookTicker feed

Developer documentation describes the feed. It does not grant a recording licence.

- Individual symbol book ticker: `wss://fstream.binance.com/public/ws/{symbol}@bookTicker`.
- URL: https://developers.binance.com/en/docs/catalog/core-trading-derivatives-trading-usd-s-m-futures/api/ws-streams/public
- Accessed: 2026-11-10.
- The page says the stream pushes best bid and ask updates. After the CM migration the payload may include `st` (`1` = UM, `2` = CM). It does not say a recipient may store the stream.

Connection behaviour, still not a retention grant:

- URL: https://developers.binance.com/en/docs/products/derivatives-trading-usds-futures/websocket-market-streams/Connect
- Accessed: 2026-11-10.
- A connection lasts 24 hours. The server pings every 3 minutes and disconnects if no pong arrives within 10 minutes. Market-data streams are described as public and usable to drive prices in a front end. "Public" is not permission to keep a private archive.

Binance Terms of Use, last updated 6 May 2025:

- URL: https://www.binance.com/en/terms
- Accessed: 2026-11-10.
- The terms grant a non-exclusive licence to use Binance IP only as necessary to receive the services, for non-commercial personal or internal business use.
- They also prohibit using automated means to access, obtain, copy, or monitor the Platform in order to obtain materials in a manner not purposely provided, and they prohibit downloading, storing, transmitting, or publishing Binance IP.
- The terms do not say that the USD-M fstream bookTicker payload may be privately recorded for a 90-day research archive.

Binance Vision dataset terms are a different product and are not used here. Binance TH terms are not used here.

## 5. Retention gate

BLOCKED. No clause found on the global fstream documentation or the 6 May 2025 Terms of Use establishes permission for this project to record and retain the live USD-M bookTicker feed. API access would not create that permission.

## 6. Clarification request (not sent)

To: Binance Legal / API licensing, through the official channel published for the global Terms of Use.
Subject: Permission to privately record the USD-M fstream bookTicker stream

Please confirm in writing whether a non-commercial research user may privately record and retain the public market-data stream `wss://fstream.binance.com/public/ws/ethusdt@bookTicker` for up to 90 UTC days, solely to score a pre-registered paper study, with no redistribution, no signal service, and no order routing.

The recording would store exchange fields `T`, `E`, `u`, `s`, `b`, `B`, `a`, `A`, and `st` when present, plus a local receipt time. Please state whether this is permitted, forbidden, or permitted only under a separate data licence. This note does not treat a public websocket connection, a Binance Vision licence, or a Binance TH agreement as that permission.

Status: draft only. Not sent.
