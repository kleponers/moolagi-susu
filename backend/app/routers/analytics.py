from datetime import date, datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Query

from app.core.security import require_roles
from app.db.store import get_store
from app.schemas.analytics import (
    DailySummaryHistoryResponse,
    DailySummaryOut,
    DashboardKpi,
    DashboardResponse,
    RopAlertItem,
    RopAlertsResponse,
    RopAlertsSummary,
    StockVarianceItem,
    StockVarianceResponse,
    StockVsRopPoint,
    UsageTrendPoint,
)
from app.services.rop_service import (
    INGREDIENT_DEMAND_DEFAULTS,
    compute_rop_for_ingredients,
)
from app.services.summary_service import generate_daily_summary

router = APIRouter(prefix="/api/v1", tags=["Analytics & ROP"])


@router.get("/stocks/variance", response_model=StockVarianceResponse)
def get_stock_variance(
    target_date: date | None = Query(default=None, alias="date"),
    _: dict[str, Any] = Depends(require_roles("cfo", "owner")),
) -> StockVarianceResponse:
    """Membandingkan perkiraan stok dari pemakaian harian vs stok fisik saat closing."""
    store = get_store()
    eval_date = target_date or date.today()
    ingredients = store.list_ingredients()
    logs = store.list_stock_history(limit=200)

    items: list[StockVarianceItem] = []
    for ing in ingredients:
        ing_id = ing["id"]
        ing_logs = sorted(
            [r for r in logs if r["ingredient_id"] == ing_id],
            key=lambda x: (x["log_date"], x["created_at"]),
            reverse=True,
        )
        actual = float(ing_logs[0]["closing_stock"]) if ing_logs else 0.0
        restock = float(ing_logs[0].get("restock_qty", 0.0)) if ing_logs else 0.0
        default_usage = float(
            INGREDIENT_DEMAND_DEFAULTS.get(ing_id, {}).get("avg_daily", 1.0)
        )

        if len(ing_logs) >= 2:
            prev_stock = float(ing_logs[1]["closing_stock"])
        else:
            prev_stock = round(actual + default_usage - restock, 2)

        expected = round(max(0.0, prev_stock + restock - default_usage), 2)
        variance = round(actual - expected, 2)

        if abs(variance) <= max(0.5, default_usage * 0.1):
            note = "Sesuai perkiraan"
        elif variance < 0:
            note = "Fisik lebih rendah dari perkiraan (cek pemakaian/susut)"
        else:
            note = "Fisik lebih tinggi dari perkiraan"

        items.append(
            StockVarianceItem(
                ingredient_id=ing_id,
                ingredient_name=ing["name"],
                unit=ing["unit"],
                previous_stock=prev_stock,
                estimated_usage=default_usage,
                restock_qty=restock,
                expected_stock=expected,
                actual_closing_stock=actual,
                variance=variance,
                status_note=note,
            )
        )

    return StockVarianceResponse(
        date=eval_date,
        data_source="closing_logs_and_moolagi_reference",
        items=items,
        total=len(items),
    )


@router.get("/rop/alerts", response_model=RopAlertsResponse)
def get_rop_alerts(
    only_alerts: bool = Query(default=False),
    _: dict[str, Any] = Depends(require_roles("cfo", "owner")),
) -> RopAlertsResponse:
    """Menghitung Safety Stock, ROP, dan daftar bahan yang perlu dipesan."""
    store = get_store()
    calc_date = date.today()
    ingredients = store.list_ingredients()
    logs = store.list_stock_history(limit=200)

    rop_items, ml_used = compute_rop_for_ingredients(ingredients, logs)
    store.save_rop_results(calc_date, rop_items)

    critical_count = sum(1 for x in rop_items if x["status"] == "KRITIS")
    reorder_count = sum(1 for x in rop_items if x["status"] == "PERLU_PESAN")
    safe_count = sum(1 for x in rop_items if x["status"] == "AMAN")

    filtered = [x for x in rop_items if x["needs_reorder"]] if only_alerts else rop_items
    return RopAlertsResponse(
        calc_date=calc_date,
        summary=RopAlertsSummary(
            total_ingredients=len(rop_items),
            critical_count=critical_count,
            reorder_count=reorder_count,
            safe_count=safe_count,
            ml_service_used=ml_used,
        ),
        items=[RopAlertItem(**item) for item in filtered],
    )


@router.get("/summary/daily", response_model=DailySummaryOut)
def get_daily_summary(
    summary_date: date | None = Query(default=None, alias="date"),
    refresh: bool = Query(default=False),
    _: dict[str, Any] = Depends(require_roles("cfo", "owner")),
) -> DailySummaryOut:
    """Menghasilkan & menyimpan ringkasan kondisi stok harian (Gemini API + fallback template)."""
    store = get_store()
    target_date = summary_date or date.today()

    if not refresh:
        existing = store.get_daily_summary(target_date)
        if existing:
            return DailySummaryOut(**existing)

    ingredients = store.list_ingredients()
    logs = store.list_stock_history(limit=200)
    rop_items, _ = compute_rop_for_ingredients(ingredients, logs)
    alert_count = sum(1 for x in rop_items if x["needs_reorder"])

    text, source, fallback_reason = generate_daily_summary(target_date, rop_items)
    saved = store.save_daily_summary(
        summary_date=target_date,
        summary_text=text,
        source=source,
        alert_count=alert_count,
        fallback_reason=fallback_reason,
    )
    return DailySummaryOut(**saved)


@router.get("/summary/history", response_model=DailySummaryHistoryResponse)
def list_daily_summary_history(
    limit: int = Query(default=14, ge=1, le=60),
    _: dict[str, Any] = Depends(require_roles("cfo", "owner")),
) -> DailySummaryHistoryResponse:
    """Mengambil riwayat ringkasan harian yang tersimpan di database."""
    store = get_store()
    rows = store.list_daily_summaries(limit=limit)
    return DailySummaryHistoryResponse(
        items=[DailySummaryOut(**row) for row in rows],
        total=len(rows),
    )


@router.get("/analytics/dashboard", response_model=DashboardResponse)
def get_analytics_dashboard(
    ingredient_id: str | None = Query(default=None),
    limit: int = Query(default=60, ge=1, le=200),
    _: dict[str, Any] = Depends(require_roles("cfo", "owner")),
) -> DashboardResponse:
    """Menyediakan KPI, grafik Stok vs ROP, dan tren pemakaian untuk Dasbor Analisis DS."""
    store = get_store()
    ingredients = store.list_ingredients()
    logs = store.list_stock_history(ingredient_id=ingredient_id, limit=limit)
    all_logs = logs if ingredient_id is None else store.list_stock_history(limit=200)

    rop_items, _ = compute_rop_for_ingredients(ingredients, all_logs)
    total_ing = len(rop_items)
    critical_count = sum(1 for x in rop_items if x["status"] == "KRITIS")
    needs_reorder_count = sum(1 for x in rop_items if x["needs_reorder"])
    safe_count = sum(1 for x in rop_items if x["status"] == "AMAN")
    safe_pct = round((safe_count / total_ing) * 100, 1) if total_ing else 0.0
    stockout_events = sum(1 for r in all_logs if r.get("is_stockout_day"))

    stock_vs_rop = [
        StockVsRopPoint(
            ingredient_id=x["ingredient_id"],
            ingredient_name=x["ingredient_name"],
            unit=x["unit"],
            closing_stock=x["closing_stock"],
            safety_stock=x["safety_stock"],
            reorder_point=x["reorder_point"],
            status=x["status"],
        )
        for x in rop_items
        if ingredient_id is None or x["ingredient_id"] == ingredient_id
    ]

    # Tren kronologis dari log tersimpan
    ordered_logs = sorted(logs, key=lambda x: (x["log_date"], x["created_at"]))
    usage_trend = [
        UsageTrendPoint(
            date=r["log_date"],
            ingredient_id=r["ingredient_id"],
            ingredient_name=r["ingredient_name"],
            unit=r["unit"],
            closing_stock=float(r["closing_stock"]),
            estimated_usage=float(
                INGREDIENT_DEMAND_DEFAULTS.get(r["ingredient_id"], {}).get("avg_daily", 1.0)
            ),
            is_stockout_day=bool(r.get("is_stockout_day", False)),
        )
        for r in ordered_logs
    ]

    return DashboardResponse(
        generated_at=datetime.now(timezone.utc),
        kpi=DashboardKpi(
            total_ingredients=total_ing,
            critical_count=critical_count,
            needs_reorder_count=needs_reorder_count,
            safe_count=safe_count,
            safe_percentage=safe_pct,
            stockout_events_recent=stockout_events,
        ),
        stock_vs_rop=stock_vs_rop,
        usage_trend=usage_trend,
        data_notes=(
            "Satuan bahan baku & lead time mengacu pada diskusi bersama tim Moolagi Susu (27 Nov 2026). "
            "Jika layanan model ML sedang tidak aktif, ROP otomatis dihitung memakai rata-rata bergerak 7 hari."
        ),
    )
