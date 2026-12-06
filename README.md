# FreshKart Checkout A/B Verdict

This project is a pre-planned A/B test analysis of FreshKart's one-page checkout (B) against the current three-step checkout (A). It ends in a Launch / Do not launch / Extend recommendation.

FreshKart is a fictional grocery-delivery app, and the data is simulated for training, so the results apply to this simulated experiment only.

**Result:** Do not launch. B raised conversion by 0.92 percentage points (95% CI 0.23 to 1.61 pp), but it breached the page-load guardrail: it was 0.110 s slower, p = 1.58e-14, at the planned alpha of 0.0167. Details are in [EXPERIMENT_REPORT.md](EXPERIMENT_REPORT.md).

## Files

| File | What it is |
|---|---|
| `AB_PLAN.md` | the experiment plan and decision rule, written before any analysis |
| `generate_data.py` | builds the simulated experiment exactly as specified (seed 42) |
| `checkout_ab_test.csv` | the generated data: 30,150 rows and 8 columns, including 150 duplicated rows |
| `analysis.py` | the full analysis; prints every number used in the report, in numbered sections |
| `EXPERIMENT_REPORT.md` | the evidence-based report and recommendation |
| `ai_verification_log.md` | the prompt with aggregated numbers, the verbatim AI answer and the claim-by-claim verdicts |
| `requirements.txt` | the package versions used |
| `figures/fig1_conversion_by_group.png` | conversion comparison with 95% confidence intervals |
| `figures/fig2_order_value_distribution.png` | order-value distribution of converters in A and B |
| `figures/fig3_cumulative_daily_pvalue.png` | cumulative daily p-value with the 0.05 line |
| `figures/fig4_conversion_by_device_segment.png` | conversion by device, exploratory |
| `figures/fig5_page_load_by_group.png` | page-load time in A and B (guardrail) |

## How to run

Run these from the project folder, in this order (use `python3` on macOS or Linux if `python` is not found):

```bash
pip install -r requirements.txt
python generate_data.py
python analysis.py
```

- `generate_data.py` rebuilds `checkout_ab_test.csv`.
- `analysis.py` prints sections 1 to 11 and saves the five figures in `figures/`. It takes about 17 seconds.
- Every random step uses `np.random.default_rng` with seed 42, so the numbers are the same on every run.

## Python and package versions

| Package | Version |
|---|---|
| Python | 3.13.18 |
| numpy | 2.2.6 |
| pandas | 2.2.3 |
| scipy | 1.18.1 |
| matplotlib | 3.11.2 |

## Time per phase

| Phase | Planned (min) | Spent (min, approximate) |
|---|---|---|
| 1. Design the experiment | 35 | 29 |
| 2. Generate and inspect the data | 40 | 34 |
| 3. Trust checks and descriptive EDA | 35 | 29 |
| 4. Primary metric analysis | 50 | 42 |
| 5. Secondary metric and guardrails | 35 | 29 |
| 6. Power and peeking audit | 35 | 29 |
| 7. Segments and AI verification | 30 | 25 |
| 8. Recommendation and report | 40 | 33 |
| **Total** | **300** | **250** |
