# T-057 illustrative MC results — NOT A PROFIT FORECAST

Seed 57, 5000 paths x 500 trades, moving-block bootstrap (block 10) for r4; Normal(mu, sd=1.0417%) clipped at -1.45% for ASSUMED scenarios. r4 n=286, mean=-0.3358%. r4 = a different hypothesis from A; illustrative only, never used to select/tune. P_ruin = equity<$50 OR unable to meet $20 min notional. Equal-margin rows breach the $0.50 cap: OUTSIDE_RISK_LIMITS.

## Table — NOT A PROFIT FORECAST

| scenario | policy | mode | median_end | P5_end | P95_end | mean_log_growth_per_trade | ES97_5_log_per_trade | P_ruin | P_unable_min_notional | maxDD_median | maxDD_P95 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| r4_1h_stress_ILLUSTRATIVE_NEG_EDGE | fixed_dollar | 1x | 57.7851 | 49.8910 | 68.2384 | -0.0011 | -0.0060 | 0.0992 | 0.0000 | 0.4277 | 0.5017 |
| r4_1h_stress_ILLUSTRATIVE_NEG_EDGE | fixed_fractional_0.5pct | 1x | 77.9147 | 77.7494 | 77.9936 | -0.0008 | -0.0036 | 0.9958 | 0.9958 | 0.2218 | 0.2366 |
| r4_1h_stress_ILLUSTRATIVE_NEG_EDGE | tiered_NOT_VALIDATED | 1x | 77.9147 | 77.7494 | 77.9936 | -0.0008 | -0.0036 | 0.9958 | 0.9958 | 0.2218 | 0.2366 |
| r4_1h_stress_ILLUSTRATIVE_NEG_EDGE | continuous_g0.3 | 1x | 70.0453 | 69.8754 | 72.1993 | -0.0009 | -0.0039 | 0.9004 | 0.9004 | 0.3002 | 0.3125 |
| r4_1h_stress_ILLUSTRATIVE_NEG_EDGE | fixed_dollar | 5x_equal_notional margin=$5.13 liq_headroom=0.165 | 57.7851 | 49.8910 | 68.2384 | -0.0011 | -0.0060 | 0.0992 | 0.0000 | 0.4277 | 0.5017 |
| r4_1h_stress_ILLUSTRATIVE_NEG_EDGE | fixed_dollar | 5x_equal_margin OUTSIDE_RISK_LIMITS | 49.4593 | 48.4435 | 49.9565 | -0.0059 | -0.0329 | 1.0000 | 0.0000 | 0.5097 | 0.5520 |
| r4_1h_stress_ILLUSTRATIVE_NEG_EDGE | fixed_dollar | 10x_equal_notional margin=$2.56 liq_headroom=0.069 | 57.7851 | 49.8910 | 68.2384 | -0.0011 | -0.0060 | 0.0992 | 0.0000 | 0.4277 | 0.5017 |
| r4_1h_stress_ILLUSTRATIVE_NEG_EDGE | fixed_dollar | 10x_equal_margin OUTSIDE_RISK_LIMITS | 48.9167 | 46.8910 | 49.9151 | -0.0118 | -0.0664 | 1.0000 | 0.0000 | 0.5194 | 0.5954 |
| r4_1h_stress_ILLUSTRATIVE_NEG_EDGE | fixed_dollar | 20x_equal_notional margin=$1.28 liq_headroom=0.019 | 57.7851 | 49.8910 | 68.2384 | -0.0011 | -0.0060 | 0.0992 | 0.0000 | 0.4277 | 0.5017 |
| r4_1h_stress_ILLUSTRATIVE_NEG_EDGE | fixed_dollar | 20x_equal_margin OUTSIDE_RISK_LIMITS | 47.8525 | 43.7576 | 49.8146 | -0.0240 | -0.1363 | 1.0000 | 0.0000 | 0.5377 | 0.6626 |
| ASSUMED_mu+0.05pct | fixed_dollar | 1x | 110.5945 | 101.7531 | 119.7838 | 0.0002 | -0.0036 | 0.0000 | 0.0000 | 0.0318 | 0.0605 |
| ASSUMED_mu+0.05pct | fixed_fractional_0.5pct | 1x | 110.5900 | 101.6735 | 119.7838 | 0.0002 | -0.0036 | 0.0000 | 0.0000 | 0.0318 | 0.0597 |
| ASSUMED_mu+0.05pct | tiered_NOT_VALIDATED | 1x | 110.5900 | 101.6735 | 119.7838 | 0.0002 | -0.0036 | 0.0000 | 0.0000 | 0.0318 | 0.0597 |
| ASSUMED_mu+0.05pct | continuous_g0.3 | 1x | 110.5922 | 101.6640 | 119.7838 | 0.0002 | -0.0036 | 0.0000 | 0.0000 | 0.0318 | 0.0601 |
| ASSUMED_mu+0.05pct | fixed_dollar | 5x_equal_notional margin=$5.13 liq_headroom=0.165 | 110.5945 | 101.7531 | 119.7838 | 0.0002 | -0.0036 | 0.0000 | 0.0000 | 0.0318 | 0.0605 |
| ASSUMED_mu+0.05pct | fixed_dollar | 5x_equal_margin OUTSIDE_RISK_LIMITS | 152.9726 | 108.7655 | 198.9191 | 0.0008 | -0.0185 | 0.0002 | 0.0000 | 0.1310 | 0.2638 |
| ASSUMED_mu+0.05pct | fixed_dollar | 10x_equal_notional margin=$2.56 liq_headroom=0.069 | 110.5945 | 101.7531 | 119.7838 | 0.0002 | -0.0036 | 0.0000 | 0.0000 | 0.0318 | 0.0605 |
| ASSUMED_mu+0.05pct | fixed_dollar | 10x_equal_margin OUTSIDE_RISK_LIMITS | 205.8763 | 107.3280 | 297.8382 | 0.0014 | -0.0382 | 0.0236 | 0.0000 | 0.2216 | 0.4808 |
| ASSUMED_mu+0.05pct | fixed_dollar | 20x_equal_notional margin=$1.28 liq_headroom=0.019 | 110.5945 | 101.7531 | 119.7838 | 0.0002 | -0.0036 | 0.0000 | 0.0000 | 0.0318 | 0.0605 |
| ASSUMED_mu+0.05pct | fixed_dollar | 20x_equal_margin OUTSIDE_RISK_LIMITS | 304.2439 | 47.0277 | 491.8602 | 0.0020 | -0.0751 | 0.1470 | 0.0000 | 0.3567 | 0.6313 |
| ASSUMED_mu+0.15pct | fixed_dollar | 1x | 122.1981 | 113.3591 | 131.1705 | 0.0004 | -0.0035 | 0.0000 | 0.0000 | 0.0210 | 0.0360 |
| ASSUMED_mu+0.15pct | fixed_fractional_0.5pct | 1x | 122.1981 | 113.3472 | 131.1705 | 0.0004 | -0.0035 | 0.0000 | 0.0000 | 0.0210 | 0.0360 |
| ASSUMED_mu+0.15pct | tiered_NOT_VALIDATED | 1x | 122.1981 | 113.3472 | 131.1705 | 0.0004 | -0.0035 | 0.0000 | 0.0000 | 0.0210 | 0.0360 |
| ASSUMED_mu+0.15pct | continuous_g0.3 | 1x | 122.1981 | 113.3591 | 131.1705 | 0.0004 | -0.0035 | 0.0000 | 0.0000 | 0.0210 | 0.0360 |
| ASSUMED_mu+0.15pct | fixed_dollar | 5x_equal_notional margin=$5.13 liq_headroom=0.165 | 122.1981 | 113.3591 | 131.1705 | 0.0004 | -0.0035 | 0.0000 | 0.0000 | 0.0210 | 0.0360 |
| ASSUMED_mu+0.15pct | fixed_dollar | 5x_equal_margin OUTSIDE_RISK_LIMITS | 210.9905 | 166.7957 | 255.8526 | 0.0015 | -0.0162 | 0.0000 | 0.0000 | 0.0806 | 0.1474 |
| ASSUMED_mu+0.15pct | fixed_dollar | 10x_equal_notional margin=$2.56 liq_headroom=0.069 | 122.1981 | 113.3591 | 131.1705 | 0.0004 | -0.0035 | 0.0000 | 0.0000 | 0.0210 | 0.0360 |
| ASSUMED_mu+0.15pct | fixed_dollar | 10x_equal_margin OUTSIDE_RISK_LIMITS | 321.9809 | 232.8473 | 411.7052 | 0.0023 | -0.0306 | 0.0010 | 0.0000 | 0.1324 | 0.2612 |
| ASSUMED_mu+0.15pct | fixed_dollar | 20x_equal_notional margin=$1.28 liq_headroom=0.019 | 122.1981 | 113.3591 | 131.1705 | 0.0004 | -0.0035 | 0.0000 | 0.0000 | 0.0210 | 0.0360 |
| ASSUMED_mu+0.15pct | fixed_dollar | 20x_equal_margin OUTSIDE_RISK_LIMITS | 542.6933 | 347.5526 | 723.4104 | 0.0033 | -0.0571 | 0.0188 | 0.0000 | 0.2120 | 0.4492 |


## Equity fan (P5/P50/P95 at trades 100..500) — NOT A PROFIT FORECAST

- r4_1h_stress_ILLUSTRATIVE_NEG_EDGE / fixed_dollar: t100: 87.4/91.5/96.6; t250: 72.5/78.8/86.6; t500: 49.9/57.8/68.2
- r4_1h_stress_ILLUSTRATIVE_NEG_EDGE / fixed_fractional_0.5pct: t100: 88.4/92.0/96.6; t250: 77.9/81.4/87.5; t500: 77.7/77.9/78.0
- r4_1h_stress_ILLUSTRATIVE_NEG_EDGE / tiered_NOT_VALIDATED: t100: 88.4/92.0/96.6; t250: 77.9/81.4/87.5; t500: 77.7/77.9/78.0
- r4_1h_stress_ILLUSTRATIVE_NEG_EDGE / continuous_g0.3: t100: 88.3/91.9/96.5; t250: 75.7/80.8/87.5; t500: 69.9/70.0/72.2
- ASSUMED_mu+0.05pct / fixed_dollar: t100: 98.0/102.1/106.3; t250: 98.8/105.3/111.9; t500: 101.8/110.6/119.8
- ASSUMED_mu+0.05pct / fixed_fractional_0.5pct: t100: 97.9/102.1/106.3; t250: 98.7/105.3/111.9; t500: 101.7/110.6/119.8
- ASSUMED_mu+0.05pct / tiered_NOT_VALIDATED: t100: 97.9/102.1/106.3; t250: 98.7/105.3/111.9; t500: 101.7/110.6/119.8
- ASSUMED_mu+0.05pct / continuous_g0.3: t100: 98.0/102.1/106.3; t250: 98.8/105.3/111.9; t500: 101.7/110.6/119.8
- ASSUMED_mu+0.15pct / fixed_dollar: t100: 100.4/104.5/108.5; t250: 104.8/111.2/117.6; t500: 113.4/122.2/131.2
- ASSUMED_mu+0.15pct / fixed_fractional_0.5pct: t100: 100.4/104.5/108.5; t250: 104.8/111.2/117.6; t500: 113.3/122.2/131.2
- ASSUMED_mu+0.15pct / tiered_NOT_VALIDATED: t100: 100.4/104.5/108.5; t250: 104.8/111.2/117.6; t500: 113.3/122.2/131.2
- ASSUMED_mu+0.15pct / continuous_g0.3: t100: 100.4/104.5/108.5; t250: 104.8/111.2/117.6; t500: 113.4/122.2/131.2
