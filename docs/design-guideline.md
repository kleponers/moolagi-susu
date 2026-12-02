# Moolagi Susu — Design Guideline & Anti-Slop Rules

Dokumen ini menjadi acuan visual tunggal untuk seluruh halaman frontend **Moolagi Susu** (`/login`, `/stok`, `/alerts`, `/summary`, `/dashboard`).

- **Figma UI System (Halaman `Moolagi Susu · UI System`):**
  https://www.figma.com/design/6RCa8ulS1UhSb029n1boqZ/Untitled?node-id=55-2
- **Inspirasi identitas:** `@moolagisusu` (Biru Kobalt + Putih Susu + Kuning Mentega) dipadukan gaya *Dairy Ledger / Craft POS* yang bersih, datar, dan cepat dibaca.

---

## 1. Palet Warna (Tokens)

Gunakan token CSS/Tailwind yang sudah terpasang di `frontend/src/app/globals.css`:

| Token | Hex | Kegunaan |
|---|---|---|
| `brand/cobalt` (`--color-cobalt`) | `#0155D0` | Tombol utama (CTA), tab aktif, brand wordmark, angka saran pesan |
| `brand/navy` (`--color-navy`) | `#0A2656` | Judul utama, teks penting, hover tombol utama |
| `brand/butter` (`--color-butter`) | `#F6D620` | Highlight editorial (mis. `4 bahan kritis`), tag `PESAN`, progres di header biru |
| `surface/white` | `#FFFFFF` | Kanvas utama halaman & tabel |
| `surface/milk-paper` (`--color-milk`) | `#FAFBFD` | Permukaan memo/baris sekunder |
| `surface/soft-blue` (`--color-soft-blue`) | `#EEF4FF` | Hover/aksen tombol `+` stepper |
| `border/hairline` (`--color-hairline`) | `#E2E8F0` | Sekat baris & pembatas 1px |
| `border/input` | `#CBD5E1` | Border input form |
| `text/muted` | `#64748B` | Label sekunder & metadata |
| `status/kritis` (`--color-kritis`) | `#DC2626` | Tag solid `KRITIS` & bar stok di bawah safety stock |

---

## 2. Tipografi (`next/font/google`)

Sudah terpasang di `frontend/src/app/layout.tsx`:

- **Display / Heading (`font-display`):** `Bricolage Grotesque` (Bold `700`, ExtraBold `800`, `tracking-tight`) — untuk judul halaman, wordmark `moolagi`, dan angka metrik besar.
- **UI & Body (`font-sans`):** `Plus Jakarta Sans` (`400`, `500`, `600`, `700`) — untuk label, deskripsi, tombol, dan teks tabel.
- **Angka, Rumus & Kode (`font-mono`):** `JetBrains Mono` (`400`, `500`, `700`) + wajib class `tabular-nums` untuk seluruh kolom stok, safety stock, ROP, saran pesan, jam, dan rumus ML.

---

## 3. Komponen Standar

- **Tag Status (persegi tegas `rounded-[3px]`, BUKAN pil pastel bertitik):**
  - `KRITIS` → `bg-[#DC2626] text-white text-[10px] font-bold tracking-wider uppercase px-1.5 py-0.5 rounded-[3px]`
  - `PESAN` → `bg-[#F6D620] text-[#0A2656] text-[10px] font-bold tracking-wider uppercase px-1.5 py-0.5 rounded-[3px]`
  - `Aman` → teks polos `text-[11px] font-semibold text-[#64748B]` (tanpa kotak latar).
- **Tombol Utama:** `rounded-[6px] bg-[#0155D0] hover:bg-[#0A2656] text-white font-bold`.
- **Navigasi Desktop (4 menu utama):** Top bar horizontal tipis `h-14` (`56px`) dengan border bawah `1px #E2E8F0` — bukan sidebar lebar 240px:
  1. `Input Stok` → `/stok` (semua role; Dairysta mobile/tablet ledger)
  2. `Pesan Ulang` → `/alerts` (CFO & Owner; daftar ROP + saran pesan + salin WA)
  3. `Ringkasan` → `/summary` (CFO & Owner; `GET /api/v1/summary/daily` lengkap + `GET /api/v1/summary/history`)
  4. `Dashboard` → `/dashboard` (CFO & Owner; KPI strip + grafik Stok vs ROP + preview *Catatan Belanja Besok* yang memakai endpoint `GET /api/v1/summary/daily` yang sama dengan tautan ke `/summary`)
- **Tab Filter:** Underline tab (`border-b-2 border-[#0155D0] text-[#0155D0]`), bukan pil bulat.

---

## 4. Daftar Larangan Anti-Slop (Wajib Diikuti Tim & AI Agent)

1. **Dilarang memakai eyebrow uppercase** di atas judul halaman (contoh salah: `MOOLAGI SUSU · PEMBELIAN`).
2. **Dilarang memakai pil pastel `rounded-full` dengan titik warna** (`• Kritis`, `• Perlu Pesan`).
3. **Dilarang memakai 4 kotak KPI kembar** (`rounded-2xl shadow-sm` seragam). Gunakan **strip angka horizontal** bersekat garis vertikal `1px #E2E8F0`.
4. **Dilarang memakai card-in-card** dan **garis kiri tebal (`border-l-4`)** di daftar stok/ROP. Gunakan **flat ledger** bersekat `divide-y divide-[#E2E8F0]`.
5. **Dilarang memakai gradien ungu/teal, glassmorphism, atau emoji sparkle (`✨`)** di label AI.
6. **Target sentuh minimal 44px** di halaman `/stok` agar Dairysta nyaman input dari HP saat closing.
