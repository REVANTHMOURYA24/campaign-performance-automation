"""Create synthetic weekly ad reports. No real seller or client data is used.

The files contain deliberate problems (duplicate rows, rupee signs, commas,
stray spaces, blank sales) so the cleaning step has something real to do.
"""
from pathlib import Path

import numpy as np
import pandas as pd

RAW = Path(__file__).parent / "data" / "raw"
START, WEEKS = "2026-09-07", 12  # a Monday

# name, type, daily impressions, click rate, cost per click, conversion rate, order value
CAMPAIGNS = [
    ("Office Chairs - Exact", "Sponsored Products", 5200, 0.011, 14, 0.060, 1900),
    ("Office Chairs - Broad", "Sponsored Products", 9000, 0.007, 16, 0.022, 1850),
    ("Printer Paper - Exact", "Sponsored Products", 7000, 0.013, 6, 0.110, 420),
    ("Printer Paper - Auto", "Sponsored Products", 8200, 0.008, 7, 0.050, 400),
    ("Desk Lamps - Brand", "Sponsored Brands", 6000, 0.009, 11, 0.048, 780),
    ("Safety Gloves - Exact", "Sponsored Products", 4300, 0.012, 8, 0.085, 560),
    ("Storage Bins - Retarget", "Sponsored Display", 11000, 0.004, 9, 0.030, 650),
    ("Whiteboards - Brand", "Sponsored Brands", 3900, 0.010, 12, 0.055, 1250),
]


def main():
    rng = np.random.default_rng(42)
    RAW.mkdir(parents=True, exist_ok=True)
    days = pd.date_range(START, periods=WEEKS * 7)
    rows = []
    for i, day in enumerate(days):
        weekday = 0.65 if day.dayofweek >= 5 else 1.0
        for name, kind, imp, ctr, cpc, cvr, aov in CAMPAIGNS:
            # Planted issue: one campaign stops converting in the final week.
            if name == "Desk Lamps - Brand" and i >= (WEEKS - 1) * 7:
                cvr *= 0.5
            impressions = rng.poisson(imp * weekday * (1 + 0.004 * i))
            clicks = rng.binomial(impressions, ctr)
            orders = rng.binomial(clicks, cvr)
            rows.append([day.strftime("%Y-%m-%d"), name, kind, impressions, clicks,
                         round(clicks * cpc * rng.normal(1, 0.05), 2), orders,
                         round(orders * aov * rng.normal(1, 0.04), 2)])
    cols = ["Date", "Campaign Name", "Campaign Type", "Impressions", "Clicks",
            "Spend", "Orders", "Sales"]
    df = pd.DataFrame(rows, columns=cols)

    for w in range(WEEKS):
        part = df.iloc[w * 7 * len(CAMPAIGNS):(w + 1) * 7 * len(CAMPAIGNS)].copy()
        part["Spend"] = part["Spend"].map(lambda v: f"₹{v:,.2f}")
        part["Sales"] = part["Sales"].map(lambda v: "" if v == 0 else f"₹{v:,.2f}")
        messy = part.sample(5, random_state=w).index
        part.loc[messy, "Campaign Name"] = "  " + part.loc[messy, "Campaign Name"] + " "
        part = pd.concat([part, part.sample(3, random_state=w)])  # duplicates
        part.to_csv(RAW / f"ad_report_week_{w + 1:02d}.csv", index=False)
    print(f"Wrote {WEEKS} weekly files to {RAW}")


if __name__ == "__main__":
    main()
