from __future__ import annotations

import math
import statistics
from datetime import date, timedelta
from typing import Any

import httpx

from app.core.config import get_settings

# Referensi pemakaian harian & batas aman awal berdasarkan wawancara Kak Dida (27 Nov 2026)
# Dipakai sebagai fallback bila riwayat historis di DB belum cukup panjang (< 3 hari)
INGREDIENT_DEMAND_DEFAULTS: dict[str, dict[str, float]] = {
    "ING-ESKRIM": {"avg_daily": 2.0, "std_daily": 0.5, "min_safety": 1.0},
    "ING-SUSU": {"avg_daily": 45.0, "std_daily": 6.0, "min_safety": 10.0},
    "ING-POWDER": {"avg_daily": 1.0, "std_daily": 0.3, "min_safety": 2.0},
    "ING-CRUMBLE-CNC": {"avg_daily": 0.6, "std_daily": 0.2, "min_safety": 1.0},
    "ING-CRUMBLE-MATCHA": {"avg_daily": 0.6, "std_daily": 0.2, "min_safety": 1.0},
    "ING-CRUMBLE-RV": {"avg_daily": 0.3, "std_daily": 0.1, "min_safety": 1.0},
    "ING-CRUMBLE-TIRA": {"avg_daily": 0.3, "std_daily": 0.1, "min_safety": 1.0},
    "ING-ESBATU": {"avg_daily": 2.0, "std_daily": 0.4, "min_safety": 1.0},
    "ING-SKM": {"avg_daily": 2.0, "std_daily": 0.5, "min_safety": 4.0},
    "ING-CHEESE": {"avg_daily": 1.0, "std_daily": 0.3, "min_safety": 2.0},
    "ING-CUP-14": {"avg_daily": 2.0, "std_daily": 0.5, "min_safety": 5.0},
    "ING-CUP-22": {"avg_daily": 2.0, "std_daily": 0.5, "min_safety": 5.0},
    "ING-LID-DOME": {"avg_daily": 1.0, "std_daily": 0.3, "min_safety": 5.0},
    "ING-SEDOTAN-BIASA": {"avg_daily": 0.3, "std_daily": 0.1, "min_safety": 0.5},
    "ING-SEDOTAN-SENDOK": {"avg_daily": 0.3, "std_daily": 0.1, "min_safety": 0.5},
    "ING-PLASTIK": {"avg_daily": 1.0, "std_daily": 0.25, "min_safety": 2.0},
    "ING-SEALER": {"avg_daily": 0.1, "std_daily": 0.05, "min_safety": 0.0},
}


def _call_ml_service(
    ingredient_id: str,
    history_payload: list[dict[str, Any]],
    horizon_days: int = 7,
) -> tuple[float, float] | None:
    """Memanggil ML Service (POST /predict) secara server-to-server. Return None bila gagal."""
    settings = get_settings()
    base_url = settings.ml_service_url.strip().rstrip("/")
    if not base_url or not history_payload:
        return None
    try:
        with httpx.Client(timeout=4.0) as client:
            resp = client.post(
                f"{base_url}/predict",
                json={
                    "ingredient_id": ingredient_id,
                    "horizon_days": horizon_days,
                    "history": history_payload,
                },
            )
            if resp.status_code == 200:
                body = resp.json()
                return float(body["avg_daily_demand"]), float(body.get("std_daily_demand", 0.0))
    except Exception:
        return None
    return None


def _build_usage_history(
    ingredient_id: str,
    logs: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Menurunkan seri pemakaian harian dari log stok atau fallback default Moolagi."""
    # Urutkan kronologis (lama -> baru)
    ing_logs = sorted(
        [r for r in logs if r["ingredient_id"] == ingredient_id],
        key=lambda x: (x["log_date"], x["created_at"]),
    )
    series: list[dict[str, Any]] = []
    for idx in range(1, len(ing_logs)):
        prev = ing_logs[idx - 1]
        curr = ing_logs[idx]
        # Pemakaian ~ stok sebelumnya + restock - stok akhir sekarang (minimal 0)
        usage = max(0.0, float(prev["closing_stock"]) + float(curr.get("restock_qty", 0.0)) - float(curr["closing_stock"]))
        series.append(
            {
                "date": curr["log_date"].isoformat(),
                "usage": round(usage, 2),
                "is_event_day": False,
                "is_stockout_day": bool(curr.get("is_stockout_day", False)),
            }
        )

    if len(series) >= 3:
        return series[-14:]

    # Jika riwayat log masih pendek (< 3 hari), gunakan referensi rata-rata Moolagi
    defaults = INGREDIENT_DEMAND_DEFAULTS.get(
        ingredient_id, {"avg_daily": 2.0, "std_daily": 0.5, "min_safety": 1.0}
    )
    avg = defaults["avg_daily"]
    today = date.today()
    synthetic: list[dict[str, Any]] = []
    for offset in range(7, 0, -1):
        d = today - timedelta(days=offset)
        # Pola Senin-Rabu sedikit lebih ramai dari Kamis-Jumat (sesuai info Kak Fahmi)
        factor = 1.1 if d.weekday() in (0, 1, 2) else 0.9
        synthetic.append(
            {
                "date": d.isoformat(),
                "usage": round(avg * factor, 2),
                "is_event_day": False,
                "is_stockout_day": False,
            }
        )
    return synthetic


def compute_rop_for_ingredients(
    ingredients: list[dict[str, Any]],
    logs: list[dict[str, Any]],
    service_level_z: float = 1.65,  # ~95% service level
    use_ml_service: bool = True,
) -> tuple[list[dict[str, Any]], bool]:
    """Menghitung Safety Stock, ROP, dan status sinyal pemesanan seluruh bahan aktif."""
    results: list[dict[str, Any]] = []
    any_ml_used = False
    ml_available = use_ml_service

    for ing in ingredients:
        ing_id = ing["id"]
        lead_time = max(1, int(ing.get("lead_time_days", 1)))
        closing = float(ing["latest_closing_stock"]) if ing.get("latest_closing_stock") is not None else 0.0
        history_payload = _build_usage_history(ing_id, logs)

        ml_out = _call_ml_service(ing_id, history_payload) if ml_available else None
        if ml_out is not None:
            avg_daily, std_daily = ml_out
            method_used = "ml_prediction"
            any_ml_used = True
        else:
            # Jika panggilan pertama gagal (layanan ML mati/timeout), langsung fallback untuk sisa bahan
            ml_available = False
            normal_vals = [h["usage"] for h in history_payload if not h["is_stockout_day"]]
            vals = normal_vals if normal_vals else [h["usage"] for h in history_payload]
            avg_daily = sum(vals) / len(vals) if vals else 1.0
            std_daily = statistics.stdev(vals) if len(vals) > 1 else 0.0
            method_used = "moving_average_fallback"

        defaults = INGREDIENT_DEMAND_DEFAULTS.get(ing_id, {"min_safety": 1.0})
        min_safety = float(defaults.get("min_safety", 1.0))

        # Safety Stock = max(batas aman referensi, Z * std * sqrt(lead_time))
        stat_safety = service_level_z * std_daily * math.sqrt(lead_time)
        safety_stock = round(max(min_safety, stat_safety), 2)
        reorder_point = round((avg_daily * lead_time) + safety_stock, 2)

        needs_reorder = closing <= reorder_point
        if closing <= safety_stock:
            status_label = "KRITIS"
        elif closing <= reorder_point:
            status_label = "PERLU_PESAN"
        else:
            status_label = "AMAN"

        # Saran jumlah order untuk menutupi kebutuhan 2 hari ke depan + safety stock
        target_stock = reorder_point + avg_daily
        recommended_order = round(max(0.0, target_stock - closing), 2) if needs_reorder else 0.0

        method_text = "prediksi ML" if method_used == "ml_prediction" else "rata-rata bergerak 7 hari (cadangan)"
        explanation = (
            f"ROP = ({avg_daily:.2f} {ing['unit']}/hari x {lead_time} hari lead time) "
            f"+ Safety Stock {safety_stock:.2f} {ing['unit']} = {reorder_point:.2f} {ing['unit']} "
            f"[{method_text}]."
        )

        results.append(
            {
                "ingredient_id": ing_id,
                "ingredient_name": ing["name"],
                "unit": ing["unit"],
                "lead_time_days": lead_time,
                "is_critical": bool(ing.get("is_critical", False)),
                "closing_stock": round(closing, 2),
                "avg_daily_demand": round(avg_daily, 2),
                "safety_stock": safety_stock,
                "reorder_point": reorder_point,
                "recommended_order_qty": recommended_order,
                "needs_reorder": needs_reorder,
                "status": status_label,
                "method_used": method_used,
                "formula_explanation": explanation,
            }
        )

    # Urutkan: KRITIS -> PERLU_PESAN -> AMAN, lalu bahan kritis duluan
    priority_rank = {"KRITIS": 0, "PERLU_PESAN": 1, "AMAN": 2}
    results.sort(key=lambda r: (priority_rank[r["status"]], not r["is_critical"], r["ingredient_name"]))
    return results, any_ml_used
