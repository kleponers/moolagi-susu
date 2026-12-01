"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";

import { clearAuth, getAuth } from "@/lib/auth-storage";
import { getIngredients } from "@/lib/api/ingredients";
import { saveClosingStock } from "@/lib/api/stocks";
import { ApiError } from "@/lib/api/client";

import type { Ingredient } from "@/types/api";

type FilterTab = "all" | "utama" | "kemasan";

const PACKAGING_UNITS = new Set(["pack", "roll"]);

function getStepForUnit(unit: string): number {
  const normalized = unit.toLowerCase();
  if (normalized === "kg" || normalized === "ember") return 0.5;
  return 1;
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

export default function StokPage() {
  const router = useRouter();

  const [token, setToken] = useState("");
  const [userName, setUserName] = useState("Dairysta");
  const [ingredients, setIngredients] = useState<Ingredient[]>([]);
  const [stockInputs, setStockInputs] = useState<Record<string, string>>({});
  const [logDate, setLogDate] = useState("");
  const [activeTab, setActiveTab] = useState<FilterTab>("all");

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    const auth = getAuth();

    if (!auth?.token) {
      router.replace("/login");
      return;
    }

    const accessToken = auth.token;
    setToken(accessToken);
    if (auth.user?.full_name) {
      setUserName(auth.user.full_name);
    }

    const today = new Date();
    const localDate = [
      today.getFullYear(),
      String(today.getMonth() + 1).padStart(2, "0"),
      String(today.getDate()).padStart(2, "0"),
    ].join("-");

    setLogDate(localDate);

    async function loadIngredients() {
      try {
        const response = await getIngredients(accessToken);
        setIngredients(response.items);
      } catch (err) {
        setError(
          err instanceof Error
            ? err.message
            : "Gagal mengambil daftar bahan."
        );
      } finally {
        setLoading(false);
      }
    }

    loadIngredients();
  }, [router]);

  const filledCount = useMemo(() => {
    return ingredients.filter((ing) => {
      const val = stockInputs[ing.id];
      return val !== undefined && val.trim() !== "" && Number.isFinite(Number(val));
    }).length;
  }, [ingredients, stockInputs]);

  const visibleIngredients = useMemo(() => {
    if (activeTab === "all") return ingredients;
    if (activeTab === "kemasan") {
      return ingredients.filter((i) =>
        PACKAGING_UNITS.has(i.unit.toLowerCase())
      );
    }
    return ingredients.filter(
      (i) => !PACKAGING_UNITS.has(i.unit.toLowerCase())
    );
  }, [ingredients, activeTab]);

  function handleStockChange(id: string, value: string) {
    setStockInputs((previous) => ({
      ...previous,
      [id]: value,
    }));
    setError("");
    setSuccess("");
  }

  function adjustStock(ingredient: Ingredient, delta: number) {
    const raw = stockInputs[ingredient.id];
    const base =
      raw !== undefined && raw.trim() !== "" && Number.isFinite(Number(raw))
        ? Number(raw)
        : ingredient.latest_closing_stock ?? 0;
    const next = Math.max(0, Math.round((base + delta) * 100) / 100);
    handleStockChange(ingredient.id, String(next));
  }

  function handleLogout() {
    clearAuth();
    router.replace("/login");
  }

  async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();

    setError("");
    setSuccess("");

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
        setError(`Stok ${ingredient.name} wajib diisi.`);
        return;
      }

      const numberValue = Number(value);

      if (!Number.isFinite(numberValue) || numberValue < 0) {
        setError(
          `Stok ${ingredient.name} harus berupa angka nol atau lebih.`
        );
        return;
      }
    }

    const payload = {
      log_date: logDate,
      items: ingredients.map((ingredient) => ({
        ingredient_id: ingredient.id,
        closing_stock: Number(stockInputs[ingredient.id]),
      })),
    };

    try {
      setSaving(true);
      const response = await saveClosingStock(payload, token);
      setSuccess(
        `${response.message} Total ${response.saved_count} bahan berhasil dicatat.`
      );
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError("Terjadi kesalahan. Silakan coba lagi.");
      }
    } finally {
      setSaving(false);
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

  return (
    <main className="min-h-screen bg-[#FAFBFD] text-[#0A2656] pb-24 sm:px-4 sm:py-6 md:px-6 md:py-8">
      <div className="mx-auto max-w-5xl bg-white sm:border sm:border-[#E2E8F0]">
        {/* Compact Cobalt Header */}
        <header className="bg-[#0155D0] px-5 py-4 text-white">
          <div className="flex items-center justify-between gap-3">
            <div>
              <h1 className="font-display text-lg font-extrabold leading-tight tracking-tight">
                {formatDateHeader(logDate)}
              </h1>
              <p className="mt-0.5 text-[11px] text-[#EEF4FF]">
                {userName} · Purple Corner
              </p>
            </div>

            <div className="flex items-center gap-4">
              <div className="text-right tabular-nums">
                <div className="font-mono text-base font-bold text-[#F6D620] leading-none">
                  {filledCount} / {ingredients.length}
                </div>
                <div className="mt-0.5 text-[10px] text-[#EEF4FF]">terisi</div>
              </div>

              <button
                type="button"
                onClick={handleLogout}
                className="rounded-[4px] border border-white/25 px-2.5 py-1.5 text-[11px] font-semibold text-white transition hover:bg-white/10"
              >
                Keluar
              </button>
            </div>
          </div>
        </header>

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
                    className={`border-b-2 py-3 transition ${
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

            <div className="py-2">
              <label htmlFor="logDate" className="sr-only">
                Tanggal pencatatan
              </label>
              <input
                id="logDate"
                type="date"
                value={logDate}
                onChange={(e) => setLogDate(e.target.value)}
                className="h-8 rounded-[4px] border border-[#CBD5E1] bg-white px-2 font-mono text-xs text-[#0A2656] outline-none focus:border-[#0155D0]"
                required
              />
            </div>
          </div>

          {/* Feedback Banners */}
          {error && (
            <div
              role="alert"
              className="border-b border-[#DC2626] bg-[#FEF2F2] px-5 py-3 text-xs font-semibold text-[#DC2626]"
            >
              {error}
            </div>
          )}

          {success && (
            <div
              role="status"
              className="border-b border-[#0155D0] bg-[#EEF4FF] px-5 py-3 text-xs font-semibold text-[#0155D0]"
            >
              {success}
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
                const step = getStepForUnit(ingredient.unit);
                const isLeftCol = idx % 2 === 0;

                return (
                  <div
                    key={ingredient.id}
                    className={`flex items-center justify-between gap-3 border-b border-[#E2E8F0] px-5 py-3.5 transition ${
                      isLeftCol ? "md:border-r md:border-r-[#E2E8F0]" : ""
                    } ${isFilled ? "bg-white" : "bg-[#FAFBFD]/60"}`}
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
                        Kemarin:{" "}
                        {ingredient.latest_closing_stock !== null
                          ? `${ingredient.latest_closing_stock} ${ingredient.unit}`
                          : "-"}{" "}
                        · {ingredient.code}
                      </p>
                    </div>

                    {/* Tactile Stepper: [ - | input + unit | + ] */}
                    <div className="flex shrink-0 items-center overflow-hidden rounded-[6px] border border-[#CBD5E1] bg-white">
                      <button
                        type="button"
                        aria-label={`Kurangi ${ingredient.name}`}
                        onClick={() => adjustStock(ingredient, -step)}
                        className="flex h-11 w-10 items-center justify-center text-base font-bold text-[#0A2656] transition hover:bg-[#FAFBFD] active:bg-[#E2E8F0]"
                      >
                        −
                      </button>

                      <div className="flex h-11 w-20 flex-col items-center justify-center border-x border-[#E2E8F0] px-1">
                        <input
                          id={`stock-${ingredient.id}`}
                          type="number"
                          min="0"
                          step="any"
                          inputMode="decimal"
                          placeholder={
                            ingredient.latest_closing_stock !== null
                              ? String(ingredient.latest_closing_stock)
                              : "0"
                          }
                          value={val}
                          onChange={(e) =>
                            handleStockChange(ingredient.id, e.target.value)
                          }
                          className="w-full bg-transparent text-center font-mono text-sm font-bold text-[#0A2656] outline-none placeholder:text-[#94A3B8] tabular-nums"
                          required
                        />
                        <span className="text-[9px] leading-none text-[#64748B]">
                          {ingredient.unit}
                        </span>
                      </div>

                      <button
                        type="button"
                        aria-label={`Tambah ${ingredient.name}`}
                        onClick={() => adjustStock(ingredient, step)}
                        className="flex h-11 w-10 items-center justify-center bg-[#EEF4FF] text-base font-bold text-[#0155D0] transition hover:bg-[#DCE9FF]"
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
          <div className="fixed right-0 bottom-0 left-0 border-t border-[#E2E8F0] bg-[#FAFBFD] px-5 py-3.5 sm:static">
            <div className="mx-auto flex max-w-5xl items-center justify-between gap-3">
              <span className="hidden font-mono text-xs text-[#64748B] tabular-nums sm:inline">
                {filledCount} dari {ingredients.length} bahan siap disimpan
              </span>
              <button
                type="submit"
                disabled={saving || ingredients.length === 0}
                className="h-11 w-full rounded-[6px] bg-[#0155D0] px-6 text-sm font-bold text-white transition hover:bg-[#0A2656] disabled:cursor-not-allowed disabled:opacity-50 sm:w-auto"
              >
                {saving ? "Menyimpan..." : "Simpan Stok Closing"}
              </button>
            </div>
          </div>
        </form>
      </div>
    </main>
  );
}
