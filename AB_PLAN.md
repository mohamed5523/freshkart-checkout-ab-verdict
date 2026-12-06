# A/B test plan: FreshKart one-page checkout

Written and saved before any data was generated or analysed. After the first results are printed, only typos may be fixed here; any other change goes in the last section, "Changes after seeing data".

## Business question

Does the new one-page checkout (group B) lead more visitors to complete a purchase than the current three-step checkout (group A), without making refunds or page loading worse?

## Decision to support

The Head of Growth decides next week whether to:

- **Launch** the one-page checkout to every user,
- **Do not launch**: keep the current three-step checkout, or
- **Extend the test**: run it longer before deciding.

## Hypotheses (primary metric)

- **H0:** the purchase conversion rate of B equals that of A (p_B - p_A = 0).
- **H1:** the purchase conversion rate of B differs from that of A (p_B - p_A ≠ 0).
- The test is two-sided: a worse checkout must be detected as well as a better one.

## Metrics

| Role | Metric | Definition | Test |
|---|---|---|---|
| Primary | Purchase conversion | users with `converted` = 1 / users in the group | pooled two-proportion z-test by hand, checked with a 2x2 chi-square (`correction=False`) and a permutation test (10,000 shuffles) |
| Secondary | Average order value (EGP) | mean `order_value_egp` among converted users | Welch's t-test (`equal_var=False`), plus a 95% percentile bootstrap interval for each group's median |
| Guardrail 1 | Refund rate | refunded orders / converted users | two-proportion z-test among converters |
| Guardrail 2 | Page-load time (seconds) | mean `page_load_seconds` per user | Welch's t-test |

- **Effect size for the primary metric:** the absolute difference in percentage points and the relative lift of B over A, each with a 95% confidence interval from the unpooled standard error.
- **Multiple metrics:** the secondary metric and the two guardrails are one family of three tests, so each is judged at a Bonferroni alpha of 0.05 / 3 = 0.0167.
- **Breached guardrail:** a guardrail counts as breached only if B is significantly worse at 0.0167 (higher refund rate or slower page load). Worse but not significant is a warning to report, not a breach.

## Design settings

| Setting | Value |
|---|---|
| Randomization unit | user (each user is assigned once to A or B) |
| Alpha (primary) | 0.05, two-sided |
| Power | 0.80 |
| Baseline conversion | 0.10 |
| Minimum detectable effect (MDE) | 0.01 absolute (0.10 to 0.11) |
| Alpha (secondary and guardrails) | 0.05 / 3 = 0.0167 |

## Sample size per group

The function below follows the A/B design formula: z for 1 - alpha/2, z for the power, the pooled average proportion, divided by the squared difference, rounded up.

```python
import numpy as np
from scipy import stats


def sample_size_per_group(p1, p2, alpha=0.05, power=0.80):
    z_alpha = stats.norm.ppf(1 - alpha / 2)
    z_power = stats.norm.ppf(power)
    p_bar = (p1 + p2) / 2
    n = (z_alpha + z_power) ** 2 * 2 * p_bar * (1 - p_bar) / (p2 - p1) ** 2
    return int(np.ceil(n))


sample_size_per_group(0.10, 0.11)    # 14,752 (14,751.97 before rounding up)
sample_size_per_group(0.10, 0.105)   # 57,764: halving the MDE needs about 3.9 times as many users
```

**Result:** 14,752 users per group, 29,504 users in total.

## Duration

- **Daily traffic:** 30,000 users over 14 days = 2,142.9 users per day.
- **Days needed:** 29,504 / 2,142.9 = 13.8 days.
- **Rounded up to whole weeks:** 2 weeks, so the test runs for **14 days**, and the decision is made once, on the day-14 data.

## Decision rule (fixed sample, applied once on day 14)

The primary result uses the two-sided p-value of the z-test and the 95% confidence interval of the absolute difference p_B - p_A. The guardrails use the Bonferroni alpha of 0.0167. The conditions are checked in this order, and the first one that holds gives the decision:

1. **Do not launch** if any guardrail is breached: B has a significantly higher refund rate or a significantly slower page load at alpha 0.0167. This holds whatever the primary result is.
2. **Launch** if the primary p-value is below 0.05, the whole 95% CI of p_B - p_A is above 0 (its lower bound is greater than 0), and no guardrail is breached.
3. **Do not launch** if the primary p-value is below 0.05 and the whole 95% CI is below 0: B converts significantly worse.
4. **Do not launch** if the primary result is not significant (the p-value is 0.05 or above, or the 95% CI includes 0) and the upper bound of the 95% CI is below the MDE of 0.01. The test then rules out a gain worth launching for, even with no guardrail breached.
5. **Extend the test** if the primary result is not significant (the p-value is 0.05 or above, or the 95% CI includes 0), the upper bound of the 95% CI is 0.01 or more, and no guardrail is breached. A gain of the planned size is still possible, so more data is needed.

Every possible result falls under exactly one outcome. Daily looks at the data (the peeking audit) do not change the decision; only day 14 counts. Segment results (device) are exploratory and cannot change the decision.

## Data

The data is simulated with `generate_data.py`, exactly as the brief specifies (N = 30,000, seed 42, plus 150 duplicated rows that imitate a logging error), so the findings apply only to this simulated experiment.

## Changes after seeing data

None.
