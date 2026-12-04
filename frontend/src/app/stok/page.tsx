"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import Topbar from "@/components/topbar";
import { clearAuth, getAuth } from "@/lib/auth-storage";
import { getIngredients } from "@/lib/api/ingredients";
import { getStockHistory, saveClosingStock } from "@/lib/api/stocks";
import { ApiError } from "@/lib/api/client";

import type { ClosingStockRecord, Ingredient, User } from "@/types/api";

type FilterTab = "all" | "utama" | "kemasan";

const PACKAGING_UNITS = new Set(["pack", "roll"]);

function formatWholeNumber(n: number): string {
  return Math.round(n).toLocaleString("id-ID", { maximumFractionDigits: 0 });
}

function formatDateHeader(isoDate: string): string {
  if (!isoDate) return "Closing Hari Ini";
  const [y, m, d] = isoDate.split("-").map(Number);
  if (!y || !m || !d) return `Closing ${isoDate}`;
  const dt = new Date(y, m - 1, d);
  return (
    "Closing " +
    dt.toLocaleDateString("id-ID", {
      weekday: "short",
      day: "numeric",
      month: "short",
    })
  );
}

function formatShortDate(isoDate: string): string {
  const [y, m, d] = isoDate.split("-").map(Number);
  if (!y || !m || !d) return isoDate;
  return new Date(y, m - 1, d).toLocaleDateString("id-ID", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

function formatTime(isoTs: string): string {
  const dt = new Date(isoTs);
  if (Number.isNaN(dt.getTime())) return "";
  return dt.toLocaleTimeString("id-ID", {
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function StokPage() {
  const router = useRouter();

  const [token, setToken] = useState("");
  const [user, setUser] = useState<User | null>(null);
  const [ingredients, setIngredients] = useState<Ingredient[]>([]);
  const [stockInputs, setStockInputs] = useState<Record<string, string>>({});
  const [logDate, setLogDate] = useState("");
  const [activeTab, setActiveTab] = useState<FilterTab>("all");

  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [invalidId, setInvalidId] = useState<string | null>(null);
  const [success, setSuccess] = useState("");

  // Riwayat stok closing
  const [history, setHistory] = useState<ClosingStockRecord[]>([]);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [historyError, setHistoryError] = useState("");
  const [historyIngredientFilter, setHistoryIngredientFilter] = useState("");

  const handleUnauthorized = useCallback(() => {
    clearAuth();
    router.replace("/login");
  }, [router]);

  const fetchIngredients = useCallback(
    async (accessToken: string) => {
      setLoading(true);
      setLoadError("");
      try {
        const response = await getIngredients(accessToken);
        setIngredients(response.items);
      } catch (err) {
        if (err instanceof ApiError && err.status === 401) {
          handleUnauthorized();
          return;
        }
        setLoadError(
          err instanceof Error
            ? err.message
            : "Gagal mengambil daftar bahan baku.",
        );
      } finally {
        setLoading(false);
      }
    },
    [handleUnauthorized],
  );

  const fetchHistory = useCallback(
    async (accessToken: string, ingredientId?: string) => {
      setHistoryLoading(true);
      setHistoryError("");
      try {
        const response = await getStockHistory(accessToken, {
          ingredient_id: ingredientId || undefined,
          limit: 30,
        });
        setHistory(response.items);
      } catch (err) {
        if (err instanceof ApiError && err.status === 401) {
          handleUnauthorized();
          return;
        }
        setHistoryError(
          err instanceof Error
            ? err.message
            : "Gagal mengambil riwayat stok closing.",
        );
      } finally {
        setHistoryLoading(false);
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

    const today = new Date();
    const localDate = [
      today.getFullYear(),
      String(today.getMonth() + 1).padStart(2, "0"),
      String(today.getDate()).padStart(2, "0"),
    ].join("-");

    async function init() {
      await Promise.resolve();
      setToken(accessToken);
      setUser(currentUser);
      setLogDate(localDate);
      await Promise.all([
        fetchIngredients(accessToken),
        fetchHistory(accessToken),
      ]);
    }

    init();
  }, [router, fetchIngredients, fetchHistory]);

  const filledCount = useMemo(() => {
    return ingredients.filter((ing) => {
      const val = stockInputs[ing.id];
      return (
        val !== undefined &&
        val.trim() !== "" &&
        /^\d+$/.test(val.trim()) &&
        Number.isInteger(Number(val)) &&
        Number(val) >= 0
      );
    }).length;
  }, [ingredients, stockInputs]);

  const visibleIngredients = useMemo(() => {
    if (activeTab === "all") return ingredients;
    if (activeTab === "kemasan") {
      return ingredients.filter(
        (i) =>
          PACKAGING_UNITS.has(i.unit.toLowerCase()) && i.id !== "ING-CHEESE",
      );
    }
    return ingredients.filter(
      (i) =>
        !PACKAGING_UNITS.has(i.unit.toLowerCase()) || i.id === "ING-CHEESE",
    );
  }, [ingredients, activeTab]);

  function handleStockChange(id: string, value: string) {
    // Hanya terima bilangan bulat non-negatif (tanpa desimal/tanda minus)
    const cleaned = value.replace(/[^\d]/g, "");
    setStockInputs((previous) => ({
      ...previous,
      [id]: cleaned,
    }));
    if (invalidId === id) setInvalidId(null);
    setError("");
    setSuccess("");
  }

  function adjustStock(ingredient: Ingredient, delta: number) {
    const raw = stockInputs[ingredient.id];
    const base =
      raw !== undefined && raw.trim() !== "" && /^\d+$/.test(raw.trim())
        ? Number(raw)
        : Math.round(ingredient.latest_closing_stock ?? 0);
    const next = Math.max(0, base + delta);
    handleStockChange(ingredient.id, String(next));
  }

  function handlePrefillFromLatest() {
    const next: Record<string, string> = {};
    for (const ing of ingredients) {
      if (ing.latest_closing_stock !== null) {
        next[ing.id] = String(Math.max(0, Math.round(ing.latest_closing_stock)));
      } else {
        next[ing.id] = "0";
      }
    }
    setStockInputs(next);
    setInvalidId(null);
    setError("");
    setSuccess("");
  }

  function handleLogout() {
    clearAuth();
    router.replace("/login");
  }

  function handleHistoryFilterChange(nextIngredientId: string) {
    setHistoryIngredientFilter(nextIngredientId);
    if (token) {
      fetchHistory(token, nextIngredientId);
    }
  }

  async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();

    setError("");
    setSuccess("");
    setInvalidId(null);

    if (!logDate) {
      setError("Tanggal pencatatan wajib diisi.");
      return;
    }

    if (ingredients.length === 0) {
      setError("Tidak ada bahan yang dapat dicatat.");
      return;
    }

    for (const ingredient of ingredients) {
      const value = stockInputs[ingredient.id];

      if (value === undefined || value.trim() === "") {
        setInvalidId(ingredient.id);
        setActiveTab("all");
        setError(`Stok ${ingredient.name} wajib diisi.`);
        return;
      }

      const numberValue = Number(value);

      if (
        !/^\d+$/.test(value.trim()) ||
        !Number.isInteger(numberValue) ||
        numberValue < 0
      ) {
        setInvalidId(ingredient.id);
        setActiveTab("all");
        setError(
          `Stok ${ingredient.name} harus berupa bilangan bulat (0, 1, 2, ...).`,
        );
        return;
      }
    }

    const payload = {
      log_date: logDate,
      items: ingredients.map((ingredient) => {
        const qty = Number(stockInputs[ingredient.id]);
        return {
          ingredient_id: ingredient.id,
          closing_stock: qty,
          is_stockout_day: qty === 0,
        };
      }),
    };

    try {
      setSaving(true);
      const response = await saveClosingStock(payload, token);
      const savedAt = new Date().toLocaleTimeString("id-ID", {
        hour: "2-digit",
        minute: "2-digit",
      });
      setSuccess(
        `${response.message} Total ${response.saved_count} bahan tersimpan pada pukul ${savedAt}.`,
      );
      await Promise.all([
        fetchIngredients(token),
        fetchHistory(token, historyIngredientFilter),
      ]);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        handleUnauthorized();
        return;
      }
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError("Terjadi kesalahan saat menyimpan. Silakan coba lagi.");
      }
    } finally {
      setSaving(false);
    }
  }

  if (loading && ingredients.length === 0) {
    return (
      <main className="min-h-screen bg-white text-[#0A2656]">
        <Topbar user={user} active="/stok" onLogout={handleLogout} />
        <div className="flex min-h-[70vh] flex-col items-center justify-center gap-3 px-5">
          <div className="h-6 w-6 animate-spin rounded-full border-2 border-[#E2E8F0] border-t-[#0155D0]" />
          <p className="font-mono text-xs text-[#64748B]">
            Memuat daftar bahan baku...
          </p>
        </div>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-[#FAFBFD] pb-24 text-[#0A2656] sm:pb-12">
      <Topbar user={user} active="/stok" onLogout={handleLogout} />

      <div className="mx-auto max-w-5xl sm:px-5 sm:pt-6 md:px-8">
        <div className="bg-white sm:border sm:border-[#E2E8F0]">
          {/* Compact Cobalt Header */}
          <header className="bg-[#0155D0] px-5 py-4 text-white">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h1 className="font-display text-lg leading-tight font-extrabold tracking-tight sm:text-xl">
                  {formatDateHeader(logDate)}
                </h1>
                <p className="mt-0.5 text-[11px] text-[#EEF4FF]">
                  {user?.full_name ?? "Dairysta"} · Satuan bulat outlet (ember,
                  liter, kg, bal, pack, roll)
                </p>
              </div>

              <div className="flex items-center gap-4">
                <div className="text-right tabular-nums">
                  <div className="font-mono text-base leading-none font-bold text-[#F6D620]">
                    {filledCount} / {ingredients.length}
                  </div>
                  <div className="mt-0.5 text-[10px] text-[#EEF4FF]">
                    terisi
                  </div>
                </div>

                <Link
                  href="/panduan"
                  className="inline-flex h-9 items-center rounded-[4px] border border-white/30 px-2.5 text-[11px] font-semibold text-white transition hover:bg-white/10"
                >
                  Panduan
                </Link>
              </div>
            </div>
          </header>

          {loadError && (
            <div
              role="alert"
              className="flex flex-wrap items-center justify-between gap-3 border-b border-[#DC2626] bg-[#FEF2F2] px-5 py-3 text-xs font-semibold text-[#DC2626]"
            >
              <span>{loadError}</span>
              <button
                type="button"
                onClick={() => fetchIngredients(token)}
                className="rounded-[4px] border border-[#DC2626] px-3 py-1.5 text-[11px] font-bold text-[#DC2626] transition hover:bg-[#DC2626] hover:text-white"
              >
                Coba Lagi
              </button>
            </div>
          )}

          <form onSubmit={handleSubmit}>
            {/* Date + Underline Filter Bar */}
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E2E8F0] bg-[#FAFBFD] px-5">
              <div className="flex items-center gap-5 text-xs font-bold">
                {(
                  [
                    ["all", `Semua (${ingredients.length})`],
                    ["utama", "Bahan Utama"],
                    ["kemasan", "Kemasan"],
                  ] as const
                ).map(([key, label]) => {
                  const isActive = activeTab === key;
                  return (
                    <button
                      key={key}
                      type="button"
                      onClick={() => setActiveTab(key)}
                      className={`min-h-11 border-b-2 py-3 transition ${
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

              <div className="flex flex-wrap items-center gap-2 py-2">
                <button
                  type="button"
                  onClick={handlePrefillFromLatest}
                  disabled={ingredients.length === 0 || saving}
                  className="h-9 rounded-[4px] border border-[#CBD5E1] bg-white px-2.5 text-[11px] font-semibold text-[#0A2656] transition hover:bg-[#EEF4FF] hover:text-[#0155D0] disabled:opacity-50"
                >
                  Isi dari stok terakhir
                </button>

                <label htmlFor="logDate" className="sr-only">
                  Tanggal pencatatan
                </label>
                <input
                  id="logDate"
                  type="date"
                  value={logDate}
                  onChange={(e) => setLogDate(e.target.value)}
                  className="h-9 rounded-[4px] border border-[#CBD5E1] bg-white px-2 font-mono text-xs text-[#0A2656] outline-none focus:border-[#0155D0]"
                  required
                />
              </div>
            </div>

            {/* Feedback Banners */}
            {error && (
              <div
                role="alert"
                className="flex items-center justify-between gap-3 border-b border-[#DC2626] bg-[#FEF2F2] px-5 py-3 text-xs font-semibold text-[#DC2626]"
              >
                <span>{error}</span>
                <button
                  type="button"
                  onClick={() => setError("")}
                  className="text-[11px] underline"
                >
                  Tutup
                </button>
              </div>
            )}

            {success && (
              <div
                role="status"
                className="flex items-center justify-between gap-3 border-b border-[#0155D0] bg-[#EEF4FF] px-5 py-3 text-xs font-semibold text-[#0155D0]"
              >
                <span>{success}</span>
                <button
                  type="button"
                  onClick={() => setSuccess("")}
                  className="text-[11px] underline"
                >
                  Tutup
                </button>
              </div>
            )}

            {/* Flat Closing Ledger */}
            {visibleIngredients.length === 0 ? (
              <div className="px-5 py-12 text-center text-xs text-[#64748B]">
                Belum ada data bahan pada kategori ini.
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2">
                {visibleIngredients.map((ingredient, idx) => {
                  const val = stockInputs[ingredient.id] ?? "";
                  const isFilled = val.trim() !== "";
                  const isInvalid = invalidId === ingredient.id;
                  const isLeftCol = idx % 2 === 0;

                  return (
                    <div
                      key={ingredient.id}
                      className={`flex items-center justify-between gap-3 border-b border-[#E2E8F0] px-5 py-3.5 transition ${
                        isLeftCol ? "md:border-r md:border-r-[#E2E8F0]" : ""
                      } ${
                        isInvalid
                          ? "bg-[#FEF2F2]/70"
                          : isFilled
                            ? "bg-white"
                            : "bg-[#FAFBFD]/60"
                      }`}
                    >
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-2">
                          <label
                            htmlFor={`stock-${ingredient.id}`}
                            className="truncate text-sm font-bold text-[#0A2656]"
                          >
                            {ingredient.name}
                          </label>
                          {ingredient.is_critical && (
                            <span className="shrink-0 rounded-[3px] bg-[#DC2626] px-1.5 py-0.5 text-[9px] font-bold tracking-wider text-white uppercase">
                              Kritis
                            </span>
                          )}
                        </div>
                        <p className="mt-0.5 truncate font-mono text-[11px] text-[#64748B] tabular-nums">
                          Terakhir:{" "}
                          {ingredient.latest_closing_stock !== null
                            ? `${formatWholeNumber(ingredient.latest_closing_stock)} ${ingredient.unit}`
                            : "-"}{" "}
                          · bilangan bulat ({ingredient.unit})
                        </p>
                      </div>

                      {/* Tactile Stepper: [ - | input + unit | + ] (>= 44px touch target) */}
                      <div
                        className={`flex shrink-0 items-center overflow-hidden rounded-[6px] border bg-white ${
                          isInvalid ? "border-[#DC2626]" : "border-[#CBD5E1]"
                        }`}
                      >
                        <button
                          type="button"
                          aria-label={`Kurangi ${ingredient.name}`}
                          onClick={() => adjustStock(ingredient, -1)}
                          className="flex h-11 w-11 items-center justify-center text-base font-bold text-[#0A2656] transition hover:bg-[#FAFBFD] active:bg-[#E2E8F0]"
                        >
                          −
                        </button>

                        <div className="flex h-11 w-20 flex-col items-center justify-center border-x border-[#E2E8F0] px-1">
                          <input
                            id={`stock-${ingredient.id}`}
                            type="text"
                            inputMode="numeric"
                            pattern="[0-9]*"
                            placeholder={
                              ingredient.latest_closing_stock !== null
                                ? String(
                                    Math.round(ingredient.latest_closing_stock),
                                  )
                                : "0"
                            }
                            value={val}
                            onChange={(e) =>
                              handleStockChange(ingredient.id, e.target.value)
                            }
                            className="w-full bg-transparent text-center font-mono text-sm font-bold text-[#0A2656] outline-none placeholder:text-[#94A3B8] tabular-nums"
                            required
                          />
                          <span className="text-[9px] leading-none font-medium text-[#64748B]">
                            {ingredient.unit}
                          </span>
                        </div>

                        <button
                          type="button"
                          aria-label={`Tambah ${ingredient.name}`}
                          onClick={() => adjustStock(ingredient, 1)}
                          className="flex h-11 w-11 items-center justify-center bg-[#EEF4FF] text-base font-bold text-[#0155D0] transition hover:bg-[#DCE9FF]"
                        >
                          +
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}

            {/* Sticky Bottom Action Bar */}
            <div className="fixed right-0 bottom-0 left-0 z-20 border-t border-[#E2E8F0] bg-[#FAFBFD] px-5 py-3.5 sm:static">
              <div className="mx-auto flex max-w-5xl items-center justify-between gap-3">
                <span className="hidden font-mono text-xs text-[#64748B] tabular-nums sm:inline">
                  {filledCount} dari {ingredients.length} bahan siap disimpan
                </span>
                <button
                  type="submit"
                  disabled={saving || ingredients.length === 0}
                  className="inline-flex h-11 w-full items-center justify-center gap-2 rounded-[6px] bg-[#0155D0] px-6 text-sm font-bold text-white transition hover:bg-[#0A2656] disabled:cursor-not-allowed disabled:opacity-50 sm:w-auto"
                >
                  {saving && (
                    <span className="h-4 w-4 animate-spin rounded-full border-2 border-white/30 border-t-white" />
                  )}
                  {saving ? "Menyimpan..." : "Simpan Stok Closing"}
                </button>
              </div>
            </div>
          </form>
        </div>

        {/* Riwayat Pencatatan Stok Closing */}
        <section className="mt-6 bg-white sm:border sm:border-[#E2E8F0]">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E2E8F0] px-5 py-4">
            <div>
              <h2 className="font-display text-lg font-extrabold tracking-tight text-[#0A2656]">
                Riwayat Pencatatan Stok
              </h2>
              <p className="mt-0.5 text-xs text-[#64748B]">
                Menampilkan 30 catatan stok closing terbaru dari server.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <label htmlFor="historyFilter" className="sr-only">
                Filter riwayat per bahan
              </label>
              <select
                id="historyFilter"
                value={historyIngredientFilter}
                onChange={(e) => handleHistoryFilterChange(e.target.value)}
                className="h-10 rounded-[4px] border border-[#CBD5E1] bg-white px-2.5 text-xs font-medium text-[#0A2656] outline-none focus:border-[#0155D0]"
              >
                <option value="">Semua bahan</option>
                {ingredients.map((ing) => (
                  <option key={ing.id} value={ing.id}>
                    {ing.name}
                  </option>
                ))}
              </select>

              <button
                type="button"
                onClick={() => fetchHistory(token, historyIngredientFilter)}
                disabled={historyLoading}
                className="h-10 rounded-[4px] border border-[#CBD5E1] bg-white px-3 text-xs font-semibold text-[#0A2656] transition hover:bg-[#FAFBFD] disabled:opacity-50"
              >
                {historyLoading ? "Memuat..." : "Muat Ulang"}
              </button>
            </div>
          </div>

          {historyError && (
            <div
              role="alert"
              className="flex flex-wrap items-center justify-between gap-3 border-b border-[#DC2626] bg-[#FEF2F2] px-5 py-3 text-xs font-semibold text-[#DC2626]"
            >
              <span>{historyError}</span>
              <button
                type="button"
                onClick={() => fetchHistory(token, historyIngredientFilter)}
                className="rounded-[4px] border border-[#DC2626] px-3 py-1 text-[11px] font-bold text-[#DC2626] hover:bg-[#DC2626] hover:text-white"
              >
                Coba Lagi
              </button>
            </div>
          )}

          {historyLoading ? (
            <div className="flex items-center justify-center gap-2.5 px-5 py-10">
              <div className="h-4 w-4 animate-spin rounded-full border-2 border-[#E2E8F0] border-t-[#0155D0]" />
              <span className="font-mono text-xs text-[#64748B]">
                Memuat riwayat stok...
              </span>
            </div>
          ) : history.length === 0 ? (
            <div className="px-5 py-10 text-center text-xs text-[#64748B]">
              Belum ada riwayat pencatatan stok untuk filter ini.
            </div>
          ) : (
            <div className="divide-y divide-[#E2E8F0]">
              {history.map((item) => (
                <div
                  key={item.id}
                  className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1.5 px-5 py-3.5"
                >
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <span className="truncate text-sm font-bold text-[#0A2656]">
                        {item.ingredient_name}
                      </span>
                      {item.is_stockout_day && (
                        <span className="shrink-0 rounded-[3px] bg-[#DC2626] px-1.5 py-0.5 text-[9px] font-bold tracking-wider text-white uppercase">
                          Habis
                        </span>
                      )}
                    </div>
                    <p className="mt-0.5 font-mono text-[11px] text-[#64748B] tabular-nums">
                      {formatShortDate(item.log_date)}
                      {item.created_at ? ` · ${formatTime(item.created_at)}` : ""}
                      {" · "}oleh {item.recorded_by}
                    </p>
                  </div>

                  <div className="text-right font-mono tabular-nums">
                    <div className="text-sm font-bold text-[#0A2656]">
                      {formatWholeNumber(item.closing_stock)} {item.unit}
                    </div>
                    {item.restock_qty > 0 && (
                      <div className="text-[11px] text-[#0155D0]">
                        +{formatWholeNumber(item.restock_qty)} {item.unit} restock
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </main>
  );
}
