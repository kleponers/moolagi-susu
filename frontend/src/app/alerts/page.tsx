"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";

import Topbar from "@/components/topbar";
import { clearAuth, getAuth } from "@/lib/auth-storage";
import { getRopAlerts } from "@/lib/api/rop";

import type { RopAlertItem, RopAlertsResponse, User } from "@/types/api";

type FilterTab = "needs" | "kritis" | "all";

const ROW_GRID =
  "grid grid-cols-[minmax(220px,1fr)_96px_72px_72px_140px_84px] items-center gap-x-4";

const formatNumber = (n: number) =>
  n.toLocaleString("id-ID", { maximumFractionDigits: 2 });

function subLine(item: RopAlertItem): string {
  if (!item.needs_reorder) return `lead time ${item.lead_time_days} hari`;
  const method = item.method_used === "ml_prediction" ? "ML" : "MA";
  return `${item.avg_daily_demand.toFixed(2)}/hari × ${item.lead_time_days}h + ${item.safety_stock.toFixed(2)} [${method}]`;
}

function buildShoppingList(data: RopAlertsResponse): string {
  const line = (i: RopAlertItem) =>
    `- ${i.ingredient_name}: +${formatNumber(i.recommended_order_qty)} ${i.unit} (sisa ${formatNumber(i.closing_stock)})`;

  const kritis = data.items.filter((i) => i.status === "KRITIS");
  const perlu = data.items.filter((i) => i.status === "PERLU_PESAN");

  const parts = [`*[Moolagi Susu] Daftar Belanja (${data.calc_date})*`];
  if (kritis.length > 0) {
    parts.push("", "*KRITIS (pesan hari ini):*", ...kritis.map(line));
  }
  if (perlu.length > 0) {
    parts.push("", "*PERLU DIPESAN:*", ...perlu.map(line));
  }
  return parts.join("\n");
}

function StatusTag({ status }: { status: RopAlertItem["status"] }) {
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

export default function AlertsPage() {
  const router = useRouter();

  const [user, setUser] = useState<User | null>(null);
  const [data, setData] = useState<RopAlertsResponse | null>(null);
  const [activeTab, setActiveTab] = useState<FilterTab>("needs");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    const auth = getAuth();

    if (!auth?.token) {
      router.replace("/login");
      return;
    }

    const accessToken = auth.token;
    const currentUser = auth.user;

    async function loadAlerts() {
      try {
        const response = await getRopAlerts(accessToken);
        setData(response);
      } catch (err) {
        setError(
          err instanceof Error
            ? err.message
            : "Gagal mengambil daftar bahan perlu dipesan.",
        );
      } finally {
        setUser(currentUser);
        setLoading(false);
      }
    }

    loadAlerts();
  }, [router]);

  const items = useMemo(() => data?.items ?? [], [data]);
  const needsItems = useMemo(
    () => items.filter((i) => i.needs_reorder),
    [items],
  );
  const kritisItems = useMemo(
    () => items.filter((i) => i.status === "KRITIS"),
    [items],
  );

  const visibleItems =
    activeTab === "needs"
      ? needsItems
      : activeTab === "kritis"
        ? kritisItems
        : items;

  function handleLogout() {
    clearAuth();
    router.replace("/login");
  }

  async function handleCopy() {
    if (!data || needsItems.length === 0) return;
    try {
      await navigator.clipboard.writeText(buildShoppingList(data));
      setError("");
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setError("Gagal menyalin daftar belanja. Coba lagi.");
    }
  }

  if (loading) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-white">
        <p className="font-mono text-xs text-[#64748B]">
          Memuat daftar bahan...
        </p>
      </main>
    );
  }

  const criticalCount = data?.summary.critical_count ?? 0;
  const reorderCount = data?.summary.reorder_count ?? 0;

  return (
    <main className="min-h-screen bg-white text-[#0A2656]">
      <Topbar user={user} active="/alerts" onLogout={handleLogout} />

      <div className="mx-auto max-w-6xl px-5 pb-16 sm:px-8">
        {/* Heading */}
        <section className="flex flex-wrap items-end justify-between gap-4 pt-6 pb-6 sm:pt-10 sm:pb-8">
          <div>
            <h1 className="font-display text-3xl leading-tight font-extrabold tracking-tight sm:text-5xl">
              {criticalCount > 0 && (
                <span className="bg-[#F6D620] px-2.5">
                  {criticalCount} bahan kritis
                </span>
              )}
              {criticalCount > 0 && reorderCount > 0 && (
                <span className="mx-2">·</span>
              )}
              {reorderCount > 0 && <span>{reorderCount} perlu dipesan</span>}
              {criticalCount === 0 && reorderCount === 0 && (
                <span>Semua stok aman</span>
              )}
            </h1>

            {data && (
              <p className="mt-3 text-sm text-[#64748B]">
                Dihitung otomatis dari stok closing terakhir &{" "}
                {data.summary.ml_service_used
                  ? "prediksi ML 7 hari"
                  : "rata-rata pemakaian 7 hari"}{" "}
                ({data.summary.safe_count} bahan lain aman).
              </p>
            )}
          </div>

          <button
            type="button"
            onClick={handleCopy}
            disabled={needsItems.length === 0}
            className="h-11 w-full rounded-[6px] bg-[#0155D0] px-6 text-sm font-bold text-white transition hover:bg-[#0A2656] disabled:cursor-not-allowed disabled:opacity-50 sm:w-auto"
          >
            {copied ? "Tersalin" : "Salin daftar belanja WA"}
          </button>
        </section>

        {error && (
          <div
            role="alert"
            className="mb-4 rounded-[6px] border border-[#DC2626] bg-[#FEF2F2] px-4 py-3 text-xs font-semibold text-[#DC2626]"
          >
            {error}
          </div>
        )}

        {/* Underline Tabs */}
        <div className="flex items-center gap-6 overflow-x-auto border-b border-[#E2E8F0] text-sm font-bold sm:gap-8">
          {(
            [
              ["needs", `Perlu tindakan (${needsItems.length})`],
              ["kritis", `Kritis (${kritisItems.length})`],
              ["all", `Semua bahan (${items.length})`],
            ] as const
          ).map(([key, label]) => {
            const isActive = activeTab === key;
            return (
              <button
                key={key}
                type="button"
                onClick={() => setActiveTab(key)}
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

        {/* Mobile Flat Ledger (< md) */}
        <div className="mt-6 md:hidden">
          {visibleItems.length === 0 ? (
            <div className="border-y border-[#E2E8F0] py-12 text-center text-xs text-[#64748B]">
              {activeTab === "all"
                ? "Belum ada data bahan."
                : "Tidak ada bahan pada kategori ini."}
            </div>
          ) : (
            <div className="divide-y divide-[#E2E8F0] border-y border-[#E2E8F0]">
              {visibleItems.map((item) => (
                <div key={item.ingredient_id} className="py-4">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <p className="text-sm font-bold text-[#0A2656]">
                        {item.ingredient_name}
                      </p>
                      <p className="mt-0.5 font-mono text-[11px] text-[#94A3B8] tabular-nums">
                        {subLine(item)}
                      </p>
                    </div>
                    <div className="shrink-0">
                      <StatusTag status={item.status} />
                    </div>
                  </div>

                  <div className="mt-3 grid grid-cols-2 gap-x-4 gap-y-2 font-mono text-xs tabular-nums">
                    <div>
                      <span className="text-[#64748B]">Sisa: </span>
                      <span className="font-semibold text-[#0A2656]">
                        {formatNumber(item.closing_stock)} {item.unit}
                      </span>
                    </div>
                    <div>
                      <span className="text-[#64748B]">Saran: </span>
                      <span className="font-bold text-[#0155D0]">
                        {item.needs_reorder
                          ? `+${formatNumber(item.recommended_order_qty)} ${item.unit}`
                          : "—"}
                      </span>
                    </div>
                    <div>
                      <span className="text-[#64748B]">Safety: </span>
                      <span className="text-[#64748B]">
                        {formatNumber(item.safety_stock)}
                      </span>
                    </div>
                    <div>
                      <span className="text-[#64748B]">ROP: </span>
                      <span className="text-[#0A2656]">
                        {formatNumber(item.reorder_point)}
                      </span>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Desktop Flat Ledger (>= md) */}
        <div className="hidden overflow-x-auto md:block">
          <div className="min-w-[760px]">
            <div
              className={`${ROW_GRID} mt-8 border-b border-[#0A2656] pb-3 text-xs font-medium text-[#64748B]`}
            >
              <span>Bahan Baku</span>
              <span className="text-right">Sisa</span>
              <span className="text-right">Safety</span>
              <span className="text-right">ROP</span>
              <span className="text-right">Saran Pesan</span>
              <span className="text-right">Status</span>
            </div>

            {visibleItems.length === 0 ? (
              <div className="border-b border-[#E2E8F0] py-12 text-center text-xs text-[#64748B]">
                {activeTab === "all"
                  ? "Belum ada data bahan."
                  : "Tidak ada bahan pada kategori ini."}
              </div>
            ) : (
              <div className="divide-y divide-[#E2E8F0] border-b border-[#E2E8F0]">
                {visibleItems.map((item) => (
                  <div key={item.ingredient_id} className={`${ROW_GRID} py-4`}>
                    <div className="min-w-0">
                      <p className="truncate text-sm font-bold text-[#0A2656]">
                        {item.ingredient_name}
                      </p>
                      <p className="mt-0.5 truncate font-mono text-[11px] text-[#94A3B8] tabular-nums">
                        {subLine(item)}
                      </p>
                    </div>

                    <span className="text-right font-mono text-sm font-medium text-[#0A2656] tabular-nums">
                      {formatNumber(item.closing_stock)} {item.unit}
                    </span>

                    <span className="text-right font-mono text-sm text-[#94A3B8] tabular-nums">
                      {formatNumber(item.safety_stock)}
                    </span>

                    <span className="text-right font-mono text-sm text-[#0A2656] tabular-nums">
                      {formatNumber(item.reorder_point)}
                    </span>

                    <span className="text-right font-mono text-sm font-bold text-[#0155D0] tabular-nums">
                      {item.needs_reorder
                        ? `+${formatNumber(item.recommended_order_qty)} ${item.unit}`
                        : "—"}
                    </span>

                    <span className="text-right">
                      <StatusTag status={item.status} />
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </main>
  );
}
