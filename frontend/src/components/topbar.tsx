import Link from "next/link";

import type { User } from "@/types/api";

const ROLE_LABEL: Record<string, string> = {
  karyawan: "Karyawan",
  cfo: "Pembelian",
  owner: "Pemilik",
};

const NAV = [
  { href: "/stok", label: "Input Stok" },
  { href: "/alerts", label: "Pesan Ulang" },
  { href: "/summary", label: "Ringkasan" },
];

export default function Topbar({
  user,
  active,
}: {
  user: User | null;
  active: string;
}) {
  return (
    <header className="h-14 border-b border-[#E2E8F0] bg-white">
      <div className="mx-auto flex h-full max-w-6xl items-stretch justify-between gap-4 px-5 sm:px-8">
        <div className="flex items-stretch gap-6 overflow-x-auto sm:gap-8">
          <div className="flex shrink-0 items-center gap-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-[4px] bg-[#0155D0] font-display text-lg font-extrabold text-white select-none">
              m
            </span>
            <span className="font-display text-xl font-extrabold tracking-tight text-[#0155D0]">
              moolagi
            </span>
          </div>

          <nav className="flex items-stretch gap-5 text-sm sm:gap-6">
            {NAV.map((n) => {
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

        {user && (
          <div className="hidden shrink-0 items-center text-sm text-[#64748B] md:flex">
            {user.full_name} · {ROLE_LABEL[user.role] ?? user.role}
          </div>
        )}
      </div>
    </header>
  );
}
