# T-055 Candidate A v3: results (prereg_A_v3.md sha256 0a9775af...4e3d, verified)
**Proposed label for both slots: DATA BLOCKED.** OOS trade_id-gap skips are 95.6% (A0) and 96.8% (A1), against a 5% gate. The Validator decides.
Every other metric is reported for information only. Each one is also negative: OOS net at stress is -0.63% (A0) and -0.78% (A1), IS net at stress is below 0 for every one of the 9 grid cells, and 0/9 folds are positive.

| slot | n OOS | gross | EV@0.20 | EV@0.40 | raw p / Holm p (m=13) | paired A1-A0 (p) | random pct | folds +/9 | maxDD $ | worst / gains $ | gap-skip | size-skip | label (proposal) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A0-1h (X=90) | 16 | -0.226% | -0.427% | -0.627% | 1.00 / 1.00 | n/a | 0.1 | 0 | 2.19 | -0.29 / 0.08 | 95.6% | 0% | DATA BLOCKED |
| A1-1h (X=70, z*=1.0) | 3 | -0.376% | -0.576% | -0.776% | 1.00 / 1.00 | +$0.0019/day (p=0.0507) | 1.1 | 0 | 0.51 | -0.26 / 0.00 | 96.8% | 0% | DATA BLOCKED |
| random ref (A0) | 16 x 1000 seeds | | | mean -0.40%, p95 -0.32% | | | | | | | | | reference |
| BTC (INFEASIBLE) | sized: 0 (all size skips); unsized research: 165 | | | -0.40% unsized | | | | | | | | | INFEASIBLE |

See results.json for full detail: skips, exits, risk study, leverage, folds, months and gap lists.
Next smallest task: close the family at m=13 with NO EDGE / DATA BLOCKED, no holdout. The trade_id-gap rule is unusable as written on Vision aggTrades: gaps are present in nearly every 30-minute window, and their rate is about 10x higher from 2025-08 onward.
