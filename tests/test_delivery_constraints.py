"""验证当前结果汇总和冻结策略验收的不同约束。"""

import csv
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from delivery_data import strategy_summary


class StrategySummaryTests(unittest.TestCase):
    thresholds = {"threshold_high": 0.2682178602934613, "threshold_low": 0.086682547208175}

    def oot(self, affected):
        return [
            {"period": "OOT", "metric": "拒绝", "FPR": 821 / 85498, "cap": 0.01},
            {"period": "OOT", "metric": "总打扰", "FPR": affected, "cap": 0.05},
        ]

    def test_report_accepts_compliant_and_over_limit_rates(self):
        for rate in (0.049, 0.05, 0.051):
            with self.subTest(rate=rate):
                summary = strategy_summary([], self.oot(rate), self.thresholds)
                self.assertEqual(summary.iloc[1].FPR, rate)

    def test_frozen_check_accepts_published_rates(self):
        with (ROOT / "outputs/risk_strategy_oot.csv").open(encoding="utf-8", newline="") as file:
            affected = sum(
                float(row["normal_affected_rate"])
                for row in csv.DictReader(file) if row["strategy"] in {"Review", "Reject"}
            )
        summary = strategy_summary([], self.oot(affected), self.thresholds, verify_frozen=True)
        self.assertEqual(f"{summary.iloc[1].FPR:.4%}", "5.0995%")

    def test_frozen_check_rejects_other_rates_even_above_limit(self):
        for rate in (0.049, 0.05, 0.052):
            with self.subTest(rate=rate), self.assertRaises(AssertionError):
                strategy_summary([], self.oot(rate), self.thresholds, verify_frozen=True)

    def test_frozen_check_rejects_changed_thresholds(self):
        with self.assertRaisesRegex(ValueError, "冻结版本"):
            changed = dict(self.thresholds, threshold_low=0.09)
            strategy_summary([], self.oot(4360 / 85498), changed, verify_frozen=True)


if __name__ == "__main__":
    unittest.main()
