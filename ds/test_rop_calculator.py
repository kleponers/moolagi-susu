import unittest

from rop_calculator import (
    calculate_rop,
    calculate_rop_from_history,
    filter_normal_usage,
)


class TestRopCalculator(unittest.TestCase):
    def test_calculate_rop_contract_keys_and_empirical_method(self):
        usage = [10.0, 12.0, 14.0, 15.0, 18.0, 20.0, 22.0]
        res = calculate_rop(
            usage, lead_time_days=2, service_level=0.95, method="empirical_percentile"
        )
        self.assertEqual(
            set(res.keys()),
            {
                "avg_daily_demand",
                "safety_stock",
                "reorder_point",
                "method_used",
                "formula_explanation",
            },
        )
        self.assertEqual(res["method_used"], "empirical_percentile")
        self.assertAlmostEqual(res["avg_daily_demand"], sum(usage) / len(usage), places=4)
        self.assertGreater(res["safety_stock"], 0.0)
        self.assertAlmostEqual(
            res["reorder_point"],
            res["avg_daily_demand"] * 2 + res["safety_stock"],
            places=3,
        )

    def test_calculate_rop_normal_z_with_ml_prediction(self):
        usage = [10.0, 12.0, 14.0, 16.0, 18.0]
        res = calculate_rop(
            usage,
            lead_time_days=1,
            predicted_daily_demand=20.0,
            service_level=0.95,
            method="normal_z",
        )
        self.assertEqual(res["method_used"], "normal_z")
        self.assertEqual(res["avg_daily_demand"], 20.0)
        self.assertAlmostEqual(res["reorder_point"], 20.0 + res["safety_stock"], places=4)

    def test_filter_normal_usage_excludes_stockout_and_has_fallback(self):
        usage = [0.4, 0.0, 0.5, 0.0]
        flags = [False, True, False, True]
        self.assertEqual(filter_normal_usage(usage, flags), [0.4, 0.5])

        all_so = [True, True]
        self.assertEqual(filter_normal_usage([0.0, 0.1], all_so), [0.0, 0.1])

    def test_calculate_rop_from_history_ignores_stockout_days(self):
        history = [
            {"date": "2026-09-01", "usage": 0.4, "is_stockout_day": False},
            {"date": "2026-09-02", "usage": 0.0, "is_stockout_day": True},
            {"date": "2026-09-03", "usage": 0.5, "is_stockout_day": False},
        ]
        res = calculate_rop_from_history(history, lead_time_days=1)
        self.assertAlmostEqual(res["avg_daily_demand"], 0.45, places=4)

    def test_calculate_rop_validation_errors(self):
        with self.assertRaises(ValueError):
            calculate_rop([], lead_time_days=1)
        with self.assertRaises(ValueError):
            calculate_rop([1.0, -0.5], lead_time_days=1)
        with self.assertRaises(ValueError):
            calculate_rop([1.0, 2.0], lead_time_days=-1)
        with self.assertRaises(ValueError):
            calculate_rop([1.0, 2.0], lead_time_days=1, service_level=1.0)
        with self.assertRaises(ValueError):
            calculate_rop([1.0, 2.0], lead_time_days=1, method="unknown")


if __name__ == "__main__":
    unittest.main()
