# T-044 Binance Spot API digest (Market Scout)
Source: https://github.com/binance/binance-spot-api-docs (master), raw files in src/, fetched 2026-10-16T23:13:56+07:00. No key, no signed request.
VERIFIED (verbatim from docs):
- PRICE_FILTER minPrice/maxPrice/tickSize, 0 disables rule (filters.md L38-50)
- LOT_SIZE minQty/maxQty/stepSize (filters.md L129-141)
- NOTIONAL applyMinToMarket; MARKET uses reference price or avgPriceMins VWAP (filters.md L184-195)
- PERCENT_PRICE_BY_SIDE BUY: price within avg*bidMultiplierDown..bidMultiplierUp; SELL: askMultiplierDown..askMultiplierUp (filters.md L92-127)
- MAX_NUM_ORDERS counts algo+normal open orders per symbol (filters.md L255-258)
- 429 = rate limit; 418 = auto IP ban after ignoring 429; bans 2 min to 3 days; Retry-After seconds; limits per IP not key; X-MBX-USED-WEIGHT-* and X-MBX-ORDER-COUNT-* headers (rest-api.md L132-145, L215-239)
- HTTP 5XX: do NOT treat as failure, execution status UNKNOWN (rest-api.md L141-143)
- -1021 INVALID_TIMESTAMP: outside recvWindow or >1000ms ahead; recvWindow default 5000ms, max 60000 (errors.md L70-73; rest-api.md L309-319)
- -2010 NEW_ORDER_REJECTED, -2011 CANCEL_REJECTED, -2013 NO_SUCH_ORDER (errors.md L427-437)
- newClientOrderId unique among open orders; reuse accepted only after previous filled (rest-api.md L2160)
- Order types: LIMIT, MARKET, STOP_LOSS, STOP_LOSS_LIMIT, TAKE_PROFIT, TAKE_PROFIT_LIMIT, LIMIT_MAKER (enums.md L91-97)
- User Data Stream: subscribe via WebSocket API with API key; REST listenKey endpoints POST/PUT/DELETE /api/v3/userDataStream removed from 2026-02-20 07:00 UTC (user-data-stream.md; CHANGELOG.md 2026-01-21)
- Testnet base https://testnet.binance.vision/api (testnet/rest-api.md L83)
INFERENCE: recovery after timeout/5XX = query by origClientOrderId before any retry. Per-endpoint weights must be taken from live exchangeInfo rateLimits + headers, not hard-coded.
UNKNOWN: weight numbers per endpoint not transcribed here; testnet/mainnet filter differences must be compared live.
