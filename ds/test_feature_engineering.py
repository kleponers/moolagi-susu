"""Unit test & verifikasi anti-data-leakage untuk pipeline `ds/feature_engineering.py`."""

from __future__ import annotations

import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from feature_engineering import (
    FEATURE_COLUMNS,
    TARGET_COLUMN,
    build_feature_dataframe,
)
from rop import ICE_CREAM_DEPENDENT_INGREDIENTS, INGREDIENT_PARAMETERS

DS_DIR = Path(__file__).resolve().parent
DATA_DIR = DS_DIR / "data"


class TestFeatureEngineeringAntiLeakage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sales_df = pd.read_csv(DATA_DIR / "sales_penjualan_dummy.csv")
        cls.usage_df = pd.read_csv(DATA_DIR / "daily_ingredient_usage_dummy.csv")
        cls.full_df = build_feature_dataframe(cls.sales_df, cls.usage_df)
        cls.train_df = cls.full_df[cls.full_df["split"] == "train"].reset_index(drop=True)
        cls.test_df = cls.full_df[cls.full_df["split"] == "test"].reset_index(drop=True)

    def test_shapes_and_zero_nans_in_train_and_test(self):
        self.assertEqual(self.full_df["ingredient_id"].nunique(), 17)
        self.assertEqual(len(self.full_df), 261 * 17)
        self.assertEqual(int(self.train_df[list(FEATURE_COLUMNS)].isna().sum().sum()), 0)
        self.assertEqual(int(self.test_df[list(FEATURE_COLUMNS)].isna().sum().sum()), 0)
        self.assertTrue((self.full_df["day_of_week"] <= 4).all())  # Senin-Jumat saja

    def test_strict_temporal_split_without_overlap(self):
        # Tidak ada tanggal train yang >= tanggal test (global maupun per bahan)
        self.assertLess(self.train_df["date"].max(), self.test_df["date"].min())
        for ing_id in INGREDIENT_PARAMETERS:
            tr_max = self.train_df[self.train_df["ingredient_id"] == ing_id]["date"].max()
            te_min = self.test_df[self.test_df["ingredient_id"] == ing_id]["date"].min()
            self.assertLess(tr_max, te_min)

        # Walk-forward folds terurut kronologis ketat
        for fold in (1, 2, 3, 4):
            tr_f = self.train_df[self.train_df["walk_forward_fold"] < fold]
            va_f = self.train_df[self.train_df["walk_forward_fold"] == fold]
            self.assertGreater(len(tr_f), 0)
            self.assertGreater(len(va_f), 0)
            self.assertLess(tr_f["date"].max(), va_f["date"].min())

    def test_perturbation_zero_future_leakage_exact(self):
        """Uji kausalitas eksak: mengubah target `usage` di tanggal cutoff & masa depan
        TIDAK boleh mengubah satupun nilai fitur pada tanggal <= cutoff."""
        cutoff_date = str(self.test_df["date"].min())  # hari pertama test set (2026-09-24)
        mutated_usage = self.usage_df.copy()
        future_mask = mutated_usage["tanggal"] >= cutoff_date
        for spec in INGREDIENT_PARAMETERS.values():
            mutated_usage.loc[future_mask, spec.ingredient_name] = 999999.0

        mutated_full = build_feature_dataframe(self.sales_df, mutated_usage)

        orig_le = self.full_df[self.full_df["date"] <= cutoff_date].reset_index(drop=True)
        mut_le = mutated_full[mutated_full["date"] <= cutoff_date].reset_index(drop=True)

        for col in FEATURE_COLUMNS:
            np.testing.assert_allclose(
                orig_le[col].to_numpy(dtype=float),
                mut_le[col].to_numpy(dtype=float),
                rtol=0.0,
                atol=0.0,
                equal_nan=True,
                err_msg=f"DATA LEAKAGE terdeteksi pada kolom fitur '{col}'!",
            )

    def test_stockout_flags_and_clean_lags_behave_properly(self):
        # Pastikan is_stockout_day (hari t) tidak termasuk di FEATURE_COLUMNS
        self.assertNotIn("is_stockout_day", FEATURE_COLUMNS)
        self.assertNotIn("is_ingredient_stockout", FEATURE_COLUMNS)
        self.assertIn("stockout_lag_1", FEATURE_COLUMNS)

        # Pastikan total hari stockout harian = 43
        so_days = self.full_df.drop_duplicates("date")["is_stockout_day"].sum()
        self.assertEqual(int(so_days), 43)

        # Bahan non-Es-Krim selalu is_ingredient_stockout == 0
        susu = self.full_df[self.full_df["ingredient_id"] == "ING-SUSU"]
        self.assertEqual(int(susu["is_ingredient_stockout"].sum()), 0)

        # Bahan dependen Es Krim: is_ingredient_stockout == 1 di 43 hari & is_trainable_target == 0
        for dep_id in ICE_CREAM_DEPENDENT_INGREDIENTS:
            sub = self.full_df[self.full_df["ingredient_id"] == dep_id]
            self.assertEqual(int(sub["is_ingredient_stockout"].sum()), 43)
            self.assertEqual(int((sub["is_trainable_target"] == 0).sum()), 43)

        # Pada hari tepat setelah stockout Es Krim, usage_lag_1 == 0 tetapi usage_clean_lag_1 > 0
        eskrim = self.full_df[self.full_df["ingredient_id"] == "ING-ESKRIM"].reset_index(drop=True)
        after_so = eskrim[eskrim["stockout_lag_1"] == 1]
        self.assertGreater(len(after_so), 0)
        self.assertTrue((after_so["usage_lag_1"] == 0.0).all())
        self.assertTrue((after_so["usage_clean_lag_1"] > 0.0).all())


if __name__ == "__main__":
    unittest.main()
