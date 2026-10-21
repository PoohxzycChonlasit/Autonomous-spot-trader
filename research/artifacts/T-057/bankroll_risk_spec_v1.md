# T-057 Bankroll & Risk Specification v1 (documentation only)

Status: SPEC ONLY. No code changes, no data downloads, no exchange calls, nothing run against markets.
Scope: offline, paper-only research for Binance USD-M perpetuals. ETHUSDT = tradable in sim; BTCUSDT = INFEASIBLE.
Hypothetical bankroll: $100. No validated edge exists (T-053 = NO EDGE; T-055 preregistration passed, NOT run).
Every simulation output MUST carry the label: **NOT A PROFIT FORECAST**.

## 0. Hard limits (cannot be loosened by anything in this spec)

| # | Limit |
|---|-------|
| H1 | Max loss per position = **$0.50 all-in, FIXED DOLLAR cap** (not % of equity). Does not grow with equity without separate owner approval. |
| H2 | Stop distance fixed at **1.0%**. |
| H3 | Sizing buffer **0.95%** = 0.40% stress round trip + 0.50% gap reserve + 0.05% funding reserve. Used ONLY for sizing. |
| H4 | P&L accounting uses 0.20% base / 0.40% stress round-trip cost + actual funding (not the 0.95% buffer). |
| H5 | Notional N must satisfy N x (1.0% + 0.95%) <= $0.50 -> N <= $25.64; N >= min notional (ETH $20, BTC $50); qty q a multiple of 0.001 (EMPIRICAL, from observed filters). Feasible ETH window: **$20 - $25.6**. |
| H6 | N < $20 after all reductions = **SKIP**. Never round up. |
| H7 | Any policy may only REDUCE size from the H1-H5 result. |
| H8 | No martingale, no loss chasing, no automatic relaxation of limits. |
| H9 | Leverage: **1x is the approved engine limit**. 5x/10x/20x are offline research only. |
| H10 | Approx. liquidation distance incl. 1.25% clearance fee and MMR 0.40%: 5x ~18%, 10x ~8.4%, 20x ~3.4%. |
| H11 | Leverage does not change $ P&L at equal notional. Equal-margin (larger notional) scenarios are labelled **OUTSIDE_RISK_LIMITS**. |
| H12 | Any leverage where stop (1.0%) + worst observed gap >= liquidation distance = **FAIL**. |
| H13 | BTC stays INFEASIBLE regardless of equity ($50 min x 1.95% = $0.975 > $0.50). A $195 equity figure is informational only and unlocks nothing. |

## 1. Sizing pipeline (ordered min, reduce-only)

```
N1 = risk_budget / (stop + 0.0095)            # risk_budget <= $0.50
N2 = 0.50 / (0.01 + 0.0095)  = 25.64          # H1 fixed-dollar cap
N3 = 25.6                                     # ETH window cap
N4 = available_collateral x approved_leverage(1x) - reserved_margin
N5 = liquidation-buffer cap: largest N with liq distance > stop + worst_gap (+ margin);
     at 1x not binding; if violated -> 0 (FAIL)
N6 = edge_uncertainty_factor (in [0,1]) x min(N1..N5); factor = 0 when no validated edge
N  = floor_to_step(min(N1..N6), q=0.001 ETH x price)
if N < min_notional: SKIP
```
Derived: initial margin IM = N / leverage_used; effective leverage = N / total_equity.
At $100 equity: N <= $25.6 -> effective leverage <= ~0.26x; IM at 1x = N.
Current state: no validated edge -> N6 = 0 -> live-in-sim size is SKIP except for labelled engineering tests.

## 2. Formulas (ceilings only; never increase size above Section 1)

- Expected log growth: G(f) = E[ln(1 + f R)], R = per-trade net return on risked capital.
- Kelly: f* = argmax G(f); small-edge approx f* ~ mu/sigma^2.
- Edge input: mu_L = LOWER CI bound of OOS net edge at 0.40% stress cost. If mu_L <= 0 -> f = 0 (size 0).
- Fractional Kelly: f = k x f*(mu_L), k <= 0.25 (preregistered), used ONLY as a ceiling.
- Risk-constrained Kelly (method: Busseti, Ryu, Boyd, "Risk-Constrained Kelly Gambling", 2016): maximize G(f) s.t. P(equity ever < alpha x start) <= beta; conservative sufficient condition E[(1+fR)^(-lambda)] <= 1 with lambda = ln(beta)/ln(alpha).
- Fixed fractional: risk_$ = p x equity, then capped by H1 ($0.50).
- Volatility targeting: N = target_vol_$ / sigma_price(lookback); reduce-only vs Section 1.
- Expected Shortfall budget: ES_97.5(per-trade loss) <= $0.50 and portfolio ES_97.5(daily) <= preregistered $ budget; else reduce.
- Risk of ruin: P(equity < E_ruin before horizon T), E_ruin = max(preregistered floor, equity at which an ETH $20 position is no longer affordable/allowed under limits). Default preregistered floor proposal: $90 (open question 9.3).

## 3. Bankroll tier models (COMPARISON ONLY, NOT VALIDATED)

| Model | Rule |
|---|---|
| Fixed-dollar | risk $0.50 per trade regardless of equity |
| Fixed-fractional | risk p% x equity, capped at $0.50 |
| Tiered | step table equity -> risk $, monotone non-increasing risk % |
| Continuous | risk = g(equity), g concave, risk % non-increasing |

At $100 under the $0.50 cap and $20-25.6 window, all four produce nearly identical N (difference < one ETH quantity step range). Risk % must stay flat or DECREASE as equity grows; any increase of the $ cap needs separate owner approval.

## 4. Profit preservation

- HWM = max equity to date; drawdown DD = (HWM - equity)/HWM.
- Giveback % = (HWM - equity)/(HWM - start), defined only when HWM > start.
- Stepwise risk reduction (reduce-only), preregistered, e.g. DD >= 2% -> risk x0.5; DD >= 4% -> risk 0 (halt pending review); giveback >= 50% -> risk x0.5. Restoring risk requires a new HWM or owner approval, never automatic relaxation beyond H1.
- Exposure caps: position N <= $25.6; portfolio gross notional <= preregistered cap (proposal: one open ETH position); effective leverage <= 0.26x at $100.
- State: restart-safe, append-only log (UTC timestamps, equity, HWM, tier, risk budget, reason codes); state recomputed from log on restart, never reset.
- Stops and floors are NOT a guarantee against gaps, slippage or liquidation; realized loss can exceed $0.50.
- All thresholds preregistered and at least as strict as current limits.

## 5. Monte Carlo / block bootstrap

- Base case (engineering simulation): synthetic trade distributions with EV = 0 and EV < 0 (e.g. -0.05%, -0.20% per trade), fat-tailed variants.
- T-053 r4 OOS trades: labelled STRESS CASE only, never growth evidence.
- Real validated OOS trades: only after Validator PASS.
- Stationary/moving block bootstrap; block length preregistered (proposal: 5 trades, sensitivity 1/10); preregistered N paths (>= 10,000) and seed.
- Report: median, P5 ending equity, maxDD distribution, ES, risk of ruin, mean log growth. All labelled NOT A PROFIT FORECAST.
- Never rank policies by prettiest curve or ending equity. Policy choice locked from IS; OOS only confirms/rejects.

## 6. Capacity / slippage

Market Scout: slippage UNKNOWN (no event-level L2). bookDepth used only as a proxy. Capacity not expected to bind at $20-$1000 notional; still apply 0.40% stress cost.

## 7. Dashboard contract fields

total_equity, start_of_day_equity, end_of_day_equity, realized_pnl, unrealized_pnl, daily_net_account_return_pct, hwm, current_drawdown, max_drawdown, giveback_pct, tier, risk_budget_usd, notional_usd, initial_margin_usd, effective_leverage, fees_usd, funding_usd, equity_curve, underwater_curve, label ("NOT A PROFIT FORECAST").
Timestamps: UTC canonical storage; Asia/Bangkok (UTC+7) display only.
account_return_pct and margin_roi_pct in SEPARATE columns; margin ROI is never quoted as account return.

## 8. Bounded implementation task (after paper engine is ready)

Task: add a read-only `size_from_equity(equity, price, stop=0.01, buffer=0.0095, cap_usd=0.50, min_notional=20, window_cap=25.6, edge_factor)` returning N, qty, SKIP reason, IM, effective leverage, plus margin/effective-leverage reporting fields. No order placement, no limit changes.
Gates: separate owner approval required for each of edit, test, and commit. No push.

## 9. Open questions / limitations

1. No validated edge; all sizing above min is hypothetical; edge factor = 0 today.
2. Quantity step 0.001 and min notionals are EMPIRICAL; reverify before any run.
3. Ruin floor and drawdown thresholds need owner preregistration ($90 / 2% / 4% are proposals).
4. Worst observed gap sample is limited; H12 checks depend on it.
5. Liquidation distances are approximations (tier MMR, fees may change).
6. Slippage UNKNOWN; bookDepth proxy may understate costs in stress.
7. Funding modelled from history; future funding unknown.
