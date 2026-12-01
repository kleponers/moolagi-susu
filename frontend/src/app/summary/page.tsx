"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { getAuth } from "@/lib/auth-storage";
import { getDailySummary, getSummaryHistory } from "@/lib/api/summary";

import type { DailySummary } from "@/types/api";

function formatDate(iso: string) {
  return new Date(iso + "T00:00:00").toLocaleDateString("id-ID", {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
  });
}

function sourceLabel(source: string) {
  return source === "gemini" ? "Gemini AI" : "Template otomatis";
}

export default function SummaryPage() {
  const router = useRouter();

  const [summary, setSummary] = useState<DailySummary | null>(null);
  const [history, setHistory] = useState<DailySummary[]>([]);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const auth = getAuth();

    if (!auth?.token) {
      router.replace("/login");
      return;
    }

    const accessToken = auth.token;

    async function loadSummary() {
      try {
        const [today, past] = await Promise.all([
          getDailySummary(accessToken),
          getSummaryHistory(accessToken),
        ]);
        setSummary(today);
        setHistory(past.items);
      } catch (err) {
        setError(
          err instanceof Error
            ? err.message
            : "Gagal mengambil ringkasan harian.",
        );
      } finally {
        setLoading(false);
      }
    }

    loadSummary();
  }, [router]);

  if (loading) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-slate-50">
        <p className="text-sm text-slate-500">Memuat ringkasan...</p>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-slate-50 px-4 py-6 sm:px-6 lg:px-10">
      <div className="mx-auto max-w-5xl">
        <header className="mb-8">
          <p className="mb-2 text-sm font-medium text-emerald-700">
            MOOLAGI SUSU · PEMILIK
          </p>

          <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
            Ringkasan Harian
          </h1>

          <p className="mt-2 text-sm text-slate-500">
            Ringkasan kondisi stok bahan baku hari ini.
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

        {summary && (
          <section className="mb-8 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-lg font-bold text-slate-900">
                {formatDate(summary.summary_date)}
              </h2>

              <span className="rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700">
                {sourceLabel(summary.source)}
              </span>
            </div>

            <p className="whitespace-pre-line text-sm leading-relaxed text-slate-700">
              {summary.summary_text}
            </p>

            <p className="mt-3 text-xs text-slate-500">
              {summary.alert_count} bahan perlu dipesan
            </p>
          </section>
        )}

        <section>
          <div className="mb-4">
            <h2 className="text-lg font-bold text-slate-900">
              Riwayat Ringkasan
            </h2>
            <p className="mt-1 text-sm text-slate-500">
              Ringkasan hari-hari sebelumnya.
            </p>
          </div>

          {history.length === 0 ? (
            <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500">
              Belum ada riwayat ringkasan.
            </div>
          ) : (
            <div className="space-y-3">
              {history.map((item) => (
                <div
                  key={item.id}
                  className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="font-semibold text-slate-900">
                      {formatDate(item.summary_date)}
                    </h3>

                    <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600">
                      {sourceLabel(item.source)}
                    </span>
                  </div>

                  <p className="mt-2 text-sm text-slate-600">
                    {item.summary_text}
                  </p>

                  <p className="mt-2 text-xs text-slate-500">
                    {item.alert_count} bahan perlu dipesan
                  </p>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </main>
  );
}
