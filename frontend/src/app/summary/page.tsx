"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import Topbar from "@/components/topbar";
import { clearAuth, getAuth } from "@/lib/auth-storage";
import { getDailySummary, getSummaryHistory } from "@/lib/api/summary";

import type { DailySummary, User } from "@/types/api";

function formatDate(iso: string) {
  return new Date(iso + "T00:00:00").toLocaleDateString("id-ID", {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
  });
}

function formatTime(iso: string) {
  return new Date(iso).toLocaleTimeString("id-ID", {
    hour: "2-digit",
    minute: "2-digit",
  });
}

function sourceLabel(source: string) {
  return source === "gemini" ? "Gemini AI" : "Template otomatis";
}

export default function SummaryPage() {
  const router = useRouter();

  const [user, setUser] = useState<User | null>(null);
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
    const currentUser = auth.user;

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
        setUser(currentUser);
        setLoading(false);
      }
    }

    loadSummary();
  }, [router]);

  function handleLogout() {
    clearAuth();
    router.replace("/login");
  }

  function handleSelect(item: DailySummary) {
    setSummary(item);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  if (loading) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-white">
        <p className="font-mono text-xs text-[#64748B]">Memuat ringkasan...</p>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-white text-[#0A2656]">
      <Topbar user={user} active="/summary" onLogout={handleLogout} />

      <div className="mx-auto max-w-6xl px-5 pb-16 sm:px-8">
        {/* Heading */}
        <section className="pt-6 pb-6 sm:pt-10 sm:pb-8">
          <h1 className="font-display text-3xl leading-tight font-extrabold tracking-tight sm:text-5xl">
            {!summary ? (
              <span>Ringkasan Harian</span>
            ) : summary.alert_count > 0 ? (
              <span className="bg-[#F6D620] px-2.5">
                {summary.alert_count} bahan perlu dipesan
              </span>
            ) : (
              <span>Semua stok aman</span>
            )}
          </h1>

          {summary && (
            <p className="mt-3 text-sm text-[#64748B]">
              {formatDate(summary.summary_date)} · Disusun oleh{" "}
              {sourceLabel(summary.source)}
            </p>
          )}
        </section>

        {error && (
          <div
            role="alert"
            className="mb-4 rounded-[6px] border border-[#DC2626] bg-[#FEF2F2] px-4 py-3 text-xs font-semibold text-[#DC2626]"
          >
            {error}
          </div>
        )}

        {/* Ringkasan terpilih */}
        {summary && (
          <section className="border-y border-[#E2E8F0] py-8">
            <p className="w-full text-base leading-relaxed whitespace-pre-line text-[#0A2656] sm:text-lg">
              {summary.summary_text}
            </p>

            <p className="mt-5 font-mono text-[11px] text-[#64748B] tabular-nums">
              Dibuat pukul {formatTime(summary.created_at)}
            </p>

            {summary.source !== "gemini" && summary.fallback_reason && (
              <p className="mt-1 font-mono text-[11px] text-[#94A3B8]">
                {summary.fallback_reason}
              </p>
            )}
          </section>
        )}

        {/* Riwayat */}
        <section className="mt-12">
          <h2 className="font-display text-xl font-extrabold tracking-tight">
            Riwayat ringkasan
          </h2>
          <p className="mt-1 text-sm text-[#64748B]">
            Ketuk salah satu untuk membukanya di atas.
          </p>

          {history.length === 0 ? (
            <div className="mt-6 border-y border-[#E2E8F0] py-12 text-center text-xs text-[#64748B]">
              Belum ada riwayat ringkasan.
            </div>
          ) : (
            <div className="mt-6 divide-y divide-[#E2E8F0] border-y border-[#E2E8F0]">
              {history.map((item) => {
                const isActive = item.id === summary?.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => handleSelect(item)}
                    className={`block min-h-11 w-full px-2 py-4 text-left transition hover:bg-[#FAFBFD] ${
                      isActive ? "bg-[#FAFBFD]" : ""
                    }`}
                  >
                    <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
                      <span
                        className={`text-sm font-bold ${
                          isActive ? "text-[#0155D0]" : "text-[#0A2656]"
                        }`}
                      >
                        {formatDate(item.summary_date)}
                      </span>
                      <span className="font-mono text-[11px] text-[#64748B] tabular-nums">
                        {item.alert_count} perlu dipesan ·{" "}
                        {sourceLabel(item.source)}
                      </span>
                    </div>
                    <p className="mt-1 line-clamp-2 text-sm text-[#64748B]">
                      {item.summary_text}
                    </p>
                  </button>
                );
              })}
            </div>
          )}
        </section>
      </div>
    </main>
  );
}
