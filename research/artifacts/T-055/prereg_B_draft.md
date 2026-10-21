# T-055 Pre-registration DRAFT -- three intraday candidates (A trend-pullback+delta, B range-MR+VWAP/liquidity, C vol-breakout+liquidity), ETHUSDT perp (BTCUSDT research-only)
Author: Quant Researcher. Written 2026-10-22 ~01:45 (UTC+7). Status: DRAFT, NOT RUN, NO TRADE. Documentation only:
no data downloaded, no signal/threshold/return computed, no network used to write it (local files only).
No live API (fapi), no keys, no orders, no testnet. The owner's prior is NO EDGE, and so is the author's.
File name kept as "prereg_B_draft" (originally the single candidate "B" = VWAP pullback + delta). After the scope
expansion that candidate is relabelled **A** below. Old candidate "A" (L2/OFI) is DATA BLOCKED (section 3).

Inputs read (sha256):
- artifacts/T-053/prereg_r4.md 72dd61af6991869eaaca36c800273923c35000ee4149748af26dad7484ab81c1 (format and rules mirrored)
- artifacts/T-053/run_r3/family_pvalues.json 3fa9c343caa089a5485f62d741921ec198272fe39b01f6411e98f584fa5c1bba
- /workspace/artifacts/T-056/orderflow_data_mapping.md 7c7fc1a9eedc5ab31c820cf758912e5b5139e08d5a6e7815b384b5a6353f5434
  (NOTE: the file is NOT at autonomous-ai-trading-team/artifacts/T-056/ as specified. The copy used is at /workspace/artifacts/T-056/.)

## 1. Product / constraints (as in r4)
Binance USD-M perpetual. ETHUSDT is the only tradable symbol. BTCUSDT is INFEASIBLE: min notional 50 x (1.0% + 0.95%) =
$0.975 > $0.50. BTC is run with the same rules for research only. It gets no label, no m slot and no influence on selection.
LONG and SHORT, symmetric rules. 1x isolated in the main test. One position at a time per candidate, flat by 23:55 UTC.
Max loss $0.50 per position, including fees, spread/slippage, gaps and funding.

## 2. Hypotheses and economic rationale (honest)
Common grid: decisions at each 5m bar close t, using only data with timestamp <= t (bars closed at or before t). Entry at
the open of the next 5m bar. Session VWAP = cumulative sum(typical price x volume) / sum(volume) from 00:00 UTC to t,
from 5m klines. Entries are allowed from 01:00 UTC (so VWAP has >= 12 bars) up to 23:55 - H. Exits are forced by 23:55 UTC.
Regime and ATR inputs: ATR14 on 1h bars closed <= t. "Trend" = slope of the 1h EMA50 over 6 closed 1h bars.

### Candidate A -- regime-filtered VWAP trend pullback (+ executed-trade delta)
- H_A0 (baseline, price/volume only). Trend regime: |EMA50 slope| > IS pX (X locked on IS).
  LONG: slope > 0, close > VWAP for >= 6 of the last 12 bars, then a pullback where the bar low touches VWAP +/- 0.25 x ATR5m,
  and the bar closes back above VWAP. SHORT is the mirror image.
- H_A1 = H_A0 plus a delta confirmation. Taker delta per 5m bar = sum(qty | is_buyer_maker = false) - sum(qty | is_buyer_maker = true),
  from aggTrades with transact_time <= t. LONG requires delta over the pullback bar > 0 AND CVD over the last 6 bars rising (z > IS
  threshold, normalised by trailing 1-day volume). SHORT is the mirror image.
- Rationale: in a trend, VWAP is a widely used execution benchmark. Pullbacks to it may attract passive and institutional flow
  in the trend direction. Aggressive taker buying or selling at the pullback indicates resumption rather than reversal.
- Doubt: public, crowded, extensively data-mined pattern. Gross needs > 0.40%. Expected NO EDGE.

### Candidate B -- range mean reversion + VWAP/liquidity
- Range regime: |EMA50 slope| < IS pY AND 1h ATR percentile < IS pZ.
  SHORT when close > VWAP + k x session sigma(VWAP-deviation) and the bar is an up-close with taker delta <= 0 (absorption).
  LONG is the mirror image. "Liquidity" = kline-based (5m quote volume vs trailing 1-day median >= IS threshold, i.e. a liquid enough
  tape). bookDepth +/-1% notional is reported descriptively only. It exists only from 2023-01-01, so it does not cover all of IS.
- Price/volume baseline B0 = the same rule without the delta/absorption condition.
- Rationale: in low-trend regimes, deviations from VWAP revert because inventory-providing flow fades extremes.
  Doubt: the reversion size in a range is often < 0.4% plus a 1.0% stop. Negative skew. Expected NO EDGE.

### Candidate C -- volatility breakout + liquidity state
- Compression: 5m-ATR(12) / 5m-ATR(288) < IS pW. LONG on a close above the 24-bar high with 5m quote volume > IS pV of
  trailing-day bars ("liquidity state" = volume expansion). SHORT is the mirror image.
- Price/volume baseline C0 = breakout without the volume/liquidity filter.
- Rationale: volatility clusters. Breaking out of compression with participation may start a range expansion that exceeds costs.
  Doubt: false breakouts dominate intraday. Prior NO EDGE (T-021 H6-NR7BO OOS CI was entirely < 0).

## 3. Data status
- Usable (Vision, files dated <= 2026-09-30 only): um 5m klines, markPriceKlines, monthly fundingRate, daily aggTrades
  (is_buyer_maker, first/last_trade_id, ms timestamps, VERIFIED by Scout), metrics (descriptive only).
- DATA BLOCKED: old Candidate A (L2/OFI). Vision has no diff-depth/L2. bookDepth is aggregate +/-1..5% snapshots and bookTicker is
  L1 for 2023-05-16..2024-03-30 only. USD-M liquidation data does not exist on Vision (COIN-M only). Any feature that needs L2 or
  liquidations is dropped, and that candidate falls back to its price/volume baseline.
- Previously "Candidate C" (deferred) is superseded by the current C above.
- bookDepth 2024-06-12 is defective (near-empty), and 2023-02-08/09 are missing. Descriptive use only.
- Correlated order-flow features (delta, CVD, metrics taker ratio, absorption) count as ONE piece of evidence. No candidate may claim
  "multiple confirmations" from them.

## 4. Splits / walk-forward
- IS 2021-12-01..2024-06-30 (threshold locking). OOS 2024-07-01..2026-09-30. Never read data after 2026-09-30.
- Walk-forward folds (chronological, identical for every candidate, baseline and random entry). Thresholds are locked once on IS
  and NOT refit. OOS is split into 9 quarterly folds: 2024Q3 .. 2026Q3. Results are reported per fold. Paired tests use the same folds.
- HOLDOUT (> 2026-09-30) is untouched. It gets ONE single run, only for a walk-forward survivor, only after a Validator PASS, with
  frozen code (sha256 recorded before the run).
- Percentile thresholds use IS percentiles from a fixed grid: p70/p80/p90 for filters, k in {1.5, 2.0}. Selection is by IS mean
  net at stress only, and the chosen values are written to a frozen config (sha256) before OOS is loaded.

## 5. Holds and multiplicity (Holm, family continues from m = 11)
Holds (preregistered, no selection after OOS):
- A: 1h and 4h (two holds).
- B: 1h only (mean reversion is a short-horizon thesis).
- C: 4h only (breakout needs time to expand).
New slots (side-pooled, ETH only): A0x1h, A0x4h, A1x1h, A1x4h, B1x1h, Cx4h = 6.
**New m = 11 + 6 = 17.** The existing 11 are listed in T-053 r4 (9 from family_pvalues.json + T-053 r4 1h/4h).
- B0 and C0 baselines are NOT tested for significance. They are comparators only, used in the paired gate, so they get no slot.
  (A0 has a slot because it was originally preregistered as its own hypothesis, H_B0.)
- Random-entry baselines, BTC, per-side, per-regime and the risk/leverage study get no slot.
- A CANDIDATE needs raw p < 0.05 AND Holm-adjusted p < 0.05 at m = 17. If more candidates are added later, m grows. It never shrinks.

## 6. Entry / exit / no-trade (all candidates)
- Entry at the next 5m open after the signal bar. Initial stop FIXED at 1.0% (LONG entry x 0.990, SHORT entry x 1.010), checked
  against bar low/high.
- Thesis invalidation (checked at 5m closes, exit at next open):
  - A: close on the wrong side of VWAP by > 0.25 x ATR5m, or the trend-regime flag lost.
  - B: the regime flips to trend, or the deviation extends to 2k (the range broke).
  - C: close back inside the pre-breakout range.
- Time exit at H. Forced flat at 23:55 UTC.
- No trade when:
  - a position is open;
  - in the first hour of the UTC day;
  - within +/-10 min of a funding settlement (calc_time);
  - during excluded days or missing data (section 8);
  - on a size skip;
  - when the delta window has a trade_id gap (A1/B only, section 8).
- If the same bar hits both the stop and the exit, assume the stop fires first (conservative).
- Gap-through: if a bar opens beyond the stop, fill at that open moved a further 0.40% adverse. Every gap over 1.5% is listed separately.

## 7. Sizing / costs / funding (as r4)
- q = the smallest multiple of 0.001 ETH (EMPIRICAL from aggTrades; exchange filter UNVERIFIED) such that q x entry >= $20.
  Require q x entry <= $25.6, else SKIP. Pre-trade check: N x (1.0% + 0.95%) <= $0.50. The 0.95% is used ONLY for sizing.
- P&L uses 0.20% base / 0.40% stress round trip on actual notional, plus ACTUAL funding for each Vision fundingRate calc_time inside
  the hold (q x mark x rate; rate > 0 means long pays). Reserves are never deducted.
- Gates:
  - Zero trades with realised loss > $0.50.
  - Size skip rate > 5% of signals = FAIL.
- BTC: the same arithmetic gives INFEASIBLE. It is reported anyway, at N = $50 notional, labelled INFEASIBLE.

## 8. Missing data / PIT
- The r4 missing-data rule applies unchanged. Days with > 5% of expected rows missing in the required 5m klines (> 14 of 288) are
  EXCLUDED. For aggTrades: a missing daily file excludes the day. Other decisions with missing required inputs are SKIPPED.
  There is no imputation and no ffill.
- If excluded days > 5% of OOS days (> 41 of 822), the result is DATA BLOCKED.
- Applied identically to IS, OOS, baselines and random entry. The random baseline draws only from eligible bars.
- trade_id gap rule (A1, B): within the delta window [t - 6 x 5m, t], if any aggTrade has first_trade_id != previous
  last_trade_id + 1, the decision is SKIPPED, for the variant AND for its baseline on the same bar, so the comparison stays paired.
  - Report gap counts per day/period and the number of skipped decisions.
  - Cause UNKNOWN (51 gaps on ETH 2024-03-01). If gap-skips > 5% of signals, report that as a limitation. If > 20%, A1/B are DATA BLOCKED.
- Timestamps: per-file digit-count detection (13 = ms, 16 = us). Fail closed on mixed/unknown units. Test contiguity at the 2024-12/2025-01 boundary.
- PIT: aggTrades and klines are exchange-time records. The Vision publication process is not verified, so the run is PIT_UNVERIFIED.
  The label is capped at PROVISIONAL.
- Metrics (descriptive only) use the r4 +5m lag.

## 9. Gates for CANDIDATE (per slot)
1. OOS mean net at STRESS (with funding) > 0, and Holm-adjusted p < 0.05 at m = 17. Test: moving-block bootstrap, 24-trade blocks,
   10,000 resamples, seed 55, mean-centred.
2. IS mean net at stress > 0.
3. Incremental test:
   - A1 must beat A0: the paired difference on shared eligible bars / the same OOS folds must be > 0, block-bootstrap p < 0.05.
     Gate only. The A1 slot itself is still in Holm.
   - Likewise B1 vs B0 and C vs C0.
   - A filter that does not beat its baseline means NO EDGE for that filter, even if the baseline is significant.
4. OOS mean > the 95th percentile of a random-entry baseline: 1000 seeds (0..999), same n, side mix, hours, exits, costs, funding,
   skip rules, non-overlapping.
5. No-lookahead checks: shifting inputs +1 bar must not materially improve results. Truncating at 2 cut points must give
   byte-identical earlier decisions.
6. Zero loss-cap breaches. Size skips <= 5%. n >= 99 OOS trades per hold (r4 power calculation: sigma 1.2%, delta 0.30%),
   else INSUFFICIENT_SAMPLE.
7. Fold stability: positive mean in >= 5 of 9 OOS folds (reported; required for CANDIDATE).
Labels: NO EDGE / PROVISIONAL / CANDIDATE / INSUFFICIENT_SAMPLE / DATA BLOCKED / INFEASIBLE (BTC). The Validator decides.

## 10. Required metrics (per candidate x hold x side-pooled, plus per-side, per-fold, per-regime)
- n, trades/day, net EV per trade (%, $) at 0.20% and 0.40%, gross, funding column.
- Win rate, avg win / avg loss, profit factor.
- Max drawdown ($ and % of $100), worst trade vs cumulative gains (worst trade / sum of winners).
- Per-regime results (trend-up / trend-down / range / high-vol, using the IS-locked flags).
- EVERY losing fold and losing calendar month listed (no omission).
- Exit-reason mix (stop / invalidation / time / EOD). Gap list > 1.5%. Skip counts by type.

## 11. Risk-control study (separate; NO m increment; NOT used for candidate selection)
- Run only on slots that already passed gates 1-7, or descriptively on the A0 baseline if none passed. Fixed, preregistered menu,
  no tuning on OOS:
  - fixed fractional (risk 0.5% of equity per trade, within the $0.50 cap);
  - vol-adjusted size (target 1x ATR risk, capped at $25.6);
  - drawdown-aware reduction (halve size after a -3% equity drawdown, restore at a new high);
  - high-watermark giveback exit (exit when open PnL falls 50% from its peak after reaching +0.5%);
  - initial 1.0% stop vs trailing 1.0% stop (activated at +0.5%).
- Leverage 5x/10x/20x, offline simulation only. Isolated liquidation distance including the 1.25% clearance fee is about 18% / 8.4% / 3.4%
  (inputs VERIFIED in r2/r4; distances approximate).
  - A) Equal notional: $ P&L is identical to 1x. Report margin used, margin ROI and liquidation-distance headroom vs the 1.0% stop
    plus the worst gap. Flag any bar whose adverse move from entry is >= the liquidation distance.
  - B) Equal margin (notional x5/10/20): labelled OUTSIDE_RISK_LIMITS (breaches the $0.50 cap by construction). Reported for information only.
  - Report account return % (net PnL / start-of-day equity, $100) separately from margin ROI (net PnL / posted margin).
    Margin ROI must never be quoted as account return.

## 12. Deliverable spec
1. One ranked evidence table. Rows: A0-1h, A0-4h, A1-1h, A1-4h, B1-1h, C-4h (ETH), plus BTC rows (INFEASIBLE) and the random/baseline
   reference rows. Columns: n, OOS EV@0.20/0.40, raw p, Holm p, paired delta vs baseline (p), random-baseline percentile,
   folds positive /9, maxDD, worst trade / gains, skip rates, label.
   Ranked by Holm p, then OOS EV at stress.
2. The next smallest task, stated in one line. Default if no survivor: "Close family at m=17, record NO EDGE, no holdout run."
   If there is a survivor: "Validator review, then one holdout run of the frozen config."

## 13. Doubts (honest)
- Prior NO EDGE for all three. VWAP pullback, VWAP reversion and compression breakout are public and heavily mined. The 0.40%
  stress hurdle is ~0.3-0.5 sigma of the 1h move.
- A fixed 1.0% stop is tight vs 4h ETH noise. B has negative skew. C has a history of failure (H6).
- Researcher degrees of freedom: VWAP band, ATR multiples, EMA50, 6-bar windows and the percentile grid are judgment calls, fixed here.
  The IS grid search itself inflates IS results.
- The delta/CVD signal from aggTrades does not distinguish liquidations from voluntary flow. The trade_id gaps (cause unknown) may
  bias delta.
- The "liquidity state" is a volume proxy, not book liquidity (L2 blocked; bookDepth starts 2023 and is aggregate only).
- n >= 99 at 1h may be reachable, but the filtered A1/B variants may be INSUFFICIENT_SAMPLE.
- The 0.001 lot step is empirical, not an exchange-filter read. ETH > ~$5,600 would break sizing.
- Four of the prior family p-values are CI-estimated (r4 limitation, carried over).
- PIT_UNVERIFIED caps the label at PROVISIONAL. Results can never be better than PROVISIONAL without PIT verification.
- The scope expanded mid-draft (single candidate to three). m = 17 was chosen to stay small. Adding holds or variants later must
  increase m.
