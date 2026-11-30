from datetime import date, datetime
from pydantic import BaseModel


class StockVarianceItem(BaseModel):
    ingredient_id: str
    ingredient_name: str
    unit: str
    previous_stock: float
    estimated_usage: float
    restock_qty: float
    expected_stock: float
    actual_closing_stock: float
    variance: float
    status_note: str


class StockVarianceResponse(BaseModel):
    date: date
    data_source: str
    items: list[StockVarianceItem]
    total: int


class RopAlertItem(BaseModel):
    ingredient_id: str
    ingredient_name: str
    unit: str
    lead_time_days: int
    is_critical: bool
    closing_stock: float
    avg_daily_demand: float
    safety_stock: float
    reorder_point: float
    recommended_order_qty: float
    needs_reorder: bool
    status: str  # KRITIS | PERLU_PESAN | AMAN
    method_used: str  # ml_prediction | moving_average_fallback
    formula_explanation: str


class RopAlertsSummary(BaseModel):
    total_ingredients: int
    critical_count: int
    reorder_count: int
    safe_count: int
    ml_service_used: bool


class RopAlertsResponse(BaseModel):
    calc_date: date
    summary: RopAlertsSummary
    items: list[RopAlertItem]


class DailySummaryOut(BaseModel):
    id: str
    summary_date: date
    summary_text: str
    source: str  # gemini | template_fallback
    alert_count: int
    fallback_reason: str | None = None
    created_at: datetime


class DailySummaryHistoryResponse(BaseModel):
    items: list[DailySummaryOut]
    total: int


class DashboardKpi(BaseModel):
    total_ingredients: int
    critical_count: int
    needs_reorder_count: int
    safe_count: int
    safe_percentage: float
    stockout_events_recent: int


class StockVsRopPoint(BaseModel):
    ingredient_id: str
    ingredient_name: str
    unit: str
    closing_stock: float
    safety_stock: float
    reorder_point: float
    status: str


class UsageTrendPoint(BaseModel):
    date: date
    ingredient_id: str
    ingredient_name: str
    unit: str
    closing_stock: float
    estimated_usage: float
    is_stockout_day: bool


class DashboardResponse(BaseModel):
    generated_at: datetime
    kpi: DashboardKpi
    stock_vs_rop: list[StockVsRopPoint]
    usage_trend: list[UsageTrendPoint]
    data_notes: str
