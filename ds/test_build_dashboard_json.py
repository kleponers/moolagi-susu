import json
import unittest
from pathlib import Path

from build_dashboard_json import build_dashboard_payload


class TestBuildDashboardJson(unittest.TestCase):
    def test_build_dashboard_payload_matches_backend_and_fe_contract(self):
        ds_dir = Path(__file__).resolve().parent
        payload = build_dashboard_payload(
            sales_path=ds_dir / "data" / "sales_penjualan_dummy.csv",
            usage_path=ds_dir / "data" / "daily_ingredient_usage_dummy.csv",
            ingredients_path=ds_dir / "data" / "ingredients_master.csv",
            trend_days=30,
        )

        # Kunci wajib DashboardResponse (backend/app/schemas/analytics.py & frontend/src/types/api.ts)
        for key in ("generated_at", "kpi", "stock_vs_rop", "usage_trend", "data_notes"):
            self.assertIn(key, payload)

        kpi = payload["kpi"]
        self.assertEqual(kpi["total_ingredients"], 17)
        self.assertEqual(
            kpi["critical_count"] + (kpi["needs_reorder_count"] - kpi["critical_count"]) + kpi["safe_count"],
            17,
        )
        self.assertEqual(len(payload["stock_vs_rop"]), 17)
        self.assertEqual(len(payload["sales_trend"]), 30)
        self.assertEqual(len(payload["usage_trend"]), 30 * 17)

        # Pastikan urutan prioritas KRITIS -> PERLU_PESAN -> AMAN
        ranks = {"KRITIS": 0, "PERLU_PESAN": 1, "AMAN": 2}
        order = [ranks[x["status"]] for x in payload["stock_vs_rop"]]
        self.assertEqual(order, sorted(order))

        # Pastikan serializable ke JSON valid
        encoded = json.dumps(payload)
        self.assertGreater(len(encoded), 1000)


if __name__ == "__main__":
    unittest.main()
