"""Generator JSON agregat metrik dasbor web Moolagi Susu (siap integrasi Backend/FE).

Menghasilkan payload JSON yang kompatibel dengan skema `DashboardResponse` & `RopAlertsResponse`
pada `backend/app/schemas/analytics.py` dan `frontend/src/types/api.ts`, ditambah `sales_trend`,
`critical_ingredients`, dan `eda_highlights`.

- Output publik (dari dataset simulasi 1 tahun): `ds/data/dashboard_metrics_dummy.json`
- Output privat opsional (jika `ds/data/actual/` ada): `ds/data/actual/dashboard_metrics_actual.json`
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from rop_calculator import (
    ICE_CREAM_DEPENDENT_INGREDIENTS,
    calculate_rop_from_history,
)
from wrangle_data import DATA_LABEL_ASSUMPTION, DATA_LABEL_CONFIRMED, parse_bool

CRITICAL_INGREDIENT_IDS: frozenset[str] = frozenset(
    {
        "ING-ESKRIM",
        "ING-SUSU",
        "ING-POWDER",
        "ING-CRUMBLE-CNC",
        "ING-CRUMBLE-MATCHA",
        "ING-ESBATU",
    }
)


def _load_ingredients(path: Path) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    with path.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            is_assumption = parse_bool(row["is_assumption"])
            ing_id = row["ingredient_id"].strip()
            items.append(
                {
                    "ingredient_id": ing_id,
                    "ingredient_name": row["ingredient_name"].strip(),
                    "unit": row["unit"].strip(),
                    "lead_time_days": int(row["lead_time_days"]),
                    "initial_stock": float(row["initial_stock"]),
                    "is_critical": ing_id in CRITICAL_INGREDIENT_IDS,
                    "is_assumption": is_assumption,
                    "data_label": DATA_LABEL_ASSUMPTION if is_assumption else DATA_LABEL_CONFIRMED,
                }
            )
    return items


def _load_sales_daily(path: Path) -> list[dict[str, Any]]:
    by_date: dict[str, dict[str, Any]] = {}
    with path.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            d = row["tanggal"].strip()
            if d not in by_date:
                by_date[d] = {
                    "date": d,
                    "total_qty": 0,
                    "moo_basic": 0,
                    "moo_special": 0,
                    "moo_float": 0,
                    "add_on": 0,
                    "is_stockout_day": False,
                    "musim": row.get("musim", "").strip() or None,
                    "periode_akademik": row.get("periode_akademik", "").strip() or None,
                    "is_campus_break": parse_bool(row["is_campus_break"]) if "is_campus_break" in row else False,
                    "is_holiday": parse_bool(row["is_holiday"]) if "is_holiday" in row else False,
                }
            qty = int(float(row["qty"]))
            kat = row["kategori"].strip()
            rec = by_date[d]
            rec["total_qty"] += qty
            if kat == "Moo Basic":
                rec["moo_basic"] += qty
            elif kat == "Moo Special":
                rec["moo_special"] += qty
            elif kat == "Moo Float":
                rec["moo_float"] += qty
            elif kat == "Add-on":
                rec["add_on"] += qty

            if parse_bool(row["is_stockout_day"]):
                rec["is_stockout_day"] = True

    return [by_date[d] for d in sorted(by_date.keys())]


def _load_usage_pivot(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            rows.append(dict(row))
    rows.sort(key=lambda r: r["tanggal"])
    return rows


def _reconstruct_closing_series(
    usages: list[float],
    latest_closing: float,
    reorder_point: float,
    avg_daily: float,
) -> list[float]:
    """Rekonstruksi stok penutup historis yang berakhir tepat di `latest_closing`."""
    if not usages:
        return []
    n = len(usages)
    closing = [0.0] * n
    closing[-1] = round(max(0.0, latest_closing), 2)
    cap = max(reorder_point + (2.0 * avg_daily), latest_closing + avg_daily, 1.0)
    for idx in range(n - 2, -1, -1):
        candidate = closing[idx + 1] + usages[idx + 1]
        if candidate > cap:
            # Simulasikan adanya restock pada hari idx+1 agar stok historis tetap realistis
            candidate = max(reorder_point * 0.6, closing[idx + 1])
        closing[idx] = round(max(0.0, candidate), 2)
    return closing


def _compute_eda_highlights(sales_daily: list[dict[str, Any]]) -> dict[str, Any]:
    if not sales_daily:
        return {}
    total_days = len(sales_daily)
    stockout_days = sum(1 for d in sales_daily if d["is_stockout_day"])
    avg_all = round(sum(d["total_qty"] for d in sales_daily) / total_days, 2)

    active = [d for d in sales_daily if not d["is_campus_break"] and not d["is_holiday"]]
    mon_wed = [d["total_qty"] for d in active if date.fromisoformat(d["date"]).weekday() <= 2]
    thu_fri = [d["total_qty"] for d in active if date.fromisoformat(d["date"]).weekday() >= 3]
    exam = [d["total_qty"] for d in sales_daily if d.get("periode_akademik") == "ujian_ipb"]
    regular = [d["total_qty"] for d in sales_daily if d.get("periode_akademik") == "kuliah_aktif"]

    exam_lift = None
    if exam and regular:
        exam_mean = sum(exam) / len(exam)
        reg_mean = sum(regular) / len(regular)
        if reg_mean > 0:
            exam_lift = round(((exam_mean / reg_mean) - 1.0) * 100.0, 1)

    return {
        "date_from": sales_daily[0]["date"],
        "date_to": sales_daily[-1]["date"],
        "operational_days": total_days,
        "stockout_days_total": stockout_days,
        "avg_daily_sales_qty": avg_all,
        "avg_senin_rabu_qty": round(sum(mon_wed) / len(mon_wed), 2) if mon_wed else None,
        "avg_kamis_jumat_qty": round(sum(thu_fri) / len(thu_fri), 2) if thu_fri else None,
        "exam_vs_active_lift_pct": exam_lift,
    }


def build_dashboard_payload(
    sales_path: Path,
    usage_path: Path,
    ingredients_path: Path,
    trend_days: int = 30,
    service_level: float = 0.95,
    data_notes: str | None = None,
) -> dict[str, Any]:
    """Bangun payload JSON dasbor lengkap dari file penjualan, pemakaian bahan, dan master."""
    ingredients = _load_ingredients(ingredients_path)
    sales_daily = _load_sales_daily(sales_path)
    usage_rows = _load_usage_pivot(usage_path)

    stockout_date_set = {d["date"] for d in sales_daily if d["is_stockout_day"]}
    usage_by_date = {r["tanggal"]: r for r in usage_rows}
    all_dates = [d["date"] for d in sales_daily if d["date"] in usage_by_date]
    window_dates = all_dates[-trend_days:] if trend_days > 0 else all_dates

    rop_alerts: list[dict[str, Any]] = []
    stock_vs_rop: list[dict[str, Any]] = []
    usage_trend_points: list[dict[str, Any]] = []

    for ing in ingredients:
        ing_id = ing["ingredient_id"]
        name = ing["ingredient_name"]
        lt = ing["lead_time_days"]
        closing = round(ing["initial_stock"], 2)

        history = []
        full_series = []
        stockout_count_ing = 0
        for d in all_dates:
            val = float(usage_by_date[d][name])
            is_so_ing = (d in stockout_date_set) and (ing_id in ICE_CREAM_DEPENDENT_INGREDIENTS)
            if is_so_ing:
                stockout_count_ing += 1
            full_series.append(val)
            history.append({"usage": val, "is_stockout_day": is_so_ing})

        rop_res = calculate_rop_from_history(
            history,
            lead_time_days=lt,
            service_level=service_level,
            method="empirical_percentile",
            exclude_stockout=True,
        )
        avg_daily = round(rop_res["avg_daily_demand"], 2)
        ss = round(rop_res["safety_stock"], 2)
        rop = round(rop_res["reorder_point"], 2)

        needs_reorder = closing <= rop
        if closing <= ss:
            status = "KRITIS"
        elif closing <= rop:
            status = "PERLU_PESAN"
        else:
            status = "AMAN"

        target_stock = rop + avg_daily
        rec_order = round(max(0.0, target_stock - closing), 2) if needs_reorder else 0.0

        rop_alerts.append(
            {
                "ingredient_id": ing_id,
                "ingredient_name": name,
                "unit": ing["unit"],
                "lead_time_days": lt,
                "is_critical": ing["is_critical"],
                "closing_stock": closing,
                "avg_daily_demand": avg_daily,
                "safety_stock": ss,
                "reorder_point": rop,
                "recommended_order_qty": rec_order,
                "needs_reorder": needs_reorder,
                "status": status,
                "method_used": rop_res["method_used"],
                "formula_explanation": rop_res["formula_explanation"],
                "is_assumption": ing["is_assumption"],
                "data_label": ing["data_label"],
                "stockout_days_count": stockout_count_ing,
            }
        )

        stock_vs_rop.append(
            {
                "ingredient_id": ing_id,
                "ingredient_name": name,
                "unit": ing["unit"],
                "closing_stock": closing,
                "safety_stock": ss,
                "reorder_point": rop,
                "status": status,
                "_is_critical": ing["is_critical"],
            }
        )

        win_usages = [round(float(usage_by_date[d][name]), 4) for d in window_dates]
        win_closing = _reconstruct_closing_series(win_usages, closing, rop, avg_daily)
        for d, est_u, cl_u in zip(window_dates, win_usages, win_closing):
            is_so_point = (d in stockout_date_set) and (ing_id in ICE_CREAM_DEPENDENT_INGREDIENTS)
            usage_trend_points.append(
                {
                    "date": d,
                    "ingredient_id": ing_id,
                    "ingredient_name": name,
                    "unit": ing["unit"],
                    "closing_stock": cl_u,
                    "estimated_usage": round(est_u, 2),
                    "is_stockout_day": is_so_point,
                }
            )

    priority_rank = {"KRITIS": 0, "PERLU_PESAN": 1, "AMAN": 2}
    rop_alerts.sort(
        key=lambda r: (priority_rank[r["status"]], not r["is_critical"], r["ingredient_name"])
    )
    stock_vs_rop.sort(
        key=lambda r: (priority_rank[r["status"]], not r["_is_critical"], r["ingredient_name"])
    )
    for item in stock_vs_rop:
        item.pop("_is_critical", None)

    usage_trend_points.sort(key=lambda p: (p["date"], p["ingredient_id"]))

    total_ing = len(rop_alerts)
    critical_count = sum(1 for r in rop_alerts if r["status"] == "KRITIS")
    reorder_count = sum(1 for r in rop_alerts if r["status"] == "PERLU_PESAN")
    needs_reorder_count = sum(1 for r in rop_alerts if r["needs_reorder"])
    safe_count = sum(1 for r in rop_alerts if r["status"] == "AMAN")
    safe_pct = round((safe_count / total_ing) * 100.0, 1) if total_ing else 0.0
    stockout_events_recent = sum(1 for p in usage_trend_points if p["is_stockout_day"])

    critical_ingredients = [
        r for r in rop_alerts if r["is_critical"] or r["needs_reorder"]
    ]

    sales_trend = [
        {
            "date": d["date"],
            "total_qty": d["total_qty"],
            "moo_basic": d["moo_basic"],
            "moo_special": d["moo_special"],
            "moo_float": d["moo_float"],
            "add_on": d["add_on"],
            "is_stockout_day": d["is_stockout_day"],
            **({"musim": d["musim"]} if d["musim"] else {}),
            **({"periode_akademik": d["periode_akademik"]} if d["periode_akademik"] else {}),
        }
        for d in sales_daily
        if d["date"] in set(window_dates)
    ]

    notes = data_notes or (
        "Agregat dasbor dihitung menggunakan ds/rop_calculator.py (metode empirical_percentile, "
        "Service Level 95%) dengan menyaring hari stockout pada bahan bergantung es krim "
        "(ING-ESKRIM, ING-LID-DOME, ING-SEDOTAN-SENDOK)."
    )

    return {
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "kpi": {
            "total_ingredients": total_ing,
            "critical_count": critical_count,
            "needs_reorder_count": needs_reorder_count,
            "safe_count": safe_count,
            "safe_percentage": safe_pct,
            "stockout_events_recent": stockout_events_recent,
        },
        "stock_vs_rop": stock_vs_rop,
        "usage_trend": usage_trend_points,
        "data_notes": notes,
        "sales_trend": sales_trend,
        "critical_ingredients": critical_ingredients,
        "rop_alerts_summary": {
            "total_ingredients": total_ing,
            "critical_count": critical_count,
            "reorder_count": reorder_count,
            "safe_count": safe_count,
            "ml_service_used": False,
        },
        "eda_highlights": _compute_eda_highlights(sales_daily),
    }


def main() -> None:
    ds_dir = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description="Generate JSON agregat dasbor web Moolagi Susu.")
    parser.add_argument("--trend-days", type=int, default=30, help="Jumlah hari tren terbaru (default: 30).")
    parser.add_argument(
        "--include-actual",
        action="store_true",
        help="Juga perbarui JSON privat jika dataset bersih di data/actual tersedia.",
    )
    args = parser.parse_args()

    ing_path = ds_dir / "data" / "ingredients_master.csv"

    dummy_payload = build_dashboard_payload(
        sales_path=ds_dir / "data" / "sales_penjualan_dummy.csv",
        usage_path=ds_dir / "data" / "daily_ingredient_usage_dummy.csv",
        ingredients_path=ing_path,
        trend_days=args.trend_days,
        data_notes=(
            "Dataset simulasi 1 tahun (261 hari operasional Senin-Jumat, 2025-12-01 s.d. 2026-11-30). "
            "ROP dihitung dengan empirical_percentile (SL 95%) dan menyaring 43 hari stockout Es Krim. "
            "closing_stock bersumber dari initial_stock master, bukan log stok closing aktual; "
            "seri stok tren direkonstruksi untuk visualisasi."
        ),
    )
    dummy_out = ds_dir / "data" / "dashboard_metrics_dummy.json"
    dummy_out.write_text(json.dumps(dummy_payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Dashboard JSON publik ditulis -> {dummy_out}")

    actual_sales = ds_dir / "data" / "actual" / "sales_penjualan_clean.csv"
    actual_usage = ds_dir / "data" / "actual" / "daily_ingredient_usage_clean.csv"
    if args.include_actual and actual_sales.exists() and actual_usage.exists():
        actual_payload = build_dashboard_payload(
            sales_path=actual_sales,
            usage_path=actual_usage,
            ingredients_path=ing_path,
            trend_days=args.trend_days,
            data_notes=(
                "Dataset bersih aktual/anonim (22 hari, 2026-11-01 s.d. 2026-11-22, privat di ds/data/actual/). "
                "ROP dihitung dengan empirical_percentile (SL 95%) dan menyaring hari stockout 2026-11-18. "
                "closing_stock bersumber dari initial_stock master, bukan log stok closing aktual; "
                "seri stok tren direkonstruksi untuk visualisasi."
            ),
        )
        actual_out = ds_dir / "data" / "actual" / "dashboard_metrics_actual.json"
        actual_out.write_text(json.dumps(actual_payload, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Dashboard JSON privat ditulis -> {actual_out}")


if __name__ == "__main__":
    main()
