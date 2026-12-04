"""Pipeline data wrangling & pembersihan dataset Moolagi Susu.

Membersihkan data penjualan mentah serta memetakan takaran resep (recipes_master.csv)
dan master bahan baku (ingredients_master.csv) dengan pelabelan eksplisit antara
data terkonfirmasi (data asli/hasil konfirmasi Kak Fahmi & Kak Dida) vs asumsi.

Output default disimpan ke direktori privat lokal `ds/data/actual/` (yang sudah
di-ignore oleh `.gitignore` agar data aktual tidak ter-push ke GitHub publik).
"""

from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from rop_calculator import ICE_CREAM_DEPENDENT_INGREDIENTS, calculate_rop_from_history

DATA_LABEL_CONFIRMED = "data_terkonfirmasi"
DATA_LABEL_ASSUMPTION = "asumsi"
SALES_DATA_STATUS = "data_asli_dimanipulasi"


@dataclass(frozen=True)
class WranglingSummary:
    """Ringkasan hasil eksekusi data wrangling."""

    sales_rows_raw: int
    sales_rows_clean: int
    unique_dates: int
    date_min: str
    date_max: str
    stockout_dates: list[str]
    ingredients_total: int
    ingredients_confirmed: int
    ingredients_assumption: int
    recipes_total: int
    recipes_confirmed: int
    recipes_assumption: int
    output_dir: Path


def parse_bool(value: Any) -> bool:
    """Konversi berbagai representasi boolean CSV menjadi bool Python."""
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in {"true", "1", "yes", "ya", "y"}:
        return True
    if text in {"false", "0", "no", "tidak", "n", ""}:
        return False
    raise ValueError(f"Nilai boolean tidak valid: {value!r}")


def format_bool(flag: bool) -> str:
    """Format boolean konsisten sebagai 'True' atau 'False'."""
    return "True" if flag else "False"


def classify_data_label(is_assumption: bool) -> str:
    """Kembalikan label eksplisit untuk membedakan data terkonfirmasi vs asumsi."""
    return DATA_LABEL_ASSUMPTION if is_assumption else DATA_LABEL_CONFIRMED


def load_ingredients_master(path: Path) -> dict[str, dict[str, Any]]:
    """Baca dan bersihkan `ingredients_master.csv`, kembalikan dict keyed by `ingredient_id`."""
    ingredients: dict[str, dict[str, Any]] = {}
    with path.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            ing_id = row["ingredient_id"].strip()
            if not ing_id:
                raise ValueError("Ditemukan ingredient_id kosong pada ingredients_master.csv.")
            is_assumption = parse_bool(row["is_assumption"])
            pack_qty = float(row["pack_qty"])
            if pack_qty <= 0:
                raise ValueError(f"pack_qty harus > 0 untuk {ing_id}.")
            ingredients[ing_id] = {
                "ingredient_id": ing_id,
                "ingredient_name": row["ingredient_name"].strip(),
                "unit": row["unit"].strip(),
                "lead_time_days": int(row["lead_time_days"]),
                "initial_stock": float(row["initial_stock"]),
                "is_assumption": is_assumption,
                "data_label": classify_data_label(is_assumption),
                "pack_qty": pack_qty,
                "pack_unit": row["pack_unit"].strip(),
                "notes": row.get("notes", "").strip(),
            }
    if not ingredients:
        raise ValueError("ingredients_master.csv kosong.")
    return ingredients


def load_and_clean_recipes(
    path: Path,
    ingredients: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Baca, validasi, dan perkaya `recipes_master.csv` dengan metadata bahan baku."""
    cleaned: list[dict[str, Any]] = []
    seen_pairs: set[tuple[str, str]] = set()

    with path.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            menu_id = row["menu_id"].strip()
            ing_id = row["ingredient_id"].strip()
            if ing_id not in ingredients:
                raise ValueError(f"ingredient_id {ing_id!r} pada resep {menu_id!r} tidak ada di master.")
            pair = (menu_id, ing_id)
            if pair in seen_pairs:
                raise ValueError(f"Duplikasi pasangan resep {pair}.")
            seen_pairs.add(pair)

            ing_info = ingredients[ing_id]
            raw_qty = float(row["raw_qty"])
            qty_per_serving = float(row["qty_per_serving"])
            if raw_qty < 0 or qty_per_serving < 0:
                raise ValueError(f"Takaran negatif pada resep {pair}.")

            expected_qty = round(raw_qty / ing_info["pack_qty"], 4)
            if abs(expected_qty - qty_per_serving) > 1e-4:
                raise ValueError(
                    f"Ketidaksesuaian konversi pada {pair}: "
                    f"qty_per_serving={qty_per_serving}, expected={expected_qty}."
                )

            recipe_assumption = parse_bool(row["is_assumption"])
            effective_assumption = recipe_assumption or ing_info["is_assumption"]

            cleaned.append(
                {
                    "menu_id": menu_id,
                    "kategori": row["kategori"].strip(),
                    "varian_rasa": row["varian_rasa"].strip(),
                    "ukuran": row["ukuran"].strip(),
                    "ingredient_id": ing_id,
                    "ingredient_name": ing_info["ingredient_name"],
                    "qty_per_serving": qty_per_serving,
                    "unit": row["unit"].strip(),
                    "raw_qty": raw_qty,
                    "raw_unit": row["raw_unit"].strip(),
                    "pack_qty": ing_info["pack_qty"],
                    "pack_unit": ing_info["pack_unit"],
                    "is_assumption_recipe": recipe_assumption,
                    "is_assumption_ingredient": ing_info["is_assumption"],
                    "is_assumption": effective_assumption,
                    "data_label": classify_data_label(effective_assumption),
                }
            )
    if not cleaned:
        raise ValueError("recipes_master.csv kosong.")
    return cleaned


def clean_sales_rows(
    path: Path,
    valid_menu_ids: set[str] | None = None,
) -> tuple[int, list[dict[str, Any]]]:
    """Bersihkan data penjualan mentah: validasi tipe, normalisasi boolean, agregasi duplikat."""
    raw_count = 0
    aggregated: dict[tuple[str, str], dict[str, Any]] = {}

    with path.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            raw_count += 1
            tanggal_str = row["tanggal"].strip()
            # Validasi format ISO YYYY-MM-DD
            date.fromisoformat(tanggal_str)

            hari_ke = int(str(row["hari_ke"]).strip())
            if hari_ke < 1:
                raise ValueError(f"hari_ke harus >= 1, ditemukan {hari_ke} pada {tanggal_str}.")

            menu_id = row["menu_id"].strip()
            if valid_menu_ids is not None and menu_id not in valid_menu_ids:
                raise ValueError(f"menu_id {menu_id!r} pada penjualan tidak ditemukan di recipes_master.csv.")

            qty = int(float(str(row["qty"]).strip()))
            if qty < 0:
                raise ValueError(f"qty negatif ({qty}) pada {tanggal_str} / {menu_id}.")

            is_stockout_row = parse_bool(row["is_stockout_day"])
            key = (tanggal_str, menu_id)

            if key not in aggregated:
                aggregated[key] = {
                    "tanggal": tanggal_str,
                    "hari_ke": hari_ke,
                    "menu_id": menu_id,
                    "kategori": row["kategori"].strip(),
                    "varian_rasa": row["varian_rasa"].strip(),
                    "ukuran": row["ukuran"].strip(),
                    "qty": qty,
                    "is_stockout_day": is_stockout_row,
                    "data_status": SALES_DATA_STATUS,
                }
            else:
                aggregated[key]["qty"] += qty
                aggregated[key]["is_stockout_day"] = (
                    aggregated[key]["is_stockout_day"] or is_stockout_row
                )

    day_stockout_map: dict[str, bool] = defaultdict(bool)
    for rec in aggregated.values():
        if rec["is_stockout_day"]:
            day_stockout_map[rec["tanggal"]] = True

    cleaned_rows = sorted(
        aggregated.values(),
        key=lambda r: (r["tanggal"], r["hari_ke"], r["menu_id"]),
    )
    for rec in cleaned_rows:
        rec["day_has_stockout"] = day_stockout_map[rec["tanggal"]]

    return raw_count, cleaned_rows


def compute_daily_usage(
    sales_rows: list[dict[str, Any]],
    recipes: list[dict[str, Any]],
    ingredients: dict[str, dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Hitung pemakaian bahan baku harian dalam format long dan pivot."""
    recipes_by_menu: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in recipes:
        recipes_by_menu[r["menu_id"]].append(r)

    dates = sorted({s["tanggal"] for s in sales_rows})
    day_has_stockout = {
        d: any(s["day_has_stockout"] for s in sales_rows if s["tanggal"] == d)
        for d in dates
    }

    usage_acc: dict[tuple[str, str], float] = defaultdict(float)
    for sale in sales_rows:
        qty = sale["qty"]
        if qty == 0:
            continue
        for item in recipes_by_menu.get(sale["menu_id"], []):
            usage_acc[(sale["tanggal"], item["ingredient_id"])] += qty * item["qty_per_serving"]

    sorted_ing_ids = sorted(ingredients.keys())
    long_rows: list[dict[str, Any]] = []
    pivot_rows: list[dict[str, Any]] = []

    sorted_ing_names = sorted(info["ingredient_name"] for info in ingredients.values())
    name_to_id = {info["ingredient_name"]: ing_id for ing_id, info in ingredients.items()}

    for d in dates:
        pivot_row: dict[str, Any] = {"tanggal": d}
        for ing_name in sorted_ing_names:
            ing_id = name_to_id[ing_name]
            pivot_row[ing_name] = round(usage_acc[(d, ing_id)], 4)
        pivot_rows.append(pivot_row)

        for ing_id in sorted_ing_ids:
            info = ingredients[ing_id]
            is_so_affected = day_has_stockout[d] and (ing_id in ICE_CREAM_DEPENDENT_INGREDIENTS)
            long_rows.append(
                {
                    "tanggal": d,
                    "ingredient_id": ing_id,
                    "ingredient_name": info["ingredient_name"],
                    "total_usage": round(usage_acc[(d, ing_id)], 4),
                    "unit": info["unit"],
                    "is_stockout_day": is_so_affected,
                    "is_assumption": info["is_assumption"],
                    "data_label": info["data_label"],
                }
            )

    return long_rows, pivot_rows


def compute_rop_baseline(
    long_usage_rows: list[dict[str, Any]],
    ingredients: dict[str, dict[str, Any]],
    service_level: float = 0.95,
) -> list[dict[str, Any]]:
    """Hitung ringkasan pemakaian + SS & ROP baseline memakai `rop_calculator.py`."""
    history_by_ing: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in long_usage_rows:
        history_by_ing[row["ingredient_id"]].append(
            {
                "usage": row["total_usage"],
                "is_stockout_day": row["is_stockout_day"],
            }
        )

    results: list[dict[str, Any]] = []
    for ing_id in sorted(ingredients.keys()):
        info = ingredients[ing_id]
        hist = history_by_ing[ing_id]
        emp = calculate_rop_from_history(
            hist,
            lead_time_days=info["lead_time_days"],
            service_level=service_level,
            method="empirical_percentile",
            exclude_stockout=True,
        )
        norm = calculate_rop_from_history(
            hist,
            lead_time_days=info["lead_time_days"],
            service_level=service_level,
            method="normal_z",
            exclude_stockout=True,
        )
        normal_days = sum(1 for h in hist if not h["is_stockout_day"])
        results.append(
            {
                "ingredient_id": ing_id,
                "ingredient_name": info["ingredient_name"],
                "unit": info["unit"],
                "lead_time_days": info["lead_time_days"],
                "initial_stock": info["initial_stock"],
                "normal_days_used": normal_days,
                "avg_daily_demand": emp["avg_daily_demand"],
                "ss_empirical_95": emp["safety_stock"],
                "rop_empirical_95": emp["reorder_point"],
                "ss_normal_z_95": norm["safety_stock"],
                "rop_normal_z_95": norm["reorder_point"],
                "is_assumption": info["is_assumption"],
                "data_label": info["data_label"],
            }
        )
    return results


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            serialized = {
                k: format_bool(v) if isinstance(v, bool) else v
                for k, v in row.items()
            }
            writer.writerow(serialized)


def run_wrangling(
    sales_path: Path,
    ingredients_path: Path,
    recipes_path: Path,
    output_dir: Path,
) -> WranglingSummary:
    """Jalankan seluruh tahapan wrangling dan tulis dataset bersih ke `output_dir`."""
    ingredients = load_ingredients_master(ingredients_path)
    recipes = load_and_clean_recipes(recipes_path, ingredients)
    valid_menus = {r["menu_id"] for r in recipes}

    raw_count, sales_clean = clean_sales_rows(sales_path, valid_menu_ids=valid_menus)
    long_usage, pivot_usage = compute_daily_usage(sales_clean, recipes, ingredients)
    rop_baseline = compute_rop_baseline(long_usage, ingredients)

    _write_csv(
        output_dir / "sales_penjualan_clean.csv",
        [
            "tanggal",
            "hari_ke",
            "menu_id",
            "kategori",
            "varian_rasa",
            "ukuran",
            "qty",
            "is_stockout_day",
            "day_has_stockout",
            "data_status",
        ],
        sales_clean,
    )
    _write_csv(
        output_dir / "recipes_clean.csv",
        [
            "menu_id",
            "kategori",
            "varian_rasa",
            "ukuran",
            "ingredient_id",
            "ingredient_name",
            "qty_per_serving",
            "unit",
            "raw_qty",
            "raw_unit",
            "pack_qty",
            "pack_unit",
            "is_assumption_recipe",
            "is_assumption_ingredient",
            "is_assumption",
            "data_label",
        ],
        recipes,
    )
    pivot_fields = ["tanggal"] + sorted(info["ingredient_name"] for info in ingredients.values())
    _write_csv(output_dir / "daily_ingredient_usage_clean.csv", pivot_fields, pivot_usage)
    _write_csv(
        output_dir / "daily_ingredient_usage_long_clean.csv",
        [
            "tanggal",
            "ingredient_id",
            "ingredient_name",
            "total_usage",
            "unit",
            "is_stockout_day",
            "is_assumption",
            "data_label",
        ],
        long_usage,
    )
    _write_csv(
        output_dir / "rop_baseline_actual.csv",
        [
            "ingredient_id",
            "ingredient_name",
            "unit",
            "lead_time_days",
            "initial_stock",
            "normal_days_used",
            "avg_daily_demand",
            "ss_empirical_95",
            "rop_empirical_95",
            "ss_normal_z_95",
            "rop_normal_z_95",
            "is_assumption",
            "data_label",
        ],
        rop_baseline,
    )

    dates = sorted({r["tanggal"] for r in sales_clean})
    stockout_dates = sorted({r["tanggal"] for r in sales_clean if r["day_has_stockout"]})
    ing_confirmed = sum(1 for v in ingredients.values() if not v["is_assumption"])
    rec_confirmed = sum(1 for r in recipes if not r["is_assumption"])

    return WranglingSummary(
        sales_rows_raw=raw_count,
        sales_rows_clean=len(sales_clean),
        unique_dates=len(dates),
        date_min=dates[0],
        date_max=dates[-1],
        stockout_dates=stockout_dates,
        ingredients_total=len(ingredients),
        ingredients_confirmed=ing_confirmed,
        ingredients_assumption=len(ingredients) - ing_confirmed,
        recipes_total=len(recipes),
        recipes_confirmed=rec_confirmed,
        recipes_assumption=len(recipes) - rec_confirmed,
        output_dir=output_dir,
    )


def main() -> None:
    ds_dir = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description="Data wrangling & pembersihan dataset Moolagi Susu.")
    parser.add_argument(
        "--sales",
        type=Path,
        default=ds_dir / "data" / "actual" / "sales_penjualan.csv",
        help="Path ke file penjualan CSV sumber.",
    )
    parser.add_argument(
        "--ingredients",
        type=Path,
        default=ds_dir / "data" / "ingredients_master.csv",
        help="Path ke ingredients_master.csv.",
    )
    parser.add_argument(
        "--recipes",
        type=Path,
        default=ds_dir / "data" / "recipes_master.csv",
        help="Path ke recipes_master.csv.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ds_dir / "data" / "actual",
        help="Direktori output dataset bersih (default: ds/data/actual/).",
    )
    args = parser.parse_args()

    summary = run_wrangling(
        sales_path=args.sales,
        ingredients_path=args.ingredients,
        recipes_path=args.recipes,
        output_dir=args.output_dir,
    )
    print(f"Wrangling selesai -> {summary.output_dir}")
    print(
        f"Penjualan : {summary.sales_rows_clean}/{summary.sales_rows_raw} baris bersih "
        f"({summary.unique_dates} hari: {summary.date_min} s.d. {summary.date_max}, "
        f"stockout: {summary.stockout_dates})"
    )
    print(
        f"Bahan     : {summary.ingredients_total} total "
        f"({summary.ingredients_confirmed} terkonfirmasi, {summary.ingredients_assumption} asumsi)"
    )
    print(
        f"Resep     : {summary.recipes_total} total "
        f"({summary.recipes_confirmed} terkonfirmasi, {summary.recipes_assumption} asumsi)"
    )


if __name__ == "__main__":
    main()
