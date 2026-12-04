"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { login } from "@/lib/api/auth";
import { ApiError } from "@/lib/api/client";
import { saveAuth } from "@/lib/auth-storage";

type FieldErrors = { username?: string; password?: string };

export default function LoginPage() {
  const router = useRouter();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setFormError("");

    const errs: FieldErrors = {};
    if (!username.trim()) errs.username = "Username wajib diisi.";
    if (!password) errs.password = "Kata sandi wajib diisi.";
    setFieldErrors(errs);
    if (Object.keys(errs).length > 0) return;

    setLoading(true);
    try {
      const res = await login({ username: username.trim(), password });
      saveAuth(res);
      router.replace(res.user.role === "karyawan" ? "/stok" : "/dashboard");
    } catch (err) {
      if (err instanceof ApiError) {
        const mapped: FieldErrors = {};
        err.details.forEach((d) => {
          if (d.field === "username" || d.field === "password") {
            mapped[d.field] = d.message;
          }
        });
        setFieldErrors(mapped);
        setFormError(err.message);
      } else {
        setFormError("Terjadi kesalahan. Silakan coba lagi.");
      }
    } finally {
      setLoading(false);
    }
  }

  const inputBase =
    "w-full h-11 rounded-[6px] border px-3 text-sm text-[#0A2656] bg-white outline-none transition focus:border-[#0155D0] focus:ring-2 focus:ring-[#0155D0]/15";

  return (
    <main className="min-h-screen flex flex-col bg-white text-[#0A2656]">
      {/* Top Cobalt accent bar */}
      <div className="h-1.5 w-full bg-[#0155D0]" />

      <div className="flex-1 flex items-center justify-center px-6 py-12">
        <form
          onSubmit={handleSubmit}
          noValidate
          className="w-full max-w-[380px] space-y-6"
        >
          {/* Brand Header */}
          <div className="flex items-center justify-between border-b border-[#E2E8F0] pb-5">
            <div className="flex items-center gap-2.5">
              <span className="flex h-8 w-8 items-center justify-center rounded-[4px] bg-[#0155D0] font-display text-lg font-extrabold text-white select-none">
                m
              </span>
              <span className="font-display text-xl font-extrabold tracking-tight text-[#0155D0]">
                moolagi
              </span>
            </div>
            <span className="font-mono text-[11px] text-[#64748B]">
              Purple Corner · IPB
            </span>
          </div>

          {/* Greeting */}
          <header className="space-y-1.5">
            <h1 className="font-display text-3xl font-extrabold tracking-tight text-[#0A2656]">
              Halo, Dairysta.
            </h1>
            <p className="text-xs text-[#64748B]">
              Masuk untuk catat stok closing atau cek daftar belanja.
            </p>
          </header>

          {formError && (
            <div
              role="alert"
              className="rounded-[6px] border border-[#DC2626] bg-[#FEF2F2] px-3.5 py-3 text-xs font-medium text-[#DC2626]"
            >
              {formError}
            </div>
          )}

          <div className="space-y-4">
            <div>
              <label
                htmlFor="username"
                className="mb-1.5 block text-xs font-bold text-[#0A2656]"
              >
                Username
              </label>
              <input
                id="username"
                type="text"
                autoComplete="username"
                placeholder="karyawan / cfo / owner"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                aria-invalid={!!fieldErrors.username}
                className={`${inputBase} ${
                  fieldErrors.username ? "border-[#DC2626]" : "border-[#CBD5E1]"
                }`}
              />
              {fieldErrors.username && (
                <p className="mt-1.5 text-xs font-medium text-[#DC2626]">
                  {fieldErrors.username}
                </p>
              )}
            </div>

            <div>
              <label
                htmlFor="password"
                className="mb-1.5 block text-xs font-bold text-[#0A2656]"
              >
                Kata sandi
              </label>
              <input
                id="password"
                type="password"
                autoComplete="current-password"
                placeholder="Masukkan kata sandi"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                aria-invalid={!!fieldErrors.password}
                className={`${inputBase} ${
                  fieldErrors.password ? "border-[#DC2626]" : "border-[#CBD5E1]"
                }`}
              />
              {fieldErrors.password && (
                <p className="mt-1.5 text-xs font-medium text-[#DC2626]">
                  {fieldErrors.password}
                </p>
              )}
            </div>

            <button
              type="submit"
              disabled={loading}
              className="h-11 w-full rounded-[6px] bg-[#0155D0] text-sm font-bold text-white transition hover:bg-[#0A2656] disabled:cursor-not-allowed disabled:opacity-60"
            >
              {loading ? "Memproses..." : "Masuk"}
            </button>
          </div>

          <footer className="flex items-center justify-between border-t border-[#E2E8F0] pt-4 text-xs text-[#64748B]">
            <span>Operasional Senin–Jumat</span>
            <span className="font-mono text-[11px] font-medium text-[#0155D0]">
              17 bahan aktif
            </span>
          </footer>
        </form>
      </div>
    </main>
  );
}
