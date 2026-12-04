# Kamus Data (Data Dictionary) — Moolagi Susu

Dokumen ini berisi penjelasan struktur seluruh dataset pada proyek **Moolagi Susu (Tim A26-CS226)** — baik dataset publik/simulasi di `ds/data/` maupun dataset bersih hasil *data wrangling* privat di `ds/data/actual/` — lengkap dengan pemisahan label **Data Terkonfirmasi (Asli/Dimanipulasi)** vs **Asumsi**.

---

## 1. Kebijakan Privasi & Penyimpanan (GitHub Publik vs Lokal/Drive Privat)

| Lokasi | Status Git | Isi | Keterangan |
|---|---|---|---|
| `ds/data/actual/` | **Di-ignore** ([.gitignore](../../.gitignore)) | `sales_penjualan.csv`, `sales_penjualan_clean.csv`, `recipes_clean.csv`, `daily_ingredient_usage_clean.csv`, `daily_ingredient_usage_long_clean.csv`, `rop_baseline_actual.csv` | **JANGAN di-commit atau di-push ke GitHub publik.** Simpan secara lokal dan arsipkan ke Google Drive privat tim. |
| `ds/data/` | Publik (Git) | `ingredients_master.csv`, `recipes_master.csv`, `sales_penjualan_dummy.csv`, `daily_ingredient_usage_dummy.csv`, `generator.ipynb`, `data_dictionary.md` | Aman untuk repositori publik karena hanya memuat struktur master/asumsi, data simulasi 1 tahun, dan kamus data. |
| `ds/` | Publik (Git) | `wrangle_data.py`, `test_wrangle_data.py`, `rop_calculator.py`, `test_rop_calculator.py`, `eda_rob_dummy.ipynb` | Kode pipeline wrangling, perhitungan Safety Stock & ROP, serta EDA atas data dummy publik. |

> **Catatan Sumber Data:**
> - Data penjualan yang diterima dari klien mencakup **bulan Oktober**. Untuk menjaga kerahasiaan, salinan kerja privat (`sales_penjualan.csv`, **CONFIDENTIAL** / di-ignore Git) telah dimanipulasi/dianonimkan; salinan yang ada di workspace berisi 550 baris × 25 SKU dengan label tanggal kerja `2026-11-01` s.d. `2026-11-22` (22 tanggal pengamatan). Label tanggal pada salinan tersebut bukan periode sumber dari klien dan tidak boleh dipakai untuk menyimpulkan bahwa data sumber berasal dari November.
> - Takaran resep pada `recipes_master.csv` & `ingredients_master.csv` mengacu pada konfirmasi Kak Dida (27 Nov) dan sheet Kak Fahmi (30 Nov) yang juga disesuaikan untuk menjaga keaslian resep komersial mitra.
> - Karena data sumber klien hanya mencakup Oktober, data dummy/simulasi digunakan untuk memperluas cakupan analisis dan kebutuhan data pelatihan hingga satu tahun. Dataset publik `sales_penjualan_dummy.csv` & `daily_ingredient_usage_dummy.csv` adalah **data simulasi**, bukan satu tahun transaksi aktual klien; file yang ada mencakup **2025-12-01 s.d. 2026-11-30** (**261 hari operasional Senin–Jumat**; Sabtu–Minggu tutup) dan memodelkan iklim Kota Bogor serta Kalender Akademik IPB University. Pertahankan label asal data ketika data aktual dan dummy digunakan bersama.

---

## 2. Label Jelas: Data Terkonfirmasi vs Asumsi (`is_assumption` & `data_label`)

Seluruh tabel master dan hasil *wrangling* menyertakan kolom boolean `is_assumption` (`True`/`False`) serta kolom label `data_label` (`data_terkonfirmasi` / `asumsi`):

| Kategori Data | `is_assumption` | `data_label` / `data_status` | Cakupan Item |
|---|---|---|---|
| **Penjualan Sumber Klien** | — | `data_asli_dimanipulasi` | Sumber bisnis mencakup Oktober. Salinan kerja privat berisi 550 baris × 25 SKU dengan label tanggal yang telah dimanipulasi (`2026-11-01` s.d. `2026-11-22`), termasuk 1 hari stockout Es Krim pada `2026-11-18`; label tanggal salinan bukan bulan sumber. |
| **Master Bahan — Terkonfirmasi (12 bahan)** | `False` | `data_terkonfirmasi` | `ING-ESKRIM`, `ING-SUSU`, `ING-POWDER`, `ING-CRUMBLE-CNC`, `ING-CRUMBLE-MATCHA`, `ING-CRUMBLE-RV`, `ING-CRUMBLE-TIRA`, `ING-ESBATU`, `ING-SKM`, `ING-CHEESE`, `ING-CUP-14`, `ING-CUP-22`. |
| **Master Bahan — Asumsi (5 bahan kemasan)** | `True` | `asumsi` | `ING-LID-DOME`, `ING-SEDOTAN-BIASA`, `ING-SEDOTAN-SENDOK`, `ING-PLASTIK`, `ING-SEALER` (kapasitas 50 pcs/pack & 1.000 pcs/roll, lead time 2–3 hari, stok awal). |
| **Takaran Resep — Terkonfirmasi (140 baris)** | `False` | `data_terkonfirmasi` | Takaran bahan utama (Susu, Es Batu, Powder, Crumble, SKM, Cheese Foam, Es Krim, Cup 14oz/22oz) pada 22 SKU minuman reguler (`Moo Basic`, `Moo Special`, `Moo Float`). |
| **Takaran Resep — Asumsi (72 baris)** | `True` | `asumsi` | Seluruh baris kemasan pelengkap (`ING-PLASTIK`, `ING-SEALER`, `ING-LID-DOME`, `ING-SEDOTAN-BIASA`, `ING-SEDOTAN-SENDOK`) pada menu minuman + seluruh baris resep kategori `Add-on` (`ADDON-CRUMBLE`, `ADDON-CHEESE-FOAM`, `ADDON-ES-KRIM`). |
| **Dataset Simulasi 1 Tahun** | — | Data Dummy | `sales_penjualan_dummy.csv` & `daily_ingredient_usage_dummy.csv` (261 hari Senin–Jumat, `2025-12-01` s.d. `2026-11-30`), digunakan untuk memperluas cakupan analisis/pelatihan di luar data sumber klien yang hanya satu bulan. Bukan transaksi aktual satu tahun. |

---

## 3. Dataset Bersih Privat (`ds/data/actual/` — Di-ignore Git)

Dihasilkan oleh pipeline [wrangle_data.py](../wrangle_data.py) dan **hanya disimpan di lokal / Drive privat**:

### A. `sales_penjualan_clean.csv` (550 baris)
Tabel penjualan harian bersih per SKU setelah validasi format tanggal, normalisasi boolean, validasi `menu_id` terhadap `recipes_master.csv`, dan pelabelan hari stockout. Data sumber klien yang mendasari berkas ini berasal dari Oktober; tanggal pada salinan kerja sudah dimanipulasi/dianonimkan dan bukan penanda bulan sumber.

| Kolom | Tipe | Deskripsi |
|---|---|---|
| `tanggal` | `date` (`YYYY-MM-DD`) | Label tanggal pada salinan kerja privat (`2026-11-01` s.d. `2026-11-22`); tidak merepresentasikan periode sumber klien yang berasal dari Oktober. |
| `hari_ke` | `int` | Urutan hari pengamatan (`1` s.d. `22`). |
| `menu_id` | `string` | Kode unik SKU (25 SKU: 6 `Moo Basic`, 8 `Moo Special`, 8 `Moo Float`, 3 `Add-on`). |
| `kategori` | `string` | Kategori menu (`Moo Basic`, `Moo Special`, `Moo Float`, `Add-on`). |
| `varian_rasa` | `string` | Varian rasa minuman atau jenis add-on. |
| `ukuran` | `string` | Ukuran cup (`S` = 14 oz, `L` = 22 oz, `-` untuk `Add-on`). |
| `qty` | `int` | Jumlah cup/porsi terjual (`>= 0`). |
| `is_stockout_day` | `bool` | `True` pada baris SKU terdampak stockout Es Krim (`Moo Float` dan `ADDON-ES-KRIM` pada label tanggal kerja `2026-11-18`). |
| `day_has_stockout` | `bool` | `True` untuk seluruh SKU pada label tanggal kerja yang mengalami stockout Es Krim (`2026-11-18`). |
| `data_status` | `string` | Penanda asal data (`data_asli_dimanipulasi`). |

### B. `recipes_clean.csv` (212 baris)
Tabel *Bill of Materials* (BOM) hasil penggabungan `recipes_master.csv` dan `ingredients_master.csv` yang terverifikasi konversinya (`qty_per_serving == round(raw_qty / pack_qty, 4)`).

| Kolom | Tipe | Deskripsi |
|---|---|---|
| `menu_id`, `kategori`, `varian_rasa`, `ukuran` | `string` | Identitas SKU produk (25 SKU). |
| `ingredient_id`, `ingredient_name` | `string` | Identitas bahan baku (17 bahan aktif). |
| `qty_per_serving` | `float` | Pemakaian per 1 porsi dalam satuan `unit` stok. |
| `unit` | `string` | Satuan stok bahan (`ember`, `liter`, `kg`, `bal`, `kaleng`, `pack`, `roll`). |
| `raw_qty`, `raw_unit` | `float`, `string` | Takaran resep mentah dalam satuan dasar (`gr/ml`, `gr`, `pcs`). |
| `pack_qty`, `pack_unit` | `float`, `string` | Faktor konversi per 1 `unit` kemasan/stok. |
| `is_assumption_recipe` | `bool` | Status asumsi pada baris resep. |
| `is_assumption_ingredient` | `bool` | Status asumsi pada master bahan baku. |
| `is_assumption` | `bool` | Gabungan (`is_assumption_recipe OR is_assumption_ingredient`). |
| `data_label` | `string` | Label eksplisit: `data_terkonfirmasi` atau `asumsi`. |

### C. `daily_ingredient_usage_clean.csv` (22 baris × 18 kolom)
Tabel *pivot* total pemakaian bahan baku harian (`tanggal` + 17 kolom `ingredient_name`), dihitung dari `qty × qty_per_serving` dalam satuan `unit` masing-masing (dibulatkan 4 desimal).

### D. `daily_ingredient_usage_long_clean.csv` (374 baris = 22 hari × 17 bahan)
Tabel *long format* pemakaian bahan baku harian untuk input langsung ke modul `rop_calculator.py` dan pipeline ML.

| Kolom | Tipe | Deskripsi |
|---|---|---|
| `tanggal` | `date` | Label tanggal pada data privat hasil manipulasi (`2026-11-01` s.d. `2026-11-22`); sumber bisnis klien berasal dari Oktober dan label ini bukan periode sumber. |
| `ingredient_id`, `ingredient_name` | `string` | Kode dan nama bahan baku. |
| `total_usage` | `float` | Total pemakaian harian dalam satuan `unit`. |
| `unit` | `string` | Satuan stok bahan. |
| `is_stockout_day` | `bool` | `True` pada `2026-11-18` khusus bahan yang ikut terhenti saat Es Krim habis (`ING-ESKRIM`, `ING-LID-DOME`, `ING-SEDOTAN-SENDOK`). |
| `is_assumption` | `bool` | `True` jika bahan termasuk kelompok asumsi. |
| `data_label` | `string` | `data_terkonfirmasi` atau `asumsi`. |

### E. `rop_baseline_actual.csv` (17 baris)
Ringkasan *baseline* Safety Stock (SS) & Reorder Point (ROP) menggunakan [rop_calculator.py](../rop_calculator.py) dengan Service Level 95% (menyaring hari stockout pada bahan bergantung es krim, sehingga `normal_days_used = 21` untuk 3 bahan terkait es krim dan `22` untuk 14 bahan lainnya).

| Kolom | Tipe | Deskripsi |
|---|---|---|
| `ingredient_id`, `ingredient_name`, `unit` | `string` | Identitas dan satuan bahan baku. |
| `lead_time_days`, `initial_stock` | `int`, `float` | Parameter lead time (hari) dan stok awal dari master. |
| `normal_days_used` | `int` | Jumlah hari normal (non-stockout) yang dipakai menghitung SS & ROP. |
| `avg_daily_demand` | `float` | Rata-rata pemakaian harian bersih (misal Susu Pasteurisasi `27.2795` L/hari, Es Krim `0.3689` ember/hari). |
| `ss_empirical_95`, `rop_empirical_95` | `float` | Safety Stock & ROP metode `empirical_percentile` (SL 95%). |
| `ss_normal_z_95`, `rop_normal_z_95` | `float` | Safety Stock & ROP metode `normal_z` (SL 95%). |
| `is_assumption`, `data_label` | `bool`, `string` | Label jelas `data_terkonfirmasi` vs `asumsi`. |

---

## 4. Dataset Publik & Simulasi (`ds/data/`)

### A. [sales_penjualan_dummy.csv](sales_penjualan_dummy.csv)
Tabel simulasi transaksi penjualan harian per SKU selama 1 tahun penuh (6.525 baris = 261 hari × 25 `menu_id`).

* **`tanggal`**: Tanggal operasional (Format: `YYYY-MM-DD`, rentang `2025-12-01` s.d. `2026-11-30`).
* **`hari_ke`**: Urutan hari operasional simulasi (`1` s.d. `261`).
* **`menu_id`**: Kode unik SKU (25 SKU total: 6 `Moo Basic`, 8 `Moo Special`, 8 `Moo Float`, dan 3 `Add-on`).
* **`kategori`**: Kategori produk (`Moo Basic`, `Moo Special`, `Moo Float`, `Add-on`).
* **`varian_rasa`**: Varian rasa minuman (`Original`, `Cokelat`, `Taro`, `Tiramisu`, `Red Velvet`, `Cookies & Cream`, `Matcha`) atau jenis add-on (`Cheese Foam`, `Crumble`, `Es Krim`).
* **`ukuran`**: Ukuran cup (`S` = 14 oz / Small, `L` = 22 oz / Large, `-` untuk `Add-on`).
* **`qty`**: Jumlah cup atau porsi add-on yang terjual pada hari tersebut.
* **`is_stockout_day`**: Penanda boolean (`True`/`False`) kehabisan stok es krim (43 hari operasional; aktif pada baris `Moo Float` dan `ADDON-ES-KRIM`).
* **`musim`**: Klasifikasi musim Kota Bogor (`hujan`, `transisi`, `panas`).
* **`periode_akademik`**: Status periode kalender akademik IPB University (`kuliah_aktif`, `ujian_ipb`, `libur_kuliah`, `libur_lebaran`, `libur_nasional`).
* **`is_exam_week`**: Penanda boolean (`True`/`False`) minggu ujian UTS/UAS IPB (40 hari).
* **`is_campus_break`**: Penanda boolean (`True`/`False`) masa libur semester/KKNT atau libur Lebaran (71 hari).
* **`is_holiday`**: Penanda boolean (`True`/`False`) hari libur nasional sesuai kalender IPB (14 hari).
* **`is_event_day`**: Penanda boolean (`True`/`False`) hari event kampus seperti Wisuda IPB atau event minor kampus (15 hari).

### B. [daily_ingredient_usage_dummy.csv](daily_ingredient_usage_dummy.csv)
Tabel *pivot* hasil konversi `qty` penjualan (`sales_penjualan_dummy.csv`) dengan takaran resep (`recipes_master.csv`) menjadi total pemakaian harian per bahan baku (261 baris × 18 kolom, dibulatkan 4 angka di belakang koma).

* **`tanggal`**: Tanggal operasional (`YYYY-MM-DD`, `2025-12-01` s.d. `2026-11-30`).
* **17 kolom nama bahan baku** *(sesuai `ingredient_name` pada `ingredients_master.csv`)*:
  * **Susu Pasteurisasi** (`liter`): Rata-rata pemakaian dummy ~25,80 L/hari (maks ~49,45 L/hari; catatan target referensi ~50 L/hari).
  * **Es Krim Vanila (1 ember = 8L)** (`ember`): 1 ember = 8.000 gr/ml; 1 scoop = 60 gr (`0,0075` ember). Bernilai `0.0` pada hari stockout es krim.
  * **Es Batu (1 bal = 10kg)** (`bal`): 1 bal = 10.000 gr.
  * **Powder Minuman (All Varian)** & **Crumble** (*Cookies & Cream*, *Matcha*, *Red Velvet*, *Tiramisu*) (`kg`): 1 kg = 1.000 gr.
  * **Susu Kental Manis (SKM)** (`kaleng`): 1 kaleng = 490 gr.
  * **Cheese Foam** (`pack`): 1 pack = 1.000 gr/ml.
  * **Kemasan & Perlengkapan** (`pack` isi 50 pcs): `Cup 14oz - Small (1 pack = 50 pcs)`, `Cup 22oz - Large (1 pack = 50 pcs)`, `Lid Dome (Tutup Moo Float)`, `Sedotan Biasa`, `Sedotan Sendok`, `Plastik T`. (*Lid Dome* dan *Sedotan Sendok* bernilai `0.0` saat stockout es krim).
  * **Lid Sealer (0 = roll terakhir dipakai)** (`roll`): 1 roll = 1.000 pcs (untuk `Moo Basic` dan `Moo Special`).

### C. [ingredients_master.csv](ingredients_master.csv)
Tabel master 17 bahan baku dan kemasan beserta parameter inventori dan asumsi konversi kemasan.

* **`ingredient_id`**: Kode unik bahan baku (`ING-ESKRIM`, `ING-SUSU`, `ING-CUP-14`, `ING-SEALER`, dll).
* **`ingredient_name`**: Nama bahan baku (header kolom pada `daily_ingredient_usage_*.csv`).
* **`unit`**: Satuan utama pencatatan stok & pemakaian harian (`ember`, `liter`, `kg`, `bal`, `kaleng`, `pack`, `roll`).
* **`lead_time_days`**: Waktu tunggu pengiriman pesanan dalam hari (`1` s.d. `3` hari).
* **`initial_stock`**: Stok awal dalam satuan `unit`.
* **`is_assumption`**: `false` untuk 12 bahan terkonfirmasi; `true` untuk 5 item kemasan asumsi (`ING-LID-DOME`, `ING-SEDOTAN-BIASA`, `ING-SEDOTAN-SENDOK`, `ING-PLASTIK`, `ING-SEALER`).
* **`pack_qty`**, **`pack_unit`**: Kapasitas isi per 1 `unit` kemasan (`8000 gr/ml`, `1000 gr/ml`, `490 gr`, `50 pcs`, `1000 pcs`).
* **`notes`**: Catatan konversi satuan, frekuensi pemakaian, atau keterangan stok.

### D. [recipes_master.csv](recipes_master.csv)
Tabel relasi *Bill of Materials* (BOM) yang memetakan 25 `menu_id` ke 17 `ingredient_id` (212 baris).

* **`menu_id`**, **`kategori`**, **`varian_rasa`**, **`ukuran`**, **`ingredient_id`**: Kunci relasi SKU dan bahan baku.
* **`qty_per_serving`**, **`unit`**: Pemakaian per 1 porsi dalam satuan `unit` stok (`raw_qty / pack_qty`).
* **`raw_qty`**, **`raw_unit`**: Takaran asli per porsi dalam satuan dasar (`gr/ml`, `gr`, `pcs`).
* **`is_assumption`**: `false` untuk 140 baris bahan utama terkonfirmasi; `true` untuk 72 baris kemasan pelengkap dan seluruh item `Add-on`.

### E. [dashboard_metrics_dummy.json](dashboard_metrics_dummy.json)
Payload agregat untuk prototipe dasbor, dibangkitkan/diperbarui oleh [build_dashboard_json.py](../build_dashboard_json.py) dari `sales_penjualan_dummy.csv`, `daily_ingredient_usage_dummy.csv`, dan `ingredients_master.csv`. Default-nya memuat 30 hari operasional terbaru untuk tren, sementara `eda_highlights` merangkum seluruh periode simulasi.

| Kunci | Isi |
|---|---|
| `generated_at` | Waktu pembuatan payload dalam ISO 8601 UTC. |
| `kpi` | Jumlah bahan, status KRITIS/perlu pesan/aman, persentase aman, dan jumlah baris bahan-hari stockout dalam jendela tren. `critical_count` menghitung status stok `KRITIS`, bukan jumlah bahan berflag `is_critical`. |
| `sales_trend` | Total penjualan harian per kategori, dengan penanda stockout dan konteks musim/akademik jika tersedia. |
| `usage_trend` | Pemakaian harian per bahan, estimasi stok penutup, satuan, dan flag stockout. |
| `stock_vs_rop` | `closing_stock`, Safety Stock, ROP, dan status per bahan. |
| `critical_ingredients` | Gabungan bahan berflag kritis dan bahan yang perlu dipesan; `is_critical` membedakan keduanya. |
| `rop_alerts_summary` | Ringkasan status bahan untuk tampilan alert. |
| `eda_highlights` | Ringkasan periode penuh: jumlah hari operasional/stockout, rerata penjualan, dan perbandingan hari/periode. |
| `data_notes` | Asal data dan batasan interpretasi. |

JSON ini adalah fixture simulasi, bukan feed stok aktual. `closing_stock` awal diambil dari `initial_stock` master; seri tren stok direkonstruksi untuk kebutuhan visualisasi. Jangan gunakan angka tersebut untuk keputusan pembelian riil. Lihat [README data science](../README.md#agregat-json-dasbor) untuk perintah pembaruan dan catatan integrasi Backend/Frontend.

---

## 5. Cara Menjalankan Pipeline Wrangling & Pengujian

```bash
cd ds
python -m unittest -v test_rop_calculator.py test_wrangle_data.py
python wrangle_data.py --sales data/actual/sales_penjualan.csv --output-dir data/actual
```
