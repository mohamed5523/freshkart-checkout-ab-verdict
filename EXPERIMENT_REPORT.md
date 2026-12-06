# FreshKart Checkout A/B Test: Experiment Report

Mohamed Ashraf · AMIT Course 2 independent project (c2-t6-ip4) · simulated data, so every conclusion applies to this simulated experiment only. Each number names its source: `analysis.py` section (§) or figure.

## Summary

**Recommendation: Do not launch the one-page checkout in its current form.**

- **Why:** it raised purchase conversion by 0.92 percentage points (from 9.93% to 10.85%, 95% CI 0.23 to 1.61 pp, §4), but it also made page loading 0.110 seconds slower (§5). That breaks the page-load guardrail that the plan set before the test (§9).
- **Next:** fixing the page speed and re-testing is the way to capture the conversion gain.

## Business Question and Design

- **Question:** does the new one-page checkout (B) lead more users to buy than the current three-step checkout (A), without hurting refunds or page speed?
- **Decision:** the Head of Growth chooses Launch, Do not launch or Extend the test.
- **Plan:** written before the data existed (`AB_PLAN.md`), with no changes after seeing data.

| Element | Value |
|---|---|
| Hypotheses | H0: p_B = p_A; H1: p_B ≠ p_A (two-sided) |
| Primary metric | purchase conversion (users who bought / users) |
| Secondary metric | average order value among converters (EGP) |
| Guardrails | refund rate among converters; page-load time (s) |
| Unit, alpha, power | user; 0.05; 0.80 |
| MDE | 0.01 absolute on a 0.10 baseline |
| Sample size | 14,752 users per group (own function; 14,751.97 before rounding up, §6) |
| Duration | 29,504 users / 2,142.9 per day = 13.8 days, rounded up to 2 weeks (14 days, §6) |
| Multiple metrics | secondary + 2 guardrails = a family of 3, each judged at 0.05 / 3 = 0.0167 |

**Decision rule (fixed sample, day 14 only, checked in order):**

1. Do not launch if a guardrail is breached, meaning B is significantly worse at 0.0167.
2. Launch if p < 0.05, the whole CI is above 0, and no guardrail is breached.
3. Do not launch if p < 0.05 and the whole CI is below 0.
4. Do not launch if the result is not significant and the CI's upper bound is below 1 pp.
5. Extend the test if the result is not significant and the CI's upper bound is 1 pp or more.

## Data and Quality Decisions

`generate_data.py` builds the data exactly as specified (N = 30,000, seed 42, plus 150 copied rows), and `checkout_ab_test.csv` has 30,150 rows and 8 columns (§1).

| Check (§1, §2) | Result | Decision and reason |
|---|---|---|
| Missing values | 0 in every column | nothing to fix |
| Duplicated rows | 150 (the same 150 `user_id`s) | **dropped, one copy of each user kept**: the copies are a logging error, and a user counted twice is not an independent observation. 30,000 users remain |
| Order value on a non-converted user | 0 | none found |
| Refund on a non-converted user | 0 | none found |
| Negative page-load time | 0 | none found |
| Sample ratio (SRM), `stats.chisquare` against 50/50 | A 14,954, B 15,046; chi-square 0.282, p = 0.5953 | the split matches the planned 50/50, so the assignment looks trustworthy |
| Device balance, normalised crosstab + chi-square | mobile share A 64.71%, B 64.34%; chi-square 0.430, p = 0.5119 | A and B have the same device mix within chance, so device does not bias the comparison |

## Results

All results in this section are PRE-PLANNED and read on day 14.

### Primary metric: purchase conversion (§4, figure 1)

| Group | Users | Purchases | Conversion |
|---|---|---|---|
| A (three-step) | 14,954 | 1,485 | 9.93% |
| B (one-page) | 15,046 | 1,632 | 10.85% |

**The three methods agree:**

| Method | Statistic | p-value | Decision at 0.05 |
|---|---|---|---|
| Hand-built pooled z-test | z = 2.6006 | 0.0093 | reject H0 |
| Chi-square 2x2 (`correction=False`) | 6.7631 (= z squared) | 0.0093 | reject H0 |
| Permutation test, 10,000 shuffles | difference 0.00916 | 0.0088 | reject H0 |

**Effect size:**

- **Absolute difference:** B converts **+0.92 percentage points** more (95% CI 0.23 to 1.61 pp).
- **Relative lift:** **+9.23%** (95% CI 2.27% to 16.18%).
- **Neither interval includes zero.**
- **What the interval means:** the true gain could be as small as 0.23 pp or as large as 1.61 pp, so the planned 1 pp MDE is plausible but not certain.
- **How the lift interval is built:** it divides the absolute interval by A's rate, treating that rate as fixed.

![Conversion by group](figures/fig1_conversion_by_group.png)

### Secondary metric: average order value among converters (§5, figure 2)

| Group | Converters | Mean | Median (95% bootstrap CI) | SD | Skew |
|---|---|---|---|---|---|
| A | 1,485 | 424.01 EGP | 372.45 (360.77 to 386.49) | 225.21 | 1.54 |
| B | 1,632 | 409.99 EGP | 358.04 (346.51 to 371.69) | 224.92 | 1.78 |

- **Welch's t-test:** t = -1.736, p = 0.0826. The difference B - A is -14.01 EGP (95% CI -29.84 to 1.81).
- **Result:** we **fail to reject** at the Bonferroni alpha of 0.0167. This does not show the order values are equal; B's are slightly lower but within chance.

![Order value distribution](figures/fig2_order_value_distribution.png)

### Guardrails (§5, figure 5), each judged at alpha 0.0167

| Guardrail | A | B | Test | Difference B - A (95% CI) | Result |
|---|---|---|---|---|---|
| Refund rate among converters | 86 / 1,485 = 5.79% | 96 / 1,632 = 5.88% | z = 0.108, p = 0.9137 | +0.09 pp (-1.56 to 1.74) | fail to reject, **not breached** |
| Page-load time | 2.405 s (n = 14,954) | 2.515 s (n = 15,046) | Welch t = 7.685, p = 1.58e-14 | +0.110 s (0.082 to 0.138), 4.6% slower | significant, **breached** |

![Page-load time by group](figures/fig5_page_load_by_group.png)

## Power and Peeking Audit

**Power and false positives** (§6):

- **Simulated power:** 4,000 simulated experiments at the planned 14,752 users per group gave **0.820** for a true 10% vs 11% conversion. The target is 0.80.
- **A/A false positive rate:** 4,000 A/A runs (10% vs 10%) gave **0.054**. The target is 0.05.
- **What this shows:** the test and the code behave as planned.
- **For this experiment:** with about 15,000 users per group it had close to 80% power for a 1 pp gain. A non-significant result here would still have left about a one-in-five chance of missing a real gain of that size.

**Peeking** (§7, figure 3):

- **Cumulative daily p-value:** it was below 0.05 on days 3, 5, 7 and 9 to 14.
- **What an early stop would have looked like:** a team checking every day could have stopped on day 3 (p = 0.0193, only 6,436 users). It would have declared a winner even though the p-value later rose above 0.05 again, on days 4, 6 and 8.
- **Simulated A/A test with 14 daily looks:** 1,000 runs, stopping at the first p < 0.05, gave a false winner in **22.3%** of runs (0.223), against 5% for one look.
- **What the decision uses:** only the planned day-14 result.

![Cumulative daily p-value](figures/fig3_cumulative_daily_pvalue.png)

## Exploratory Segments

Device was not in the plan, so these results cannot change the decision (§8, figure 4).

- EXPLORATORY: on mobile, B converts 10.01% (n = 9,680) against A's 8.72% (n = 9,676), a difference of +1.29 pp (95% CI 0.47 to 2.11 pp), which excludes zero.
- EXPLORATORY: on desktop, B converts 12.36% (n = 5,366) against A's 12.14% (n = 5,278), a difference of +0.21 pp (95% CI -1.03 to 1.46 pp), which includes zero.
- EXPLORATORY: the samples are smaller than the whole test and two segments were looked at, so a mobile-only gain is a hypothesis for a future planned test, not a finding.

![Conversion by device](figures/fig4_conversion_by_device_segment.png)

## AI Verification

I sent an AI assistant only aggregated numbers and asked for a conclusion (`ai_verification_log.md`; prompt in §10, checks in §11).

- **Accepted (6 claims):** all of its numbers, including z ≈ 2.60, p ≈ 0.009 and the 0.23 to 1.61 pp interval.
- **Corrected (2 claims):**
  - "Refunds are unchanged" became fail to reject, with a 95% CI up to +1.74 pp.
  - "Roughly 9% more revenue" was corrected: revenue was not a tested metric. B's order value was 14.01 EGP lower (not significant), and the descriptive revenue per visitor rose 5.6%.
- **Rejected (2 claims):** "the slower page load is negligible" and "launch B". Both contradict the guardrail and decision rule written before the test.

## Recommendation

**Do not launch** (rule 1 of the plan: the page-load guardrail is breached).

- **Conversion:** the one-page checkout lifted conversion by 0.92 pp, a result confirmed by three methods with an interval that excludes zero.
- **Page speed:** it also loaded 0.110 s slower, which is significant at the planned alpha of 0.0167. The plan defines that as a breach whatever the conversion result.
- **What a fixed version could be worth:** about **916 extra orders per 100,000 visitors**, with a 95% CI of **226 to 1,607** (§9).
- **What the order value does to revenue:** the order value was not higher in B (-14.01 EGP, fail to reject), so any revenue gain would come from more orders, not bigger baskets. The descriptive estimate is +2.37 EGP per visitor, about 236,508 EGP per 100,000 visitors (§9). It is not a tested result.
- **What the data cannot tell:**
  - whether 0.11 s slower loading hurts users in ways this test did not measure;
  - whether the gain lasts beyond 14 days;
  - whether B would win once its page speed is fixed.

## Limitations

- The data is simulated, so nothing here describes a real FreshKart or any real company.
- The test ran for 14 days with no calendar context, so seasonality, campaigns and novelty effects are not modelled.
- Each user appears once after de-duplication, so repeat purchases and retention cannot be studied.
- Revenue per visitor was not a planned metric. The revenue figure is descriptive only.
- The plan set no practical tolerance for page load, so any significant slowdown counts as a breach, even a small one.
- The relative-lift interval treats A's conversion rate as fixed, so it is slightly too narrow.
- Device is the only segment and was not planned.

## Next Steps

These are verification steps, not decisions:

1. Profile the one-page checkout to find where the extra 0.110 s comes from, then re-check page-load time on a staging build before any new test.
2. Re-run the A/B test with the faster B under a new pre-written plan with the same decision rule. Ideally, also set an agreed tolerance for page-load time.
3. Plan a mobile-focused test if the product team wants to confirm the EXPLORATORY mobile gain.
4. If revenue matters for the decision, add revenue per visitor to the next plan as a pre-planned metric.

## How to Reproduce

- **Packages:** Python 3.13 with numpy 2.2.6, pandas 2.2.3, scipy 1.18.1 and matplotlib 3.11.2 (`requirements.txt`).
- **Commands:** from the project folder, run:

```bash
python generate_data.py
python analysis.py
```

- **What they do:** `generate_data.py` rebuilds `checkout_ab_test.csv` (30,150 rows, 8 columns). `analysis.py` prints every number in this report, section by section, and saves the five figures in `figures/` at dpi 150.
- **Seeds:** every random step uses `np.random.default_rng` with seed 42. The full run takes about 17 seconds.
