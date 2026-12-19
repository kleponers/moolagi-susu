"use client";

import { useEffect, useId, useRef, useState } from "react";
import Link from "next/link";

import type { Role, User } from "@/types/api";

const ROLE_LABEL: Record<string, string> = {
  karyawan: "Karyawan",
  cfo: "Pembelian",
  owner: "Pemilik",
};

const NAV: Array<{ href: string; label: string; roles: Role[] }> = [
  { href: "/stok", label: "Input Stok", roles: ["karyawan", "cfo", "owner"] },
  { href: "/alerts", label: "Pesan Ulang", roles: ["cfo", "owner"] },
  { href: "/summary", label: "Ringkasan", roles: ["cfo", "owner"] },
  { href: "/dashboard", label: "Dashboard", roles: ["cfo", "owner"] },
];

export default function Topbar({
  user,
  active,
  onLogout,
}: {
  user: User | null;
  active: string;
  onLogout?: () => void;
}) {
  const visibleNav = user
    ? NAV.filter((n) => n.roles.includes(user.role))
    : NAV;

  const isGuideActive = active === "/panduan";
  const drawerLinks = [
    ...visibleNav,
    {
      href: "/panduan",
      label: "Panduan",
      roles: ["karyawan", "cfo", "owner"] as Role[],
    },
  ];

  const drawerId = useId();
  const drawerRef = useRef<HTMLDialogElement | null>(null);
  const [isOpen, setIsOpen] = useState(false);

  function openDrawer() {
    const drawer = drawerRef.current;
    if (!drawer) return;
    if (!drawer.open) {
      drawer.showModal();
    }
    setIsOpen(true);
  }

  function closeDrawer() {
    const drawer = drawerRef.current;
    if (drawer?.open) {
      drawer.close();
    }
    setIsOpen(false);
  }

  // Pastikan drawer selalu tertutup saat berpindah halaman
  useEffect(() => {
    const drawer = drawerRef.current;
    if (drawer?.open) {
      drawer.close();
    }
  }, [active]);

  const homeHref = user?.role === "karyawan" ? "/stok" : "/dashboard";

  return (
    <>
      <header className="sticky top-0 z-30 h-14 border-b border-[#E2E8F0] bg-white">
        <div className="mx-auto flex h-full max-w-6xl items-stretch justify-between gap-3 px-4 sm:px-8">
          <div className="flex min-w-0 items-stretch gap-3 md:gap-8">
            <button
              type="button"
              onClick={openDrawer}
              aria-label="Buka menu navigasi"
              aria-expanded={isOpen}
              aria-controls={drawerId}
              className="my-auto inline-flex min-h-11 min-w-11 shrink-0 cursor-pointer items-center justify-center rounded-[4px] border border-[#CBD5E1] text-[#0A2656] transition hover:bg-[#FAFBFD] md:hidden"
            >
              <svg
                aria-hidden="true"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                className="h-5 w-5"
              >
                <path d="M4 7h16M4 12h16M4 17h16" />
              </svg>
            </button>

            <Link
              href={homeHref}
              className="flex shrink-0 items-center gap-2.5"
            >
              <span className="flex h-8 w-8 items-center justify-center rounded-[4px] bg-[#0155D0] font-display text-lg font-extrabold text-white select-none">
                m
              </span>
              <span className="font-display text-xl font-extrabold tracking-tight text-[#0155D0]">
                moolagi
              </span>
            </Link>

            <nav
              aria-label="Navigasi utama"
              className="hidden items-stretch gap-5 text-sm md:flex md:gap-6"
            >
              {visibleNav.map((n) => {
                const isActive = n.href === active;
                return (
                  <Link
                    key={n.href}
                    href={n.href}
                    aria-current={isActive ? "page" : undefined}
                    className={`flex shrink-0 items-center border-b-2 transition ${
                      isActive
                        ? "border-[#0155D0] font-bold text-[#0A2656]"
                        : "border-transparent font-medium text-[#64748B] hover:text-[#0A2656]"
                    }`}
                  >
                    {n.label}
                  </Link>
                );
              })}
            </nav>
          </div>

          <div className="flex shrink-0 items-center gap-3 md:gap-4">
            <Link
              href="/panduan"
              aria-current={isGuideActive ? "page" : undefined}
              className={`hidden h-full items-center border-b-2 text-sm transition md:flex ${
                isGuideActive
                  ? "border-[#0155D0] font-bold text-[#0A2656]"
                  : "border-transparent font-medium text-[#64748B] hover:text-[#0A2656]"
              }`}
            >
              Panduan
            </Link>

            {user && (
              <div className="hidden items-center text-sm text-[#64748B] lg:flex">
                {user.full_name} · {ROLE_LABEL[user.role] ?? user.role}
              </div>
            )}

            {user && (
              <span className="font-mono text-[11px] font-semibold text-[#64748B] md:hidden">
                {ROLE_LABEL[user.role] ?? user.role}
              </span>
            )}

            {onLogout && (
              <button
                type="button"
                onClick={onLogout}
                className="min-h-9 cursor-pointer rounded-[4px] border border-[#CBD5E1] px-2.5 py-1 text-xs font-semibold text-[#0A2656] transition hover:bg-[#FAFBFD]"
              >
                Keluar
              </button>
            )}
          </div>
        </div>
      </header>

      {/* Mobile Navigation Drawer */}
      <dialog
        ref={drawerRef}
        id={drawerId}
        className="moolagi-drawer"
        aria-label="Menu navigasi Moolagi"
        onClose={() => setIsOpen(false)}
        onClick={(event) => {
          if (event.target === drawerRef.current) {
            closeDrawer();
          }
        }}
      >
        <nav className="moolagi-drawer-sheet" aria-label="Menu halaman">
          <div className="flex h-14 items-center justify-between border-b border-[#E2E8F0] px-4">
            <Link
              href={homeHref}
              onClick={closeDrawer}
              className="flex items-center gap-2.5"
            >
              <span className="flex h-8 w-8 items-center justify-center rounded-[4px] bg-[#0155D0] font-display text-lg font-extrabold text-white select-none">
                m
              </span>
              <span className="font-display text-xl font-extrabold tracking-tight text-[#0155D0]">
                moolagi
              </span>
            </Link>

            <button
              type="button"
              autoFocus
              onClick={closeDrawer}
              aria-label="Tutup menu"
              className="inline-flex min-h-11 min-w-11 cursor-pointer items-center justify-center rounded-[4px] border border-[#CBD5E1] text-[#0A2656] transition hover:bg-[#FAFBFD]"
            >
              <svg
                aria-hidden="true"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                className="h-5 w-5"
              >
                <path d="M6 6l12 12M18 6L6 18" />
              </svg>
            </button>
          </div>

          <ul className="divide-y divide-[#E2E8F0] px-3 py-2">
            {drawerLinks.map((n) => {
              const isActive = n.href === active;
              return (
                <li key={n.href}>
                  <Link
                    href={n.href}
                    onClick={closeDrawer}
                    aria-current={isActive ? "page" : undefined}
                    className={`flex min-h-11 items-center justify-between border-l-2 px-3 py-3 text-sm transition ${
                      isActive
                        ? "border-[#0155D0] bg-[#EEF4FF] font-bold text-[#0155D0]"
                        : "border-transparent font-medium text-[#0A2656] hover:bg-[#FAFBFD]"
                    }`}
                  >
                    <span>{n.label}</span>
                    {isActive && (
                      <span className="font-mono text-[10px] font-bold tracking-wider uppercase">
                        Aktif
                      </span>
                    )}
                  </Link>
                </li>
              );
            })}
          </ul>

          <div className="border-t border-[#E2E8F0] bg-[#FAFBFD] p-4">
            {user && (
              <div className="mb-3">
                <p className="text-xs font-bold text-[#0A2656]">
                  {user.full_name}
                </p>
                <p className="font-mono text-[11px] text-[#64748B]">
                  Peran: {ROLE_LABEL[user.role] ?? user.role}
                </p>
              </div>
            )}

            {onLogout && (
              <button
                type="button"
                onClick={() => {
                  closeDrawer();
                  onLogout();
                }}
                className="min-h-11 w-full cursor-pointer rounded-[6px] border border-[#CBD5E1] bg-white px-4 text-sm font-semibold text-[#0A2656] transition hover:bg-[#EEF4FF]"
              >
                Keluar
              </button>
            )}
          </div>
        </nav>
      </dialog>
    </>
  );
}
