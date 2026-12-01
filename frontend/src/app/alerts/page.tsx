"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { getAuth } from "@/lib/auth-storage";
import { getRopAlerts } from "@/lib/api/rop";

import type { RopAlertsResponse, RopStatus } from "@/types/api";

const STATUS_STYLE: Record<
  RopStatus,
  { label: string; badge: string; card: string }
> = {
  KRITIS: {
    label: "Kritis",
    badge: "bg-red-50 text-red-700",
    card: "border-red-200",
  },
  PERLU_PESAN: {
    label: "Perlu Dipesan",
    badge: "bg-amber-50 text-amber-700",
    card: "border-amber-200",
  },
  AMAN: {
    label: "Aman",
    badge: "bg-emerald-50 text-emerald-700",
    card: "border-slate-200",
  },
};

const formatNumber = (n: number) =>
  n.toLocaleString("id-ID", { maximumFractionDigits: 2 });

export default function AlertsPage() {
  const router = useRouter();

  const [data, setData] = useState<RopAlertsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const auth = getAuth();

    if (!auth?.token) {
      router.replace("/login");
      return;
    }

    const accessToken = auth.token;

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
        setLoading(false);
      }
    }

    loadAlerts();
  }, [router]);

  if (loading) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-slate-50">
        <p className="text-sm text-slate-500">Memuat daftar bahan...</p>
      </main>
    );
  }

  const items = data?.items ?? [];

  return (
    <main className="min-h-screen bg-slate-50 px-4 py-6 sm:px-6 lg:px-10">
      <div className="mx-auto max-w-5xl">
        <header className="mb-8">
          <p className="mb-2 text-sm font-medium text-emerald-700">
            MOOLAGI SUSU · PEMBELIAN
          </p>

          <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
            Daftar Bahan Perlu Dipesan
          </h1>

          <p className="mt-2 text-sm text-slate-500">
            Bahan dengan stok di bawah atau sama dengan titik pemesanan (ROP)
            ditandai agar segera dipesan.
          </p>
        </header>

        {error && (
          <div
            role="alert"
            className="mb-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
          >
            {error}
          </div>
        )}

        {data && (
          <section className="mb-6 flex flex-wrap gap-2">
            <span className="rounded-full bg-red-50 px-3 py-1 text-xs font-semibold text-red-700">
              {data.summary.critical_count} kritis
            </span>
            <span className="rounded-full bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-700">
              {data.summary.reorder_count} perlu dipesan
            </span>
            <span className="rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700">
              {data.summary.safe_count} aman
            </span>
          </section>
        )}

        <section>
          {items.length === 0 ? (
            <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500">
              Belum ada data bahan.
            </div>
          ) : (
            <div className="space-y-3">
              {items.map((item) => {
                const style = STATUS_STYLE[item.status] ?? STATUS_STYLE.AMAN;

                return (
                  <div
                    key={item.ingredient_id}
                    className={`rounded-2xl border bg-white p-4 shadow-sm ${style.card}`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="font-semibold text-slate-900">
                          {item.ingredient_name}
                        </h3>

                      </div>

                      <span
                        className={`rounded-full px-3 py-1 text-xs font-semibold ${style.badge}`}
                      >
                        {style.label}
                      </span>
                    </div>

                    <div className="mt-3 grid grid-cols-2 gap-3 text-sm text-slate-600 sm:grid-cols-4">
                      <p>
                        Stok terakhir:{" "}
                        <span className="font-semibold text-slate-900">
                          {formatNumber(item.closing_stock)} {item.unit}
                        </span>
                      </p>
                      <p>
                        Safety Stock:{" "}
                        <span className="font-semibold text-slate-900">
                          {formatNumber(item.safety_stock)} {item.unit}
                        </span>
                      </p>
                      <p>
                        ROP:{" "}
                        <span className="font-semibold text-slate-900">
                          {formatNumber(item.reorder_point)} {item.unit}
                        </span>
                      </p>
                      <p>
                        Saran pesan:{" "}
                        <span className="font-semibold text-slate-900">
                          {item.needs_reorder
                            ? `${formatNumber(item.recommended_order_qty)} ${item.unit}`
                            : "-"}
                        </span>
                      </p>
                    </div>

                    <p className="mt-3 text-xs text-slate-500">
                      {item.formula_explanation}
                    </p>
                  </div>
                );
              })}
            </div>
          )}
        </section>
      </div>
    </main>
  );
}
