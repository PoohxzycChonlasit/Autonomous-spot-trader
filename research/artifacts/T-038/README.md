# T-038 — ENGINEERING_TEST
Single unauthenticated GET https://testnet.binance.vision/api/v3/exchangeInfo?symbols=["BTCUSDT","ETHUSDT"] (HTTP 200), retrieved 2026-10-16 22:41:14 +07. No key, no signed endpoint, no POST/DELETE, no orders, no config writes, not routed via Jev.
BTCUSDT: TRADING; tick 0.01; step 0.00001; minQty 0.00001; minNotional 5 (applyMinToMarket=true, avgPriceMins=5)
ETHUSDT: TRADING; tick 0.01; step 0.0001; minQty 0.0001; minNotional 5 (applyMinToMarket=true, avgPriceMins=5)
Order types (both): LIMIT, LIMIT_MAKER, MARKET, STOP_LOSS, STOP_LOSS_LIMIT, TAKE_PROFIT, TAKE_PROFIT_LIMIT
Check vs baseline: BTCUSDT matches recorded filters. Recorded baseline listed only BTC step; ETH step 0.0001 is new info for Risk. $5 min, no-round-up rule unchanged.
