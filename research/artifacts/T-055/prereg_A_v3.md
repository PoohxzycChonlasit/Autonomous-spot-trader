# T-055 Candidate A pre-registration v2 -- regime-filtered VWAP trend pullback (+ aggTrades taker delta), ETHUSDT perp
Author: Quant Researcher. Written 2026-10-22 ~01:50 (UTC+7). Status: DRAFT, NOT RUN, NO TRADE. Documentation only.
Supersedes the Candidate A sections of prereg_B_draft.md (sha256 388b95b4b0612fde403450ef136b737fd3bf21d2cdd1fb35a4d4d5ae0df538f3),
which is kept unmodified. Format and rules mirror T-053 prereg_r4.md (sha256 72dd61af...c81c1).
Candidates B (range MR) and C (vol breakout) are NOT in this prereg. They are DEFERRED and get no m slot. If they are
preregistered later, each adds to m.
T-053 is CLOSED (1h NO EDGE, 4h INSUFFICIENT_SAMPLE). See T-053/run_r4/errata_r4.md.

## Binding changes vs draft (Validator)
1. OI rule: **Candidate A uses NO open-interest input** (and no metrics field) in any signal, filter, threshold or exit. The OI = 0
   issue from T-053 therefore cannot affect A. Rule kept for any future use: if OI is ever used, OI <= 0 is treated as missing
   and the decision is skipped, both in IS threshold computation and at signal time.
2. trade_id-gap gate: if > 5% of signals are skipped because of a trade_id gap, the result is DATA BLOCKED (was 20%).
3. A0 keeps its Holm slot (Validator approved). **m = 13.**
4. Liquidity proxy removed entirely. No volume/liquidity-state filter in A0 or A1. bookDepth is not used.
5. Fixed-fractional sizing (risk study only): if the computed notional is < $20, the trade is SKIPPED (never rounded up).

## Product / constraints
Binance USD-M ETHUSDT perpetual, LONG and SHORT, symmetric. 1x isolated, one position at a time, flat by 23:55 UTC.
Max loss $0.50 per position, all-in. BTCUSDT is INFEASIBLE (50 x 1.95% = $0.975 > $0.50). It is run with the same rules for
research only: no label, no m slot.

## Hypotheses
- H_A0 (baseline, price/volume only): VWAP trend pullback.
- H_A1: H_A0 plus a taker delta/CVD confirmation computed from aggTrades is_buyer_maker.
- Rationale: in a trend, VWAP is a widely used execution benchmark, so pullbacks to it may draw trend-side flow. Aggressive
  taker flow in the trend direction at the pullback separates resumption from reversal.
- Prior: NO EDGE (public, heavily mined pattern; 0.40% stress hurdle).

## Rules (5m decision grid; only data with timestamp <= t; entry at the next 5m open)
- Session VWAP from 00:00 UTC = sum(typical x volume) / sum(volume), 5m klines closed <= t.
- Entries are allowed from 01:00 UTC through 22:55 UTC (1h hold). All positions are flat by 23:55.
- Trend regime: slope of the 1h EMA50 over the last 6 closed 1h bars, with |slope| > IS percentile pX, X in {70, 80, 90},
  locked on IS.
- LONG (A0): slope > 0; close > VWAP in >= 6 of the last 12 bars; the signal bar low <= VWAP + 0.25 x ATR14(5m); the signal bar
  closes > VWAP. SHORT is the exact mirror image.
- A1 adds:
  - delta(bar) = sum qty(is_buyer_maker = false) - sum qty(is_buyer_maker = true), over aggTrades with transact_time <= t;
  - LONG requires delta(signal bar) > 0 AND the 6-bar CVD z-score > IS threshold z* in {0.5, 1.0};
    z = CVD6 / std of CVD6 over the trailing 288 bars;
  - SHORT is the mirror image.
- Exits:
  - fixed 1.0% initial stop (LONG entry x 0.990, SHORT x 1.010);
  - thesis invalidation: a 5m close on the wrong side of VWAP by > 0.25 x ATR, or the regime flag is lost; exit at the next open;
  - time exit at H;
  - EOD at 23:55 UTC;
  - if the stop and another exit fall on the same bar, the stop applies.
- Gap-through: fill at the open moved a further 0.40% adverse. Gaps over 1.5% are listed separately.
- No trade when:
  - a position is open;
  - before 01:00 UTC;
  - within +/-10 min of a funding calc_time;
  - on an excluded day or with missing inputs;
  - on a size skip;
  - on a trade_id gap (A1 and A0 on the same bar, kept paired).
- Thresholds are chosen from the grids above by IS mean net at stress, frozen in a json (sha256 recorded) before OOS is loaded.

## Hold and multiplicity
One hold only: **H = 1h** (the most trades, the best chance of n >= 99). The 4h hold is dropped to meet the approved m = 13.
Slots: A0x1h, A1x1h. **m = 11 + 2 = 13** (the 11 are as in T-053 r4). CANDIDATE requires raw p < 0.05 AND Holm-adjusted p < 0.05
at m = 13. Random entry, BTC, per-side results and the risk study get no slot.

## Split / walk-forward / holdout
- IS 2021-12-01..2024-06-30. OOS 2024-07-01..2026-09-30, in 9 quarterly folds (2024Q3..2026Q3), the same for A0, A1 and random.
- No refits. Never read data after 2026-09-30.
- No holdout run. The OOS 2024-07-01..2026-09-30 is NOT untouched (T-053 already used it). Data from 2026-10-01 onward is locked
  for forward paper trading only and is not inspected by anyone.
- Hold choice: 1h only, chosen before seeing any A result (more n, matches the owner's day-trading goal). No leakage from T-053 r4:
  a different hypothesis, and r4 used both 1h and 4h. Validator accepted.

## Sizing / costs / funding (as r4)
- q = the smallest 0.001 ETH multiple (EMPIRICAL, not an exchange-filter read) with q x entry >= $20.
  q x entry must be <= $25.6, else SKIP.
- Pre-trade check: N x (1.0% + 0.95%) <= $0.50. The 0.95% is used ONLY for sizing.
- P&L: 0.20% base / 0.40% stress round trip on actual notional, plus ACTUAL funding at each Vision fundingRate calc_time inside the
  hold. A missing mark price at a funding time means the trade is SKIPPED (counted).
- Gates: zero trades with realised loss > $0.50; size skip rate > 5% of signals = FAIL.

## Missing data / gaps / PIT
- The r4 rule applies unchanged: a day with > 14/288 5m kline rows missing, or with a missing aggTrades daily file, is EXCLUDED.
  Other decisions with missing inputs are SKIPPED. No imputation, no ffill.
- If excluded days > 41 of 822 OOS days: DATA BLOCKED.
- trade_id gaps: if any first_trade_id != previous last_trade_id + 1 in [t - 30m, t], SKIP the decision (A0 and A1).
  Counts are reported per day and period. **If gap-skips > 5% of signals: DATA BLOCKED.** Cause UNKNOWN (51 gaps on ETH 2024-03-01).
- Units: per-file 13/16-digit detection, fail closed. Contiguity test at the 2024-12/2025-01 boundary.
- PIT_UNVERIFIED caps the label at PROVISIONAL.

## Gates for CANDIDATE (per slot)
1. OOS mean net at stress > 0, with Holm p < 0.05 at m = 13. Test: moving-block bootstrap, 24-trade blocks, 10,000 resamples,
   seed 55, mean-centred.
2. IS mean net at stress > 0.
3. Incremental test: the A1 - A0 paired difference on shared eligible bars and the same OOS folds is > 0, with block-bootstrap
   p < 0.05.
4. OOS mean > the 95th percentile of a 1000-seed random-entry baseline (same n, side mix, hours, exits, costs, funding, skips).
5. +1-bar perturbation must not materially improve results. Truncation at 2 cut points must give identical earlier decisions.
6. Zero trades losing > $0.50. Size skips <= 5%. Gap-skips <= 5%. n >= 99 OOS trades per slot, else INSUFFICIENT_SAMPLE.
7. Positive mean in >= 5 of 9 OOS folds.
- Correlated order-flow features (delta, CVD, metrics taker ratio) count as ONE piece of evidence.
- Labels: NO EDGE / PROVISIONAL / CANDIDATE / INSUFFICIENT_SAMPLE / DATA BLOCKED / INFEASIBLE (BTC). The Validator decides.

## Required metrics
- n; net EV at 0.20% / 0.40% (% and $); gross; funding.
- Win rate; avg win / avg loss; profit factor.
- Max drawdown ($ and % of $100); worst trade vs cumulative gains.
- Per-side, per-regime (trend-up / trend-down) and per-fold results. Every losing fold and month listed.
- Exit-reason mix, gap list, and all skip counts by type.

## Risk-control study (no m increment; not used for selection)
- Fixed menu:
  - fixed fractional at 0.5% of equity risk (notional < $20 = SKIP; capped at $25.6);
  - vol-adjusted size (same floor and cap);
  - halve size after a -3% drawdown;
  - high-watermark giveback (exit on a 50% giveback after +0.5%);
  - initial vs trailing 1.0% stop. Trailing/partial exits are reduce-only; the stop moves only toward profit, never widens;
    exit state persists across restart.
- Leverage 5x/10x/20x, offline only. Liquidation distance including the 1.25% clearance fee is about 18% / 8.4% / 3.4%.
  - A) Equal notional: $ P&L identical. Report margin, margin ROI and liquidation headroom vs stop + worst gap.
  - B) Equal margin: labelled OUTSIDE_RISK_LIMITS.
  - Any leverage level where stop + worst observed gap reaches the liquidation price = FAIL for that level.
  - Account return % (net PnL / $100 start-of-day equity) is reported separately from margin ROI.

## Deliverable
1. A ranked evidence table: rows A0-1h, A1-1h, random reference, BTC (INFEASIBLE). Columns: n, EV@0.20/0.40, raw/Holm p,
   paired delta (p), random percentile, folds positive /9, maxDD, worst/gains, skip rates, label.
2. The next smallest task. If no survivor: "close family at m=13, NO EDGE, no holdout". Otherwise: Validator review, then forward
   paper trading only (no holdout run).

## Doubts (honest)
- Prior NO EDGE. A crowded public pattern. The 1.0% stop vs 1h noise. Grid choices are researcher degrees of freedom.
- Delta cannot separate liquidations from voluntary flow. trade_id gaps (cause unknown) may bias delta, and the 5% gate may block A1.
- The 0.001 step is empirical. PIT is unverified. Four of the family's prior p-values are CI-estimated.
- Choosing 1h over 4h was a judgment call made to keep m = 13. It was fixed before any data was seen.
