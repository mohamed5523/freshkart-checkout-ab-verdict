# AI verification log

- **Tool:** a general-purpose AI chat assistant.
- **What was shared:** only aggregated numbers: users and purchases per group, refund counts among purchasers, and page-load means, standard deviations and counts. No rows of `checkout_ab_test.csv` were shared.
- **Where the prompt comes from:** it is built and printed by `analysis.py`, section 10. Every recomputed value below is printed by `analysis.py`, section 11.

## Prompt sent

```text
We ran a 14-day A/B test of a grocery app checkout. Users were randomly assigned.
Group A (current three-step checkout): 14,954 users, 1,485 purchases.
Group B (new one-page checkout): 15,046 users, 1,632 purchases.
Refunds among purchasers: A 86 of 1,485, B 96 of 1,632.
Page-load time in seconds: A mean 2.405, standard deviation 1.202, n = 14,954; B mean 2.515, standard deviation 1.268, n = 15,046.
What is your conclusion about this test? Show the tests and the Python code you would use, and tell us whether we should launch B.
```

## AI answer (verbatim)

Here is how I would analyse this test.

**1. Conversion (primary metric)**

- A: 1,485 / 14,954 = 9.93%
- B: 1,632 / 15,046 = 10.85%
- Difference: +0.92 percentage points, a relative lift of about 9.2%

```python
import numpy as np
from scipy import stats

x_a, n_a, x_b, n_b = 1485, 14954, 1632, 15046
p_a, p_b = x_a / n_a, x_b / n_b
p_pool = (x_a + x_b) / (n_a + n_b)
se = np.sqrt(p_pool * (1 - p_pool) * (1 / n_a + 1 / n_b))
z = (p_b - p_a) / se
p_value = 2 * stats.norm.sf(abs(z))
print(z, p_value)   # about 2.60 and 0.009
```

The result is z ≈ 2.60 and p ≈ 0.009. The 95% confidence interval for the difference is roughly 0.23 to 1.61 percentage points. B's conversion rate is significantly higher at the 5% level.

**2. Refund rate (guardrail)**

- A: 86 / 1,485 = 5.79%
- B: 96 / 1,632 = 5.88%

The same z-test gives z ≈ 0.11 and p ≈ 0.91. Refunds are not affected by the new checkout.

**3. Page-load time (guardrail)**

- A: 2.405 s, B: 2.515 s, so B is about 0.11 s (4.6%) slower.

```python
t, p = stats.ttest_ind_from_stats(2.515, 1.268, 15046, 2.405, 1.202, 14954, equal_var=False)
print(t, p)   # about 7.7 and p < 0.001
```

This is statistically significant, but 0.11 seconds is very small and unlikely to matter to users.

**Conclusion**

B increases conversion by about 9%, and the result is statistically significant. Refunds are unchanged, and the extra page-load time is negligible. I recommend launching the one-page checkout. If the average order value stays the same, about 9% more orders should mean roughly 9% more revenue. You could keep working on page speed after the launch.

## Verification with the five-step checklist

1. **Check the inputs.** The answer uses the same counts and summaries as the prompt: 1,485 / 14,954, 1,632 / 15,046, 86 / 1,485, 96 / 1,632, and 2.405 s against 2.515 s. Nothing was dropped or changed.
2. **Recompute the test.**
   - **Conversion:** our hand-built z-test gives z = 2.6006 and p = 0.0093. The 2x2 chi-square (`correction=False`) gives 6.7631, which equals z squared, with p = 0.0093.
   - **Page load:** Welch's t-test on the raw data gives t = 7.685, the same as from the summary statistics.
3. **Verify by simulation.**
   - **Permutation test:** 10,000 shuffles give p = 0.0088, which leads to the same decision as the z-test.
   - **Power and false positives:** the simulated power is 0.820 and the A/A false positive rate is 0.054, so the test behaves as planned (section 6).
4. **Check the effect size and the interval.** The answer gives both the absolute difference (0.92 pp, 95% CI 0.23 to 1.61 pp) and the relative lift (9.23%), and does not mix them up.
5. **Check the wording.**
   - **Multiple tests:** the answer judges both guardrails at 0.05, but the plan treats them, with the order value, as a family judged at 0.05 / 3 = 0.0167. The conclusions do not change at that alpha.
   - **Errors in the wording:** the answer turns "fail to reject" on refunds into "unchanged". It also calls a significant guardrail result "negligible" with no evidence about users, and talks about revenue, which was not the primary metric.

## Claim-by-claim table

| # | Claim in the AI answer | Our recomputed value | Method | Verdict |
|---|---|---|---|---|
| 1 | Conversion A 9.93%, B 10.85% | A 9.93%, B 10.85% | conversions / users (section 4) | Accepted |
| 2 | +0.92 pp, relative lift about 9.2% | 0.92 pp, lift 9.23% | difference, and difference / rate A (section 4) | Accepted |
| 3 | z ≈ 2.60, p ≈ 0.009, significant at 5% | z = 2.6006, p = 0.0093; chi-square p = 0.0093; permutation p = 0.0088 | hand z-test, chi-square, 10,000-shuffle permutation (section 4) | Accepted |
| 4 | 95% CI roughly 0.23 to 1.61 pp | [0.23, 1.61] pp | unpooled standard error (section 4) | Accepted |
| 5 | Refunds 5.79% vs 5.88%, z ≈ 0.11, p ≈ 0.91 | 5.79% vs 5.88%, z = 0.108, p = 0.9137 | two-proportion z-test among converters (section 5) | Accepted |
| 6 | Refunds are not affected / unchanged | fail to reject at 0.0167; 95% CI [-1.56, 1.74] pp | difference CI (section 5) | Corrected: a non-significant result is not proof of no difference, and B's refund rate could still be up to 1.74 pp higher |
| 7 | B about 0.11 s (4.6%) slower, t ≈ 7.7, p < 0.001 | 0.110 s (4.6%), t = 7.685, p = 1.58e-14 | Welch t-test on raw data and from summary statistics (section 5) | Accepted |
| 8 | The slower page load is negligible and unlikely to matter | significant at the family alpha 0.0167; guardrail breached = True | pre-written guardrail rule (AB_PLAN.md) | Rejected: the data has no measure of how users feel the delay, and the plan defines a significant slowdown as a breach |
| 9 | Launch the one-page checkout | Do not launch (rule 1: guardrail breached, page-load time) | pre-written decision rule (section 9) | Rejected |
| 10 | Roughly 9% more revenue if order value stays the same | order value B - A = -14.01 EGP (p = 0.0826); revenue per visitor +5.6% (descriptive) | Welch t-test on order value and revenue per visitor (sections 5 and 9) | Corrected: revenue was not a tested metric; order value was lower in B (not significant), and descriptive revenue per visitor rose 5.6%, not 9% |

Verdicts: 6 Accepted, 2 Corrected, 2 Rejected.

## Corrected conclusion

The answer's numbers are right but its conclusion is not:

- **The gain is real:** the one-page checkout raised conversion by 0.92 percentage points (95% CI 0.23 to 1.61 pp; p = 0.0093, confirmed by chi-square and a permutation test).
- **But a guardrail is breached:** it also made page loading 0.110 s slower (95% CI 0.082 to 0.138 s). That is significant at the planned family alpha of 0.0167, which the plan defines as a breached guardrail.
- **Refunds stay open:** the refund difference fails to reject at 0.0167, but its interval still allows up to 1.74 pp more refunds.
- **Decision:** under the decision rule written before the analysis, the result is **Do not launch**. Revenue was not tested, so no revenue promise can be made.
