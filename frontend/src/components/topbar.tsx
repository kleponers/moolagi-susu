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

  return (
    <header className="h-14 border-b border-[#E2E8F0] bg-white">
      <div className="mx-auto flex h-full max-w-6xl items-stretch justify-between gap-4 px-5 sm:px-8">
        <div className="flex items-stretch gap-5 overflow-x-auto sm:gap-8">
          <Link
            href={user?.role === "karyawan" ? "/stok" : "/dashboard"}
            className="flex shrink-0 items-center gap-2.5"
          >
            <span className="flex h-8 w-8 items-center justify-center rounded-[4px] bg-[#0155D0] font-display text-lg font-extrabold text-white select-none">
              m
            </span>
            <span className="font-display text-xl font-extrabold tracking-tight text-[#0155D0]">
              moolagi
            </span>
          </Link>

          <nav className="flex items-stretch gap-5 text-sm sm:gap-6">
            {visibleNav.map((n) => {
              const isActive = n.href === active;
              return (
                <Link
                  key={n.href}
                  href={n.href}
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

        <div className="flex shrink-0 items-center gap-4">
          <Link
            href="/panduan"
            className={`flex h-full items-center border-b-2 text-sm transition ${
              isGuideActive
                ? "border-[#0155D0] font-bold text-[#0A2656]"
                : "border-transparent font-medium text-[#64748B] hover:text-[#0A2656]"
            }`}
          >
            Panduan
          </Link>

          {user && (
            <div className="hidden items-center text-sm text-[#64748B] md:flex">
              {user.full_name} · {ROLE_LABEL[user.role] ?? user.role}
            </div>
          )}

          {onLogout && (
            <button
              type="button"
              onClick={onLogout}
              className="rounded-[4px] border border-[#CBD5E1] px-2.5 py-1 text-xs font-semibold text-[#0A2656] transition hover:bg-[#FAFBFD]"
            >
              Keluar
            </button>
          )}
        </div>
      </div>
    </header>
  );
}
