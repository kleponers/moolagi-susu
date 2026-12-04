export type Role = "karyawan" | "cfo" | "owner";

export interface User {
  id: string;
  username: string;
  full_name: string;
  role: Role;
}

export interface LoginRequest {
  username: string;
  password: string;
}

export interface LoginResponse {
  access_token: string;
  token_type: "bearer";
  expires_in_minutes: number;
  user: User;
}

export interface ApiErrorDetail {
  field: string;
  message: string;
}

export interface ApiErrorBody {
  error: { code: string; message: string; details?: ApiErrorDetail[] };
}

export interface Ingredient {
  id: string;
  code: string;
  name: string;
  unit: string;
  lead_time_days: number;
  is_critical: boolean;
  is_assumption: boolean;
  latest_closing_stock: number | null;
  latest_log_date: string | null;
}

export interface IngredientsResponse {
  items: Ingredient[];
  total: number;
}

export interface ClosingStockItem {
  ingredient_id: string;
  closing_stock: number;
  restock_qty?: number;
  is_stockout_day?: boolean;
  notes?: string;
}

export interface ClosingStockRequest {
  log_date: string;
  items: ClosingStockItem[];
}

export interface ClosingStockRecord extends ClosingStockItem {
  id: string;
  log_date: string;
  ingredient_name: string;
  unit: string;
  restock_qty: number;
  is_stockout_day: boolean;
  recorded_by: string;
  created_at: string;
}

export interface ClosingStockResponse {
  message: string;
  log_date: string;
  saved_count: number;
  records: ClosingStockRecord[];
}

export interface StockHistoryResponse {
  items: ClosingStockRecord[];
  total: number;
}

export type RopStatus = "KRITIS" | "PERLU_PESAN" | "AMAN";

export interface RopAlertItem {
  ingredient_id: string;
  ingredient_name: string;
  unit: string;
  lead_time_days: number;
  is_critical: boolean;
  closing_stock: number;
  avg_daily_demand: number;
  safety_stock: number;
  reorder_point: number;
  recommended_order_qty: number;
  needs_reorder: boolean;
  status: RopStatus;
  method_used: "ml_prediction" | "moving_average_fallback" | string;
  formula_explanation: string;
}

export interface RopAlertsSummary {
  total_ingredients: number;
  critical_count: number;
  reorder_count: number;
  safe_count: number;
  ml_service_used: boolean;
}

export interface RopAlertsResponse {
  calc_date: string;
  summary: RopAlertsSummary;
  items: RopAlertItem[];
}

export interface DailySummary {
  id: string;
  summary_date: string;
  summary_text: string;
  source: "gemini" | "template_fallback" | string;
  alert_count: number;
  fallback_reason: string | null;
  created_at: string;
}

export interface DailySummaryHistoryResponse {
  items: DailySummary[];
  total: number;
}

export interface DashboardKpi {
  total_ingredients: number;
  critical_count: number;
  needs_reorder_count: number;
  safe_count: number;
  safe_percentage: number;
  stockout_events_recent: number;
}

export interface StockVsRopPoint {
  ingredient_id: string;
  ingredient_name: string;
  unit: string;
  closing_stock: number;
  safety_stock: number;
  reorder_point: number;
  status: RopStatus;
}

export interface UsageTrendPoint {
  date: string;
  ingredient_id: string;
  ingredient_name: string;
  unit: string;
  closing_stock: number;
  estimated_usage: number;
  is_stockout_day: boolean;
}

export interface DashboardResponse {
  generated_at: string;
  kpi: DashboardKpi;
  stock_vs_rop: StockVsRopPoint[];
  usage_trend: UsageTrendPoint[];
  data_notes: string;
}
