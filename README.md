# Moolagi Susu — Sistem Pencatatan & Peringatan Stok Bahan Baku

**Tim Capstone:** A26-CS226 (Program Asah 2026 — Dicoding x GoTo)  
**UMKM Mitra:** Moolagi Susu (Kantin Purple Corner, Kampus IPB Dramaga, Bogor)  
**Judul Use Case:** *Digitalisasi Pencatatan dan Peringatan Stok Bahan Baku untuk Mencegah Menu Kehabisan di Moolagi Susu*

---

## Ringkasan Masalah & Pengguna Sasaran

Moolagi Susu sebelumnya mencatat stok *closing* harian secara manual melalui Google Form di tablet outlet dan mengirimkannya lewat WhatsApp tanpa terhubung dengan data penjualan maupun waktu tunggu (*lead time*) pemasok (1–2 hari). Akibatnya, bahan baku kritis seperti es krim vanila dan susu sempat kehabisan 1–2 kali per minggu.

Aplikasi web prototipe (MVP) ini dibangun untuk tiga pengguna utama di Moolagi Susu:
- **Karyawan Outlet (`karyawan`):** mencatat sisa stok 17 bahan baku saat *closing* lewat tombol stepper `+/-` yang ramah tablet/HP.
- **Bagian Pembelian / CFO (`cfo`):** memantau daftar pesan ulang berbasis *Safety Stock* dan *Reorder Point* (ROP), dasbor grafik stok, serta menerima peringatan otomatis via WhatsApp.
- **Pemilik Usaha (`owner`):** memantau seluruh dasbor, ringkasan harian berbahasa natural dari Gemini AI, serta konfigurasi parameter asumsi.

## Ringkasan Arsitektur

```text
[Tablet / Browser: Next.js + Tailwind]
                │  REST JSON + JWT Bearer
                ▼
[Backend Utama: Python FastAPI] ──────────► [PostgreSQL via Supabase]
       │                     │
       │ POST /predict       │ Server-side call (API key di server)
       ▼                     ▼
[ML Service: FastAPI]   [Gemini API + fallback template]
                             │
                             ▼
                  [Notifikasi WhatsApp: Fonnte + fallback wa.me]
```

## Tautan Deploy

| Layanan | Platform | URL | Tautan Tambahan |
|---|---|---|---|
| Frontend (aplikasi web) | Vercel | [moolagi-susu.vercel.app](https://moolagi-susu.vercel.app) | - |
| Backend API | Render | [moolagi-backend.onrender.com](https://moolagi-backend.onrender.com) | [Swagger UI (`/docs`)](https://moolagi-backend.onrender.com/docs)<br>[Health Check (`/health`)](https://moolagi-backend.onrender.com/health) |
| ML Service | Render | [moolagi-ml-service.onrender.com](https://moolagi-ml-service.onrender.com) | [Swagger UI (`/docs`)](https://moolagi-ml-service.onrender.com/docs)<br>[Health Check (`/health`)](https://moolagi-ml-service.onrender.com/health) |

> **Catatan:** Layanan backend dan ML memakai *free tier* sehingga dapat *sleep* bila 15 menit tidak diakses; permintaan pertama dapat memakan waktu sekitar 30-60 detik. Untuk mencoba versi *deploy*, lihat informasi peran akun pada bagian [**Akun Demo & Hak Akses**](#akun-demo--hak-akses) di bawah.

## Struktur Repositori

| Folder | Isi | Penanggung Jawab |
|---|---|---|
| `frontend/` | Aplikasi web Next.js 16 + Tailwind CSS (input stok, alerts, summary, dasbor, panduan) | Naura, Rafiqi, Kevin, Nabil |
| `backend/` | REST API utama Python FastAPI (JWT RBAC, stok, ROP, jembatan ML, Gemini AI & Fonnte WA) | Kevin, Rafiqi, Faizah |
| `ml-service/` | Layanan REST API terpisah untuk model prediksi pemakaian bahan (`/health`, `/predict`) | Faizah |
| `ds/` | Generator data simulasi 1 tahun, EDA, perhitungan & validasi Safety Stock / ROP | Nugraheni, Nabil |
| `supabase/` | Skema SQL (`schema.sql`) & data awal (`seed.sql`) PostgreSQL Supabase | Kevin |
| `docs/` | Kontrak API (`api-contract.md`) & panduan desain antarmuka (`design-guideline.md`) | Tim A26-CS226 |

---

## Sumber Data, Evaluasi Model & Bukti Teknis

### 1. Sumber Data
- **Data Primer UMKM (Oktober 2026):** Daftar 17 bahan baku, satuan, estimasi *lead time*, dan pola penjualan 1 bulan dari wawancara bersama PIC Moolagi Susu (tidak dipublikasikan secara mentah demi kerahasiaan usaha).
- **Data Simulasi 1 Tahun Terkalibrasi (`ds/data/`):** Disusun tim Data Science untuk 261 hari kerja (1 Desember 2025 – 30 November 2026, Senin–Jumat) mencakup 17 bahan baku, penanda *stockout* (43 hari disaring saat kalibrasi), dan kalender akademik IPB (kuliah aktif, ujian, libur, event).
- **Validasi Rumus Safety Stock & ROP:** Diuji pada 4.437 sel data (`ds/docs/validasi_rop.md`) dengan galat maksimum `0,000000` dan lulus 10/10 skenario uji ekstrem.

### 2. Perbandingan Model Prediksi & Model Terpilih (`ml-service/`)
Validasi menggunakan skema *walk-forward* pada 120 hari kerja terakhir (16 Juni – 30 November 2026) untuk 5 bahan kritis (`ING-ESKRIM`, `ING-SUSU`, `ING-POWDER`, `ING-CUP-14`, `ING-CUP-22`):

| Model | Library | MAE Relatif vs Baseline | Keterangan |
|---|---|---|---|
| Moving Average 7 Hari | Baseline | `1,0000` | Rata-rata 7 hari normal terakhir |
| SARIMA | `statsmodels` | `0,9325` | Musiman 5 hari kerja (-6,8% galat) |
| Random Forest (Tuned) | `scikit-learn` | `0,9142` | Fitur lag + kalender akademik (-8,6% galat) |
| **XGBoost (Tuned — Terpilih)** | **`xgboost`** | **`0,9013`** | **Galat terendah (-9,9%), unggul di 4 dari 5 bahan kritis** |

**Alasan pemilihan XGBoost (`v0.3.0`):** menghasilkan MAE relatif paling rendah (`0,9013`), unggul pada 4 dari 5 bahan kritis (termasuk susu dengan penurunan MAPE dari `32,19%` menjadi `25,75%`), serta langsung merespons pergantian fase kalender akademik IPB. Detail lengkap evaluasi tersedia di [ml-service/README.md](ml-service/README.md) dan [ml-service/reports/comparison_ds.md](ml-service/reports/comparison_ds.md).

**Artefak Model ML:** Seluruh file model terlatih (`.joblib` dan `calendar.json`) tersedia langsung di folder [`ml-service/models/`](ml-service/models/). *(Cadangan tautan Google Drive untuk asesor `capstone@student.devacademy.id` dapat ditambahkan sesuai kebutuhan pengiriman.)*

---

## Cara Menjalankan Proyek Secara Lokal

### 1. Backend Utama (`backend/`)
Prasyarat: **Python 3.11 / 3.12** (disarankan 3.12).

```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
copy .env.example .env   # atau cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

- Health check: `http://localhost:8000/health`
- Swagger UI: `http://localhost:8000/docs`
- Automated test: `pytest -v`

> Secara default (`DATABASE_URL` kosong), backend berjalan dalam **mode `memory`** dengan data *seed* asumsi. Saat `DATABASE_URL` Supabase diisi di `.env`, backend otomatis memakai **mode `postgres`**.

### 2. ML Service (`ml-service/`)

```bash
cd ml-service
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn main:app --reload --port 8001
```

- Health check: `http://localhost:8001/health`
- Swagger UI: `http://localhost:8001/docs`
- Automated test: `pytest -v`

### 3. Frontend Web (`frontend/`)
Prasyarat: **Node.js 20+**.

```bash
cd frontend
npm install
copy .env.example .env.local   # set NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
npm run dev
```

- Aplikasi lokal: `http://localhost:3000`
- Panduan penggunaan interaktif juga tersedia di dalam aplikasi pada menu `/panduan`.

---

## Akun Demo & Hak Akses

Semua kata sandi disimpan dalam bentuk hash di database (bukan teks biasa). Demi keamanan repositori publik, kata sandi akun demo diberikan melalui kanal terbatas / catatan pengumpulan Asah 2026:

| Peran | Username | Kata Sandi Demo | Hak Akses Utama |
|---|---|---|---|
| Karyawan Outlet | `karyawan` | *(via kanal terbatas)* | Input stok closing, lihat riwayat & master bahan |
| Pembelian (CFO) | `cfo` | *(via kanal terbatas)* | Akses karyawan + daftar bahan perlu dipesan & dasbor |
| Pemilik (Owner) | `owner` | *(via kanal terbatas)* | Akses CFO + ringkasan harian AI & parameter asumsi |

## Aturan Git & Keamanan Tim

1. **Dilarang keras commit** file `.env`, API key (Supabase/Gemini/Fonnte), password produksi, atau data asli/rahasia UMKM ke repositori.
2. Kerjakan fitur di **branch masing-masing** lalu buka Pull Request ke `main`.
3. Seluruh angka takaran resep dan *lead time* yang belum dikonfirmasi PIC Moolagi **wajib ditandai sebagai asumsi** (`is_assumption = true`).
4. Lihat [docs/api-contract.md](docs/api-contract.md) sebelum mengubah format endpoint atau kolom data.
