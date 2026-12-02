import os
import pandas as pd
from datetime import datetime, timezone

# Replace with your own source from PLAN.md
DATA_URL = "https://raw.githubusercontent.com/owid/co2-data/master/owid-co2-data.csv"

os.makedirs("data", exist_ok=True)

df = pd.read_csv(DATA_URL)

# ---- Clean ----
df = df.dropna(how="all")
df.columns = [c.strip() for c in df.columns]
if "year" in df.columns:
    df = df[df["year"] >= 2000]          # keep file small

# ---- Validate (the run fails if the data looks wrong) ----
assert len(df) > 100, "Too few rows - source may have changed"

df.to_csv("data/data.csv", index=False)
with open("data/last_updated.txt", "w") as f:
    f.write(datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"))

print(f"Saved {len(df):,} rows")
