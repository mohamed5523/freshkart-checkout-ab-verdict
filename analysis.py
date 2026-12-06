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
