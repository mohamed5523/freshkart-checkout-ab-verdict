from pathlib import Path

import numpy as np
import pandas as pd

OUT_PATH = Path(__file__).resolve().parent / "checkout_ab_test.csv"
N = 30_000

rng = np.random.default_rng(42)

# draw order matters: every draw below uses the same generator, in the order of the specification
visit_day = rng.integers(1, 15, N)                                   # 1 to 14, the upper value is excluded
device = np.where(rng.random(N) < 0.65, "mobile", "desktop")
group = np.where(rng.random(N) < 0.5, "A", "B")

p_conv = np.where(group == "A",
                  np.where(device == "mobile", 0.09, 0.12),
                  np.where(device == "mobile", 0.10, 0.125))
converted = (rng.random(N) < p_conv).astype(int)

order_value_egp = np.round(np.where(converted == 1, rng.lognormal(5.9, 0.5, N), 0), 2)
refunded = np.where(converted == 1, rng.random(N) < np.where(group == "A", 0.05, 0.065), False).astype(int)
page_load_seconds = np.round(np.where(group == "A", rng.gamma(4, 0.6, N), rng.gamma(4, 0.625, N)), 2)

df = pd.DataFrame({
    "user_id": np.arange(1, N + 1),
    "visit_day": visit_day,
    "device": device,
    "group": group,
    "converted": converted,
    "order_value_egp": order_value_egp,
    "refunded": refunded,
    "page_load_seconds": page_load_seconds,
})

# 150 exact copies imitate a logging error
df = pd.concat([df, df.sample(150, random_state=1)], ignore_index=True)
df.to_csv(OUT_PATH, index=False)

print("Saved", OUT_PATH.name)
print("Shape:", df.shape)
print("Duplicated rows:", df.duplicated().sum())
print(df.head())
