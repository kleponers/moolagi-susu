"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import Topbar from "@/components/topbar";
import { clearAuth, getAuth } from "@/lib/auth-storage";
import { getAnalyticsDashboard } from "@/lib/api/analytics";
import { getIngredients } from "@/lib/api/ingredients";
import { getDailySummary } from "@/lib/api/summary";
import { ApiError } from "@/lib/api/client";

import type {
  DailySummary,
  DashboardResponse,
  Ingredient,
  RopStatus,
  StockVsRopPoint,
  UsageTrendPoint,
  User,
} from "@/types/api";

type DashboardSection = "rop" | "trend" | "usage" | "summary";
type RopFilter = "all" | "needs" | "kritis";
type DatePreset = "all" | "7" | "14" | "30";

const PACKAGING_UNITS = new Set(["pack", "roll"]);

function isPackagingItem(item: { ingredient_id: string; unit: string }): boolean {
  return (
    PACKAGING_UNITS.has(item.unit.toLowerCase()) &&
    item.ingredient_id !== "ING-CHEESE"
  );
}

function formatNumber(n: number): string {
  return Math.round(n).toLocaleString("id-ID", { maximumFractionDigits: 0 });
}

function formatShortDate(iso: string): string {
  const [y, m, d] = iso.split("-").map(Number);
  if (!y || !m || !d) return iso;
  return new Date(y, m - 1, d).toLocaleDateString("id-ID", {
    day: "numeric",
    month: "short",
  });
}

function formatDateTime(iso: string): string {
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return iso;
  return dt.toLocaleString("id-ID", {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function StatusTag({ status }: { status: RopStatus }) {
  if (status === "KRITIS") {
    return (
      <span className="rounded-[3px] bg-[#DC2626] px-1.5 py-0.5 text-[10px] font-bold tracking-wider text-white uppercase">
        Kritis
      </span>
    );
  }
  if (status === "PERLU_PESAN") {
    return (
      <span className="rounded-[3px] bg-[#F6D620] px-1.5 py-0.5 text-[10px] font-bold tracking-wider text-[#0A2656] uppercase">
        Pesan
      </span>
    );
  }
  return <span className="text-[11px] font-semibold text-[#64748B]">Aman</span>;
}

interface DailyAggregatePoint {
  date: string;
  closing_stock: number;
  estimated_usage: number;
  stockout_count: number;
  unit: string;
  entries: number;
}

function aggregateTrendByDate(
  points: UsageTrendPoint[],
  singleIngredient: boolean,
): DailyAggregatePoint[] {
  const map = new Map<string, DailyAggregatePoint>();
  for (const p of points) {
    const existing = map.get(p.date);
    if (!existing) {
      map.set(p.date, {
        date: p.date,
        closing_stock: p.closing_stock,
        estimated_usage: p.estimated_usage,
        stockout_count: p.is_stockout_day ? 1 : 0,
        unit: singleIngredient ? p.unit : "unit",
        entries: 1,
      });
    } else {
      existing.closing_stock =
        Math.round((existing.closing_stock + p.closing_stock) * 100) / 100;
      existing.estimated_usage =
        Math.round((existing.estimated_usage + p.estimated_usage) * 100) / 100;
      existing.stockout_count += p.is_stockout_day ? 1 : 0;
      existing.entries += 1;
    }
  }
  return Array.from(map.values()).sort((a, b) => a.date.localeCompare(b.date));
}

function StockRopRow({
  item,
  isSelected,
  onSelect,
}: {
  item: StockVsRopPoint;
  isSelected: boolean;
  onSelect: () => void;
}) {
  const scaleMax = Math.max(
    1,
    item.closing_stock,
    item.reorder_point * 1.35,
    item.safety_stock * 1.5,
  );
  const stockPct = Math.min(100, (item.closing_stock / scaleMax) * 100);
  const ssPct = Math.min(100, (item.safety_stock / scaleMax) * 100);
  const ropPct = Math.min(100, (item.reorder_point / scaleMax) * 100);

  const barColor =
    item.status === "KRITIS"
      ? "bg-[#DC2626]"
      : item.status === "PERLU_PESAN"
        ? "bg-[#F6D620]"
        : "bg-[#0155D0]";

  return (
    <button
      type="button"
      onClick={onSelect}
      className={`block w-full px-2 py-4 text-left transition hover:bg-[#FAFBFD] ${
        isSelected ? "bg-[#EEF4FF]/50" : ""
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <span className="text-sm font-bold text-[#0A2656]">
            {item.ingredient_name}
          </span>
          <StatusTag status={item.status} />
        </div>

        <div className="flex flex-wrap items-center gap-4 font-mono text-xs tabular-nums">
          <span className="font-bold text-[#0A2656]">
            Sisa: {formatNumber(item.closing_stock)} {item.unit}
          </span>
          <span className="text-[#64748B]">
            SS: {formatNumber(item.safety_stock)}
          </span>
          <span className="font-semibold text-[#0155D0]">
            ROP: {formatNumber(item.reorder_point)}
          </span>
        </div>
      </div>

      {/* Bullet Bar */}
      <div className="relative mt-2.5 h-3 w-full bg-[#F1F5F9]">
        <div
          className={`h-full transition-all ${barColor}`}
          style={{ width: `${Math.max(2, stockPct)}%` }}
        />
        <div
          title={`Safety Stock: ${formatNumber(item.safety_stock)} ${item.unit}`}
          className="absolute top-0 bottom-0 border-l border-dashed border-[#64748B]"
          style={{ left: `${ssPct}%` }}
        />
        <div
          title={`ROP: ${formatNumber(item.reorder_point)} ${item.unit}`}
          className="absolute -top-0.5 -bottom-0.5 w-0.5 bg-[#0A2656]"
          style={{ left: `${ropPct}%` }}
        />
      </div>
    </button>
  );
}

export default function DashboardPage() {
  const router = useRouter();

  const [token, setToken] = useState("");
  const [user, setUser] = useState<User | null>(null);
  const [ingredients, setIngredients] = useState<Ingredient[]>([]);
  const [dashboard, setDashboard] = useState<DashboardResponse | null>(null);
  const [dailySummary, setDailySummary] = useState<DailySummary | null>(null);

  // Active Section Tab
  const [activeSection, setActiveSection] = useState<DashboardSection>("rop");

  // Filters
  const [selectedIngredientId, setSelectedIngredientId] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [datePreset, setDatePreset] = useState<DatePreset>("all");
  const [ropFilter, setRopFilter] = useState<RopFilter>("all");
  const [selectedTrendIndex, setSelectedTrendIndex] = useState<number | null>(
    null,
  );

  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");

  const handleUnauthorized = useCallback(() => {
    clearAuth();
    router.replace("/login");
  }, [router]);

  const loadDashboardData = useCallback(
    async (
      accessToken: string,
      ingredientId: string,
      isInitial = false,
    ) => {
      if (isInitial) {
        setLoading(true);
      } else {
        setRefreshing(true);
      }
      setError("");

      try {
        const dashRes = await getAnalyticsDashboard(accessToken, {
          ingredient_id: ingredientId || undefined,
          limit: 120,
        });
        setDashboard(dashRes);
        setSelectedTrendIndex(null);
      } catch (err) {
        if (err instanceof ApiError && err.status === 401) {
          handleUnauthorized();
          return;
        }
        setError(
          err instanceof Error
            ? err.message
            : "Gagal memuat data dasbor analisis.",
        );
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [handleUnauthorized],
  );

  useEffect(() => {
    const auth = getAuth();
    if (!auth?.token) {
      router.replace("/login");
      return;
    }

    const accessToken = auth.token;
    const currentUser = auth.user;

    async function init() {
      if (currentUser.role === "karyawan") {
        await Promise.resolve();
        setToken(accessToken);
        setUser(currentUser);
        setLoading(false);
        return;
      }

      try {
        const [ingRes, dashRes, summaryRes] = await Promise.all([
          getIngredients(accessToken),
          getAnalyticsDashboard(accessToken, { limit: 120 }),
          getDailySummary(accessToken).catch(() => null),
        ]);
        setToken(accessToken);
        setUser(currentUser);
        setIngredients(ingRes.items);
        setDashboard(dashRes);
        setDailySummary(summaryRes);
      } catch (err) {
        if (err instanceof ApiError && err.status === 401) {
          handleUnauthorized();
          return;
        }
        setToken(accessToken);
        setUser(currentUser);
        setError(
          err instanceof Error
            ? err.message
            : "Gagal memuat data dasbor analisis.",
        );
      } finally {
        setLoading(false);
      }
    }

    init();
  }, [router, handleUnauthorized]);

  function handleLogout() {
    clearAuth();
    router.replace("/login");
  }

  function handleIngredientChange(nextId: string) {
    setSelectedIngredientId(nextId);
    if (token) {
      loadDashboardData(token, nextId, false);
    }
  }

  function handleInspectIngredientTrend(ingredientId: string) {
    setActiveSection("trend");
    if (selectedIngredientId !== ingredientId) {
      handleIngredientChange(ingredientId);
    }
  }

  function applyDatePreset(preset: DatePreset) {
    setDatePreset(preset);
    if (preset === "all") {
      setDateFrom("");
      setDateTo("");
      return;
    }
    const days = Number(preset);
    const end = new Date();
    const start = new Date();
    start.setDate(end.getDate() - (days - 1));

    const toIso = (d: Date) =>
      [
        d.getFullYear(),
        String(d.getMonth() + 1).padStart(2, "0"),
        String(d.getDate()).padStart(2, "0"),
      ].join("-");

    setDateFrom(toIso(start));
    setDateTo(toIso(end));
  }

  function handleResetFilters() {
    setDatePreset("all");
    setDateFrom("");
    setDateTo("");
    if (selectedIngredientId !== "") {
      handleIngredientChange("");
    }
  }

  // Filtered Stock vs ROP list, grouped into Bahan Utama & Kemasan
  const visibleStockVsRop = useMemo(() => {
    const items = dashboard?.stock_vs_rop ?? [];
    if (ropFilter === "kritis") return items.filter((i) => i.status === "KRITIS");
    if (ropFilter === "needs") {
      return items.filter(
        (i) => i.status === "KRITIS" || i.status === "PERLU_PESAN",
      );
    }
    return items;
  }, [dashboard, ropFilter]);

  const ropMainItems = useMemo(
    () => visibleStockVsRop.filter((i) => !isPackagingItem(i)),
    [visibleStockVsRop],
  );
  const ropPackagingItems = useMemo(
    () => visibleStockVsRop.filter((i) => isPackagingItem(i)),
    [visibleStockVsRop],
  );

  const priorityItems = useMemo(
    () =>
      (dashboard?.stock_vs_rop ?? []).filter(
        (i) => i.status === "KRITIS" || i.status === "PERLU_PESAN",
      ),
    [dashboard],
  );

  // Filtered Usage Trend by date
  const filteredRawTrend = useMemo(() => {
    const raw = dashboard?.usage_trend ?? [];
    return raw.filter((p) => {
      if (dateFrom && p.date < dateFrom) return false;
      if (dateTo && p.date > dateTo) return false;
      return true;
    });
  }, [dashboard, dateFrom, dateTo]);

  const dailySeries = useMemo(
    () => aggregateTrendByDate(filteredRawTrend, Boolean(selectedIngredientId)),
    [filteredRawTrend, selectedIngredientId],
  );

  const activePoint =
    selectedTrendIndex !== null
      ? dailySeries[selectedTrendIndex]
      : (dailySeries[dailySeries.length - 1] ?? null);

  const selectedIngredientObj = useMemo(
    () => ingredients.find((i) => i.id === selectedIngredientId) ?? null,
    [ingredients, selectedIngredientId],
  );

  // Ringkasan pemakaian per bahan
  const usageByIngredient = useMemo(() => {
    const map = new Map<
      string,
      {
        ingredient_id: string;
        ingredient_name: string;
        unit: string;
        latest_stock: number;
        avg_daily_usage: number;
        total_est_usage: number;
        log_days: number;
        stockout_days: number;
      }
    >();

    for (const row of filteredRawTrend) {
      const existing = map.get(row.ingredient_id);
      if (!existing) {
        map.set(row.ingredient_id, {
          ingredient_id: row.ingredient_id,
          ingredient_name: row.ingredient_name,
          unit: row.unit,
          latest_stock: row.closing_stock,
          avg_daily_usage: row.estimated_usage,
          total_est_usage: row.estimated_usage,
          log_days: 1,
          stockout_days: row.is_stockout_day ? 1 : 0,
        });
      } else {
        existing.latest_stock = row.closing_stock;
        existing.total_est_usage += row.estimated_usage;
        existing.log_days += 1;
        existing.avg_daily_usage = existing.total_est_usage / existing.log_days;
        existing.stockout_days += row.is_stockout_day ? 1 : 0;
      }
    }

    return Array.from(map.values()).sort(
      (a, b) => b.total_est_usage - a.total_est_usage,
    );
  }, [filteredRawTrend]);

  // Role guard for karyawan
  if (!loading && user?.role === "karyawan") {
    return (
      <main className="min-h-screen bg-white text-[#0A2656]">
        <Topbar user={user} active="/dashboard" onLogout={handleLogout} />
        <div className="mx-auto max-w-2xl px-5 py-16 text-center">
          <h1 className="font-display text-2xl font-extrabold tracking-tight">
            Dasbor khusus Pembelian &amp; Pemilik
          </h1>
          <p className="mt-2 text-sm text-[#64748B]">
            Akun karyawan digunakan untuk pencatatan stok closing harian.
          </p>
          <div className="mt-6 flex items-center justify-center gap-3">
            <Link
              href="/stok"
              className="inline-flex h-11 items-center rounded-[6px] bg-[#0155D0] px-5 text-sm font-bold text-white transition hover:bg-[#0A2656]"
            >
              Ke Input Stok Closing
            </Link>
            <Link
              href="/panduan"
              className="inline-flex h-11 items-center rounded-[6px] border border-[#CBD5E1] px-5 text-sm font-semibold text-[#0A2656] transition hover:bg-[#FAFBFD]"
            >
              Buka Panduan
            </Link>
          </div>
        </div>
      </main>
    );
  }

  if (loading) {
    return (
      <main className="min-h-screen bg-white text-[#0A2656]">
        <Topbar user={user} active="/dashboard" onLogout={handleLogout} />
        <div className="flex min-h-[70vh] flex-col items-center justify-center gap-3 px-5">
          <div className="h-6 w-6 animate-spin rounded-full border-2 border-[#E2E8F0] border-t-[#0155D0]" />
          <p className="font-mono text-xs text-[#64748B]">
            Memuat dasbor analisis stok...
          </p>
        </div>
      </main>
    );
  }

  const kpi = dashboard?.kpi;

  // SVG chart dimensions
  const chartW = 720;
  const chartH = 240;
  const padL = 44;
  const padR = 16;
  const padT = 18;
  const padB = 32;
  const plotW = chartW - padL - padR;
  const plotH = chartH - padT - padB;

  const maxChartVal = Math.max(
    1,
    ...dailySeries.map((d) => Math.max(d.closing_stock, d.estimated_usage)),
  );

  const getX = (idx: number) => {
    if (dailySeries.length <= 1) return padL + plotW / 2;
    return padL + (idx / (dailySeries.length - 1)) * plotW;
  };
  const getY = (val: number) => padT + plotH - (val / maxChartVal) * plotH;

  const linePath = dailySeries
    .map(
      (d, idx) =>
        `${idx === 0 ? "M" : "L"} ${getX(idx)} ${getY(d.closing_stock)}`,
    )
    .join(" ");

  return (
    <main className="min-h-screen bg-white text-[#0A2656]">
      <Topbar user={user} active="/dashboard" onLogout={handleLogout} />

      <div className="mx-auto max-w-6xl px-5 pb-16 sm:px-8">
        {/* Heading */}
        <section className="flex flex-wrap items-end justify-between gap-4 pt-6 pb-6 sm:pt-10 sm:pb-8">
          <div>
            <h1 className="font-display text-3xl leading-tight font-extrabold tracking-tight sm:text-5xl">
              {kpi && kpi.critical_count > 0 ? (
                <>
                  Dasbor Stok ·{" "}
                  <span className="bg-[#F6D620] px-2">
                    {kpi.critical_count} kritis
                  </span>
                </>
              ) : (
                "Dasbor Analisis Stok"
              )}
            </h1>
            <p className="mt-3 text-sm text-[#64748B]">
              Pilih tab di bawah untuk membaca grafik stok, tren pemakaian, dan
              ringkasan belanja secara terpisah
              {dashboard?.generated_at
                ? ` · diperbarui ${formatDateTime(dashboard.generated_at)}`
                : ""}
              .
            </p>
          </div>

          <div className="flex w-full flex-wrap items-center gap-2.5 sm:w-auto">
            <button
              type="button"
              onClick={() =>
                loadDashboardData(token, selectedIngredientId, false)
              }
              disabled={refreshing}
              className="h-11 flex-1 rounded-[6px] border border-[#CBD5E1] bg-white px-4 text-sm font-semibold text-[#0A2656] transition hover:bg-[#FAFBFD] disabled:opacity-50 sm:flex-none"
            >
              {refreshing ? "Memuat..." : "Muat Ulang"}
            </button>
            <Link
              href="/alerts"
              className="inline-flex h-11 flex-1 items-center justify-center rounded-[6px] bg-[#0155D0] px-5 text-sm font-bold text-white transition hover:bg-[#0A2656] sm:flex-none"
            >
              Daftar Pesan Ulang
            </Link>
          </div>
        </section>

        {error && (
          <div
            role="alert"
            className="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-[6px] border border-[#DC2626] bg-[#FEF2F2] px-4 py-3 text-xs font-semibold text-[#DC2626]"
          >
            <span>{error}</span>
            <button
              type="button"
              onClick={() =>
                loadDashboardData(token, selectedIngredientId, false)
              }
              className="rounded-[4px] border border-[#DC2626] px-3 py-1 text-[11px] font-bold hover:bg-[#DC2626] hover:text-white"
            >
              Coba Lagi
            </button>
          </div>
        )}

        {/* 2-Column Layout: Left KPI Rail + Right Tabs & Content */}
        <div
          className={`grid grid-cols-1 items-start gap-8 ${
            kpi ? "lg:grid-cols-[220px_minmax(0,1fr)] lg:gap-10" : ""
          }`}
        >
          {/* KPI Strip / Vertical Rail */}
          {kpi && (
            <aside
              aria-label="Ringkasan KPI Stok"
              className="grid grid-cols-2 divide-y divide-[#E2E8F0] border-y border-[#E2E8F0] sm:grid-cols-5 sm:divide-x sm:divide-y-0 lg:sticky lg:top-20 lg:grid-cols-1 lg:divide-x-0 lg:divide-y lg:border-y lg:border-r lg:border-[#E2E8F0] lg:pr-6"
            >
              <div className="px-4 py-5 first:pl-0 lg:px-0 lg:py-4">
                <div className="text-xs font-medium text-[#64748B]">
                  Total Bahan Aktif
                </div>
                <div className="mt-1.5 font-display text-3xl font-extrabold tracking-tight text-[#0A2656] tabular-nums">
                  {kpi.total_ingredients}
                </div>
              </div>

              <div className="px-4 py-5 lg:px-0 lg:py-4">
                <div className="text-xs font-medium text-[#64748B]">
                  Kondisi Aman
                </div>
                <div className="mt-1.5 flex items-baseline gap-2 tabular-nums">
                  <span className="font-display text-3xl font-extrabold tracking-tight text-[#0A2656]">
                    {kpi.safe_count}
                  </span>
                  <span className="font-mono text-xs font-semibold text-[#0155D0]">
                    {kpi.safe_percentage}%
                  </span>
                </div>
              </div>

              <div className="px-4 py-5 lg:px-0 lg:py-4">
                <div className="text-xs font-medium text-[#64748B]">
                  Perlu Pesan
                </div>
                <div className="mt-1.5 font-display text-3xl font-extrabold tracking-tight text-[#0155D0] tabular-nums">
                  {kpi.needs_reorder_count}
                </div>
              </div>

              <div className="px-4 py-5 lg:px-0 lg:py-4">
                <div className="text-xs font-medium text-[#64748B]">
                  Status Kritis
                </div>
                <div
                  className={`mt-1.5 font-display text-3xl font-extrabold tracking-tight tabular-nums ${
                    kpi.critical_count > 0 ? "text-[#DC2626]" : "text-[#0A2656]"
                  }`}
                >
                  {kpi.critical_count}
                </div>
              </div>

              <div className="col-span-2 px-4 py-5 sm:col-span-1 lg:col-span-1 lg:px-0 lg:py-4">
                <div className="text-xs font-medium text-[#64748B]">
                  Kejadian Stockout
                </div>
                <div
                  className={`mt-1.5 font-display text-3xl font-extrabold tracking-tight tabular-nums ${
                    kpi.stockout_events_recent > 0
                      ? "text-[#DC2626]"
                      : "text-[#0A2656]"
                  }`}
                >
                  {kpi.stockout_events_recent}
                </div>
              </div>
            </aside>
          )}

          {/* Right Column: Primary Section Tabs + Active Content + Data Notes */}
          <div className="min-w-0">
            {/* Primary Section Tabs (Per-Section Navigation) */}
            <div
              role="tablist"
              aria-label="Bagian Dasbor Analisis"
              className="mt-0 flex items-center gap-6 overflow-x-auto border-b border-[#E2E8F0] text-sm font-bold sm:gap-8"
            >
          {(
            [
              ["rop", "1. Stok vs ROP"],
              ["trend", "2. Tren Pemakaian"],
              ["usage", "3. Ringkasan Bahan"],
              ["summary", "4. Catatan Belanja"],
            ] as const
          ).map(([key, label]) => {
            const isActive = activeSection === key;
            return (
              <button
                key={key}
                role="tab"
                aria-selected={isActive}
                type="button"
                onClick={() => setActiveSection(key)}
                className={`min-h-11 shrink-0 border-b-2 py-3.5 transition ${
                  isActive
                    ? "border-[#0155D0] text-[#0155D0]"
                    : "border-transparent text-[#64748B] hover:text-[#0A2656]"
                }`}
              >
                {label}
              </button>
            );
          })}
        </div>

        {/* ============================================================
            SECTION 1: PERBANDINGAN STOK AKTUAL VS ROP
           ============================================================ */}
        {activeSection === "rop" && (
          <section className="mt-6">
            <div className="flex flex-wrap items-end justify-between gap-4">
              <div>
                <h2 className="font-display text-xl font-extrabold tracking-tight text-[#0A2656]">
                  Perbandingan Stok Aktual vs ROP
                </h2>
                <p className="mt-1 text-sm text-[#64748B]">
                  Garis vertikal biru tua = batas ROP; garis putus-putus =
                  Safety Stock. Klik salah satu bahan untuk membuka grafik
                  trennya.
                </p>
              </div>

              <div className="flex items-center gap-4 text-[11px] font-medium text-[#64748B]">
                <span className="flex items-center gap-1.5">
                  <span className="inline-block h-2.5 w-2.5 bg-[#0155D0]" />
                  Aman
                </span>
                <span className="flex items-center gap-1.5">
                  <span className="inline-block h-2.5 w-2.5 bg-[#F6D620]" />
                  Pesan
                </span>
                <span className="flex items-center gap-1.5">
                  <span className="inline-block h-2.5 w-2.5 bg-[#DC2626]" />
                  Kritis
                </span>
                <span className="flex items-center gap-1.5">
                  <span className="inline-block h-3 w-0.5 bg-[#0A2656]" />
                  ROP
                </span>
              </div>
            </div>

            {/* Filter Bar khusus Section 1 */}
            <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-b border-[#E2E8F0] pb-4">
              <div className="flex items-center gap-2">
                {(
                  [
                    ["all", `Semua (${dashboard?.stock_vs_rop.length ?? 0})`],
                    [
                      "needs",
                      `Perlu Pesan (${
                        dashboard?.stock_vs_rop.filter(
                          (i) => i.status !== "AMAN",
                        ).length ?? 0
                      })`,
                    ],
                    [
                      "kritis",
                      `Kritis (${
                        dashboard?.stock_vs_rop.filter(
                          (i) => i.status === "KRITIS",
                        ).length ?? 0
                      })`,
                    ],
                  ] as const
                ).map(([key, label]) => (
                  <button
                    key={key}
                    type="button"
                    onClick={() => setRopFilter(key)}
                    className={`h-9 rounded-[4px] border px-3 text-xs font-semibold transition ${
                      ropFilter === key
                        ? "border-[#0155D0] bg-[#EEF4FF] text-[#0155D0]"
                        : "border-[#CBD5E1] bg-white text-[#64748B] hover:text-[#0A2656]"
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>

              {selectedIngredientId && (
                <button
                  type="button"
                  onClick={() => handleIngredientChange("")}
                  className="text-xs font-semibold text-[#0155D0] underline"
                >
                  Tampilkan semua bahan
                </button>
              )}
            </div>

            {visibleStockVsRop.length === 0 ? (
              <div className="border-b border-[#E2E8F0] py-12 text-center text-xs text-[#64748B]">
                Tidak ada bahan pada kategori ini.
              </div>
            ) : (
              <div className="mt-6 space-y-8">
                {/* Group A: Bahan Utama */}
                {ropMainItems.length > 0 && (
                  <div>
                    <h3 className="border-b border-[#0A2656] pb-2 text-xs font-bold text-[#0A2656]">
                      Bahan Utama ({ropMainItems.length})
                    </h3>
                    <div className="divide-y divide-[#E2E8F0] border-b border-[#E2E8F0]">
                      {ropMainItems.map((item) => (
                        <StockRopRow
                          key={item.ingredient_id}
                          item={item}
                          isSelected={
                            selectedIngredientId === item.ingredient_id
                          }
                          onSelect={() =>
                            handleInspectIngredientTrend(item.ingredient_id)
                          }
                        />
                      ))}
                    </div>
                  </div>
                )}

                {/* Group B: Kemasan */}
                {ropPackagingItems.length > 0 && (
                  <div>
                    <h3 className="border-b border-[#0A2656] pb-2 text-xs font-bold text-[#0A2656]">
                      Kemasan &amp; Perlengkapan ({ropPackagingItems.length})
                    </h3>
                    <div className="divide-y divide-[#E2E8F0] border-b border-[#E2E8F0]">
                      {ropPackagingItems.map((item) => (
                        <StockRopRow
                          key={item.ingredient_id}
                          item={item}
                          isSelected={
                            selectedIngredientId === item.ingredient_id
                          }
                          onSelect={() =>
                            handleInspectIngredientTrend(item.ingredient_id)
                          }
                        />
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}
          </section>
        )}

        {/* ============================================================
            SECTION 2: GRAFIK TREN STOK & ESTIMASI PEMAKAIAN HARIAN
           ============================================================ */}
        {activeSection === "trend" && (
          <section className="mt-6">
            <div>
              <h2 className="font-display text-xl font-extrabold tracking-tight text-[#0A2656]">
                Tren Stok Closing &amp; Estimasi Pemakaian
                {selectedIngredientObj ? ` · ${selectedIngredientObj.name}` : ""}
              </h2>
              <p className="mt-1 text-sm text-[#64748B]">
                {selectedIngredientObj
                  ? `Menampilkan pergerakan stok akhir (${selectedIngredientObj.unit}) dan rata-rata pemakaian harian.`
                  : "Menampilkan agregat harian seluruh bahan baku. Pilih salah satu bahan di bawah untuk melihat tren per satuan."}
              </p>
            </div>

            {/* Filter Bahan + Tanggal */}
            <div className="mt-5 flex flex-col gap-4 border-y border-[#E2E8F0] bg-[#FAFBFD] p-4 sm:flex-row sm:flex-wrap sm:items-end sm:justify-between">
              <div className="grid w-full grid-cols-1 gap-3 sm:flex sm:w-auto sm:flex-wrap sm:items-end">
                <div className="w-full sm:w-auto">
                  <label
                    htmlFor="dash-ingredient-trend"
                    className="block text-xs font-semibold text-[#64748B]"
                  >
                    Pilih Bahan Baku
                  </label>
                  <select
                    id="dash-ingredient-trend"
                    value={selectedIngredientId}
                    onChange={(e) => handleIngredientChange(e.target.value)}
                    className="mt-1 h-10 w-full rounded-[4px] border border-[#CBD5E1] bg-white px-3 text-sm font-medium text-[#0A2656] outline-none focus:border-[#0155D0] sm:w-auto sm:min-w-[220px]"
                  >
                    <option value="">Semua bahan baku</option>
                    {ingredients.map((ing) => (
                      <option key={ing.id} value={ing.id}>
                        {ing.name} ({ing.unit})
                      </option>
                    ))}
                  </select>
                </div>

                <div className="grid grid-cols-2 gap-3 sm:flex sm:items-end">
                  <div>
                    <label
                      htmlFor="dash-date-from"
                      className="block text-xs font-semibold text-[#64748B]"
                    >
                      Dari Tanggal
                    </label>
                    <input
                      id="dash-date-from"
                      type="date"
                      value={dateFrom}
                      onChange={(e) => {
                        setDateFrom(e.target.value);
                        setDatePreset("all");
                      }}
                      className="mt-1 h-10 w-full rounded-[4px] border border-[#CBD5E1] bg-white px-2.5 font-mono text-xs text-[#0A2656] outline-none focus:border-[#0155D0]"
                    />
                  </div>

                  <div>
                    <label
                      htmlFor="dash-date-to"
                      className="block text-xs font-semibold text-[#64748B]"
                    >
                      Sampai Tanggal
                    </label>
                    <input
                      id="dash-date-to"
                      type="date"
                      value={dateTo}
                      onChange={(e) => {
                        setDateTo(e.target.value);
                        setDatePreset("all");
                      }}
                      className="mt-1 h-10 w-full rounded-[4px] border border-[#CBD5E1] bg-white px-2.5 font-mono text-xs text-[#0A2656] outline-none focus:border-[#0155D0]"
                    />
                  </div>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                {(
                  [
                    ["all", "Semua"],
                    ["7", "7H"],
                    ["14", "14H"],
                    ["30", "30H"],
                  ] as const
                ).map(([preset, label]) => (
                  <button
                    key={preset}
                    type="button"
                    onClick={() => applyDatePreset(preset)}
                    className={`h-9 rounded-[4px] border px-3 font-mono text-xs font-semibold transition ${
                      datePreset === preset
                        ? "border-[#0155D0] bg-[#EEF4FF] text-[#0155D0]"
                        : "border-[#CBD5E1] bg-white text-[#64748B] hover:text-[#0A2656]"
                    }`}
                  >
                    {label}
                  </button>
                ))}

                {(selectedIngredientId || dateFrom || dateTo) && (
                  <button
                    type="button"
                    onClick={handleResetFilters}
                    className="h-9 px-2 text-xs font-semibold text-[#0155D0] underline"
                  >
                    Reset
                  </button>
                )}
              </div>
            </div>

            {dailySeries.length === 0 ? (
              <div className="mt-6 border-y border-[#E2E8F0] py-12 text-center text-xs text-[#64748B]">
                Belum ada data tren pemakaian pada rentang tanggal ini.
              </div>
            ) : (
              <div className="mt-6 border border-[#E2E8F0] bg-[#FAFBFD] p-5">
                <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                  <div className="flex flex-wrap items-center gap-4 text-[11px] font-medium text-[#64748B]">
                    <span className="flex items-center gap-1.5">
                      <span className="inline-block h-0.5 w-4 bg-[#0155D0]" />
                      Stok Closing
                    </span>
                    <span className="flex items-center gap-1.5">
                      <span className="inline-block h-2.5 w-2.5 bg-[#F6D620]" />
                      Estimasi Pemakaian
                    </span>
                    <span className="flex items-center gap-1.5">
                      <span className="inline-block h-2.5 w-2.5 rounded-full bg-[#DC2626]" />
                      Hari Stockout
                    </span>
                  </div>

                  {activePoint && (
                    <div className="font-mono text-xs text-[#0A2656] tabular-nums">
                      <span className="font-bold">
                        {formatShortDate(activePoint.date)}
                      </span>{" "}
                      · Stok:{" "}
                      <span className="font-bold text-[#0155D0]">
                        {formatNumber(activePoint.closing_stock)}{" "}
                        {activePoint.unit}
                      </span>{" "}
                      · Est. Pakai:{" "}
                      <span className="font-semibold">
                        {formatNumber(activePoint.estimated_usage)}{" "}
                        {activePoint.unit}
                      </span>
                      {activePoint.stockout_count > 0 && (
                        <span className="ml-2 rounded-[3px] bg-[#DC2626] px-1.5 py-0.5 text-[10px] font-bold text-white uppercase">
                          Stockout ({activePoint.stockout_count})
                        </span>
                      )}
                    </div>
                  )}
                </div>

                <div className="w-full overflow-x-auto">
                  <svg
                    viewBox={`0 0 ${chartW} ${chartH}`}
                    className="h-64 w-full min-w-[480px]"
                    role="img"
                    aria-label="Grafik tren stok closing dan estimasi pemakaian harian"
                  >
                    {[0, 0.25, 0.5, 0.75, 1].map((ratio) => {
                      const y = padT + plotH * (1 - ratio);
                      const val = Math.round(maxChartVal * ratio);
                      return (
                        <g key={ratio}>
                          <line
                            x1={padL}
                            x2={chartW - padR}
                            y1={y}
                            y2={y}
                            stroke="#E2E8F0"
                            strokeWidth="1"
                          />
                          <text
                            x={padL - 8}
                            y={y + 4}
                            textAnchor="end"
                            className="fill-[#64748B] font-mono text-[10px]"
                          >
                            {val}
                          </text>
                        </g>
                      );
                    })}

                    {dailySeries.map((d, idx) => {
                      const x = getX(idx);
                      const barW = Math.min(
                        24,
                        Math.max(
                          8,
                          plotW / Math.max(dailySeries.length * 2, 4),
                        ),
                      );
                      const y = getY(d.estimated_usage);
                      const h = padT + plotH - y;
                      return (
                        <rect
                          key={`bar-${d.date}`}
                          x={x - barW / 2}
                          y={y}
                          width={barW}
                          height={Math.max(1, h)}
                          fill="#F6D620"
                          opacity={0.75}
                        />
                      );
                    })}

                    {dailySeries.length > 1 && (
                      <path
                        d={linePath}
                        fill="none"
                        stroke="#0155D0"
                        strokeWidth="2.5"
                        strokeLinejoin="round"
                      />
                    )}

                    {dailySeries.map((d, idx) => {
                      const x = getX(idx);
                      const y = getY(d.closing_stock);
                      const isActive =
                        selectedTrendIndex === idx ||
                        (selectedTrendIndex === null &&
                          idx === dailySeries.length - 1);
                      const showLabel =
                        dailySeries.length <= 8 ||
                        idx === 0 ||
                        idx === dailySeries.length - 1 ||
                        idx % Math.ceil(dailySeries.length / 6) === 0;

                      return (
                        <g
                          key={`pt-${d.date}`}
                          className="cursor-pointer"
                          onClick={() => setSelectedTrendIndex(idx)}
                          onMouseEnter={() => setSelectedTrendIndex(idx)}
                        >
                          <circle
                            cx={x}
                            cy={y}
                            r={isActive ? 5.5 : 4}
                            fill={d.stockout_count > 0 ? "#DC2626" : "#0155D0"}
                            stroke="#FFFFFF"
                            strokeWidth="1.5"
                          />
                          {showLabel && (
                            <text
                              x={x}
                              y={chartH - 8}
                              textAnchor="middle"
                              className="fill-[#64748B] font-mono text-[10px]"
                            >
                              {formatShortDate(d.date)}
                            </text>
                          )}
                        </g>
                      );
                    })}
                  </svg>
                </div>
              </div>
            )}
          </section>
        )}

        {/* ============================================================
            SECTION 3: RINGKASAN PEMAKAIAN PER BAHAN
           ============================================================ */}
        {activeSection === "usage" && (
          <section className="mt-6">
            <div className="flex flex-wrap items-end justify-between gap-4">
              <div>
                <h2 className="font-display text-xl font-extrabold tracking-tight text-[#0A2656]">
                  Ringkasan Pemakaian Bahan
                </h2>
                <p className="mt-1 text-sm text-[#64748B]">
                  Rekap estimasi pemakaian harian, sisa stok terakhir, dan
                  perkiraan daya tahan stok.
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                {(
                  [
                    ["all", "Semua"],
                    ["7", "7H"],
                    ["14", "14H"],
                    ["30", "30H"],
                  ] as const
                ).map(([preset, label]) => (
                  <button
                    key={preset}
                    type="button"
                    onClick={() => applyDatePreset(preset)}
                    className={`h-9 rounded-[4px] border px-3 font-mono text-xs font-semibold transition ${
                      datePreset === preset
                        ? "border-[#0155D0] bg-[#EEF4FF] text-[#0155D0]"
                        : "border-[#CBD5E1] bg-white text-[#64748B] hover:text-[#0A2656]"
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>
            </div>

            {usageByIngredient.length === 0 ? (
              <div className="mt-6 border-y border-[#E2E8F0] py-12 text-center text-xs text-[#64748B]">
                Belum ada data pemakaian bahan pada filter ini.
              </div>
            ) : (
              <>
                {/* Mobile Flat Ledger (< md) */}
                <div className="mt-6 divide-y divide-[#E2E8F0] border-y border-[#E2E8F0] md:hidden">
                  {usageByIngredient.map((row) => {
                    const daysLeft =
                      row.avg_daily_usage > 0
                        ? Math.floor(row.latest_stock / row.avg_daily_usage)
                        : 0;
                    return (
                      <button
                        key={row.ingredient_id}
                        type="button"
                        onClick={() =>
                          handleInspectIngredientTrend(row.ingredient_id)
                        }
                        className="block w-full py-4 text-left transition hover:bg-[#FAFBFD]"
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div className="min-w-0">
                            <p className="truncate text-sm font-bold text-[#0A2656]">
                              {row.ingredient_name}
                            </p>
                            <p className="mt-0.5 font-mono text-[11px] text-[#64748B] tabular-nums">
                              {row.log_days} catatan · satuan {row.unit}
                            </p>
                          </div>
                          {row.stockout_days > 0 && (
                            <span className="shrink-0 rounded-[3px] bg-[#DC2626] px-1.5 py-0.5 font-mono text-[10px] font-bold text-white uppercase">
                              {row.stockout_days}x stockout
                            </span>
                          )}
                        </div>

                        <div className="mt-3 grid grid-cols-3 gap-2 font-mono text-xs tabular-nums">
                          <div>
                            <div className="text-[10px] text-[#64748B]">
                              Pakai / Hari
                            </div>
                            <div className="font-semibold text-[#0A2656]">
                              {formatNumber(row.avg_daily_usage)} {row.unit}
                            </div>
                          </div>
                          <div>
                            <div className="text-[10px] text-[#64748B]">
                              Stok Terakhir
                            </div>
                            <div className="font-bold text-[#0155D0]">
                              {formatNumber(row.latest_stock)} {row.unit}
                            </div>
                          </div>
                          <div>
                            <div className="text-[10px] text-[#64748B]">
                              Est. Tahan
                            </div>
                            <div
                              className={`font-semibold ${
                                daysLeft <= 1
                                  ? "text-[#DC2626]"
                                  : "text-[#0A2656]"
                              }`}
                            >
                              ~{daysLeft} hari
                            </div>
                          </div>
                        </div>
                      </button>
                    );
                  })}
                </div>

                {/* Desktop Table (>= md) */}
                <div className="mt-6 hidden overflow-x-auto md:block">
                  <div className="min-w-[680px]">
                    <div className="grid grid-cols-[minmax(200px,1.4fr)_110px_110px_110px_90px] items-center gap-x-4 border-b border-[#0A2656] pb-3 text-xs font-medium text-[#64748B]">
                      <span>Bahan Baku</span>
                      <span className="text-right">Pakai / Hari</span>
                      <span className="text-right">Stok Terakhir</span>
                      <span className="text-right">Est. Tahan</span>
                      <span className="text-right">Stockout</span>
                    </div>

                    <div className="divide-y divide-[#E2E8F0] border-b border-[#E2E8F0]">
                      {usageByIngredient.map((row) => {
                        const daysLeft =
                          row.avg_daily_usage > 0
                            ? Math.floor(row.latest_stock / row.avg_daily_usage)
                            : 0;
                        return (
                          <button
                            key={row.ingredient_id}
                            type="button"
                            onClick={() =>
                              handleInspectIngredientTrend(row.ingredient_id)
                            }
                            className="grid w-full grid-cols-[minmax(200px,1.4fr)_110px_110px_110px_90px] items-center gap-x-4 py-3.5 text-left text-sm transition hover:bg-[#FAFBFD]"
                          >
                            <div className="min-w-0">
                              <p className="truncate font-bold text-[#0A2656]">
                                {row.ingredient_name}
                              </p>
                              <p className="mt-0.5 font-mono text-[11px] text-[#64748B] tabular-nums">
                                {row.log_days} catatan · satuan {row.unit}
                              </p>
                            </div>

                            <span className="text-right font-mono text-sm text-[#0A2656] tabular-nums">
                              {formatNumber(row.avg_daily_usage)} {row.unit}
                            </span>

                            <span className="text-right font-mono text-sm font-bold text-[#0155D0] tabular-nums">
                              {formatNumber(row.latest_stock)} {row.unit}
                            </span>

                            <span
                              className={`text-right font-mono text-sm font-semibold tabular-nums ${
                                daysLeft <= 1
                                  ? "text-[#DC2626]"
                                  : "text-[#0A2656]"
                              }`}
                            >
                              ~{daysLeft} hari
                            </span>

                            <span className="text-right font-mono text-xs tabular-nums">
                              {row.stockout_days > 0 ? (
                                <span className="rounded-[3px] bg-[#DC2626] px-1.5 py-0.5 text-[10px] font-bold text-white uppercase">
                                  {row.stockout_days}x
                                </span>
                              ) : (
                                <span className="text-[#64748B]">0</span>
                              )}
                            </span>
                          </button>
                        );
                      })}
                    </div>
                  </div>
                </div>
              </>
            )}
          </section>
        )}

        {/* ============================================================
            SECTION 4: CATATAN BELANJA BESOK & PRIORITAS PESAN
           ============================================================ */}
        {activeSection === "summary" && (
          <section className="mt-6 space-y-8">
            <div className="border border-[#E2E8F0] bg-[#FAFBFD] p-5 sm:p-6">
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <h2 className="font-display text-xl font-extrabold tracking-tight text-[#0A2656]">
                  Catatan Belanja Besok
                </h2>
                <Link
                  href="/summary"
                  className="text-xs font-bold text-[#0155D0] hover:underline"
                >
                  Buka Ringkasan Lengkap →
                </Link>
              </div>

              {dailySummary ? (
                <>
                  <p className="mt-4 text-sm leading-relaxed whitespace-pre-line text-[#0A2656] sm:text-base">
                    {dailySummary.summary_text}
                  </p>
                  <p className="mt-4 font-mono text-[11px] text-[#64748B] tabular-nums">
                    Tanggal {dailySummary.summary_date} ·{" "}
                    {dailySummary.source === "gemini"
                      ? "Gemini AI"
                      : "Template otomatis"}
                  </p>
                </>
              ) : (
                <p className="mt-3 text-sm text-[#64748B]">
                  Ringkasan harian belum tersedia. Buka halaman{" "}
                  <Link href="/summary" className="text-[#0155D0] underline">
                    Ringkasan
                  </Link>{" "}
                  untuk memuat ulang.
                </p>
              )}
            </div>

            {/* Daftar singkat bahan prioritas */}
            <div>
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <h3 className="font-display text-lg font-extrabold tracking-tight text-[#0A2656]">
                  Bahan Prioritas Belanja ({priorityItems.length})
                </h3>
                <Link
                  href="/alerts"
                  className="text-xs font-bold text-[#0155D0] hover:underline"
                >
                  Buka &amp; Salin Daftar WA →
                </Link>
              </div>

              {priorityItems.length === 0 ? (
                <div className="mt-4 border-y border-[#E2E8F0] py-8 text-center text-xs text-[#64748B]">
                  Semua stok bahan baku dalam kondisi aman.
                </div>
              ) : (
                <div className="mt-4 divide-y divide-[#E2E8F0] border-y border-[#E2E8F0]">
                  {priorityItems.map((item) => (
                    <div
                      key={item.ingredient_id}
                      className="flex flex-wrap items-center justify-between gap-3 py-3.5"
                    >
                      <div className="flex items-center gap-2.5">
                        <span className="text-sm font-bold text-[#0A2656]">
                          {item.ingredient_name}
                        </span>
                        <StatusTag status={item.status} />
                      </div>
                      <span className="font-mono text-xs text-[#64748B] tabular-nums">
                        Sisa{" "}
                        <strong className="text-[#0A2656]">
                          {formatNumber(item.closing_stock)} {item.unit}
                        </strong>{" "}
                        · ROP {formatNumber(item.reorder_point)}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </section>
        )}

            {/* Data Notes */}
            {dashboard?.data_notes && (
              <p className="mt-10 border-t border-[#E2E8F0] pt-5 font-mono text-[11px] leading-relaxed text-[#64748B]">
                Catatan data: {dashboard.data_notes}
              </p>
            )}
          </div>
        </div>
      </div>
    </main>
  );
}
