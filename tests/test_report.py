import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parents[1]))
from run_report import build, clean

CONFIG = {"target_acos": 0.30, "min_spend_to_flag": 0, "cvr_drop_alert": 0.10, "min_clicks_for_alert": 1}
COLS = ["Date", "Campaign Name", "Campaign Type", "Impressions", "Clicks", "Spend", "Orders", "Sales"]


def raw(*rows):
    return pd.DataFrame(rows, columns=COLS)


class ReportTests(unittest.TestCase):
    def test_cleaning(self):
        df = clean(raw(["2026-09-07", " A ", "SP", "1,000", "100", "₹1,200.50", "5", None],
                       ["2026-09-07", "A", "SP", "1,000", "100", "₹1,200.50", "5", None]))
        self.assertEqual(len(df), 1)
        self.assertEqual(df.loc[0, "spend"], 1200.50)
        self.assertEqual(df.loc[0, "sales"], 0)

    def test_conflicting_rows_stop_the_run(self):
        with self.assertRaises(ValueError):
            clean(raw(["2026-09-07", "A", "SP", "10", "1", "5", "0", "0"],
                      ["2026-09-07", "A", "SP", "10", "2", "9", "0", "0"]))

    def test_acos_uses_totals_and_sets_flags(self):
        df = clean(raw(["2026-09-07", "A", "SP", "100", "10", "10", "1", "100"],
                       ["2026-09-08", "A", "SP", "100", "10", "90", "1", "100"],
                       ["2026-09-07", "B", "SP", "100", "10", "10", "1", "100"],
                       ["2026-09-07", "C", "SP", "100", "10", "10", "0", "0"]))
        s = build(df, CONFIG)["campaign_summary"].set_index("campaign")
        self.assertEqual(s.loc["A", "acos"], 0.5)
        self.assertEqual(s.loc["A", "status"], "Above target")
        self.assertEqual(s.loc["B", "status"], "On target")
        self.assertEqual(s.loc["C", "status"], "Above target")

    def test_wow_and_cvr_alert(self):
        df = clean(raw(["2026-09-07", "A", "SP", "1000", "100", "10", "10", "100"],
                       ["2026-09-14", "A", "SP", "1000", "100", "10", "5", "150"]))
        result = build(df, CONFIG)
        self.assertEqual(result["weekly_trend"].iloc[-1]["sales_wow"], 0.5)
        self.assertEqual(result["cvr_alerts"].iloc[0]["change"], -0.5)


if __name__ == "__main__":
    unittest.main()
