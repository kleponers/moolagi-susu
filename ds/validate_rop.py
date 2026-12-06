"""Skrip Validasi Rumus ROP, Perkiraan Pemakaian, Perkiraan Stok, & Uji Skenario Ekstrem.

Membandingkan hasil modul `ds/rop.py` terhadap hitungan manual independen pada seluruh
bahan kritis (Susu Pasteurisasi, Es Krim Vanila, Powder Minuman, Crumble, Cup 14oz/22oz)
serta seluruh 17 bahan aktif Moolagi Susu, lalu menulis laporan acuan uji Bagian F ke
`ds/docs/validasi_rop.md`.

Jalankan:
    python3 ds/validate_rop.py
"""

from __future__ import annotations

import csv
import math
import statistics
import sys
from pathlib import Path
from typing import Any

DS_DIR = Path(__file__).resolve().parent
if str(DS_DIR) not in sys.path:
    sys.path.insert(0, str(DS_DIR))

from rop import (  # noqa: E402
    CRITICAL_VALIDATION_INGREDIENTS,
    ICE_CREAM_DEPENDENT_INGREDIENTS,
    INGREDIENT_PARAMETERS,
    calculate_rop,
    estimate_expected_stock,
    estimate_usage_for_day,
    estimate_usage_from_sales,
    evaluate_ingredient_rop,
    filter_normal_usage,
    load_recipes_csv,
    load_sales_csv,
    moving_average_forecast,
)

DATA_DIR = DS_DIR / "data"
DOCS_DIR = DS_DIR / "docs"
REPORT_PATH = DOCS_DIR / "validasi_rop.md"

TOLERANCE = 1e-4


def _manual_percentile(values: list[float], q: float) -> float:
    """Rumus manual persentil interpolasi linear independen dari rop.py."""
    s = sorted(values)
    n = len(s)
    if n == 1:
        return s[0]
    idx = (n - 1) * q
    lo = int(math.floor(idx))
    hi = int(math.ceil(idx))
    return s[lo] if lo == hi else s[lo] + (idx - lo) * (s[hi] - s[lo])


def _load_daily_usage_csv(path: Path) -> tuple[list[str], dict[str, list[float]]]:
    """Muat daily_ingredient_usage_dummy.csv lalu petakan nama bahan -> ingredient_id."""
    name_to_id = {spec.ingredient_name: ing_id for ing_id, spec in INGREDIENT_PARAMETERS.items()}
    dates: list[str] = []
    series: dict[str, list[float]] = {ing_id: [] for ing_id in INGREDIENT_PARAMETERS}
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            dates.append(row["tanggal"].strip())
            for col_name, ing_id in name_to_id.items():
                series[ing_id].append(float(row[col_name]))
    return dates, series


def _extract_stockout_by_date(sales_rows: list[dict[str, Any]]) -> dict[str, bool]:
    so_map: dict[str, bool] = {}
    for r in sales_rows:
        dt = r["date"]
        so_map[dt] = so_map.get(dt, False) or bool(r["is_stockout_day"])
    return so_map


def validate_usage_estimation(
    sales_rows: list[dict[str, Any]],
    recipe_rows: list[dict[str, Any]],
    dates: list[str],
    csv_series: dict[str, list[float]],
    sample_date: str = "2025-12-01",
) -> tuple[float, int, list[dict[str, Any]]]:
    """Validasi 1: Perkiraan pemakaian (penjualan x takaran) pada 261 hari x 17 bahan + sampel manual."""
    computed = estimate_usage_from_sales(sales_rows, recipe_rows)
    max_abs_err = 0.0
    checked_cells = 0

    for day_idx, dt in enumerate(dates):
        day_map = computed.get(dt, {})
        for ing_id, vals in csv_series.items():
            ref_val = vals[day_idx]
            got_val = day_map.get(ing_id, 0.0)
            err = abs(got_val - ref_val)
            if err > max_abs_err:
                max_abs_err = err
            checked_cells += 1

    # Hitungan manual eksplisit untuk tanggal sampel pada bahan kritis
    sample_sales = [s for s in sales_rows if s["date"] == sample_date]
    recipe_lookup: dict[tuple[str, str], float] = {
        (r["menu_id"], r["ingredient_id"]): r["qty_per_serving"] for r in recipe_rows
    }

    sample_rows: list[dict[str, Any]] = []
    for ing_id in CRITICAL_VALIDATION_INGREDIENTS:
        spec = INGREDIENT_PARAMETERS[ing_id]
        manual_total = sum(
            s["qty"] * recipe_lookup.get((s["menu_id"], ing_id), 0.0) for s in sample_sales
        )
        mod_res = estimate_usage_for_day(sales_rows, recipe_rows, ing_id, target_date=sample_date)
        diff = abs(mod_res["estimated_usage"] - manual_total)
        assert diff <= TOLERANCE, f"Selisih pemakaian {ing_id}: {diff}"
        sample_rows.append(
            {
                "ingredient_id": ing_id,
                "ingredient_name": spec.ingredient_name,
                "unit": spec.unit,
                "manual_usage": round(manual_total, 4),
                "module_usage": round(mod_res["estimated_usage"], 4),
                "diff": round(diff, 6),
                "skus": mod_res["contributing_skus"],
                "passed": diff <= TOLERANCE,
            }
        )

    assert max_abs_err <= TOLERANCE, f"Max error vs CSV melebihi toleransi: {max_abs_err}"
    return max_abs_err, checked_cells, sample_rows


def validate_expected_stock_and_variance(
    sample_usage_rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Validasi 2: Perkiraan stok akhir & variance vs hitungan manual pada bahan kritis."""
    # Skenario realistis stok awal, restock, dan stok fisik closing untuk 7 bahan kritis
    scenarios = [
        ("ING-SUSU", 35.0, 20.0, 29.0),         # normal / sesuai perkiraan
        ("ING-ESKRIM", 1.0, 0.0, 0.5),          # fisik sedikit lebih rendah
        ("ING-POWDER", 2.0, 4.0, 2.5),          # sesuai perkiraan
        ("ING-CRUMBLE-CNC", 1.0, 1.0, 1.0),     # susut/fisik lebih rendah
        ("ING-CRUMBLE-MATCHA", 1.5, 0.0, 1.4),  # sesuai perkiraan
        ("ING-CUP-14", 10.0, 0.0, 9.5),         # sesuai perkiraan
        ("ING-CUP-22", 10.0, 0.0, 9.5),         # fisik lebih tinggi
    ]
    usage_by_id = {r["ingredient_id"]: r["manual_usage"] for r in sample_usage_rows}
    rows: list[dict[str, Any]] = []
    for ing_id, prev_stock, restock, actual in scenarios:
        spec = INGREDIENT_PARAMETERS[ing_id]
        usage = usage_by_id[ing_id]
        manual_expected = round(max(0.0, prev_stock + restock - usage), 4)
        manual_variance = round(actual - manual_expected, 4)

        mod = estimate_expected_stock(
            previous_stock=prev_stock,
            estimated_usage=usage,
            restock_qty=restock,
            actual_closing_stock=actual,
            unit=spec.unit,
        )
        diff_exp = abs(mod["expected_stock"] - manual_expected)
        diff_var = abs(mod["variance"] - manual_variance)
        assert diff_exp <= TOLERANCE and diff_var <= TOLERANCE
        rows.append(
            {
                "ingredient_id": ing_id,
                "unit": spec.unit,
                "prev_stock": prev_stock,
                "restock": restock,
                "usage": usage,
                "manual_expected": manual_expected,
                "module_expected": mod["expected_stock"],
                "actual": actual,
                "manual_variance": manual_variance,
                "module_variance": mod["variance"],
                "status_note": mod["status_note"],
                "passed": diff_exp <= TOLERANCE and diff_var <= TOLERANCE,
            }
        )
    return rows


def validate_rop_manual_critical(
    dates: list[str],
    csv_series: dict[str, list[float]],
    so_by_date: dict[str, bool],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Validasi 3: SS & ROP vs hitungan manual (1 tahun empirical & 7-hari MA fallback)."""
    z95 = statistics.NormalDist().inv_cdf(0.95)
    emp_rows: list[dict[str, Any]] = []
    ma7_rows: list[dict[str, Any]] = []

    for ing_id in CRITICAL_VALIDATION_INGREDIENTS:
        spec = INGREDIENT_PARAMETERS[ing_id]
        raw_vals = csv_series[ing_id]
        history = [
            {"date": dt, "usage": val, "is_stockout_day": so_by_date[dt]}
            for dt, val in zip(dates, raw_vals)
        ]

        # Penyaringan stockout manual (khusus bahan dependen Es Krim)
        if ing_id in ICE_CREAM_DEPENDENT_INGREDIENTS:
            clean_vals = [v for dt, v in zip(dates, raw_vals) if not so_by_date[dt]]
        else:
            clean_vals = list(raw_vals)

        # --- A. Metode Empirical Percentile 1 Tahun + Batas Aman Kak Dida ---
        lt = spec.lead_time_days
        min_ss = spec.min_safety_stock
        m_avg = sum(clean_vals) / len(clean_vals)
        m_p95 = _manual_percentile(clean_vals, 0.95)
        m_stat_ss = max(0.0, m_p95 - m_avg) * math.sqrt(lt)
        m_ss = max(min_ss, m_stat_ss)
        m_rop = (m_avg * lt) + m_ss

        mod_emp = evaluate_ingredient_rop(
            ingredient_id=ing_id,
            closing_stock=spec.initial_stock,
            history=history,
            service_level=0.95,
            method="empirical_percentile",
            moving_average_window=None,
            use_kak_dida_floor=True,
        )

        diff_emp = max(
            abs(mod_emp["avg_daily_demand"] - round(m_avg, 4)),
            abs(mod_emp["safety_stock"] - round(m_ss, 4)),
            abs(mod_emp["reorder_point"] - round(m_rop, 4)),
        )
        assert diff_emp <= TOLERANCE, f"Empirical mismatch {ing_id}: {diff_emp}"

        emp_rows.append(
            {
                "ingredient_id": ing_id,
                "ingredient_name": spec.ingredient_name,
                "unit": spec.unit,
                "lt": lt,
                "n_days": len(clean_vals),
                "min_ss": min_ss,
                "manual_avg": round(m_avg, 4),
                "manual_p95": round(m_p95, 4),
                "manual_stat_ss": round(m_stat_ss, 4),
                "manual_ss": round(m_ss, 4),
                "manual_rop": round(m_rop, 4),
                "module_ss": mod_emp["safety_stock"],
                "module_rop": mod_emp["reorder_point"],
                "floor_applied": mod_emp["kak_dida_floor_applied"],
                "closing": spec.initial_stock,
                "status": mod_emp["status"],
                "diff": round(diff_emp, 6),
                "passed": diff_emp <= TOLERANCE,
            }
        )

        # --- B. Fallback Rata-Rata Bergerak 7 Hari (Normal-Z + Batas Aman Kak Dida) ---
        last7 = clean_vals[-7:]
        m7_avg = sum(last7) / len(last7)
        m7_std = statistics.stdev(last7) if len(last7) > 1 else 0.0
        m7_stat_ss = z95 * m7_std * math.sqrt(lt)
        m7_ss = max(min_ss, m7_stat_ss)
        m7_rop = (m7_avg * lt) + m7_ss

        mod_ma7 = evaluate_ingredient_rop(
            ingredient_id=ing_id,
            closing_stock=spec.initial_stock,
            history=history,
            service_level=0.95,
            method="moving_average_fallback",
            moving_average_window=7,
            use_kak_dida_floor=True,
        )

        diff_ma7 = max(
            abs(mod_ma7["avg_daily_demand"] - round(m7_avg, 4)),
            abs(mod_ma7["safety_stock"] - round(m7_ss, 4)),
            abs(mod_ma7["reorder_point"] - round(m7_rop, 4)),
        )
        assert diff_ma7 <= TOLERANCE, f"MA7 mismatch {ing_id}: {diff_ma7}"

        ma7_rows.append(
            {
                "ingredient_id": ing_id,
                "unit": spec.unit,
                "lt": lt,
                "min_ss": min_ss,
                "manual_avg7": round(m7_avg, 4),
                "manual_std7": round(m7_std, 4),
                "manual_stat_ss": round(m7_stat_ss, 4),
                "manual_ss": round(m7_ss, 4),
                "manual_rop": round(m7_rop, 4),
                "module_rop": mod_ma7["reorder_point"],
                "status": mod_ma7["status"],
                "recommended_order": mod_ma7["recommended_order_qty"],
                "diff": round(diff_ma7, 6),
                "passed": diff_ma7 <= TOLERANCE,
            }
        )

    return emp_rows, ma7_rows


def validate_extreme_scenarios() -> list[dict[str, Any]]:
    """Validasi 4: 10 skenario ekstrem untuk acuan pengujian Bagian F."""
    results: list[dict[str, Any]] = []

    # E1: Pemakaian nol terus-menerus (dengan & tanpa batas aman Kak Dida)
    r_e1_raw = calculate_rop([0.0] * 7, lead_time_days=1, method="empirical_percentile")
    r_e1_floor = evaluate_ingredient_rop(
        "ING-SUSU",
        closing_stock=5.0,
        history=[{"date": f"2026-11-0{i}", "usage": 0.0, "is_stockout_day": False} for i in range(1, 6)],
        use_kak_dida_floor=True,
    )
    ok_e1 = (
        r_e1_raw["avg_daily_demand"] == 0.0
        and r_e1_raw["safety_stock"] == 0.0
        and r_e1_raw["reorder_point"] == 0.0
        and r_e1_floor["safety_stock"] == 10.0
        and r_e1_floor["reorder_point"] == 10.0
        and r_e1_floor["status"] == "KRITIS"
    )
    results.append(
        {
            "id": "E1",
            "scenario": "Pemakaian nol terus-menerus (`[0]*7`)",
            "input": "usage=0 semua, ING-SUSU closing=5 L",
            "expected": "Raw ROP=0; dgn batas aman Kak Dida SS=10, ROP=10, status=KRITIS",
            "actual": f"raw_ROP={r_e1_raw['reorder_point']}, floor_SS={r_e1_floor['safety_stock']}, status={r_e1_floor['status']}",
            "passed": ok_e1,
        }
    )

    # E2: Pemakaian konstan (variansi = 0)
    r_e2_emp = calculate_rop([25.0] * 10, lead_time_days=2, method="empirical_percentile")
    r_e2_z = calculate_rop([25.0] * 10, lead_time_days=2, method="normal_z")
    ok_e2 = (
        r_e2_emp["safety_stock"] == 0.0
        and r_e2_emp["reorder_point"] == 50.0
        and r_e2_z["safety_stock"] == 0.0
        and r_e2_z["reorder_point"] == 50.0
    )
    results.append(
        {
            "id": "E2",
            "scenario": "Pemakaian konstan tanpa variasi (`[25.0]*10`, LT=2)",
            "input": "usage=25.0 konstan, LT=2, tanpa batas aman",
            "expected": "SS=0.0, ROP=50.0 di metode empirical maupun normal_z",
            "actual": f"emp_ROP={r_e2_emp['reorder_point']} (SS={r_e2_emp['safety_stock']}), z_ROP={r_e2_z['reorder_point']}",
            "passed": ok_e2,
        }
    )

    # E3: Lonjakan ekstrem hari wisuda/event (outlier 4x normal)
    spike_series = [25.0] * 9 + [100.0]
    r_e3_emp = calculate_rop(spike_series, lead_time_days=1, method="empirical_percentile")
    r_e3_z = calculate_rop(spike_series, lead_time_days=1, method="normal_z")
    ok_e3 = (
        r_e3_emp["safety_stock"] > 20.0
        and r_e3_z["safety_stock"] > 20.0
        and r_e3_emp["reorder_point"] > r_e3_emp["avg_daily_demand"]
    )
    results.append(
        {
            "id": "E3",
            "scenario": "Lonjakan ekstrem event/wisuda (outlier 4x normal: `[25]*9 + [100]`)",
            "input": "9 hari 25 L + 1 hari 100 L, LT=1",
            "expected": "SS naik signifikan (>20 L) & ROP > rata-rata harian (32.5 L)",
            "actual": f"emp: SS={r_e3_emp['safety_stock']}, ROP={r_e3_emp['reorder_point']}; z: SS={r_e3_z['safety_stock']}, ROP={r_e3_z['reorder_point']}",
            "passed": ok_e3,
        }
    )

    # E4: Semua hari berstatus stockout (is_stockout_day=True semua)
    all_so_hist = [
        {"date": f"2026-11-0{i}", "usage": 0.0, "is_stockout_day": True} for i in range(1, 6)
    ]
    filtered_e4 = filter_normal_usage([0.0] * 5, [True] * 5)
    r_e4 = evaluate_ingredient_rop("ING-ESKRIM", closing_stock=0.5, history=all_so_hist)
    ok_e4 = len(filtered_e4) == 5 and r_e4["safety_stock"] == 1.0 and r_e4["status"] == "KRITIS"
    results.append(
        {
            "id": "E4",
            "scenario": "Seluruh hari riwayat berstatus stockout (`is_stockout_day=True` semua)",
            "input": "5 hari ING-ESKRIM usage=0, stockout=True, closing=0.5",
            "expected": "Tidak crash/division-by-zero; fallback memakai seluruh hari + batas aman 1.0 -> KRITIS",
            "actual": f"len_fallback={len(filtered_e4)}, SS={r_e4['safety_stock']}, ROP={r_e4['reorder_point']}, status={r_e4['status']}",
            "passed": ok_e4,
        }
    )

    # E5: Riwayat kosong / sangat pendek (< 3 hari — outlet baru mulai)
    r_e5_empty = evaluate_ingredient_rop("ING-ESKRIM", closing_stock=1.0, history=[])
    r_e5_one = evaluate_ingredient_rop(
        "ING-ESKRIM",
        closing_stock=1.0,
        history=[{"date": "2026-11-27", "usage": 0.4, "is_stockout_day": False}],
    )
    r_e5_single_raw = calculate_rop([12.0], lead_time_days=1, method="normal_z")
    ok_e5 = (
        r_e5_empty["demand_source"] == "reference_fallback"
        and r_e5_one["demand_source"] == "reference_fallback"
        and r_e5_empty["avg_daily_demand"] == 2.0
        and r_e5_empty["safety_stock"] == 1.0
        and r_e5_empty["reorder_point"] == 3.0
        and r_e5_single_raw["safety_stock"] == 0.0
    )
    results.append(
        {
            "id": "E5",
            "scenario": "Riwayat kosong / 1 hari (< 3 hari minimum — outlet baru)",
            "input": "ING-ESKRIM history=[] & len=1, closing=1.0; plus raw n=1 normal_z",
            "expected": "Fallback referensi Kak Dida (avg=2.0, SS=1.0, ROP=3.0); n=1 tidak crash stdev",
            "actual": f"source={r_e5_empty['demand_source']}, ROP={r_e5_empty['reorder_point']}, raw_n1_SS={r_e5_single_raw['safety_stock']}",
            "passed": ok_e5,
        }
    )

    # E6: Lead time ekstrem: LT=0 (instant) dan LT=14 (gangguan supplier 2 minggu)
    base_u = [20.0, 22.0, 25.0, 28.0, 30.0]
    r_e6_lt0 = calculate_rop(base_u, lead_time_days=0, method="empirical_percentile")
    r_e6_lt14 = calculate_rop(base_u, lead_time_days=14, method="empirical_percentile")
    ok_e6 = (
        r_e6_lt0["safety_stock"] == 0.0
        and r_e6_lt0["reorder_point"] == 0.0
        and r_e6_lt14["reorder_point"] > r_e6_lt14["avg_daily_demand"] * 14
    )
    results.append(
        {
            "id": "E6",
            "scenario": "Lead time ekstrem (`LT=0` hari vs `LT=14` hari)",
            "input": "usage=[20,22,25,28,30], LT=0 & LT=14",
            "expected": "LT=0 -> SS=0 & ROP=0; LT=14 -> ROP > 14*avg (350.0) + SS skala sqrt(14)",
            "actual": f"LT0_ROP={r_e6_lt0['reorder_point']}; LT14_SS={r_e6_lt14['safety_stock']}, LT14_ROP={r_e6_lt14['reorder_point']}",
            "passed": ok_e6,
        }
    )

    # E7: Stok closing = 0 (habis total)
    r_e7 = evaluate_ingredient_rop("ING-POWDER", closing_stock=0.0, history=[])
    ok_e7 = (
        r_e7["status"] == "KRITIS"
        and r_e7["needs_reorder"] is True
        and r_e7["recommended_order_qty"] == round(r_e7["reorder_point"] + r_e7["avg_daily_demand"], 4)
    )
    results.append(
        {
            "id": "E7",
            "scenario": "Stok closing = 0 (habis total di outlet)",
            "input": "ING-POWDER closing=0.0 kg",
            "expected": "status=KRITIS, needs_reorder=True, recommended_order = ROP + avg_daily",
            "actual": f"status={r_e7['status']}, needs_reorder={r_e7['needs_reorder']}, order={r_e7['recommended_order_qty']} kg",
            "passed": ok_e7,
        }
    )

    # E8: Boundary exact tepat di batas SS, tepat di batas ROP, dan tepat di atas ROP
    # ING-ESKRIM fallback: avg=2.0, LT=1, SS=1.0, ROP=3.0
    b_at_ss = evaluate_ingredient_rop("ING-ESKRIM", closing_stock=1.0, history=[])
    b_at_rop = evaluate_ingredient_rop("ING-ESKRIM", closing_stock=3.0, history=[])
    b_above_rop = evaluate_ingredient_rop("ING-ESKRIM", closing_stock=3.01, history=[])
    ok_e8 = (
        b_at_ss["status"] == "KRITIS"
        and b_at_ss["needs_reorder"] is True
        and b_at_rop["status"] == "PERLU_PESAN"
        and b_at_rop["needs_reorder"] is True
        and b_above_rop["status"] == "AMAN"
        and b_above_rop["needs_reorder"] is False
        and b_above_rop["recommended_order_qty"] == 0.0
    )
    results.append(
        {
            "id": "E8",
            "scenario": "Uji batas persis (`closing == SS`, `closing == ROP`, `closing == ROP + 0.01`)",
            "input": "ING-ESKRIM (SS=1.0, ROP=3.0): closing=1.0, 3.0, 3.01",
            "expected": "1.0 -> KRITIS; 3.0 -> PERLU_PESAN; 3.01 -> AMAN (order=0)",
            "actual": f"1.0={b_at_ss['status']}, 3.0={b_at_rop['status']}, 3.01={b_above_rop['status']} (order={b_above_rop['recommended_order_qty']})",
            "passed": ok_e8,
        }
    )

    # E9: ML Service mati/timeout -> fallback otomatis ke rata-rata bergerak 7 hari
    hist_10d = [
        {"date": f"2026-11-{i:02d}", "usage": float(20 + i), "is_stockout_day": False}
        for i in range(1, 11)
    ]
    r_e9_ml = evaluate_ingredient_rop(
        "ING-SUSU", closing_stock=30.0, history=hist_10d, predicted_daily_demand=42.0, predicted_std_daily=5.0, method="normal_z"
    )
    r_e9_fb = evaluate_ingredient_rop(
        "ING-SUSU", closing_stock=30.0, history=hist_10d, predicted_daily_demand=None, method="moving_average_fallback", moving_average_window=7
    )
    ma_check = moving_average_forecast([h["usage"] for h in hist_10d], window=7)
    ok_e9 = (
        r_e9_ml["demand_source"] == "ml_prediction"
        and r_e9_ml["fallback_used"] is False
        and r_e9_fb["demand_source"] == "moving_average_fallback"
        and r_e9_fb["fallback_used"] is True
        and r_e9_fb["avg_daily_demand"] == ma_check["avg_daily_demand"]
    )
    results.append(
        {
            "id": "E9",
            "scenario": "ML Service mati/timeout (`predicted_daily_demand=None`) vs aktif",
            "input": "10 hari riwayat ING-SUSU (21..30 L); ML=42 L vs ML=None",
            "expected": "ML aktif -> ml_prediction (42.0); ML mati -> moving_average_fallback (avg 7 hari = 27.0)",
            "actual": f"ml={r_e9_ml['demand_source']}({r_e9_ml['avg_daily_demand']}), fb={r_e9_fb['demand_source']}({r_e9_fb['avg_daily_demand']})",
            "passed": ok_e9,
        }
    )

    # E10: Input tidak valid (negatif, kosong, NaN, Inf, service_level invalid)
    invalid_calls = [
        lambda: calculate_rop([], lead_time_days=1),
        lambda: calculate_rop([-1.0, 5.0], lead_time_days=1),
        lambda: calculate_rop([float("nan"), 5.0], lead_time_days=1),
        lambda: calculate_rop([float("inf"), 5.0], lead_time_days=1),
        lambda: calculate_rop([5.0, 6.0], lead_time_days=-1),
        lambda: calculate_rop([5.0, 6.0], lead_time_days=1, service_level=1.0),
        lambda: calculate_rop([5.0, 6.0], lead_time_days=1, service_level=0.0),
        lambda: estimate_expected_stock(-5.0, 10.0),
        lambda: estimate_usage_from_sales([{"date": "2026-11-01", "menu_id": "M1", "qty": -3}], []),
    ]
    rejected_count = 0
    for fn in invalid_calls:
        try:
            fn()
        except ValueError:
            rejected_count += 1
    ok_e10 = rejected_count == len(invalid_calls)
    results.append(
        {
            "id": "E10",
            "scenario": "Input tidak valid (kosong, negatif, NaN, Inf, LT<0, SL di luar 0..1)",
            "input": f"{len(invalid_calls)} variasi input invalid",
            "expected": f"Seluruh {len(invalid_calls)} kasus ditolak dengan ValueError",
            "actual": f"{rejected_count}/{len(invalid_calls)} ditolak ValueError",
            "passed": ok_e10,
        }
    )

    assert all(r["passed"] for r in results), "Ada skenario ekstrem yang gagal!"
    return results


def render_report(
    max_usage_err: float,
    checked_cells: int,
    sample_usage_rows: list[dict[str, Any]],
    variance_rows: list[dict[str, Any]],
    emp_rows: list[dict[str, Any]],
    ma7_rows: list[dict[str, Any]],
    extreme_rows: list[dict[str, Any]],
) -> str:
    lines: list[str] = [
        "# Laporan Validasi Rumus ROP, Perkiraan Pemakaian, & Uji Skenario Ekstrem",
        "",
        "**Proyek:** Moolagi Susu (Tim A26-CS226)  ",
        "**Penanggung Jawab:** Nabil (Data Science)  ",
        "**Modul yang Divalidasi:** `ds/rop.py`  ",
        "**Acuan Parameter:** Master 17 bahan aktif hasil meet Kak Dida (27 Nov 2026) & pemisahan item sheet Kak Fahmi (30 Nov 2026)  ",
        "**Acuan Dataset:** `ds/data/sales_penjualan_dummy.csv`, `ds/data/recipes_master.csv`, `ds/data/daily_ingredient_usage_dummy.csv` (261 hari kerja, 1 tahun penuh)",
        "",
        "---",
        "",
        "## Ringkasan Eksekutif Validasi",
        "",
        "| Aspek Pengujian | Cakupan | Toleransi | Hasil |",
        "|---|---|---|---|",
        f"| 1. Perkiraan Pemakaian (`penjualan x takaran`) | {checked_cells:,} sel (261 hari x 17 bahan) + rincian manual 7 bahan kritis | <= 0.0001 | **LULUS** (max error = `{max_usage_err:.6f}`) |",
        f"| 2. Perkiraan Stok Akhir & Variance | {len(variance_rows)} bahan kritis (normal, susut, surplus) | <= 0.0001 | **LULUS** (100% cocok manual) |",
        f"| 3. Rumus SS & ROP (`empirical_percentile` + batas aman Kak Dida) | {len(emp_rows)} bahan kritis (data 1 tahun, filter stockout Es Krim) | <= 0.0001 | **LULUS** (100% cocok manual) |",
        f"| 4. Rumus SS & ROP Fallback Rata-Rata Bergerak 7 Hari (`moving_average_fallback`) | {len(ma7_rows)} bahan kritis (7 hari normal terakhir) | <= 0.0001 | **LULUS** (100% cocok manual) |",
        f"| 5. Uji Skenario Ekstrem (Acuan Bagian F) | {len(extreme_rows)} skenario batas & error | Exact match | **LULUS** ({sum(r['passed'] for r in extreme_rows)}/{len(extreme_rows)}) |",
        "",
        "---",
        "",
        "## 1. Validasi Perkiraan Pemakaian (`penjualan x takaran`)",
        "",
        "**Rumus:**",
        r"$$\text{Pemakaian}_{i,t} = \sum_{m \in \text{Menu}} \left(\text{qty\_terjual}_{m,t} \times \text{takaran}_{m,i}\right)$$",
        "",
        f"Verifikasi silang pada seluruh **{checked_cells:,} sel** (`261` hari x `17` bahan) terhadap `ds/data/daily_ingredient_usage_dummy.csv` menghasilkan selisih maksimum **`{max_usage_err:.6f}`**.",
        "",
        "### Rincian Validasi Manual Tanggal Sampel (`2025-12-01`) — Bahan Kritis",
        "",
        "| Bahan Baku | ID | Satuan | SKU Terlibat | Hitungan Manual | Output `rop.py` | Selisih | Status |",
        "|---|---|---|---:|---:|---:|---:|---|",
    ]

    for r in sample_usage_rows:
        lines.append(
            f"| {r['ingredient_name']} | `{r['ingredient_id']}` | {r['unit']} | {r['skus']} | "
            f"{r['manual_usage']:.4f} | {r['module_usage']:.4f} | {r['diff']:.6f} | **COCOK** |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 2. Validasi Perkiraan Stok Akhir & Selisih (`variance`)",
            "",
            "**Rumus:**",
            r"$$\text{expected\_stock} = \max\left(0,\; \text{stok\_sebelumnya} + \text{restock} - \text{pemakaian}\right)$$",
            r"$$\text{variance} = \text{stok\_fisik\_closing} - \text{expected\_stock}$$",
            "",
            "| ID Bahan | Satuan | Stok Awal | Restock | Pemakaian | Expected (Manual) | Expected (`rop.py`) | Fisik | Variance (Manual) | Variance (`rop.py`) | Catatan Status |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
        ]
    )

    for r in variance_rows:
        lines.append(
            f"| `{r['ingredient_id']}` | {r['unit']} | {r['prev_stock']:.2f} | {r['restock']:.2f} | "
            f"{r['usage']:.4f} | {r['manual_expected']:.4f} | {r['module_expected']:.4f} | {r['actual']:.2f} | "
            f"{r['manual_variance']:+.4f} | {r['module_variance']:+.4f} | {r['status_note']} |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 3. Validasi Safety Stock (SS) & Reorder Point (ROP) vs Hitungan Manual",
            "",
            "**Rumus Final (`ds/rop.py` dengan Lead Time & Batas Aman Kak Dida):**",
            "- **Metode Utama (`empirical_percentile`, SL 95%):**",
            r"  $$SS_{\text{stat}} = \max(0, P_{95} - \bar{d}) \times \sqrt{L}$$",
            "- **Metode Parametrik / Fallback (`normal_z` & `moving_average_fallback`, SL 95%, $Z = 1.6449$):**",
            r"  $$SS_{\text{stat}} = Z_{0.95} \times s_d \times \sqrt{L}$$",
            "- **Penerapan Batas Aman Kak Dida & ROP Final:**",
            r"  $$SS_{\text{final}} = \max\left(SS_{\text{batas\_aman}}, SS_{\text{stat}}\right), \qquad ROP = (\bar{d} \times L) + SS_{\text{final}}$$",
            "- **Catatan Filter Stockout:** Khusus bahan dependen Es Krim (`ING-ESKRIM`, `ING-LID-DOME`, `ING-SEDOTAN-SENDOK`), 43 hari stockout disaring (`n = 218` hari normal) agar angka 0 saat kehabisan tidak menekan estimasi permintaan.",
            "",
            "### 3.1 Validasi Manual — Metode `empirical_percentile` (Data 1 Tahun + Batas Aman Kak Dida)",
            "",
            "| ID Bahan | Satuan | LT (hari) | n Hari | Avg/hari (Manual) | P95 (Manual) | SS Stat | Batas Aman Kak Dida | SS Final (Manual) | ROP (Manual) | ROP (`rop.py`) | Selisih | Status (Stok Awal) |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
        ]
    )

    for r in emp_rows:
        floor_tag = " *(batas aman)*" if r["floor_applied"] else ""
        lines.append(
            f"| `{r['ingredient_id']}` | {r['unit']} | {r['lt']} | {r['n_days']} | "
            f"{r['manual_avg']:.4f} | {r['manual_p95']:.4f} | {r['manual_stat_ss']:.4f} | {r['min_ss']:.2f} | "
            f"{r['manual_ss']:.4f}{floor_tag} | {r['manual_rop']:.4f} | {r['module_rop']:.4f} | "
            f"{r['diff']:.6f} | **{r['status']}** (stok={r['closing']:g}) |"
        )

    lines.extend(
        [
            "",
            "### 3.2 Validasi Manual — Fallback Rata-Rata Bergerak 7 Hari (`moving_average_fallback`)",
            "",
            "Digunakan otomatis ketika ML Service tidak aktif/timeout (`predicted_daily_demand = None`), memakai 7 hari normal terakhir dari dataset 1 tahun.",
            "",
            "| ID Bahan | Satuan | LT | Avg 7d (Manual) | Std 7d (Manual) | SS Stat | Batas Aman | SS Final | ROP (Manual) | ROP (`rop.py`) | Selisih | Saran Order (Stok Awal) |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )

    for r in ma7_rows:
        lines.append(
            f"| `{r['ingredient_id']}` | {r['unit']} | {r['lt']} | "
            f"{r['manual_avg7']:.4f} | {r['manual_std7']:.4f} | {r['manual_stat_ss']:.4f} | {r['min_ss']:.2f} | "
            f"{r['manual_ss']:.4f} | {r['manual_rop']:.4f} | {r['module_rop']:.4f} | "
            f"{r['diff']:.6f} | {r['recommended_order']:.4f} ({r['status']}) |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 4. Hasil Uji Skenario Ekstrem (Acuan Uji Bagian F)",
            "",
            "Tabel berikut dapat langsung digunakan sebagai **test oracle / acuan verifikasi Bagian F (Pengujian Fungsional & Keandalan)**.",
            "",
            "| ID Uji | Skenario Ekstrem | Input Uji | Ekspektasi | Hasil Aktual (`rop.py`) | Status |",
            "|---|---|---|---|---|---|",
        ]
    )

    for r in extreme_rows:
        status_str = "**LULUS**" if r["passed"] else "**GAGAL**"
        lines.append(
            f"| `{r['id']}` | {r['scenario']} | {r['input']} | {r['expected']} | {r['actual']} | {status_str} |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 5. Cara Menjalankan Ulang Validasi",
            "",
            "```bash",
            "# Jalankan validasi manual & generate ulang laporan ini",
            "python3 ds/validate_rop.py",
            "",
            "# Jalankan seluruh unit test modul DS",
            "python3 -m unittest discover -s ds -p \"test_*.py\" -v",
            "```",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    sales_rows = load_sales_csv(DATA_DIR / "sales_penjualan_dummy.csv")
    recipe_rows = load_recipes_csv(DATA_DIR / "recipes_master.csv")
    dates, csv_series = _load_daily_usage_csv(DATA_DIR / "daily_ingredient_usage_dummy.csv")
    so_by_date = _extract_stockout_by_date(sales_rows)

    max_err, checked_cells, sample_usage_rows = validate_usage_estimation(
        sales_rows, recipe_rows, dates, csv_series
    )
    variance_rows = validate_expected_stock_and_variance(sample_usage_rows)
    emp_rows, ma7_rows = validate_rop_manual_critical(dates, csv_series, so_by_date)
    extreme_rows = validate_extreme_scenarios()

    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    report = render_report(
        max_usage_err=max_err,
        checked_cells=checked_cells,
        sample_usage_rows=sample_usage_rows,
        variance_rows=variance_rows,
        emp_rows=emp_rows,
        ma7_rows=ma7_rows,
        extreme_rows=extreme_rows,
    )
    REPORT_PATH.write_text(report, encoding="utf-8")

    print(f"[OK] Validasi pemakaian: {checked_cells} sel cocok (max error = {max_err:.6f})")
    print(f"[OK] Validasi perkiraan stok & variance: {len(variance_rows)}/{len(variance_rows)} cocok manual")
    print(f"[OK] Validasi ROP empirical 1 tahun: {len(emp_rows)}/{len(emp_rows)} bahan kritis cocok manual")
    print(f"[OK] Validasi ROP MA-7 fallback: {len(ma7_rows)}/{len(ma7_rows)} bahan kritis cocok manual")
    print(f"[OK] Uji skenario ekstrem: {sum(r['passed'] for r in extreme_rows)}/{len(extreme_rows)} lulus")
    print(f"[OK] Laporan tersimpan di: {REPORT_PATH}")


if __name__ == "__main__":
    main()
