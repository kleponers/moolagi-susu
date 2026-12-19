"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import Topbar from "@/components/topbar";
import { clearAuth, getAuth } from "@/lib/auth-storage";

import type { User } from "@/types/api";

type GuideTab = "stok" | "rop" | "satuan";

const WHOLE_UNITS = [
  {
    bahan: "Es Krim Vanila",
    satuan: "ember",
    step: "1 ember",
    catatan: "1 ember = 8 liter. Catat dalam bilangan bulat (0, 1, 2, ...).",
  },
  {
    bahan: "Susu Pasteurisasi",
    satuan: "liter",
    step: "1 liter",
    catatan: "Hitung total liter tersisa di chiller saat closing (bilangan bulat).",
  },
  {
    bahan: "Powder Minuman & Crumble",
    satuan: "kg",
    step: "1 kg",
    catatan: "Hitung sisa dalam satuan bulat kg (0, 1, 2, ...).",
  },
  {
    bahan: "Es Batu",
    satuan: "bal",
    step: "1 bal",
    catatan: "1 bal = 10 kg. Isi 0 jika habis di akhir shift.",
  },
  {
    bahan: "Susu Kental Manis (SKM)",
    satuan: "kaleng",
    step: "1 kaleng",
    catatan: "Hitung jumlah kaleng utuh yang tersisa.",
  },
  {
    bahan: "Cup 14oz/22oz, Lid Dome, Sedotan, Plastik T, Cheese Foam",
    satuan: "pack",
    step: "1 pack",
    catatan: "Cup 1 pack = 50 pcs. Hitung jumlah pack utuh yang tersisa.",
  },
  {
    bahan: "Lid Sealer",
    satuan: "roll",
    step: "1 roll",
    catatan: "Isi 0 jika roll terakhir sedang terpasang di mesin.",
  },
];

export default function PanduanPage() {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [activeTab, setActiveTab] = useState<GuideTab>("stok");

  useEffect(() => {
    let active = true;
    Promise.resolve().then(() => {
      if (!active) return;
      const auth = getAuth();
      if (auth?.user) {
        setUser(auth.user);
      }
    });
    return () => {
      active = false;
    };
  }, []);

  function handleLogout() {
    clearAuth();
    router.replace("/login");
  }

  return (
    <main className="min-h-screen bg-white text-[#0A2656]">
      <Topbar
        user={user}
        active="/panduan"
        onLogout={user ? handleLogout : undefined}
      />

      <div className="mx-auto max-w-5xl px-5 pb-16 sm:px-8">
        {/* Heading */}
        <section className="flex flex-wrap items-end justify-between gap-4 pt-6 pb-6 sm:pt-10 sm:pb-8">
          <div>
            <h1 className="font-display text-3xl leading-tight font-extrabold tracking-tight sm:text-5xl">
              Panduan Penggunaan Singkat
            </h1>
            <p className="mt-3 text-sm text-[#64748B]">
              Langkah cepat mencatat stok closing untuk karyawan dan cara
              membaca sinyal ROP untuk tim pembelian &amp; pemilik Moolagi Susu.
            </p>
          </div>

          <div className="flex w-full flex-wrap items-center gap-2.5 sm:w-auto">
            <Link
              href="/stok"
              className="inline-flex h-11 flex-1 items-center justify-center rounded-[6px] bg-[#0155D0] px-5 text-sm font-bold text-white transition hover:bg-[#0A2656] sm:flex-none"
            >
              Mulai Input Stok
            </Link>
            {user && user.role !== "karyawan" && (
              <Link
                href="/dashboard"
                className="inline-flex h-11 flex-1 items-center justify-center rounded-[6px] border border-[#CBD5E1] px-4 text-sm font-semibold text-[#0A2656] transition hover:bg-[#FAFBFD] sm:flex-none"
              >
                Ke Dashboard
              </Link>
            )}
          </div>
        </section>

        {/* Underline Tabs */}
        <div className="flex items-center gap-6 overflow-x-auto border-b border-[#E2E8F0] text-sm font-bold sm:gap-8">
          {(
            [
              ["stok", "1. Cara Catat Stok"],
              ["rop", "2. Cara Baca Sinyal ROP"],
              ["satuan", "3. Daftar Satuan Bulat"],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => setActiveTab(key)}
              className={`min-h-11 shrink-0 border-b-2 py-3 transition ${
                activeTab === key
                  ? "border-[#0155D0] text-[#0155D0]"
                  : "border-transparent text-[#64748B] hover:text-[#0A2656]"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        {/* Tab 1: Langkah Catat Stok */}
        {activeTab === "stok" && (
          <section className="mt-8">
            <h2 className="font-display text-xl font-extrabold tracking-tight">
              Langkah Catat Stok Closing (Karyawan / Dairysta)
            </h2>
            <p className="mt-1 text-sm text-[#64748B]">
              Dilakukan setiap selesai operasional outlet agar sistem bisa
              menghitung kebutuhan belanja besok secara otomatis.
            </p>

            <div className="mt-6 divide-y divide-[#E2E8F0] border-y border-[#E2E8F0]">
              <div className="flex gap-4 py-5">
                <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-[4px] bg-[#0155D0] font-mono text-sm font-bold text-white">
                  1
                </span>
                <div>
                  <h3 className="text-sm font-bold text-[#0A2656]">
                    Buka menu Input Stok &amp; cek tanggal closing
                  </h3>
                  <p className="mt-1 text-sm leading-relaxed text-[#64748B]">
                    Tanggal otomatis terisi hari ini. Kamu bisa memakai tab{" "}
                    <span className="font-semibold text-[#0A2656]">
                      Bahan Utama
                    </span>{" "}
                    dan{" "}
                    <span className="font-semibold text-[#0A2656]">
                      Kemasan
                    </span>{" "}
                    agar pengecekan lebih rapi.
                  </p>
                </div>
              </div>

              <div className="flex gap-4 py-5">
                <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-[4px] bg-[#0155D0] font-mono text-sm font-bold text-white">
                  2
                </span>
                <div>
                  <h3 className="text-sm font-bold text-[#0A2656]">
                    Masukkan sisa stok fisik memakai satuan bulat
                  </h3>
                  <p className="mt-1 text-sm leading-relaxed text-[#64748B]">
                    Gunakan tombol{" "}
                    <span className="font-mono font-bold text-[#0A2656]">
                      −
                    </span>{" "}
                    dan{" "}
                    <span className="font-mono font-bold text-[#0155D0]">
                      +
                    </span>{" "}
                    atau ketik langsung angkanya. Jika ingin cepat, tekan{" "}
                    <span className="font-semibold text-[#0A2656]">
                      Isi dari stok terakhir
                    </span>{" "}
                    lalu ubah bahan yang berkurang saja. Isi{" "}
                    <span className="font-mono font-bold text-[#0A2656]">
                      0
                    </span>{" "}
                    bila bahan habis (jangan dikosongkan).
                  </p>
                </div>
              </div>

              <div className="flex gap-4 py-5">
                <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-[4px] bg-[#0155D0] font-mono text-sm font-bold text-white">
                  3
                </span>
                <div>
                  <h3 className="text-sm font-bold text-[#0A2656]">
                    Tekan &ldquo;Simpan Stok Closing&rdquo; &amp; cek riwayat
                  </h3>
                  <p className="mt-1 text-sm leading-relaxed text-[#64748B]">
                    Tunggu sampai muncul pesan konfirmasi berwarna biru di atas
                    daftar bahan. Catatan terbaru akan langsung muncul di bagian{" "}
                    <span className="font-semibold text-[#0A2656]">
                      Riwayat Pencatatan Stok
                    </span>{" "}
                    di bawah form.
                  </p>
                </div>
              </div>
            </div>

            <div className="mt-6 border border-[#E2E8F0] bg-[#FAFBFD] p-4 text-xs leading-relaxed text-[#64748B]">
              <span className="font-bold text-[#0A2656]">Tips saat error:</span>{" "}
              Jika muncul kotak merah bertuliskan bahan wajib diisi, lengkapi
              bahan yang ditandai garis merah lalu tekan Simpan kembali. Jika
              koneksi internet terputus, periksa sinyal lalu ulangi klik Simpan.
            </div>
          </section>
        )}

        {/* Tab 2: Cara Baca Sinyal ROP */}
        {activeTab === "rop" && (
          <section className="mt-8">
            <h2 className="font-display text-xl font-extrabold tracking-tight">
              Cara Membaca Sinyal ROP (Pembelian / CFO &amp; Pemilik)
            </h2>
            <p className="mt-1 text-sm text-[#64748B]">
              Sistem menghitung otomatis batas pesan ulang (Reorder Point) dari
              stok closing terakhir, lama kirim supplier, dan pola pemakaian
              harian.
            </p>

            {/* 3 Status Sinyal */}
            <div className="mt-6 divide-y divide-[#E2E8F0] border-y border-[#E2E8F0]">
              <div className="flex flex-wrap items-start justify-between gap-3 py-4">
                <div className="flex items-center gap-3">
                  <span className="rounded-[3px] bg-[#DC2626] px-2 py-0.5 text-[10px] font-bold tracking-wider text-white uppercase">
                    Kritis
                  </span>
                  <span className="text-sm font-bold text-[#0A2656]">
                    Sisa stok di bawah Safety Stock (atau habis)
                  </span>
                </div>
                <p className="text-sm text-[#64748B]">
                  Prioritas utama — segera pesan hari ini agar outlet tidak
                  kehabisan bahan.
                </p>
              </div>

              <div className="flex flex-wrap items-start justify-between gap-3 py-4">
                <div className="flex items-center gap-3">
                  <span className="rounded-[3px] bg-[#F6D620] px-2 py-0.5 text-[10px] font-bold tracking-wider text-[#0A2656] uppercase">
                    Pesan
                  </span>
                  <span className="text-sm font-bold text-[#0A2656]">
                    Sisa stok ≤ ROP (Reorder Point)
                  </span>
                </div>
                <p className="text-sm text-[#64748B]">
                  Jadwalkan pembelian sesuai kolom{" "}
                  <span className="font-semibold text-[#0155D0]">
                    Saran Pesan
                  </span>{" "}
                  sebelum stok menyentuh batas kritis.
                </p>
              </div>

              <div className="flex flex-wrap items-start justify-between gap-3 py-4">
                <div className="flex items-center gap-3">
                  <span className="w-14 text-xs font-semibold text-[#64748B]">
                    Aman
                  </span>
                  <span className="text-sm font-bold text-[#0A2656]">
                    Sisa stok masih di atas ROP
                  </span>
                </div>
                <p className="text-sm text-[#64748B]">
                  Belum perlu belanja hari ini. Pantau kembali setelah closing
                  berikutnya.
                </p>
              </div>
            </div>

            {/* Rumus & Istilah */}
            <div className="mt-8 border border-[#E2E8F0] bg-[#FAFBFD] p-5">
              <h3 className="font-display text-base font-extrabold text-[#0A2656]">
                Rumus Singkat ROP
              </h3>
              <p className="mt-2 font-mono text-sm font-bold text-[#0155D0] tabular-nums">
                ROP = (Rata-rata Pemakaian Harian × Lead Time) + Safety Stock
              </p>
              <ul className="mt-3 space-y-1.5 text-sm text-[#64748B]">
                <li>
                  <span className="font-semibold text-[#0A2656]">
                    Lead Time:
                  </span>{" "}
                  lama pengiriman dari supplier (misal 1–3 hari).
                </li>
                <li>
                  <span className="font-semibold text-[#0A2656]">
                    Safety Stock (SS):
                  </span>{" "}
                  stok cadangan untuk berjaga-jaga saat penjualan mendadak
                  ramai.
                </li>
                <li>
                  <span className="font-semibold text-[#0A2656]">
                    Saran Pesan:
                  </span>{" "}
                  jumlah rekomendasi pembelian (dalam satuan bulat) agar stok
                  kembali di atas batas aman.
                </li>
              </ul>
            </div>

            {/* Rutinitas Harian CFO / Owner */}
            <div className="mt-8">
              <h3 className="font-display text-base font-extrabold text-[#0A2656]">
                Alur Cepat Harian Pembelian &amp; Pemilik
              </h3>
              <ol className="mt-3 list-decimal space-y-2 pl-5 text-sm text-[#64748B]">
                <li>
                  Buka{" "}
                  <Link
                    href="/dashboard"
                    className="font-semibold text-[#0155D0] underline"
                  >
                    Dashboard
                  </Link>{" "}
                  untuk melihat ringkasan KPI, grafik Stok vs ROP, dan tren
                  pemakaian bahan.
                </li>
                <li>
                  Buka{" "}
                  <Link
                    href="/alerts"
                    className="font-semibold text-[#0155D0] underline"
                  >
                    Pesan Ulang
                  </Link>{" "}
                  lalu klik{" "}
                  <span className="font-semibold text-[#0A2656]">
                    Salin daftar belanja WA
                  </span>{" "}
                  untuk mengirim pesanan ke supplier.
                </li>
                <li>
                  Buka{" "}
                  <Link
                    href="/summary"
                    className="font-semibold text-[#0155D0] underline"
                  >
                    Ringkasan
                  </Link>{" "}
                  untuk membaca rangkuman kondisi stok harian dan riwayatnya.
                </li>
              </ol>
            </div>
          </section>
        )}

        {/* Tab 3: Daftar Satuan Bulat */}
        {activeTab === "satuan" && (
          <section className="mt-8">
            <h2 className="font-display text-xl font-extrabold tracking-tight">
              Acuan Satuan Bulat Outlet Moolagi Susu
            </h2>
            <p className="mt-1 text-sm text-[#64748B]">
              Seluruh pencatatan stok closing menggunakan satuan fisik yang
              mudah dihitung di outlet tanpa timbangan gram.
            </p>

            {/* Mobile Flat Ledger (< md) */}
            <div className="mt-6 divide-y divide-[#E2E8F0] border-y border-[#E2E8F0] md:hidden">
              {WHOLE_UNITS.map((row) => (
                <div key={row.bahan} className="py-4">
                  <div className="flex items-baseline justify-between gap-2">
                    <span className="text-sm font-bold text-[#0A2656]">
                      {row.bahan}
                    </span>
                    <span className="shrink-0 font-mono text-xs font-bold text-[#0155D0]">
                      {row.satuan} ({row.step})
                    </span>
                  </div>
                  <p className="mt-1.5 text-xs leading-relaxed text-[#64748B]">
                    {row.catatan}
                  </p>
                </div>
              ))}
            </div>

            {/* Desktop Table (>= md) */}
            <div className="mt-6 hidden overflow-x-auto md:block">
              <div className="min-w-[600px]">
                <div className="grid grid-cols-[minmax(180px,1.2fr)_80px_96px_minmax(220px,1.5fr)] gap-4 border-b border-[#0A2656] pb-3 text-xs font-medium text-[#64748B]">
                  <span>Kelompok Bahan</span>
                  <span>Satuan</span>
                  <span>Step +/-</span>
                  <span>Keterangan Hitung</span>
                </div>

                <div className="divide-y divide-[#E2E8F0] border-b border-[#E2E8F0]">
                  {WHOLE_UNITS.map((row) => (
                    <div
                      key={row.bahan}
                      className="grid grid-cols-[minmax(180px,1.2fr)_80px_96px_minmax(220px,1.5fr)] items-start gap-4 py-3.5 text-sm"
                    >
                      <span className="font-bold text-[#0A2656]">
                        {row.bahan}
                      </span>
                      <span className="font-mono font-bold text-[#0155D0]">
                        {row.satuan}
                      </span>
                      <span className="font-mono text-xs text-[#64748B] tabular-nums">
                        {row.step}
                      </span>
                      <span className="text-xs leading-relaxed text-[#64748B]">
                        {row.catatan}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </section>
        )}
      </div>
    </main>
  );
}
