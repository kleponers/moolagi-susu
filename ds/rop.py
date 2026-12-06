"""Modul Final Perkiraan Pemakaian, Safety Stock (SS), & Reorder Point (ROP) — Moolagi Susu (Tim A26-CS226).

Fitur utama modul ini (pure Python stdlib, siap diintegrasikan langsung ke backend/):
1. Perkiraan pemakaian bahan baku harian dari data penjualan x takaran resep (`estimate_usage_from_sales`,
   `estimate_usage_for_day`).
2. Perkiraan stok closing & selisih/variance terhadap stok fisik (`estimate_expected_stock`).
3. Penyaringan hari stockout & fallback rata-rata bergerak (`filter_normal_usage`, `moving_average_forecast`).
4. Perhitungan Safety Stock (SS) & Reorder Point (ROP) memakai lead time & batas aman dari Kak Dida
   (hasil diskusi 27 Nov 2026 & pemisahan item sheet Kak Fahmi 30 Nov 2026), baik dengan metode
   `empirical_percentile`, `normal_z`, maupun fallback `moving_average_fallback` (`calculate_rop`,
   `calculate_rop_from_history`, `evaluate_ingredient_rop`).

Kontrak dasar `calculate_rop` mengikuti `docs/api-contract.md` Bagian 5.2 (5 kunci JSON standar).
"""

from __future__ import annotations

import csv
import math
import statistics
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence


# Bahan yang pemakaiannya ikut terhenti (0) ketika Es Krim Vanila mengalami stockout
# karena menu Moo Float & Add-on Es Krim tidak dapat dijual.
ICE_CREAM_DEPENDENT_INGREDIENTS: frozenset[str] = frozenset(
    {
        "ING-ESKRIM",
        "ING-LID-DOME",
        "ING-SEDOTAN-SENDOK",
    }
)

# Daftar bahan kritis prioritas validasi manual (susu, es krim, powder, crumble, cup, plus es batu)
CRITICAL_VALIDATION_INGREDIENTS: tuple[str, ...] = (
    "ING-SUSU",
    "ING-ESKRIM",
    "ING-POWDER",
    "ING-CRUMBLE-CNC",
    "ING-CRUMBLE-MATCHA",
    "ING-CUP-14",
    "ING-CUP-22",
)


@dataclass(frozen=True)
class IngredientSpec:
    """Parameter master bahan baku (lead time & batas aman Kak Dida 27 Nov + Kak Fahmi 30 Nov 2026)."""

    ingredient_id: str
    ingredient_name: str
    unit: str
    lead_time_days: int
    min_safety_stock: float
    fallback_avg_daily: float
    fallback_std_daily: float
    initial_stock: float
    is_critical: bool
    is_assumption: bool


# Seluruh 17 bahan aktif Moolagi Susu (sinkron dengan ds/data/ingredients_master.csv
# dan backend/app/services/rop_service.py serta backend/app/db/store.py).
INGREDIENT_PARAMETERS: dict[str, IngredientSpec] = {
    "ING-ESKRIM": IngredientSpec(
        ingredient_id="ING-ESKRIM",
        ingredient_name="Es Krim Vanila (1 ember = 8L)",
        unit="ember",
        lead_time_days=1,
        min_safety_stock=1.0,
        fallback_avg_daily=2.0,
        fallback_std_daily=0.5,
        initial_stock=1.0,
        is_critical=True,
        is_assumption=False,
    ),
    "ING-SUSU": IngredientSpec(
        ingredient_id="ING-SUSU",
        ingredient_name="Susu Pasteurisasi",
        unit="liter",
        lead_time_days=1,
        min_safety_stock=10.0,
        fallback_avg_daily=45.0,
        fallback_std_daily=6.0,
        initial_stock=35.0,
        is_critical=True,
        is_assumption=False,
    ),
    "ING-POWDER": IngredientSpec(
        ingredient_id="ING-POWDER",
        ingredient_name="Powder Minuman (All Varian)",
        unit="kg",
        lead_time_days=2,
        min_safety_stock=2.0,
        fallback_avg_daily=1.0,
        fallback_std_daily=0.3,
        initial_stock=2.0,
        is_critical=True,
        is_assumption=False,
    ),
    "ING-CRUMBLE-CNC": IngredientSpec(
        ingredient_id="ING-CRUMBLE-CNC",
        ingredient_name="Crumble Cookies & Cream",
        unit="kg",
        lead_time_days=1,
        min_safety_stock=1.0,
        fallback_avg_daily=0.6,
        fallback_std_daily=0.2,
        initial_stock=1.0,
        is_critical=True,
        is_assumption=False,
    ),
    "ING-CRUMBLE-MATCHA": IngredientSpec(
        ingredient_id="ING-CRUMBLE-MATCHA",
        ingredient_name="Crumble Matcha",
        unit="kg",
        lead_time_days=1,
        min_safety_stock=1.0,
        fallback_avg_daily=0.6,
        fallback_std_daily=0.2,
        initial_stock=1.5,
        is_critical=True,
        is_assumption=False,
    ),
    "ING-CRUMBLE-RV": IngredientSpec(
        ingredient_id="ING-CRUMBLE-RV",
        ingredient_name="Crumble Red Velvet",
        unit="kg",
        lead_time_days=1,
        min_safety_stock=1.0,
        fallback_avg_daily=0.3,
        fallback_std_daily=0.1,
        initial_stock=3.0,
        is_critical=False,
        is_assumption=False,
    ),
    "ING-CRUMBLE-TIRA": IngredientSpec(
        ingredient_id="ING-CRUMBLE-TIRA",
        ingredient_name="Crumble Tiramisu",
        unit="kg",
        lead_time_days=1,
        min_safety_stock=1.0,
        fallback_avg_daily=0.3,
        fallback_std_daily=0.1,
        initial_stock=3.0,
        is_critical=False,
        is_assumption=False,
    ),
    "ING-ESBATU": IngredientSpec(
        ingredient_id="ING-ESBATU",
        ingredient_name="Es Batu (1 bal = 10kg)",
        unit="bal",
        lead_time_days=1,
        min_safety_stock=1.0,
        fallback_avg_daily=2.0,
        fallback_std_daily=0.4,
        initial_stock=1.0,
        is_critical=True,
        is_assumption=False,
    ),
    "ING-SKM": IngredientSpec(
        ingredient_id="ING-SKM",
        ingredient_name="Susu Kental Manis (SKM)",
        unit="kaleng",
        lead_time_days=2,
        min_safety_stock=4.0,
        fallback_avg_daily=2.0,
        fallback_std_daily=0.5,
        initial_stock=12.0,
        is_critical=False,
        is_assumption=False,
    ),
    "ING-CHEESE": IngredientSpec(
        ingredient_id="ING-CHEESE",
        ingredient_name="Cheese Foam",
        unit="pack",
        lead_time_days=3,
        min_safety_stock=2.0,
        fallback_avg_daily=1.0,
        fallback_std_daily=0.3,
        initial_stock=8.0,
        is_critical=False,
        is_assumption=False,
    ),
    "ING-CUP-14": IngredientSpec(
        ingredient_id="ING-CUP-14",
        ingredient_name="Cup 14oz - Small (1 pack = 50 pcs)",
        unit="pack",
        lead_time_days=2,
        min_safety_stock=5.0,
        fallback_avg_daily=2.0,
        fallback_std_daily=0.5,
        initial_stock=10.0,
        is_critical=False,
        is_assumption=False,
    ),
    "ING-CUP-22": IngredientSpec(
        ingredient_id="ING-CUP-22",
        ingredient_name="Cup 22oz - Large (1 pack = 50 pcs)",
        unit="pack",
        lead_time_days=2,
        min_safety_stock=5.0,
        fallback_avg_daily=2.0,
        fallback_std_daily=0.5,
        initial_stock=10.0,
        is_critical=False,
        is_assumption=False,
    ),
    "ING-LID-DOME": IngredientSpec(
        ingredient_id="ING-LID-DOME",
        ingredient_name="Lid Dome (Tutup Moo Float)",
        unit="pack",
        lead_time_days=2,
        min_safety_stock=5.0,
        fallback_avg_daily=1.0,
        fallback_std_daily=0.3,
        initial_stock=12.0,
        is_critical=False,
        is_assumption=True,
    ),
    "ING-SEDOTAN-BIASA": IngredientSpec(
        ingredient_id="ING-SEDOTAN-BIASA",
        ingredient_name="Sedotan Biasa",
        unit="pack",
        lead_time_days=2,
        min_safety_stock=0.5,
        fallback_avg_daily=0.3,
        fallback_std_daily=0.1,
        initial_stock=3.0,
        is_critical=False,
        is_assumption=True,
    ),
    "ING-SEDOTAN-SENDOK": IngredientSpec(
        ingredient_id="ING-SEDOTAN-SENDOK",
        ingredient_name="Sedotan Sendok",
        unit="pack",
        lead_time_days=2,
        min_safety_stock=0.5,
        fallback_avg_daily=0.3,
        fallback_std_daily=0.1,
        initial_stock=3.0,
        is_critical=False,
        is_assumption=True,
    ),
    "ING-PLASTIK": IngredientSpec(
        ingredient_id="ING-PLASTIK",
        ingredient_name="Plastik T",
        unit="pack",
        lead_time_days=2,
        min_safety_stock=2.0,
        fallback_avg_daily=1.0,
        fallback_std_daily=0.25,
        initial_stock=6.0,
        is_critical=False,
        is_assumption=True,
    ),
    "ING-SEALER": IngredientSpec(
        ingredient_id="ING-SEALER",
        ingredient_name="Lid Sealer (0 = roll terakhir dipakai)",
        unit="roll",
        lead_time_days=3,
        min_safety_stock=0.0,
        fallback_avg_daily=0.1,
        fallback_std_daily=0.05,
        initial_stock=2.0,
        is_critical=False,
        is_assumption=True,
    ),
}

# Alias kamus sederhana (kompatibel dengan gaya backend/app/services/rop_service.py)
KAK_DIDA_SAFETY_FLOORS: dict[str, float] = {
    ing_id: spec.min_safety_stock for ing_id, spec in INGREDIENT_PARAMETERS.items()
}


# ---------------------------------------------------------------------------
# Utilitas internal & validasi
# ---------------------------------------------------------------------------


def _validate_non_negative_number(value: float, name: str) -> float:
    num = float(value)
    if math.isnan(num) or math.isinf(num) or num < 0:
        raise ValueError(f"{name} harus angka valid >= 0 (diterima: {value}).")
    return num


def _linear_percentile(values: Sequence[float], quantile: float) -> float:
    """Hitung persentil empiris dengan interpolasi linear (identik dengan numpy method='linear')."""
    ordered = sorted(float(v) for v in values)
    n = len(ordered)
    if n == 1:
        return ordered[0]
    pos = (n - 1) * quantile
    low = math.floor(pos)
    high = math.ceil(pos)
    if low == high:
        return ordered[int(pos)]
    return ordered[low] * (high - pos) + ordered[high] * (pos - low)


def _parse_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def get_ingredient_spec(ingredient_id: str) -> IngredientSpec:
    """Ambil parameter master bahan baku (lead time & batas aman Kak Dida)."""
    if ingredient_id not in INGREDIENT_PARAMETERS:
        raise KeyError(f"ingredient_id '{ingredient_id}' tidak terdaftar di master 17 bahan aktif.")
    return INGREDIENT_PARAMETERS[ingredient_id]


# ---------------------------------------------------------------------------
# 1. Loader CSV ringan (stdlib) & Perkiraan Pemakaian (Penjualan x Takaran)
# ---------------------------------------------------------------------------


def load_recipes_csv(csv_path: str | Path) -> list[dict[str, Any]]:
    """Muat file recipes_master.csv menjadi daftar dictionary siap pakai."""
    rows: list[dict[str, Any]] = []
    with Path(csv_path).open("r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            rows.append(
                {
                    "menu_id": row["menu_id"].strip(),
                    "kategori": row.get("kategori", "").strip(),
                    "varian_rasa": row.get("varian_rasa", "").strip(),
                    "ukuran": row.get("ukuran", "").strip(),
                    "ingredient_id": row["ingredient_id"].strip(),
                    "qty_per_serving": float(row["qty_per_serving"]),
                    "unit": row.get("unit", "").strip(),
                    "is_assumption": _parse_bool(row.get("is_assumption", False)),
                }
            )
    return rows


def load_sales_csv(csv_path: str | Path) -> list[dict[str, Any]]:
    """Muat file sales_penjualan*.csv menjadi daftar dictionary siap pakai."""
    rows: list[dict[str, Any]] = []
    with Path(csv_path).open("r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            date_val = (row.get("tanggal") or row.get("date") or "").strip()
            qty_raw = row.get("qty") if "qty" in row else row.get("qty_sold", "0")
            rows.append(
                {
                    "date": date_val,
                    "menu_id": row["menu_id"].strip(),
                    "qty": float(qty_raw),
                    "is_stockout_day": _parse_bool(row.get("is_stockout_day", False)),
                    "is_event_day": _parse_bool(row.get("is_event_day", False)),
                }
            )
    return rows


def estimate_usage_from_sales(
    sales_rows: Sequence[Mapping[str, Any]],
    recipe_rows: Sequence[Mapping[str, Any]],
    ingredient_id: str | None = None,
) -> dict[str, dict[str, float]]:
    """Hitung perkiraan pemakaian bahan baku harian: pemakaian = sum(qty_terjual x takaran_resep).

    Args:
        sales_rows: Sequence dict dengan kunci `date`/`tanggal`, `menu_id`, dan `qty`/`qty_sold`.
        recipe_rows: Sequence dict dengan kunci `menu_id`, `ingredient_id`, dan `qty_per_serving`.
        ingredient_id: Opsional, batasi output ke satu `ingredient_id` tertentu.

    Returns:
        Dictionary terurut kronologis: `{tanggal: {ingredient_id: total_pemakaian_bulat_6_desimal}}`.
    """
    recipes_by_menu: dict[str, list[tuple[str, float]]] = defaultdict(list)
    for r in recipe_rows:
        ing_id = str(r["ingredient_id"]).strip()
        if ingredient_id is not None and ing_id != ingredient_id:
            continue
        takaran = _validate_non_negative_number(r["qty_per_serving"], f"qty_per_serving ({ing_id})")
        recipes_by_menu[str(r["menu_id"]).strip()].append((ing_id, takaran))

    daily_totals: dict[str, dict[str, float]] = {}
    for sale in sales_rows:
        sale_date = str(sale.get("date") or sale.get("tanggal") or "").strip()
        if not sale_date:
            raise ValueError("Setiap baris penjualan wajib memiliki field 'date' atau 'tanggal'.")
        menu_id = str(sale["menu_id"]).strip()
        qty_raw = sale["qty"] if "qty" in sale else sale.get("qty_sold")
        if qty_raw is None:
            raise ValueError(f"Baris penjualan menu '{menu_id}' pada {sale_date} tidak memiliki 'qty'/'qty_sold'.")
        qty = _validate_non_negative_number(qty_raw, f"qty ({menu_id} @ {sale_date})")

        bucket = daily_totals.setdefault(sale_date, {})
        for ing_id, takaran in recipes_by_menu.get(menu_id, []):
            bucket[ing_id] = bucket.get(ing_id, 0.0) + (qty * takaran)

    return {
        dt: {ing: round(val, 6) for ing, val in sorted(ing_map.items())}
        for dt, ing_map in sorted(daily_totals.items())
    }


def estimate_usage_for_day(
    sales_rows: Sequence[Mapping[str, Any]],
    recipe_rows: Sequence[Mapping[str, Any]],
    ingredient_id: str,
    target_date: str | None = None,
) -> dict[str, Any]:
    """Hitung rincian perkiraan pemakaian 1 bahan pada 1 hari lengkap dengan breakdown per menu."""
    recipe_map: dict[str, float] = {}
    for r in recipe_rows:
        if str(r["ingredient_id"]).strip() == ingredient_id:
            recipe_map[str(r["menu_id"]).strip()] = _validate_non_negative_number(
                r["qty_per_serving"], f"qty_per_serving ({ingredient_id})"
            )

    breakdown: list[dict[str, Any]] = []
    total_usage = 0.0
    for sale in sales_rows:
        sale_date = str(sale.get("date") or sale.get("tanggal") or "").strip()
        if target_date is not None and sale_date != target_date:
            continue
        menu_id = str(sale["menu_id"]).strip()
        if menu_id not in recipe_map:
            continue
        qty_raw = sale["qty"] if "qty" in sale else sale.get("qty_sold", 0.0)
        qty = _validate_non_negative_number(qty_raw, f"qty ({menu_id})")
        takaran = recipe_map[menu_id]
        subtotal = qty * takaran
        total_usage += subtotal
        if qty > 0:
            breakdown.append(
                {
                    "menu_id": menu_id,
                    "qty_sold": qty,
                    "qty_per_serving": takaran,
                    "usage": round(subtotal, 6),
                }
            )

    spec = INGREDIENT_PARAMETERS.get(ingredient_id)
    unit = spec.unit if spec else ""
    total_rounded = round(total_usage, 6)
    terms_preview = " + ".join(
        f"({b['qty_sold']:g} x {b['qty_per_serving']:g})" for b in breakdown[:5]
    )
    if len(breakdown) > 5:
        terms_preview += f" + ... ({len(breakdown) - 5} SKU lainnya)"
    if not terms_preview:
        terms_preview = "0"

    explanation = (
        f"Perkiraan pemakaian {ingredient_id} = sum(qty_terjual x takaran_resep) "
        f"= {terms_preview} = {total_rounded:.4f} {unit}".strip()
    )

    return {
        "date": target_date,
        "ingredient_id": ingredient_id,
        "unit": unit,
        "estimated_usage": total_rounded,
        "contributing_skus": len(breakdown),
        "breakdown": breakdown,
        "formula_explanation": explanation,
    }


# ---------------------------------------------------------------------------
# 2. Perkiraan Stok Akhir & Selisih (Variance)
# ---------------------------------------------------------------------------


def estimate_expected_stock(
    previous_stock: float,
    estimated_usage: float,
    restock_qty: float = 0.0,
    actual_closing_stock: float | None = None,
    unit: str = "",
) -> dict[str, Any]:
    """Hitung perkiraan stok akhir teoritis & selisih (variance) vs stok fisik closing.

    Rumus:
      expected_stock = max(0, previous_stock + restock_qty - estimated_usage)
      variance       = actual_closing_stock - expected_stock  (bila stok fisik tersedia)
    """
    prev = _validate_non_negative_number(previous_stock, "previous_stock")
    usage = _validate_non_negative_number(estimated_usage, "estimated_usage")
    restock = _validate_non_negative_number(restock_qty, "restock_qty")

    raw_expected = prev + restock - usage
    expected = round(max(0.0, raw_expected), 4)
    unit_suffix = f" {unit}" if unit else ""

    result: dict[str, Any] = {
        "previous_stock": round(prev, 4),
        "restock_qty": round(restock, 4),
        "estimated_usage": round(usage, 4),
        "expected_stock": expected,
        "actual_closing_stock": None,
        "variance": None,
        "status_note": None,
        "formula_explanation": (
            f"Perkiraan stok = max(0, stok_awal({prev:.4f}) + restock({restock:.4f}) "
            f"- pemakaian({usage:.4f})) = {expected:.4f}{unit_suffix}."
        ),
    }

    if actual_closing_stock is not None:
        actual = _validate_non_negative_number(actual_closing_stock, "actual_closing_stock")
        variance = round(actual - expected, 4)
        tolerance = max(0.5, usage * 0.1)
        if abs(variance) <= tolerance:
            note = "Sesuai perkiraan"
        elif variance < 0:
            note = "Fisik lebih rendah dari perkiraan (cek pemakaian/susut)"
        else:
            note = "Fisik lebih tinggi dari perkiraan"

        result["actual_closing_stock"] = round(actual, 4)
        result["variance"] = variance
        result["status_note"] = note
        result["formula_explanation"] += (
            f" Selisih (variance) = fisik({actual:.4f}) - perkiraan({expected:.4f}) "
            f"= {variance:+.4f}{unit_suffix} [{note}]."
        )

    return result


# ---------------------------------------------------------------------------
# 3. Penyaringan Stockout & Fallback Rata-Rata Bergerak
# ---------------------------------------------------------------------------


def filter_normal_usage(
    daily_usage: Sequence[float],
    is_stockout_flags: Sequence[bool],
) -> list[float]:
    """Saring hari normal (bukan stockout) agar hari kehabisan tidak menekan estimasi permintaan.

    Jika panjang kedua sequence tidak sama, ValueError dilempar. Bila seluruh hari
    berstatus stockout, seluruh nilai dikembalikan sebagai cadangan agar tidak terjadi
    pembagian nol / array kosong.
    """
    if len(daily_usage) != len(is_stockout_flags):
        raise ValueError("Panjang daily_usage dan is_stockout_flags harus sama.")
    clean = [_validate_non_negative_number(u, "daily_usage") for u in daily_usage]
    normal = [u for u, is_so in zip(clean, is_stockout_flags) if not bool(is_so)]
    return normal if normal else clean


def moving_average_forecast(
    daily_usage: Sequence[float],
    window: int = 7,
    is_stockout_flags: Sequence[bool] | None = None,
    fallback_avg: float | None = None,
    fallback_std: float | None = None,
) -> dict[str, Any]:
    """Hitung fallback rata-rata bergerak N hari terakhir (default 7 hari) & simpangan baku sampel.

    Hari stockout disaring terlebih dahulu bila `is_stockout_flags` diberikan.
    Jika `daily_usage` kosong tetapi `fallback_avg` disediakan (referensi Kak Dida),
    maka nilai referensi dipakai sebagai cadangan terakhir.
    """
    if window < 1:
        raise ValueError("window rata-rata bergerak harus >= 1.")

    if not daily_usage:
        if fallback_avg is None:
            raise ValueError("daily_usage tidak boleh kosong bila fallback_avg tidak diberikan.")
        avg_val = _validate_non_negative_number(fallback_avg, "fallback_avg")
        std_val = _validate_non_negative_number(fallback_std or 0.0, "fallback_std")
        return {
            "avg_daily_demand": round(avg_val, 4),
            "std_daily_demand": round(std_val, 4),
            "window_used": 0,
            "samples_used": 0,
            "excluded_stockout_days": 0,
            "method_used": "reference_fallback",
        }

    clean = [_validate_non_negative_number(u, "daily_usage") for u in daily_usage]
    excluded = 0
    if is_stockout_flags is not None:
        if len(clean) != len(is_stockout_flags):
            raise ValueError("Panjang daily_usage dan is_stockout_flags harus sama.")
        non_so = [u for u, flag in zip(clean, is_stockout_flags) if not bool(flag)]
        if non_so:
            excluded = len(clean) - len(non_so)
            source = non_so
        else:
            source = clean
    else:
        source = clean

    slice_vals = source[-window:]
    avg_val = sum(slice_vals) / len(slice_vals)
    std_val = statistics.stdev(slice_vals) if len(slice_vals) > 1 else 0.0

    return {
        "avg_daily_demand": round(avg_val, 4),
        "std_daily_demand": round(std_val, 4),
        "window_used": min(window, len(slice_vals)),
        "samples_used": len(slice_vals),
        "excluded_stockout_days": excluded,
        "method_used": f"moving_average_{window}d",
    }


# ---------------------------------------------------------------------------
# 4. Perhitungan Safety Stock (SS) & Reorder Point (ROP)
# ---------------------------------------------------------------------------


def calculate_rop(
    daily_usage: Sequence[float],
    lead_time_days: int,
    predicted_daily_demand: float | None = None,
    service_level: float = 0.95,
    method: str = "empirical_percentile",
    *,
    min_safety_stock: float = 0.0,
    std_daily_demand: float | None = None,
    moving_average_window: int | None = None,
) -> dict[str, Any]:
    """Hitung rata-rata permintaan harian, Safety Stock (SS), dan Reorder Point (ROP).

    Kontrak ketat sesuai `docs/api-contract.md` Bagian 5.2 — selalu mengembalikan 5 kunci:
      {
        "avg_daily_demand": float,
        "safety_stock": float,
        "reorder_point": float,
        "method_used": str,
        "formula_explanation": str
      }

    Metode yang didukung:
      - `empirical_percentile` (default): SS_stat = max(0, P_SL - mean_hist) * sqrt(LT)
      - `normal_z` / `parametric_normal`: SS_stat = Z_SL * std_daily * sqrt(LT)
      - `moving_average_fallback`: rata-rata bergerak N hari (default 7 hari) + SS berbasis Z_SL

    Batas aman Kak Dida (`min_safety_stock > 0`):
      SS_final = max(min_safety_stock, SS_stat)
      ROP      = (avg_daily_demand * lead_time_days) + SS_final
    """
    if not daily_usage:
        raise ValueError("daily_usage tidak boleh kosong.")
    clean_usage = [_validate_non_negative_number(v, "daily_usage") for v in daily_usage]
    if lead_time_days < 0:
        raise ValueError("lead_time_days tidak boleh negatif.")
    if not (0.0 < service_level < 1.0):
        raise ValueError("service_level harus berada di antara 0 dan 1 (eksklusif).")
    if predicted_daily_demand is not None:
        _validate_non_negative_number(predicted_daily_demand, "predicted_daily_demand")
    if std_daily_demand is not None:
        _validate_non_negative_number(std_daily_demand, "std_daily_demand")
    min_ss = _validate_non_negative_number(min_safety_stock, "min_safety_stock")
    if moving_average_window is not None and moving_average_window < 1:
        raise ValueError("moving_average_window harus >= 1.")

    normalized_method = method.strip().lower()
    lt_factor = math.sqrt(lead_time_days) if lead_time_days > 0 else 0.0

    # Tentukan sampel basis perhitungan (full history vs window rata-rata bergerak)
    if normalized_method == "moving_average_fallback":
        win = moving_average_window or 7
        basis_usage = clean_usage[-win:]
    elif moving_average_window is not None:
        basis_usage = clean_usage[-moving_average_window:]
    else:
        basis_usage = clean_usage

    hist_mean = sum(basis_usage) / len(basis_usage)
    avg_daily_demand = float(predicted_daily_demand) if predicted_daily_demand is not None else hist_mean

    if normalized_method == "empirical_percentile":
        p_target = _linear_percentile(basis_usage, service_level)
        daily_buffer = max(0.0, p_target - hist_mean)
        stat_safety = daily_buffer * lt_factor
        method_used = "empirical_percentile"
        pct_label = int(round(service_level * 100))
        ss_stat_detail = (
            f"SS_stat = max(0, P{pct_label}({p_target:.4f}) - rata2_hist({hist_mean:.4f})) "
            f"x sqrt({lead_time_days}) = {stat_safety:.4f}"
        )
    elif normalized_method in {"normal_z", "parametric_normal", "moving_average_fallback"}:
        z_score = statistics.NormalDist().inv_cdf(service_level)
        if std_daily_demand is not None:
            std_daily = float(std_daily_demand)
        else:
            std_daily = statistics.stdev(basis_usage) if len(basis_usage) > 1 else 0.0
        stat_safety = z_score * std_daily * lt_factor
        method_used = "moving_average_fallback" if normalized_method == "moving_average_fallback" else "normal_z"
        ss_stat_detail = (
            f"SS_stat = Z({z_score:.2f}) x std({std_daily:.4f}) x sqrt({lead_time_days}) "
            f"= {stat_safety:.4f}"
        )
    else:
        raise ValueError(
            f"Metode '{method}' tidak dikenal. Gunakan 'empirical_percentile', "
            f"'normal_z', atau 'moving_average_fallback'."
        )

    if min_ss > 0.0:
        safety_stock = max(min_ss, stat_safety)
        ss_detail = (
            f"SS = max(batas_aman({min_ss:.4f}), {ss_stat_detail}) = {safety_stock:.4f}"
        )
    else:
        safety_stock = stat_safety
        ss_detail = ss_stat_detail.replace("SS_stat", "SS", 1)

    reorder_point = (avg_daily_demand * lead_time_days) + safety_stock

    avg_rounded = round(avg_daily_demand, 4)
    ss_rounded = round(safety_stock, 4)
    rop_rounded = round(reorder_point, 4)

    if predicted_daily_demand is not None:
        demand_source = "prediksi ML"
    elif normalized_method == "moving_average_fallback" or moving_average_window is not None:
        win_label = moving_average_window or 7
        demand_source = f"rata-rata bergerak {min(win_label, len(basis_usage))} hari (cadangan)"
    else:
        demand_source = "rata-rata historis"

    explanation = (
        f"ROP = ({avg_rounded:.4f}/hari [{demand_source}] x {lead_time_days} hari lead time) "
        f"+ {ss_detail} -> ROP = {rop_rounded:.4f} [metode: {method_used}, SL {service_level:.0%}]."
    )

    return {
        "avg_daily_demand": avg_rounded,
        "safety_stock": ss_rounded,
        "reorder_point": rop_rounded,
        "method_used": method_used,
        "formula_explanation": explanation,
    }


def calculate_rop_from_history(
    history: Sequence[Mapping[str, Any]],
    lead_time_days: int,
    predicted_daily_demand: float | None = None,
    service_level: float = 0.95,
    method: str = "empirical_percentile",
    exclude_stockout: bool = True,
    *,
    min_safety_stock: float = 0.0,
    std_daily_demand: float | None = None,
    moving_average_window: int | None = None,
) -> dict[str, Any]:
    """Hitung ROP langsung dari daftar riwayat harian berformat {'usage', 'is_stockout_day'}."""
    if not history:
        raise ValueError("history tidak boleh kosong.")
    usages = [_validate_non_negative_number(item["usage"], "history.usage") for item in history]
    if exclude_stockout:
        flags = [_parse_bool(item.get("is_stockout_day", False)) for item in history]
        usages = filter_normal_usage(usages, flags)

    return calculate_rop(
        daily_usage=usages,
        lead_time_days=lead_time_days,
        predicted_daily_demand=predicted_daily_demand,
        service_level=service_level,
        method=method,
        min_safety_stock=min_safety_stock,
        std_daily_demand=std_daily_demand,
        moving_average_window=moving_average_window,
    )


def evaluate_ingredient_rop(
    ingredient_id: str,
    closing_stock: float,
    history: Sequence[Mapping[str, Any]] | None = None,
    *,
    predicted_daily_demand: float | None = None,
    predicted_std_daily: float | None = None,
    service_level: float = 0.95,
    method: str = "empirical_percentile",
    moving_average_window: int | None = 7,
    min_history_days: int = 3,
    use_kak_dida_floor: bool = True,
    lead_time_override: int | None = None,
    min_safety_override: float | None = None,
) -> dict[str, Any]:
    """Evaluasi lengkap ROP & sinyal pemesanan untuk 1 bahan aktif Moolagi Susu.

    Hierarki sumber permintaan otomatis (anti-crash saat ML Service mati atau data awal singkat):
      1. `ml_prediction`           — bila `predicted_daily_demand` tersedia dari ML Service.
      2. `moving_average_fallback` — bila ML mati/timeout, tetapi riwayat >= `min_history_days`.
      3. `reference_fallback`      — bila riwayat kosong / < `min_history_days`, memakai referensi Kak Dida.

    Aturan status stok (sinkron dengan `backend/app/services/rop_service.py`):
      - `KRITIS`      : `closing_stock <= safety_stock`
      - `PERLU_PESAN` : `safety_stock < closing_stock <= reorder_point`
      - `AMAN`        : `closing_stock > reorder_point`

    Saran jumlah pesan (menutupi kebutuhan sampai di atas ROP + 1 hari buffer):
      - `recommended_order_qty = max(0, (reorder_point + avg_daily_demand) - closing_stock)` bila `needs_reorder`
    """
    spec = get_ingredient_spec(ingredient_id)
    closing = _validate_non_negative_number(closing_stock, "closing_stock")
    if moving_average_window is not None and moving_average_window < 1:
        raise ValueError("moving_average_window harus >= 1.")
    if min_history_days < 1:
        raise ValueError("min_history_days harus >= 1.")

    lead_time = spec.lead_time_days if lead_time_override is None else int(lead_time_override)
    if lead_time < 0:
        raise ValueError("lead_time_days tidak boleh negatif.")

    if min_safety_override is not None:
        min_ss = _validate_non_negative_number(min_safety_override, "min_safety_override")
    elif use_kak_dida_floor:
        min_ss = spec.min_safety_stock
    else:
        min_ss = 0.0

    # Urutkan kronologis bila ada field date/tanggal
    ordered_history: list[Mapping[str, Any]] = list(history or [])
    if ordered_history and any(("date" in h or "tanggal" in h) for h in ordered_history):
        ordered_history.sort(key=lambda h: str(h.get("date") or h.get("tanggal") or ""))

    # Saring hari stockout khusus bahan yang terdampak Es Krim (atau semua bila flag eksplisit diberikan)
    usages_all = [_validate_non_negative_number(h["usage"], "history.usage") for h in ordered_history]
    flags_all = [_parse_bool(h.get("is_stockout_day", False)) for h in ordered_history]
    excluded_so = 0
    if usages_all:
        if ingredient_id in ICE_CREAM_DEPENDENT_INGREDIENTS:
            non_so = [u for u, f in zip(usages_all, flags_all) if not f]
            if non_so:
                excluded_so = len(usages_all) - len(non_so)
                clean_series = non_so
            else:
                clean_series = usages_all
        else:
            clean_series = usages_all
    else:
        clean_series = []

    fallback_used = False
    if predicted_daily_demand is not None:
        # Jalur 1: ML Prediction
        pred_val = _validate_non_negative_number(predicted_daily_demand, "predicted_daily_demand")
        basis = clean_series if clean_series else [pred_val]
        calc_method = method if method != "moving_average_fallback" else "normal_z"
        rop_core = calculate_rop(
            daily_usage=basis,
            lead_time_days=lead_time,
            predicted_daily_demand=pred_val,
            service_level=service_level,
            method=calc_method,
            min_safety_stock=min_ss,
            std_daily_demand=predicted_std_daily,
        )
        demand_source = "ml_prediction"
        stat_ss = calculate_rop(
            daily_usage=basis,
            lead_time_days=lead_time,
            predicted_daily_demand=pred_val,
            service_level=service_level,
            method=calc_method,
            min_safety_stock=0.0,
            std_daily_demand=predicted_std_daily,
        )["safety_stock"]
    elif len(clean_series) >= min_history_days:
        # Jalur 2: Fallback rata-rata bergerak N hari dari riwayat aktual
        fallback_used = True
        use_window = moving_average_window
        effective_method = method
        rop_core = calculate_rop(
            daily_usage=clean_series,
            lead_time_days=lead_time,
            predicted_daily_demand=None,
            service_level=service_level,
            method=effective_method,
            min_safety_stock=min_ss,
            moving_average_window=use_window,
        )
        stat_ss = calculate_rop(
            daily_usage=clean_series,
            lead_time_days=lead_time,
            predicted_daily_demand=None,
            service_level=service_level,
            method=effective_method,
            min_safety_stock=0.0,
            moving_average_window=use_window,
        )["safety_stock"]
        demand_source = "moving_average_fallback"
    else:
        # Jalur 3: Riwayat terlalu pendek (< min_history_days) -> Referensi Kak Dida (27 Nov 2026)
        fallback_used = True
        rop_core = calculate_rop(
            daily_usage=[spec.fallback_avg_daily],
            lead_time_days=lead_time,
            predicted_daily_demand=None,
            service_level=service_level,
            method="normal_z",
            min_safety_stock=min_ss,
            std_daily_demand=spec.fallback_std_daily,
        )
        stat_ss = calculate_rop(
            daily_usage=[spec.fallback_avg_daily],
            lead_time_days=lead_time,
            predicted_daily_demand=None,
            service_level=service_level,
            method="normal_z",
            min_safety_stock=0.0,
            std_daily_demand=spec.fallback_std_daily,
        )["safety_stock"]
        demand_source = "reference_fallback"
        rop_core["method_used"] = "reference_fallback"
        rop_core["formula_explanation"] = (
            f"Riwayat < {min_history_days} hari; memakai referensi Kak Dida "
            f"(avg={spec.fallback_avg_daily:.2f} {spec.unit}/hari, std={spec.fallback_std_daily:.2f}). "
            + rop_core["formula_explanation"]
        )

    avg_daily = rop_core["avg_daily_demand"]
    safety_stock = rop_core["safety_stock"]
    reorder_point = rop_core["reorder_point"]

    needs_reorder = closing <= reorder_point
    if closing <= safety_stock:
        status_label = "KRITIS"
    elif closing <= reorder_point:
        status_label = "PERLU_PESAN"
    else:
        status_label = "AMAN"

    target_stock = reorder_point + avg_daily
    recommended_order = round(max(0.0, target_stock - closing), 4) if needs_reorder else 0.0

    return {
        "ingredient_id": spec.ingredient_id,
        "ingredient_name": spec.ingredient_name,
        "unit": spec.unit,
        "lead_time_days": lead_time,
        "is_critical": spec.is_critical,
        "closing_stock": round(closing, 4),
        "avg_daily_demand": avg_daily,
        "stat_safety_stock": stat_ss,
        "min_safety_stock": round(min_ss, 4),
        "kak_dida_floor_applied": bool(min_ss > stat_ss),
        "safety_stock": safety_stock,
        "reorder_point": reorder_point,
        "recommended_order_qty": recommended_order,
        "needs_reorder": needs_reorder,
        "status": status_label,
        "demand_source": demand_source,
        "fallback_used": fallback_used,
        "excluded_stockout_days": excluded_so,
        "method_used": rop_core["method_used"],
        "formula_explanation": rop_core["formula_explanation"],
    }


__all__ = [
    "CRITICAL_VALIDATION_INGREDIENTS",
    "ICE_CREAM_DEPENDENT_INGREDIENTS",
    "INGREDIENT_PARAMETERS",
    "KAK_DIDA_SAFETY_FLOORS",
    "IngredientSpec",
    "calculate_rop",
    "calculate_rop_from_history",
    "estimate_expected_stock",
    "estimate_usage_for_day",
    "estimate_usage_from_sales",
    "evaluate_ingredient_rop",
    "filter_normal_usage",
    "get_ingredient_spec",
    "load_recipes_csv",
    "load_sales_csv",
    "moving_average_forecast",
]
