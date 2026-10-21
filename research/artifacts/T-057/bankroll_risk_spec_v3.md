# T-057 Bankroll & Risk Specification v2 (documentation only)

Status: SPEC ONLY. No code changes, no data downloads, no exchange calls, nothing run against markets.
Supersedes v1 for reading; v1 (`bankroll_risk_spec_v1.md`, sha256 ee778ac6ac2c7fa59f9935028b0126647b2137fcdc3d5a60364a15eb3a23e606) is unchanged.
Merged source: Execution Trader, `/workspace/artifacts/T-057/execution_dashboard_accounting_spec.md`,
sha256 a2fa4b2dfb53fb7fc6b89cb93e16b6a3b3d71446f04b5c72cec5c06d543b38c7 (read-only; content marked [EXEC]).
Risk corrections applied to [EXEC] content are marked [RISK-CORR]. Validator rulings marked [VALIDATOR].

Scope: offline, paper-only research for Binance USD-M perpetuals. ETHUSDT = tradable in sim; BTCUSDT = INFEASIBLE.
Hypothetical bankroll: $100. No validated edge (T-053 = NO EDGE; T-055 prereg passed, NOT run).
Every simulation output and chart MUST carry: **NOT A PROFIT FORECAST**.

## 0. Hard limits (cannot be loosened by anything in this spec)

| # | Limit |
|---|-------|
| H1 | Max loss per position = **$0.50 all-in, FIXED DOLLAR cap** (not % of equity). Does not grow with equity without separate owner approval. |
| H2 | Stop distance fixed at **1.0%**. |
| H3 | Sizing buffer **0.95% = 0.40% stress round trip + 0.50% gap reserve + 0.05% funding reserve**. SIZING ONLY. It is not "fees+slippage" [RISK-CORR]. |
| H4 | P&L and EV use 0.20% base / 0.40% stress round-trip cost + actual funding. The 0.95% buffer is **never deducted again** in EV or P&L [VALIDATOR]. |
| H5 | N x (1.0% + 0.95%) <= $0.50 -> N <= $25.64; N >= min notional (ETH $20, BTC $50); qty multiple of 0.001 (EMPIRICAL, re-verify). Feasible ETH window **$20 - $25.6**. |
| H6 | N < $20 after all reductions = **SKIP**. Never round up. |
| H7 | Any policy may only REDUCE size from H1-H5. |
| H8 | No martingale, no loss chasing, no averaging down, no automatic relaxation of limits. |
| H9 | **Engine: max_leverage = 1 (approved).** 5x/10x/20x are OFFLINE RESEARCH SCENARIOS ONLY; any change needs separate owner approval [RISK-CORR]. |
| H10 | Approx. liquidation distance (1/L - MMR 0.40% - clearance fee 1.25%): 5x ~18%, 10x ~8.4%, 20x ~3.4%. |
| H11 | Leverage does not change $ P&L at equal notional. Equal-margin (larger notional) scenarios are labelled **OUTSIDE_RISK_LIMITS**. |
| H12 | A leverage level **FAILS** if liquidation distance <= stop + worst observed gap. |
| H13 | **BTC INFEASIBLE: $50 x 1.95% = $0.975 > $0.50 fixed cap, regardless of equity** [RISK-CORR]. A $195 equity figure is informational only and unlocks nothing. |

## 1. Sizing pipeline - `size_from_equity()` (ordered min, reduce-only)

Merged from [EXEC] §2 with corrections. Inputs: `equity`, `mark_price`, `symbol`, `worst_gap_pct`, `edge_factor`, and the locked config (`stop_pct=0.01`, `buffer=0.0095`, `cap_usd=0.50`, `min_notional`, `window_cap=25.6`, `max_leverage=1`). Leverage is NOT an input parameter [EXEC].
Outputs: `qty`, `notional`, `initial_margin`, `effective_leverage`, `status in {OK, SKIP, FAIL}`, `reason`.

```
0. if symbol == BTCUSDT: status=INFEASIBLE (H13), stop
1. risk_budget = min(risk_pct x equity, 0.50)                 # [EXEC]; fixed $ cap binds at $100
2. N1 = risk_budget / (stop_pct + 0.0095)                       # 0.0095 = H3 buffer, sizing only
3. N2 = 0.50 / 0.0195 = 25.64 ; N3 = 25.6                       # H1 cap, ETH window cap
4. N4 = available_collateral x max_leverage(1) - reserved_margin
5. Liquidation check at engine leverage 1x: liq_dist > stop_pct + worst_gap_pct, else FAIL (H12)
6. N5 = edge_factor x min(N1..N4), edge_factor in [0,1]; = 0 while no validated edge
7. qty = floor_step(N5 / mark_price, 0.001); notional = qty x mark_price
8. if notional < 20: SKIP (never round up)
9. initial_margin = notional / 1 ; effective_leverage = notional / total_equity
```
At $100 equity: notional <= $25.6, effective leverage <= ~0.26x, IM at 1x = notional.
[RISK-CORR] [EXEC] step 7 ("choose lowest feasible L among 5/10/20") is REMOVED from engine logic. It survives only as an offline research report: for each L in {5,10,20}, report liq_dist and PASS/FAIL per H12, labelled RESEARCH ONLY, never selected by the engine.
Also: adjustments are reduce-only; no automatic relaxation; no size increase after losses [EXEC §2.8-2.10].
Current state: edge_factor = 0 -> SKIP except labelled engineering tests.

## 2. Formulas (ceilings only; never increase size above §1)

- Expected log growth: G(f) = E[ln(1 + f R)], R = per-trade net return (costs per H4, buffer not re-deducted).
- Kelly: f* = argmax G(f); small-edge approx f* ~ mu/sigma^2.
- Edge input: mu_L = LOWER CI bound of OOS net edge at 0.40% stress. If mu_L <= 0 -> size 0.
- Fractional Kelly: f = k x f*(mu_L), **k <= 0.25 (ACCEPTED, locked before any data)**; ceiling only.
- Risk-constrained Kelly (Busseti, Ryu, Boyd, "Risk-Constrained Kelly Gambling", 2016): maximize G(f) s.t. P(equity ever < alpha x start) <= beta; sufficient condition E[(1+fR)^(-lambda)] <= 1, lambda = ln(beta)/ln(alpha).
- Fixed fractional: risk_$ = p x equity, capped at $0.50.
- Volatility targeting: N = target_vol_$ / sigma_price; reduce-only vs §1.
- Expected Shortfall: ES_97.5(per-trade loss) <= $0.50; portfolio daily ES_97.5 <= preregistered $ budget; else reduce.
- Risk of ruin: P(equity < E_ruin before horizon T), **E_ruin = $90 preregistered floor (ACCEPTED, locked)**, or the equity at which an ETH $20 position is unaffordable if higher.

## 3. Bankroll tier models (COMPARISON ONLY, NOT VALIDATED)

| Model | Rule |
|---|---|
| Fixed-dollar | risk $0.50 per trade regardless of equity |
| Fixed-fractional | risk p% x equity, capped at $0.50 |
| Tiered | step table equity -> risk $, risk % non-increasing |
| Continuous | risk = g(equity), concave, risk % non-increasing |

At $100 under the $0.50 cap and $20-25.6 window, all four are nearly identical. Risk % stays flat or DECREASES as equity grows.
Tier labels (e.g. [EXEC] `T0: <$150`, `T1: $150-$500`) are EXAMPLES / LABELS FOR COMPARISON ONLY, not validated, **no behaviour change** derives from them [RISK-CORR][VALIDATOR].

## 4. Profit preservation and restart-safe accounting

### 4.1 Rules
- HWM = max(starting_capital, max total_equity); DD = (HWM - equity)/HWM.
- Giveback % = (HWM - equity)/(HWM - start), only when HWM > start; else n/a.
- Stepwise reduce-only, **ACCEPTED, locked before any data, never tuned on simulation results** [VALIDATOR]: DD >= 2% -> risk x0.5; DD >= 4% -> risk 0 (halt pending review). Note: at the $0.50 cap a 2% DD on $100 (= $2) is about **4 consecutive full losses**; 4% is about 8.
- Restoring risk requires a new HWM or owner approval; never automatic relaxation beyond H1.
- Exposure caps: position notional <= $25.6; **max 1 open ETH position (ACCEPTED, locked)**; effective leverage <= ~0.26x at $100.
- All thresholds preregistered, at least as strict as current limits.

### 4.2 Append-only journal and restart accounting [EXEC §3]
- Event journal, append-only; types `FILL, FEE, FUNDING, MARK_SNAPSHOT, STOP_MOVE, HWM_UPDATE, EXTERNAL_FLOW, HALT`.
- Each event: `seq` (strictly +1), `event_id` (deterministic; duplicate => no-op), `ts_utc`, `payload`, `prev_hash`, `hash = sha256(prev_hash || canonical_json(event))`.
- Replay invariant: state rebuilt from journal == latest snapshot field-for-field (equity, balance, position, stop, HWM); mismatch => HALT.
- Atomic writes: `*.tmp` -> fsync(file) -> rename -> fsync(dir).
- Trailing stop journaled; ratchets only toward profit.
- Startup reconcile before any entry; mismatch, seq gap or hash break => HALT, no auto-repair, human review.

### 4.3 Disclaimer [EXEC §4]
Stops, trailing stops and drawdown floors **do not guarantee** protection against gaps, slippage, liquidity voids, outages or liquidation; losses can exceed $0.50. Simulated results are not indicative of live results.

## 5. Monte Carlo / block bootstrap

- Base case (engineering simulation): synthetic distributions with EV = 0 and EV < 0, fat-tailed variants.
- T-053 r4 OOS trades: labelled STRESS CASE only, never growth evidence.
- Real validated OOS trades: only after Validator PASS.
- Block bootstrap, **block length = 24 trades (main); 12 and 48 as sensitivity** [VALIDATOR; 5 rejected]. **>= 10,000 paths**, fixed preregistered seed.
- Report: median, P5 ending equity, maxDD distribution **with P(touch $90) alongside** [VALIDATOR], ES, risk of ruin, mean log growth. All labelled NOT A PROFIT FORECAST.
- EV uses H4 costs; 0.95% buffer not re-deducted.
- Never rank by prettiest curve or ending equity. Policy choice locked from IS.

## 6. Capacity / slippage
Market Scout: slippage UNKNOWN (no event-level L2); bookDepth proxy only; not expected to bind at $20-$1000; 0.40% stress cost still applied.

## 7. Dashboard contract [EXEC §1, with corrections]

All thresholds/limits shown (cap, stop, buffer, k, DD steps, floor, tier labels, max_leverage) are **read from a locked config, never hardcoded** [VALIDATOR].
Units USDT; % with 2 dp. Timestamps stored UTC (ISO 8601 `Z`), displayed Asia/Bangkok (UTC+7, "ICT").

| Field | Definition |
|---|---|
| total_equity | wallet_balance + sum unrealized_pnl (mark price) |
| wallet_balance | starting_capital + realized - fees +/- funding + external_flows |
| day_start_equity | total_equity at 00:00:00 UTC (07:00 ICT) |
| day_end_equity | total_equity at next 00:00 UTC (current day: provisional) |
| realized_pnl | sum (exit - entry) x qty x side, excl. fees/funding |
| unrealized_pnl | (mark - avg_entry) x qty x side; mark, never last |
| daily_net_account_return_pct | (day_end - day_start - external_flows_day)/day_start x 100 |
| margin_roi_pct | pnl_trade / initial_margin x 100; SEPARATE column, never quoted as or mixed with account return |
| equity_hwm | max(starting_capital, max total_equity); via journaled HWM_UPDATE |
| current_drawdown_pct / max_drawdown_pct | (HWM - equity)/HWM x 100 / max of series |
| profit_giveback_pct | per §4.1; n/a when HWM <= start |
| bankroll_tier | label only, caption "example, for comparison, not validated"; no behaviour |
| risk_budget | min(risk_pct x equity, 0.50) |
| position_notional | abs(qty) x mark |
| initial_margin | notional / engine leverage (1) |
| effective_leverage | notional / total_equity |
| fees, funding | cumulative and per day |
| external_flows | excluded from returns |

Charts: equity curve with HWM overlay; underwater curve. Every chart labelled **NOT A PROFIT FORECAST** while validated_edge == false.

## 8. Bounded implementation task (after paper engine is ready)
Read-only `size_from_equity()` per §1 plus margin/effective-leverage reporting. No orders, no limit changes, max_leverage 1 from locked config. Separate owner approval for each of edit, test, commit. No push.

### 8.1 Future test list [EXEC §5] - FUTURE WORK, NOT APPROVED TO IMPLEMENT [VALIDATOR]
1. Daily return uses UTC boundary; ICT display offset +7h correct.
2. Daily return excludes external flows.
3. Margin ROI and account return never combined in any aggregate.
4. Unrealized PnL uses mark price, not last price.
5. HWM monotonic non-decreasing; starts at starting_capital.
6. Profit giveback = n/a when HWM <= start; correct otherwise.
7. Max drawdown equals max of drawdown series.
8. Risk budget caps at $0.50 for any equity.
9. ETH sizing at stop 1.0% yields notional <= 25.6.
10. Notional < 20 => SKIP, never rounded up.
11. qty floored to 0.001 step.
12. BTCUSDT request => rejected as INFEASIBLE (reason per H13) [RISK-CORR].
13. Liquidation check FAILs 20x when stop+gap >= 3.4% (offline research report only; engine is 1x) [RISK-CORR].
14. Leverage is not accepted as input parameter (engine uses locked max_leverage 1).
15. Reduce-only enforced on adjustments.
16. No size increase after loss (martingale guard).
17. Limits unchanged after loss streaks (no relaxation).
18. Journal seq gap => HALT.
19. Hash chain tamper => HALT.
20. Duplicate event_id is idempotent.
21. Replay state == snapshot.
22. Crash between tmp write and rename leaves prior file intact.
23. Trailing stop never loosens across restart.
24. Restart with position mismatch => HALT before entry.
25. Every chart carries "NOT A PROFIT FORECAST" when validated_edge=false.
26. Bankroll tier label carries "for comparison, not validated" and has no behavioural effect.

## 9. Open questions / limitations
1. No validated edge; edge_factor = 0 today.
2. qty step 0.001 and min notionals EMPIRICAL; re-verify.
3. Worst observed gap sample is limited; H12 depends on it.
4. Liquidation distances approximate (MMR tiers, fees may change).
5. Slippage UNKNOWN; bookDepth proxy may understate stress costs.
6. Funding modelled from history; future unknown.
7. CLOSED [RISK]: daily portfolio ES budget LOCKED at $1.00 (= 2 max-loss trades, 1% of $100) before any simulation. Realised daily loss reaching $1.00 halts new entries until the next UTC day; the halt persists across restart. Reduce-only; never raised automatically.
8. CLOSED [VALIDATOR]: `risk_pct` LOCKED at 0.5%. Any value that would push risk_budget above $0.50 is invalid; the $0.50 fixed cap always binds.
