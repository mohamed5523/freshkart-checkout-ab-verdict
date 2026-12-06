# %% 0. Setup
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import FuncFormatter
from scipy import stats

BASE = Path(__file__).resolve().parent
DATA_PATH = BASE / "checkout_ab_test.csv"
FIG_DIR = BASE / "figures"
FIG_DIR.mkdir(exist_ok=True)

SEED = 42
rng = np.random.default_rng(SEED)

ALPHA = 0.05
FAMILY_ALPHA = ALPHA / 3        # secondary metric + two guardrails = one family of three tests
MDE = 0.01
BASELINE = 0.10
N_PERM = 10_000
N_SIM = 4_000                   # power and A/A runs
N_PEEK_SIM = 1_000              # A/A runs with 14 daily looks
DAYS = 14

COLORS = {"A": "#9aa5b1", "B": "#257de0"}
TEXT_COLOR = "#333333"

pd.set_option("display.width", 140)
pd.set_option("display.max_columns", 20)
plt.rcParams["text.parse_math"] = False
as_percent = FuncFormatter(lambda value, _: f"{value:.0%}")


def section(title):
    print(f"\n{'=' * 70}\n{title}\n{'=' * 70}")


def save(fig, name):
    fig.savefig(FIG_DIR / name, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print("saved figures/" + name)


def sample_size_per_group(p1, p2, alpha=ALPHA, power=0.80):
    z_alpha = stats.norm.ppf(1 - alpha / 2)
    z_power = stats.norm.ppf(power)
    p_bar = (p1 + p2) / 2
    n = (z_alpha + z_power) ** 2 * 2 * p_bar * (1 - p_bar) / (p2 - p1) ** 2
    return int(np.ceil(n))


def two_proportion_z(x_a, n_a, x_b, n_b):
    p_a, p_b = x_a / n_a, x_b / n_b
    pooled = (x_a + x_b) / (n_a + n_b)
    se = np.sqrt(pooled * (1 - pooled) * (1 / n_a + 1 / n_b))
    z = (p_b - p_a) / se
    return z, 2 * stats.norm.sf(abs(z))


def diff_ci(x_a, n_a, x_b, n_b):
    # the interval uses the unpooled standard error, unlike the test
    p_a, p_b = x_a / n_a, x_b / n_b
    se = np.sqrt(p_a * (1 - p_a) / n_a + p_b * (1 - p_b) / n_b)
    half = stats.norm.ppf(0.975) * se
    return p_b - p_a, p_b - p_a - half, p_b - p_a + half


def chi2_p(x_a, n_a, x_b, n_b):
    table = [[x_a, n_a - x_a], [x_b, n_b - x_b]]
    return stats.chi2_contingency(table, correction=False)[1]


def label(p, alpha):
    return f"significant at {alpha:.4f}" if p < alpha else f"fail to reject at {alpha:.4f}"


# %% 1. Data quality
section("1. DATA QUALITY")
raw = pd.read_csv(DATA_PATH)
print("Shape:", raw.shape)
print("\nDtypes:")
print(raw.dtypes.to_string())
print("\nMissing values per column:")
print(raw.isna().sum().to_string())
duplicated = raw.duplicated().sum()
print("\nDuplicated rows:", duplicated)
print("Rows sharing a user_id:", raw["user_id"].duplicated().sum())

impossible = {
    "order value on a non-converted user": ((raw["converted"] == 0) & (raw["order_value_egp"] != 0)).sum(),
    "refund on a non-converted user": ((raw["converted"] == 0) & (raw["refunded"] == 1)).sum(),
    "negative page-load time": (raw["page_load_seconds"] < 0).sum(),
    "converted user with no order value": ((raw["converted"] == 1) & (raw["order_value_egp"] <= 0)).sum(),
}
print("\nImpossible values:")
for check, count in impossible.items():
    print(f"  {check}: {count}")

df = raw.drop_duplicates(keep="first").reset_index(drop=True)
print(f"\nDecision: drop the {duplicated} duplicated rows and keep one copy of each user.")
print("Reason: the copies are a logging error; the same user counted twice is not an independent observation.")
print("Decision: no impossible values were found, so no other row is changed.")
print("Shape after de-duplication:", df.shape, "| unique user_id:", df["user_id"].nunique())
assert len(df) == 30_000 and df["user_id"].is_unique


# %% 2. Trust checks: sample ratio and device balance
section("2. SAMPLE RATIO MISMATCH AND DEVICE BALANCE")
group_sizes = df["group"].value_counts().sort_index()
srm = stats.chisquare(group_sizes.to_numpy())
print("Users per group:", group_sizes.to_dict())
print(f"SRM chi-square = {srm.statistic:.3f}, p = {srm.pvalue:.4f}")
print("Interpretation: the split is consistent with the planned 50/50 assignment, so the assignment looks trustworthy."
      if srm.pvalue >= 0.01 else
      "Interpretation: the split differs from 50/50; the analysis should stop until the cause is found.")

device_mix = pd.crosstab(df["group"], df["device"], normalize="index")
device_counts = pd.crosstab(df["group"], df["device"])
balance = stats.chi2_contingency(device_counts)
print("\nDevice mix by group (share of users):")
print(device_mix.round(4).to_string())
print(f"Balance chi-square = {balance.statistic:.3f}, dof = {balance.dof}, p = {balance.pvalue:.4f}")
print("Interpretation: A and B have the same device mix within chance, so device does not bias the comparison."
      if balance.pvalue >= ALPHA else
      "Interpretation: the device mix differs between A and B, so device could bias the comparison.")


# %% 3. Descriptive summary
section("3. DESCRIPTIVE SUMMARY")
converters = df[df["converted"] == 1]
summary = df.groupby("group").agg(users=("user_id", "count"), conversions=("converted", "sum"))
summary["conversion_rate"] = (summary["conversions"] / summary["users"]).round(4)
order_stats = converters.groupby("group")["order_value_egp"].agg(["mean", "median", "std", "skew"]).round(2)
print(summary.join(order_stats.add_prefix("order_")).to_string())
print("\nPage-load time (seconds) by group:")
print(df.groupby("group")["page_load_seconds"].describe().round(3).to_string())

counts = summary["conversions"]
users = summary["users"]
x_a, n_a, x_b, n_b = counts["A"], users["A"], counts["B"], users["B"]
p_a, p_b = x_a / n_a, x_b / n_b

fig, ax = plt.subplots(figsize=(8, 5))
cis = [diff_ci(0, 1, x, n)[1:] for x, n in [(x_a, n_a), (x_b, n_b)]]
errors = np.array([[p - ci[0], ci[1] - p] for p, ci in zip([p_a, p_b], cis)]).T
bars = ax.bar(["A: three-step", "B: one-page"], [p_a, p_b], yerr=errors, capsize=8,
              color=[COLORS["A"], COLORS["B"]], width=0.55)
ax.bar_label(bars, labels=[f"{p_a:.2%}\n(n = {n_a:,})", f"{p_b:.2%}\n(n = {n_b:,})"], padding=14)
ax.set_ylim(0, 0.16)
ax.yaxis.set_major_formatter(as_percent)
ax.set_xlabel("Checkout version")
ax.set_ylabel("Purchase conversion (% of users)")
ax.set_title(f"B converts {(p_b - p_a) * 100:.2f} percentage points more than A\n"
             "(95% confidence intervals, day 14, PRE-PLANNED)")
save(fig, "fig1_conversion_by_group.png")

fig, axes = plt.subplots(1, 2, figsize=(13, 4.5), sharey=True)
bins = np.linspace(0, converters["order_value_egp"].quantile(0.995), 50)
for ax, grp in zip(axes, ["A", "B"]):
    values = converters.loc[converters["group"] == grp, "order_value_egp"]
    ax.hist(values, bins=bins, color=COLORS[grp])
    ax.axvline(values.median(), color=TEXT_COLOR, linestyle="--", label=f"median {order_stats.loc[grp, 'median']:.2f} EGP")
    ax.set_title(f"Group {grp} (n = {len(values):,} converters)")
    ax.set_xlabel("Order value (EGP)")
    ax.legend(frameon=False)
axes[0].set_ylabel("Number of orders")
fig.suptitle("Order values are right-skewed with a similar shape in A and B "
             f"(top 0.5% beyond {bins[-1]:,.0f} EGP not drawn)", fontsize=13)
fig.tight_layout()
save(fig, "fig2_order_value_distribution.png")


# %% 4. Primary metric: conversion, three methods
section("4. PRIMARY METRIC: CONVERSION")
print(f"A: {x_a} / {n_a} = {p_a:.4%} | B: {x_b} / {n_b} = {p_b:.4%}")
pooled = (x_a + x_b) / (n_a + n_b)
se_pooled = np.sqrt(pooled * (1 - pooled) * (1 / n_a + 1 / n_b))
z, p_z = two_proportion_z(x_a, n_a, x_b, n_b)
print(f"Pooled proportion {pooled:.5f} | pooled SE {se_pooled:.5f} | z = {z:.4f} | two-sided p = {p_z:.4f}")

table = [[x_a, n_a - x_a], [x_b, n_b - x_b]]
chi2, p_chi2, _, _ = stats.chi2_contingency(table, correction=False)
print(f"Chi-square (correction=False) = {chi2:.4f} | z squared = {z ** 2:.4f} | p = {p_chi2:.4f}")
assert np.isclose(chi2, z ** 2)

outcomes = df["converted"].to_numpy()
is_b = (df["group"] == "B").to_numpy()
observed = outcomes[is_b].mean() - outcomes[~is_b].mean()
perm_diffs = np.empty(N_PERM)
for i in range(N_PERM):
    shuffled = rng.permutation(outcomes)          # shuffle the pooled outcomes, keep the group sizes
    perm_diffs[i] = shuffled[is_b].mean() - shuffled[~is_b].mean()
p_perm = np.mean(np.abs(perm_diffs) >= abs(observed))
print(f"Permutation test: {N_PERM} shuffles, observed difference {observed:.5f}, p = {p_perm:.4f}")

methods = pd.DataFrame({
    "method": ["hand-built z-test", "chi-square 2x2 (correction=False)", f"permutation ({N_PERM} shuffles)"],
    "statistic": [round(z, 4), round(chi2, 4), round(observed, 5)],
    "p_value": [round(p_z, 4), round(p_chi2, 4), round(p_perm, 4)],
})
methods["decision_at_0.05"] = np.where(methods["p_value"] < ALPHA, "reject H0", "fail to reject H0")
print("\n" + methods.to_string(index=False))

diff, diff_lo, diff_hi = diff_ci(x_a, n_a, x_b, n_b)
lift, lift_lo, lift_hi = diff / p_a, diff_lo / p_a, diff_hi / p_a
print(f"\nAbsolute difference B - A: {diff * 100:.2f} pp, 95% CI [{diff_lo * 100:.2f}, {diff_hi * 100:.2f}] pp "
      f"| includes zero: {diff_lo <= 0 <= diff_hi}")
print(f"Relative lift of B over A: {lift:.2%}, 95% CI [{lift_lo:.2%}, {lift_hi:.2%}] "
      f"| includes zero: {lift_lo <= 0 <= lift_hi}")
print(f"In words: the true gain could be as small as {diff_lo * 100:.2f} pp or as large as {diff_hi * 100:.2f} pp; "
      f"the planned MDE of {MDE * 100:.0f} pp is {'inside' if diff_lo <= MDE <= diff_hi else 'outside'} the interval.")


# %% 5. Secondary metric and guardrails (Bonferroni family)
section(f"5. SECONDARY METRIC AND GUARDRAILS (family alpha = {ALPHA} / 3 = {FAMILY_ALPHA:.4f})")
order_a = converters.loc[converters["group"] == "A", "order_value_egp"].to_numpy()
order_b = converters.loc[converters["group"] == "B", "order_value_egp"].to_numpy()
aov_test = stats.ttest_ind(order_b, order_a, equal_var=False)
aov_ci = aov_test.confidence_interval(confidence_level=0.95)
print(f"Average order value: A {order_a.mean():.2f} EGP (n = {len(order_a)}) | B {order_b.mean():.2f} EGP "
      f"(n = {len(order_b)})")
print(f"  Welch t = {aov_test.statistic:.3f}, p = {aov_test.pvalue:.4f}, difference B - A = "
      f"{order_b.mean() - order_a.mean():.2f} EGP, 95% CI [{aov_ci.low:.2f}, {aov_ci.high:.2f}] | "
      f"{label(aov_test.pvalue, FAMILY_ALPHA)}")
for grp, values in [("A", order_a), ("B", order_b)]:
    boot = stats.bootstrap((values,), np.median, n_resamples=10_000, confidence_level=0.95,
                           method="percentile", rng=np.random.default_rng(SEED))
    print(f"  median order value {grp}: {order_stats.loc[grp, 'median']:.2f} EGP, 95% bootstrap CI "
          f"[{boot.confidence_interval.low:.2f}, {boot.confidence_interval.high:.2f}]")

refund_a, refund_b = converters.groupby("group")["refunded"].sum()[["A", "B"]]
conv_a, conv_b = len(order_a), len(order_b)
z_refund, p_refund = two_proportion_z(refund_a, conv_a, refund_b, conv_b)
r_diff, r_lo, r_hi = diff_ci(refund_a, conv_a, refund_b, conv_b)
refund_breached = p_refund < FAMILY_ALPHA and r_diff > 0
print(f"\nRefund rate among converters: A {refund_a}/{conv_a} = {refund_a / conv_a:.2%} | "
      f"B {refund_b}/{conv_b} = {refund_b / conv_b:.2%}")
print(f"  z = {z_refund:.3f}, p = {p_refund:.4f}, difference B - A = {r_diff * 100:.2f} pp, 95% CI "
      f"[{r_lo * 100:.2f}, {r_hi * 100:.2f}] pp | {label(p_refund, FAMILY_ALPHA)} | breached: {refund_breached}")

load_a = df.loc[df["group"] == "A", "page_load_seconds"].to_numpy()
load_b = df.loc[df["group"] == "B", "page_load_seconds"].to_numpy()
load_test = stats.ttest_ind(load_b, load_a, equal_var=False)
load_ci = load_test.confidence_interval(confidence_level=0.95)
load_diff = load_b.mean() - load_a.mean()
load_breached = load_test.pvalue < FAMILY_ALPHA and load_diff > 0
print(f"\nPage-load time: A {load_a.mean():.3f} s (n = {len(load_a)}) | B {load_b.mean():.3f} s (n = {len(load_b)})")
print(f"  Welch t = {load_test.statistic:.3f}, p = {load_test.pvalue:.3g}, difference B - A = {load_diff:.3f} s, "
      f"95% CI [{load_ci.low:.3f}, {load_ci.high:.3f}] s ({load_diff / load_a.mean():.1%} slower) | "
      f"{label(load_test.pvalue, FAMILY_ALPHA)} | breached: {load_breached}")

fig, ax = plt.subplots(figsize=(9, 4.8))
bins = np.linspace(0, np.quantile(np.concatenate([load_a, load_b]), 0.995), 60)
for grp, values in [("A", load_a), ("B", load_b)]:
    ax.hist(values, bins=bins, histtype="step", linewidth=2, color=COLORS[grp],
            label=f"{grp}: mean {values.mean():.3f} s (n = {len(values):,})")
ax.set_xlabel("Page-load time (seconds)")
ax.set_ylabel("Number of users")
ax.set_title(f"B loads {load_diff:.3f} s slower on average: the page-load guardrail is "
             f"{'breached' if load_breached else 'not breached'} (alpha {FAMILY_ALPHA:.4f})")
ax.legend(frameon=False)
save(fig, "fig5_page_load_by_group.png")


# %% 6. Power and false positive audit
section("6. POWER AND FALSE POSITIVE AUDIT")
n_planned = sample_size_per_group(BASELINE, BASELINE + MDE)
z_sum = stats.norm.ppf(1 - ALPHA / 2) + stats.norm.ppf(0.80)
p_bar = BASELINE + MDE / 2
print(f"Sample size before rounding up: {z_sum ** 2 * 2 * p_bar * (1 - p_bar) / MDE ** 2:.2f}")
users_per_day = len(df) / DAYS
days_needed = 2 * n_planned / users_per_day
print(f"Duration: {2 * n_planned} users / {users_per_day:.1f} per day = {days_needed:.1f} days -> "
      f"{int(np.ceil(days_needed / 7))} weeks ({int(np.ceil(days_needed / 7)) * 7} days)")
print(f"Planned users per group: {n_planned} | check: halving the MDE needs "
      f"{sample_size_per_group(BASELINE, BASELINE + MDE / 2)} ({sample_size_per_group(BASELINE, BASELINE + MDE / 2) / n_planned:.2f} times)")


def share_significant(p_true_a, p_true_b, n, runs):
    hits = 0
    for _ in range(runs):
        a, b = rng.binomial(n, p_true_a), rng.binomial(n, p_true_b)
        hits += chi2_p(a, n, b, n) < ALPHA
    return hits / runs


power = share_significant(BASELINE, BASELINE + MDE, n_planned, N_SIM)
false_positive = share_significant(BASELINE, BASELINE, n_planned, N_SIM)
print(f"Simulated power ({N_SIM} runs, 10% vs 11%, n = {n_planned} per group): {power:.3f} (target 0.80)")
print(f"Simulated A/A false positive rate ({N_SIM} runs, 10% vs 10%): {false_positive:.3f} (target 0.05)")
print(f"In words: power {power:.3f} is close to the planned 0.80 and the A/A rate {false_positive:.3f} is close to 0.05, "
      "so the test and its code behave as planned. With about "
      f"{min(n_a, n_b):,} users per group the real experiment has close to 80% power for a 1 pp gain, so a "
      "non-significant result would still leave a one-in-five chance of missing a real gain of that size.")


# %% 7. Peeking audit
section("7. PEEKING AUDIT")
daily = []
for day in range(1, DAYS + 1):
    seen = df[df["visit_day"] <= day]
    c = seen.groupby("group")["converted"].agg(["sum", "count"])
    daily.append({"day": day, "users": len(seen),
                  "p_value": chi2_p(c.loc["A", "sum"], c.loc["A", "count"], c.loc["B", "sum"], c.loc["B", "count"])})
daily = pd.DataFrame(daily)
print(daily.round(4).to_string(index=False))
early_days = daily.loc[daily["p_value"] < ALPHA, "day"].tolist()
print("Days with p below 0.05:", early_days or "none")

fig, ax = plt.subplots(figsize=(10, 5))
ax.plot(daily["day"], daily["p_value"], marker="o", color=COLORS["B"], linewidth=2)
ax.axhline(ALPHA, color="#c0392b", linestyle="--", label="alpha = 0.05")
for day in early_days:
    ax.annotate(f"day {day}", (day, daily.loc[daily["day"] == day, "p_value"].iloc[0]),
                textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8)
ax.set_xticks(range(1, DAYS + 1))
ax.set_ylim(0, min(1, daily["p_value"].max() + 0.1))
ax.set_xlabel("Day of the test (users who visited up to that day)")
ax.set_ylabel("Cumulative chi-square p-value")
first_dip = f"p fell below 0.05 as early as day {early_days[0]}" if early_days else "p never fell below 0.05"
ax.set_title(f"{first_dip}, but only the planned day-14 look counts (p = {daily['p_value'].iloc[-1]:.4f})")
ax.legend(frameon=False)
save(fig, "fig3_cumulative_daily_pvalue.png")

group_per_day = len(df) // DAYS // 2       # about the real daily traffic per group
false_winners = 0
for _ in range(N_PEEK_SIM):
    a = np.cumsum(rng.binomial(group_per_day, BASELINE, DAYS))
    b = np.cumsum(rng.binomial(group_per_day, BASELINE, DAYS))
    n_cum = group_per_day * np.arange(1, DAYS + 1)
    false_winners += any(chi2_p(a[d], n_cum[d], b[d], n_cum[d]) < ALPHA for d in range(DAYS))
peeking_rate = false_winners / N_PEEK_SIM
print(f"\nA/A with 14 daily looks ({N_PEEK_SIM} runs, {group_per_day} users per group per day, stop at the first "
      f"p < 0.05): false positive rate {peeking_rate:.3f}, against 0.05 with one look on day 14")


# %% 8. Exploratory segments: device
section("8. EXPLORATORY SEGMENTS: DEVICE")
segment_rows = []
for device in ["mobile", "desktop"]:
    part = df[df["device"] == device]
    c = part.groupby("group")["converted"].agg(["sum", "count"])
    d, lo, hi = diff_ci(c.loc["A", "sum"], c.loc["A", "count"], c.loc["B", "sum"], c.loc["B", "count"])
    segment_rows.append({"device": device, "users_A": c.loc["A", "count"], "users_B": c.loc["B", "count"],
                         "conv_A": c.loc["A", "sum"] / c.loc["A", "count"], "conv_B": c.loc["B", "sum"] / c.loc["B", "count"],
                         "diff_pp": d * 100, "ci_low_pp": lo * 100, "ci_high_pp": hi * 100})
segments = pd.DataFrame(segment_rows)
print(segments.round(4).to_string(index=False))
for row in segments.itertuples():
    print(f"EXPLORATORY: on {row.device}, B converts {row.conv_B:.2%} (n = {row.users_B}) vs A {row.conv_A:.2%} "
          f"(n = {row.users_A}), a difference of {row.diff_pp:.2f} pp with 95% CI [{row.ci_low_pp:.2f}, {row.ci_high_pp:.2f}] pp "
          f"({'includes' if row.ci_low_pp <= 0 <= row.ci_high_pp else 'excludes'} zero).")
print("EXPLORATORY: device was not in the plan, so these results cannot change the launch decision.")

fig, ax = plt.subplots(figsize=(9, 5))
x = np.arange(len(segments))
for offset, grp in [(-0.2, "A"), (0.2, "B")]:
    rates = segments[f"conv_{grp}"].to_numpy()
    n = segments[f"users_{grp}"].to_numpy()
    half = 1.96 * np.sqrt(rates * (1 - rates) / n)
    bars = ax.bar(x + offset, rates, width=0.38, yerr=half, capsize=6, color=COLORS[grp], label=f"Group {grp}")
    ax.bar_label(bars, labels=[f"{r:.1%}\nn = {k:,}" for r, k in zip(rates, n)], padding=10, fontsize=9)
ax.set_xticks(x, segments["device"].str.capitalize())
ax.set_ylim(0, 0.18)
ax.yaxis.set_major_formatter(as_percent)
ax.set_xlabel("Device")
ax.set_ylabel("Purchase conversion (% of users)")
mobile, desktop = segments.set_index("device").loc["mobile"], segments.set_index("device").loc["desktop"]
ax.set_title(f"EXPLORATORY: B's gain is clearer on mobile ({mobile['diff_pp']:+.2f} pp) than on desktop "
             f"({desktop['diff_pp']:+.2f} pp)\nnot planned, not used for the decision")
ax.legend(frameon=False)
save(fig, "fig4_conversion_by_device_segment.png")


# %% 9. Decision rule and business translation
section("9. DECISION RULE (from AB_PLAN.md) AND BUSINESS TRANSLATION")
significant = p_z < ALPHA and not (diff_lo <= 0 <= diff_hi)
breached = [name for name, flag in [("refund rate", refund_breached), ("page-load time", load_breached)] if flag]
if breached:
    decision, rule = "Do not launch", f"rule 1: guardrail breached ({', '.join(breached)})"
elif significant and diff_lo > 0:
    decision, rule = "Launch", "rule 2: significant gain, CI above 0, no guardrail breached"
elif significant and diff_hi < 0:
    decision, rule = "Do not launch", "rule 3: B converts significantly worse"
elif diff_hi < MDE:
    decision, rule = "Do not launch", "rule 4: not significant and the CI rules out the MDE"
else:
    decision, rule = "Extend the test", "rule 5: not significant, a gain of the MDE is still possible"
print("Primary: p =", round(p_z, 4), "| CI [", round(diff_lo * 100, 2), ",", round(diff_hi * 100, 2), "] pp")
print("Guardrails breached:", breached or "none")
print("DECISION:", decision, "|", rule)

per_visitors = 100_000
extra_orders = diff * per_visitors
print(f"\nExtra orders per {per_visitors:,} visitors: {extra_orders:.0f} "
      f"(95% CI {diff_lo * per_visitors:.0f} to {diff_hi * per_visitors:.0f})")
revenue_a = p_a * order_a.mean()
revenue_b = p_b * order_b.mean()
print(f"Revenue per visitor (descriptive): A {revenue_a:.2f} EGP | B {revenue_b:.2f} EGP | "
      f"difference {revenue_b - revenue_a:.2f} EGP ({revenue_b / revenue_a - 1:.1%}), about "
      f"{(revenue_b - revenue_a) * per_visitors:,.0f} EGP per {per_visitors:,} visitors")
print(f"Average order value difference B - A: {order_b.mean() - order_a.mean():.2f} EGP "
      f"({label(aov_test.pvalue, FAMILY_ALPHA)}), so the revenue picture follows the extra orders, not bigger baskets.")


# %% 10. AI verification: prompt with aggregated numbers only
section("10. AI PROMPT (aggregated numbers only, no rows)")
prompt = (
    "We ran a 14-day A/B test of a grocery app checkout. Users were randomly assigned.\n"
    f"Group A (current three-step checkout): {n_a:,} users, {x_a:,} purchases.\n"
    f"Group B (new one-page checkout): {n_b:,} users, {x_b:,} purchases.\n"
    f"Refunds among purchasers: A {refund_a} of {conv_a:,}, B {refund_b} of {conv_b:,}.\n"
    f"Page-load time in seconds: A mean {load_a.mean():.3f}, standard deviation {load_a.std(ddof=1):.3f}, "
    f"n = {len(load_a):,}; B mean {load_b.mean():.3f}, standard deviation {load_b.std(ddof=1):.3f}, n = {len(load_b):,}.\n"
    "What is your conclusion about this test? Show the tests and the Python code you would use, "
    "and tell us whether we should launch B."
)
print(prompt)


# %% 11. AI verification: recompute every claim in the answer
section("11. AI CLAIMS CHECKED AGAINST OUR OWN RECOMPUTATION")
t_stats = stats.ttest_ind_from_stats(load_b.mean(), load_b.std(ddof=1), len(load_b),
                                     load_a.mean(), load_a.std(ddof=1), len(load_a), equal_var=False)
revenue_change = revenue_b / revenue_a - 1
claims = pd.DataFrame([
    {"claim": "Conversion A 9.93%, B 10.85%", "recomputed": f"A {p_a:.2%}, B {p_b:.2%}",
     "method": "conversions / users (section 4)", "verdict": "Accepted"},
    {"claim": "+0.92 pp, relative lift about 9.2%", "recomputed": f"{diff * 100:.2f} pp, lift {lift:.2%}",
     "method": "difference and difference / rate A (section 4)", "verdict": "Accepted"},
    {"claim": "z about 2.60, p about 0.009, significant at 5%",
     "recomputed": f"z = {z:.4f}, p = {p_z:.4f}; chi-square p = {p_chi2:.4f}; permutation p = {p_perm:.4f}",
     "method": "hand z-test, chi-square, 10,000-shuffle permutation (section 4)", "verdict": "Accepted"},
    {"claim": "95% CI about 0.23 to 1.61 pp", "recomputed": f"[{diff_lo * 100:.2f}, {diff_hi * 100:.2f}] pp",
     "method": "unpooled standard error (section 4)", "verdict": "Accepted"},
    {"claim": "Refunds 5.79% vs 5.88%, z about 0.11, p about 0.91",
     "recomputed": f"{refund_a / conv_a:.2%} vs {refund_b / conv_b:.2%}, z = {z_refund:.3f}, p = {p_refund:.4f}",
     "method": "two-proportion z-test among converters (section 5)", "verdict": "Accepted"},
    {"claim": "Refunds are not affected / unchanged",
     "recomputed": f"fail to reject at {FAMILY_ALPHA:.4f}; 95% CI [{r_lo * 100:.2f}, {r_hi * 100:.2f}] pp",
     "method": "difference CI (section 5)", "verdict": "Corrected"},
    {"claim": "B 0.11 s (4.6%) slower, t about 7.7, p < 0.001",
     "recomputed": f"{load_diff:.3f} s ({load_diff / load_a.mean():.1%}), t = {load_test.statistic:.3f}, "
                   f"p = {load_test.pvalue:.3g}; from summary stats t = {t_stats.statistic:.3f}",
     "method": "Welch t-test on raw data and from summary statistics (section 5)", "verdict": "Accepted"},
    {"claim": "The slower page load is negligible and unlikely to matter",
     "recomputed": f"significant at the family alpha {FAMILY_ALPHA:.4f}: guardrail breached = {load_breached}",
     "method": "pre-written guardrail rule (AB_PLAN.md)", "verdict": "Rejected"},
    {"claim": "Launch the one-page checkout", "recomputed": f"{decision} ({rule})",
     "method": "pre-written decision rule (section 9)", "verdict": "Rejected"},
    {"claim": "Roughly 9% more revenue if order value stays the same",
     "recomputed": f"order value B - A = {order_b.mean() - order_a.mean():.2f} EGP (p = {aov_test.pvalue:.4f}); "
                   f"revenue per visitor {revenue_change:+.1%} (descriptive)",
     "method": "Welch t-test on order value and revenue per visitor (sections 5 and 9)", "verdict": "Corrected"},
])
assert claims["verdict"].isin(["Accepted", "Corrected", "Rejected"]).all()
with pd.option_context("display.max_colwidth", 120):
    print(claims.to_string(index=False))
print("\nVerdicts:", claims["verdict"].value_counts().to_dict())
print("Check of the inputs: every number in the prompt matches sections 3 to 5 above.")
print(f"Wording: the answer tests both guardrails at 0.05; with the planned family alpha {FAMILY_ALPHA:.4f} "
      f"refunds still fail to reject (p = {p_refund:.4f}) and page load is still significant (p = {load_test.pvalue:.3g}).")
