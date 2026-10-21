for s in BTCUSDT ETHUSDT; do for iv in 1h 15m; do for m in $(for y in 2025 2026; do for mm in 01 02 03 04 05 06 07 08 09 10 11 12; do echo $y-$mm; done; done); do
[[ "$m" > "2026-09" ]] && continue
f=data/$s-$iv-$m.zip; [ -s $f ] || curl -sf --connect-timeout 15 --max-time 120 -o $f https://data.binance.vision/data/spot/monthly/klines/$s/$iv/$s-$iv-$m.zip || echo FAIL $f; done; done; done; echo DONE
