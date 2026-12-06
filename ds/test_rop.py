"""Unit test menyeluruh untuk modul final `ds/rop.py` (termasuk validasi manual & skenario ekstrem)."""

from __future__ import annotations

import math
import statistics
import unittest
from pathlib import Path

from rop import (
    CRITICAL_VALIDATION_INGREDIENTS,
    ICE_CREAM_DEPENDENT_INGREDIENTS,
    INGREDIENT_PARAMETERS,
    calculate_rop,
    calculate_rop_from_history,
    estimate_expected_stock,
    estimate_usage_for_day,
    estimate_usage_from_sales,
    evaluate_ingredient_rop,
    filter_normal_usage,
    load_recipes_csv,
    load_sales_csv,
    moving_average_forecast,
)

DS_DIR = Path(__file__).resolve().parent
DATA_DIR = DS_DIR / "data"


class TestRopFinalModule(unittest.TestCase):
    def test_master_parameters_cover_all_17_active_ingredients(self):
        self.assertEqual(len(INGREDIENT_PARAMETERS), 17)
        self.assertTrue(set(CRITICAL_VALIDATION_INGREDIENTS).issubset(INGREDIENT_PARAMETERS))
        self.assertEqual(INGREDIENT_PARAMETERS["ING-SUSU"].min_safety_stock, 10.0)
        self.assertEqual(INGREDIENT_PARAMETERS["ING-ESKRIM"].min_safety_stock, 1.0)
        self.assertEqual(INGREDIENT_PARAMETERS["ING-POWDER"].lead_time_days, 2)
        self.assertEqual(INGREDIENT_PARAMETERS["ING-CUP-14"].min_safety_stock, 5.0)
        self.assertEqual(INGREDIENT_PARAMETERS["ING-CUP-22"].min_safety_stock, 5.0)

    def test_usage_estimation_from_sales_matches_manual_calculation(self):
        sales = [
            {"date": "2026-11-01", "menu_id": "MOO-BASIC-ORIGINAL-S", "qty": 10},
            {"date": "2026-11-01", "menu_id": "MOO-FLOAT-MATCHA-L", "qty": 4},
        ]
        recipes = [
            {"menu_id": "MOO-BASIC-ORIGINAL-S", "ingredient_id": "ING-SUSU", "qty_per_serving": 0.15},
            {"menu_id": "MOO-FLOAT-MATCHA-L", "ingredient_id": "ING-SUSU", "qty_per_serving": 0.25},
            {"menu_id": "MOO-FLOAT-MATCHA-L", "ingredient_id": "ING-ESKRIM", "qty_per_serving": 0.0075},
        ]
        daily = estimate_usage_from_sales(sales, recipes)
        # Susu = 10*0.15 + 4*0.25 = 2.5 L; Es Krim = 4*0.0075 = 0.03 ember
        self.assertAlmostEqual(daily["2026-11-01"]["ING-SUSU"], 2.5, places=6)
        self.assertAlmostEqual(daily["2026-11-01"]["ING-ESKRIM"], 0.03, places=6)

        day_detail = estimate_usage_for_day(sales, recipes, "ING-SUSU", target_date="2026-11-01")
        self.assertAlmostEqual(day_detail["estimated_usage"], 2.5, places=6)
        self.assertEqual(day_detail["contributing_skus"], 2)
        self.assertIn("ING-SUSU", day_detail["formula_explanation"])

    def test_usage_estimation_matches_real_dummy_csv_sample_day(self):
        sales = load_sales_csv(DATA_DIR / "sales_penjualan_dummy.csv")
        recipes = load_recipes_csv(DATA_DIR / "recipes_master.csv")
        susu = estimate_usage_for_day(sales, recipes, "ING-SUSU", target_date="2025-12-01")
        eskrim = estimate_usage_for_day(sales, recipes, "ING-ESKRIM", target_date="2025-12-01")
        self.assertAlmostEqual(susu["estimated_usage"], 25.85, places=4)
        self.assertAlmostEqual(eskrim["estimated_usage"], 0.255, places=4)

    def test_expected_stock_and_variance_manual_cases(self):
        # Normal: 35 + 20 - 25.85 = 29.15; actual 29.0 -> var -0.15 (Sesuai perkiraan)
        res_ok = estimate_expected_stock(35.0, 25.85, restock_qty=20.0, actual_closing_stock=29.0, unit="liter")
        self.assertAlmostEqual(res_ok["expected_stock"], 29.15, places=4)
        self.assertAlmostEqual(res_ok["variance"], -0.15, places=4)
        self.assertEqual(res_ok["status_note"], "Sesuai perkiraan")

        # Deficit beyond tolerance
        res_low = estimate_expected_stock(10.0, 2.0, restock_qty=0.0, actual_closing_stock=6.0, unit="kg")
        self.assertAlmostEqual(res_low["expected_stock"], 8.0, places=4)
        self.assertAlmostEqual(res_low["variance"], -2.0, places=4)
        self.assertIn("lebih rendah", res_low["status_note"].lower())

        # Floor at 0 when usage > available stock
        res_floor = estimate_expected_stock(1.0, 5.0, restock_qty=0.0, actual_closing_stock=0.0)
        self.assertEqual(res_floor["expected_stock"], 0.0)
        self.assertEqual(res_floor["variance"], 0.0)

    def test_moving_average_forecast_excludes_stockout_and_handles_empty(self):
        usage = [10.0, 0.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0]
        flags = [False, True, False, False, False, False, False, False, False]
        res = moving_average_forecast(usage, window=7, is_stockout_flags=flags)
        # Non-stockout = [10, 12, 14, 16, 18, 20, 22, 24], last 7 = [12..24], mean = 18.0
        self.assertAlmostEqual(res["avg_daily_demand"], 18.0, places=4)
        self.assertEqual(res["excluded_stockout_days"], 1)
        self.assertEqual(res["samples_used"], 7)
        self.assertEqual(res["method_used"], "moving_average_7d")

        # Empty with Kak Dida reference fallback
        ref = moving_average_forecast([], window=7, fallback_avg=2.0, fallback_std=0.5)
        self.assertEqual(ref["avg_daily_demand"], 2.0)
        self.assertEqual(ref["std_daily_demand"], 0.5)
        self.assertEqual(ref["method_used"], "reference_fallback")

    def test_calculate_rop_kak_dida_safety_floor_and_moving_average_method(self):
        # Statistical SS small, Kak Dida min_safety_stock=5.0 must take effect
        usage = [1.8, 1.9, 2.0, 2.1, 2.2, 2.0, 2.0]
        res = calculate_rop(
            usage,
            lead_time_days=2,
            service_level=0.95,
            method="moving_average_fallback",
            min_safety_stock=5.0,
        )
        self.assertEqual(res["method_used"], "moving_average_fallback")
        self.assertAlmostEqual(res["avg_daily_demand"], 2.0, places=4)
        self.assertEqual(res["safety_stock"], 5.0)
        self.assertAlmostEqual(res["reorder_point"], 9.0, places=4)
        self.assertIn("batas_aman", res["formula_explanation"])

    def test_extreme_scenarios_zero_constant_spike_and_boundaries(self):
        # Zero usage
        r0 = calculate_rop([0.0] * 7, lead_time_days=2, method="empirical_percentile")
        self.assertEqual(r0["reorder_point"], 0.0)

        # Constant usage
        rc = calculate_rop([25.0] * 7, lead_time_days=2, method="normal_z")
        self.assertEqual(rc["safety_stock"], 0.0)
        self.assertEqual(rc["reorder_point"], 50.0)

        # Extreme spike
        r_spike = calculate_rop([25.0] * 9 + [100.0], lead_time_days=1, method="empirical_percentile")
        self.assertGreater(r_spike["safety_stock"], 20.0)

        # Lead time 0 and 14
        r_lt0 = calculate_rop([10.0, 20.0, 30.0], lead_time_days=0)
        self.assertEqual(r_lt0["reorder_point"], 0.0)
        r_lt14 = calculate_rop([10.0, 20.0, 30.0], lead_time_days=14)
        self.assertGreater(r_lt14["reorder_point"], 20.0 * 14)

        # Exact boundaries on ING-ESKRIM reference fallback (avg=2.0, LT=1, SS=1.0, ROP=3.0)
        at_ss = evaluate_ingredient_rop("ING-ESKRIM", closing_stock=1.0, history=[])
        at_rop = evaluate_ingredient_rop("ING-ESKRIM", closing_stock=3.0, history=[])
        above_rop = evaluate_ingredient_rop("ING-ESKRIM", closing_stock=3.01, history=[])
        self.assertEqual(at_ss["status"], "KRITIS")
        self.assertEqual(at_rop["status"], "PERLU_PESAN")
        self.assertEqual(above_rop["status"], "AMAN")
        self.assertFalse(above_rop["needs_reorder"])
        self.assertEqual(above_rop["recommended_order_qty"], 0.0)

    def test_all_stockout_history_and_short_history_fallback(self):
        all_so = [{"date": f"2026-11-0{i}", "usage": 0.0, "is_stockout_day": True} for i in range(1, 6)]
        res = evaluate_ingredient_rop("ING-ESKRIM", closing_stock=0.0, history=all_so)
        self.assertEqual(res["safety_stock"], 1.0)
        self.assertEqual(res["status"], "KRITIS")
        self.assertTrue(res["needs_reorder"])

        # Short history (<3 days) -> reference_fallback
        short = evaluate_ingredient_rop(
            "ING-SUSU",
            closing_stock=20.0,
            history=[{"date": "2026-11-27", "usage": 25.0, "is_stockout_day": False}],
        )
        self.assertEqual(short["demand_source"], "reference_fallback")
        self.assertEqual(short["avg_daily_demand"], 45.0)
        z95 = statistics.NormalDist().inv_cdf(0.95)
        expected_ss = round(max(10.0, z95 * 6.0 * math.sqrt(1)), 4)
        self.assertAlmostEqual(short["safety_stock"], expected_ss, places=4)

    def test_ml_prediction_vs_fallback_switching(self):
        hist = [{"date": f"2026-11-{i:02d}", "usage": 20.0 + i, "is_stockout_day": False} for i in range(1, 11)]
        ml_res = evaluate_ingredient_rop(
            "ING-SUSU", closing_stock=20.0, history=hist, predicted_daily_demand=40.0, predicted_std_daily=5.0, method="normal_z"
        )
        fb_res = evaluate_ingredient_rop(
            "ING-SUSU", closing_stock=20.0, history=hist, predicted_daily_demand=None, method="moving_average_fallback"
        )
        self.assertEqual(ml_res["demand_source"], "ml_prediction")
        self.assertFalse(ml_res["fallback_used"])
        self.assertEqual(fb_res["demand_source"], "moving_average_fallback")
        self.assertTrue(fb_res["fallback_used"])
        self.assertAlmostEqual(fb_res["avg_daily_demand"], 27.0, places=4)

    def test_invalid_inputs_rejected_strictly(self):
        with self.assertRaises(ValueError):
            calculate_rop([float("nan"), 1.0], lead_time_days=1)
        with self.assertRaises(ValueError):
            calculate_rop([float("inf"), 1.0], lead_time_days=1)
        with self.assertRaises(ValueError):
            calculate_rop([1.0, 2.0], lead_time_days=1, min_safety_stock=-1.0)
        with self.assertRaises(ValueError):
            estimate_expected_stock(-1.0, 2.0)
        with self.assertRaises(KeyError):
            evaluate_ingredient_rop("ING-TIDAK-ADA", closing_stock=5.0)


if __name__ == "__main__":
    unittest.main()
