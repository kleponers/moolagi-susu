import csv
import tempfile
import unittest
from pathlib import Path

from wrangle_data import (
    DATA_LABEL_ASSUMPTION,
    DATA_LABEL_CONFIRMED,
    clean_sales_rows,
    parse_bool,
    run_wrangling,
)


class TestWrangleData(unittest.TestCase):
    def test_parse_bool_variants(self):
        self.assertTrue(parse_bool("true"))
        self.assertTrue(parse_bool("True"))
        self.assertTrue(parse_bool("1"))
        self.assertFalse(parse_bool("false"))
        self.assertFalse(parse_bool("FALSE"))
        self.assertFalse(parse_bool("0"))
        with self.assertRaises(ValueError):
            parse_bool("maybe")

    def test_clean_sales_rows_aggregates_duplicates_and_flags_day_stockout(self):
        with tempfile.TemporaryDirectory() as tmp:
            sales_csv = Path(tmp) / "sales.csv"
            sales_csv.write_text(
                "\n".join(
                    [
                        "tanggal,hari_ke,menu_id,kategori,varian_rasa,ukuran,qty,is_stockout_day",
                        "2026-11-01,1,MOO-BASIC-ORIGINAL-S,Moo Basic,Original,S,5,false",
                        "2026-11-01,1,MOO-BASIC-ORIGINAL-S,Moo Basic,Original,S,3,false",
                        "2026-11-01,1,MOO-FLOAT-MATCHA-S,Moo Float,Matcha,S,0,true",
                    ]
                ),
                encoding="utf-8",
            )
            raw_count, cleaned = clean_sales_rows(
                sales_csv,
                valid_menu_ids={"MOO-BASIC-ORIGINAL-S", "MOO-FLOAT-MATCHA-S"},
            )
            self.assertEqual(raw_count, 3)
            self.assertEqual(len(cleaned), 2)
            basic = next(r for r in cleaned if r["menu_id"] == "MOO-BASIC-ORIGINAL-S")
            self.assertEqual(basic["qty"], 8)
            self.assertFalse(basic["is_stockout_day"])
            self.assertTrue(basic["day_has_stockout"])

    def test_run_wrangling_end_to_end_and_assumption_labels(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            ing_csv = tmp_dir / "ingredients.csv"
            rec_csv = tmp_dir / "recipes.csv"
            sales_csv = tmp_dir / "sales.csv"
            out_dir = tmp_dir / "out"

            ing_csv.write_text(
                "\n".join(
                    [
                        "ingredient_id,ingredient_name,unit,lead_time_days,initial_stock,is_assumption,pack_qty,pack_unit,notes",
                        "ING-SUSU,Susu Pasteurisasi,liter,1,35.0,false,1000,gr/ml,ok",
                        "ING-ESKRIM,Es Krim Vanila,ember,1,1.0,false,8000,gr/ml,ok",
                        "ING-PLASTIK,Plastik T,pack,2,6.0,true,50,pcs,asumsi",
                    ]
                ),
                encoding="utf-8",
            )
            rec_csv.write_text(
                "\n".join(
                    [
                        "menu_id,kategori,varian_rasa,ukuran,ingredient_id,qty_per_serving,unit,raw_qty,raw_unit,is_assumption",
                        "MOO-BASIC-ORIGINAL-S,Moo Basic,Original,S,ING-SUSU,0.15,liter,150,gr/ml,false",
                        "MOO-BASIC-ORIGINAL-S,Moo Basic,Original,S,ING-PLASTIK,0.02,pack,1,pcs,true",
                        "MOO-FLOAT-MATCHA-S,Moo Float,Matcha,S,ING-ESKRIM,0.0075,ember,60,gr,false",
                    ]
                ),
                encoding="utf-8",
            )
            sales_csv.write_text(
                "\n".join(
                    [
                        "tanggal,hari_ke,menu_id,kategori,varian_rasa,ukuran,qty,is_stockout_day",
                        "2026-11-01,1,MOO-BASIC-ORIGINAL-S,Moo Basic,Original,S,10,false",
                        "2026-11-01,1,MOO-FLOAT-MATCHA-S,Moo Float,Matcha,S,4,false",
                        "2026-11-02,2,MOO-BASIC-ORIGINAL-S,Moo Basic,Original,S,12,false",
                        "2026-11-02,2,MOO-FLOAT-MATCHA-S,Moo Float,Matcha,S,0,true",
                    ]
                ),
                encoding="utf-8",
            )

            summary = run_wrangling(sales_csv, ing_csv, rec_csv, out_dir)
            self.assertEqual(summary.sales_rows_clean, 4)
            self.assertEqual(summary.ingredients_confirmed, 2)
            self.assertEqual(summary.ingredients_assumption, 1)
            self.assertEqual(summary.recipes_confirmed, 2)
            self.assertEqual(summary.recipes_assumption, 1)

            with (out_dir / "recipes_clean.csv").open(newline="", encoding="utf-8") as f:
                rec_rows = list(csv.DictReader(f))
            labels = {r["ingredient_id"]: r["data_label"] for r in rec_rows}
            self.assertEqual(labels["ING-SUSU"], DATA_LABEL_CONFIRMED)
            self.assertEqual(labels["ING-PLASTIK"], DATA_LABEL_ASSUMPTION)

            with (out_dir / "rop_baseline_actual.csv").open(newline="", encoding="utf-8") as f:
                rop_rows = {r["ingredient_id"]: r for r in csv.DictReader(f)}
            # ING-ESKRIM harus mengecualikan hari stockout (hari ke-2) -> hanya 1 hari normal (0.03 ember)
            self.assertEqual(int(rop_rows["ING-ESKRIM"]["normal_days_used"]), 1)
            self.assertAlmostEqual(float(rop_rows["ING-ESKRIM"]["avg_daily_demand"]), 0.03, places=4)


if __name__ == "__main__":
    unittest.main()
