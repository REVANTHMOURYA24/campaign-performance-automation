"""Weekly campaign report: raw CSVs -> clean table -> SQL metrics -> outputs."""
import json
import sqlite3
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).parent
NUMERIC = ["impressions", "clicks", "spend", "orders", "sales"]


def load_raw(folder):
    files = sorted(Path(folder).glob("*.csv"))
    if not files:
        raise SystemExit("No CSVs in data/raw. Run: python generate_data.py")
    return pd.concat([pd.read_csv(f, dtype=str) for f in files], ignore_index=True)


def clean(raw):
    df = raw.rename(columns=lambda c: c.strip().lower().replace(" ", "_"))
    df = df.rename(columns={"campaign_name": "campaign"})
    df["campaign"] = df["campaign"].str.strip()
    for col in NUMERIC:
        # A blank means nothing was recorded; any other bad text raises an error.
        text = df[col].fillna("").str.replace(r"[₹,\s]", "", regex=True)
        df[col] = pd.to_numeric(text.replace("", "0"))
    # Decimals, so SQL does not round ratios such as 10 / 100 down to 0.
    df[["spend", "sales"]] = df[["spend", "sales"]].astype(float)
    df["date"] = pd.to_datetime(df["date"], format="%Y-%m-%d")
    df = df.drop_duplicates()
    # Same campaign and day with different numbers needs a person to decide.
    if df.duplicated(["date", "campaign"]).any():
        raise ValueError("Conflicting rows for the same campaign and date")
    df["week_start"] = (df["date"] - pd.to_timedelta(df["date"].dt.dayofweek, unit="D")).dt.strftime("%Y-%m-%d")
    df["date"] = df["date"].dt.strftime("%Y-%m-%d")
    return df.reset_index(drop=True)


def query(conn, name, params=None):
    sql = (ROOT / "sql" / f"{name}.sql").read_text(encoding="utf-8")
    return pd.read_sql_query(sql, conn, params=params or {})


def build(df, config):
    conn = sqlite3.connect(":memory:")
    df.to_sql("ad_daily", conn, index=False)
    result = {
        "campaign_summary": query(conn, "campaign_summary", {k: config[k] for k in ("target_acos", "min_spend_to_flag")}),
        "weekly_trend": query(conn, "weekly_trend"),
        "cvr_alerts": query(conn, "cvr_alerts", {k: config[k] for k in ("cvr_drop_alert", "min_clicks_for_alert")}),
    }
    conn.close()
    return result


def chart(result, target, path):
    weekly = result["weekly_trend"]
    camp = result["campaign_summary"].dropna(subset=["acos"]).sort_values("acos")
    fig, (a, b) = plt.subplots(1, 2, figsize=(13, 5))
    weeks = pd.to_datetime(weekly["week_start"]).dt.strftime("%d %b")
    a.plot(weeks, weekly["sales"] / 1000, color="#1f5f8b", marker="o", label="Sales")
    a.plot(weeks, weekly["spend"] / 1000, color="#d9822b", marker="o", label="Spend")
    a.set_title("Weekly sales and spend (₹ thousand)", loc="left")
    a.set_ylim(bottom=0)
    a.tick_params(axis="x", rotation=45)
    a.legend(frameon=False)
    colors = ["#c0392b" if s == "Above target" else "#1f5f8b" for s in camp["status"]]
    bars = b.barh(camp["campaign"], camp["acos"] * 100, color=colors)
    b.bar_label(bars, fmt="%.0f%%", padding=3)
    b.axvline(target * 100, color="#555555", linestyle="--")
    b.set_title(f"ACOS by campaign (dashed line: {target:.0%} target)", loc="left")
    b.margins(x=0.12)
    for ax in (a, b):
        ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def summary_text(result, config):
    w = result["weekly_trend"].iloc[-1]
    camps = result["campaign_summary"]
    above = camps[camps["status"] == "Above target"]
    lines = [f"# Weekly campaign report: week of {w['week_start']}", ""]
    wow = "" if pd.isna(w["sales_wow"]) else f" ({w['sales_wow']:+.1%} week on week)"
    lines += [f"- Sales: ₹{w['sales']:,.0f}{wow}", f"- Spend: ₹{w['spend']:,.0f}",
              f"- ACOS: {w['acos']:.1%}, ROAS: {w['roas']:.2f}", "",
              f"## Above {config['target_acos']:.0%} target ACOS (full period)", ""]
    lines += [f"- {r.campaign}: " + ("no sales" if pd.isna(r.acos) else f"{r.acos:.1%} ACOS")
              + f" on ₹{r.spend:,.0f} spend" for r in above.itertuples()] or ["- None"]
    lines += ["", "## Conversion alerts (latest week against previous 4 weeks)", ""]
    lines += [f"- {r.campaign}: {r.cvr:.1%} against {r.baseline_cvr:.1%} ({r.change:+.0%})"
              for r in result["cvr_alerts"].itertuples()] or ["- None"]
    return "\n".join(lines) + "\n"


def main():
    config = json.loads((ROOT / "config.json").read_text())
    raw = load_raw(ROOT / "data" / "raw")
    df = clean(raw)
    result = build(df, config)
    out = ROOT / "output"
    out.mkdir(exist_ok=True)
    df.to_csv(out / "ad_daily_clean.csv", index=False)
    for name, table in result.items():
        table.to_csv(out / f"{name}.csv", index=False)
    chart(result, config["target_acos"], out / "dashboard.png")
    (out / "weekly_summary.md").write_text(summary_text(result, config), encoding="utf-8")
    print(f"{len(raw)} raw rows -> {len(df)} clean rows ({len(raw) - len(df)} duplicates removed)")
    print((out / "weekly_summary.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
