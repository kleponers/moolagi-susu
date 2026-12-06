# Data Science — Moolagi Susu (Data Dummy, EDA, Safety Stock & ROP, Feature Engineering)

**Tim Data Science (A26-CS226):**
- **Nugraheni:** Master data (`ingredients_master.csv`, `recipes_master.csv`) & generator data dummy dasar
- **Nabil:** Data dummy 1 tahun (iklim Bogor & kalender IPB), EDA, finalisasi modul Python `rop.py`, validasi manual + skenario ekstrem, dan feature engineering + temporal split untuk AE (Faizah)

## Struktur Folder `ds/`

| File / Folder | Fungsi |
|---|---|
| `rop.py` | **Modul Python final** (pure stdlib): perkiraan pemakaian (`penjualan x takaran`), perkiraan stok & variance, filter stockout, fallback rata-rata bergerak, serta Safety Stock & ROP memakai lead time & batas aman Kak Dida (17 bahan aktif) |
| `rop_calculator.py` | Wrapper kompatibilitas menuju `rop.py` |
| `validate_rop.py` | Skrip validasi otomatis rumus `rop.py` vs hitungan manual (bahan kritis & 17 bahan) + 10 uji skenario ekstrem → menghasilkan `docs/validasi_rop.md` |
| `feature_engineering.py` | Pipeline feature engineering bebas data leakage (34 fitur) & pembagian train/test berbasis waktu + 4 walk-forward folds → menghasilkan `data/processed/` |
| `test_rop.py`, `test_rop_calculator.py`, `test_feature_engineering.py` | Automated unit tests (termasuk perturbation test anti-data-leakage) |
| `docs/validasi_rop.md` | Laporan hasil validasi manual & 10 skenario ekstrem (siap jadi acuan uji Bagian F) |
| `docs/catatan_fitur_faizah.md` | Kamus fitur, strategi split waktu, benchmark baseline MA-7, dan panduan handover untuk AE (Faizah) |
| `eda_rop.ipynb`, `data/generator.ipynb` | Notebook EDA 1 tahun & generator data dummy |
| `data/processed/` | Dataset siap latih model (`ml_train.csv`, `ml_test.csv`, `ml_dataset_full.csv`, `dataset_metadata.json`) |

## Acuan Wajib
- Kontrak modul Python ROP mengikuti [docs/api-contract.md](../docs/api-contract.md) Bagian 5.2.
- Master 17 bahan baku aktif, satuan bulat, lead time, dan batas aman mengikuti hasil meet Kak Dida (27 Nov 2026) & pemisahan item sheet Kak Fahmi (30 Nov 2026).
- Fakta Moolagi dari wawancara:
  - Operasional outlet: **Senin–Jumat** (Sabtu–Minggu tutup).
  - 3 kategori menu utama: **Moo Basic**, **Moo Special**, **Moo Float** (+ 3 Add-on = 25 SKU).
  - Bahan kritis & prioritas validasi: **Susu Pasteurisasi**, **Es Krim Vanila**, **Powder Minuman**, **Crumble**, **Cup 14oz/22oz**, dan **Es Batu**.
  - Frekuensi stockout es krim: **1–2x/minggu** (ditandai `is_stockout_day` agar hari kehabisan tidak menekan estimasi permintaan).
- Seluruh takaran resep dan parameter sementara (termasuk *lead time*) wajib ditandai `is_assumption = true` dan dicatat dalam daftar asumsi.
- **Jangan pernah commit data asli/rahasia UMKM** (folder lokal seperti `ds/data/nabil/` dan `ds/data/sales_penjualan.csv` sudah di-ignore di `.gitignore`).

## Cara Menjalankan & Memverifikasi

```bash
# 1. Validasi manual rumus ROP & 10 skenario ekstrem (generate ds/docs/validasi_rop.md)
python3 ds/validate_rop.py

# 2. Generate ulang dataset terproses siap latih ML (ds/data/processed/)
python3 ds/feature_engineering.py

# 3. Jalankan seluruh unit test DS (ROP + validasi + anti-data-leakage)
python3 -m unittest discover -s ds -p "test_*.py" -v
```

## Asal Data & Perluasan Rentang

Data penjualan yang diterima dari klien hanya mencakup Oktober dan disimpan/diolah secara privat. Untuk analisis tren tahunan dan kebutuhan data pelatihan, cakupan diperluas dengan data dummy/simulasi. Dataset tahunan publik di `ds/data/` adalah simulasi, bukan transaksi aktual klien selama satu tahun; pertahankan label asal data saat data sumber dan dummy dipakai bersama. Tanggal pada salinan kerja privat sudah dimanipulasi/dianonimkan, sehingga jangan menyimpulkan bulan sumber dari label tanggal yang tersimpan di berkas itu. Data aktual tetap berada di `ds/data/actual/` dan tidak boleh di-commit.

Notebook EDA yang hanya membaca dataset dummy tersedia di [eda_rob_dummy.ipynb](eda_rob_dummy.ipynb). Buka dan jalankan semua cell dari folder proyek melalui Jupyter/VS Code. Kernel memerlukan `pandas` dan `matplotlib` (pasang di kernel aktif dengan `%pip install pandas matplotlib` jika belum tersedia). Notebook membandingkan pola mingguan dan akademik, pemakaian saat stockout, serta Safety Stock/ROP; hasilnya adalah analisis simulasi, bukan rekomendasi pembelian operasional.

## Agregat JSON Dasbor

Generator [build_dashboard_json.py](build_dashboard_json.py) membaca dataset simulasi yang sudah ada di `ds/data/` dan memperbarui [dashboard_metrics_dummy.json](data/dashboard_metrics_dummy.json). Mode default hanya memperbarui file JSON publik yang sudah ada; JSON privat hanya dibuat/diperbarui jika `--include-actual` diminta secara eksplisit.

```bash
cd ds
python build_dashboard_json.py --trend-days 30
python -m unittest -v test_build_dashboard_json.py
```

`--trend-days` mengatur panjang tren terbaru; default-nya 30 hari operasional. JSON berisi:

- `kpi`: jumlah bahan, status stok, persentase stok aman, dan hitungan baris pemakaian pada hari stockout dalam jendela tren.
- `sales_trend`: total penjualan harian serta rincian Moo Basic, Moo Special, Moo Float, dan add-on.
- `usage_trend`: pemakaian dan estimasi stok penutup per tanggal dan bahan; hari stockout diberi flag.
- `stock_vs_rop`: stok penutup dibandingkan Safety Stock dan ROP.
- `critical_ingredients`: bahan yang ditandai kritis **atau** yang perlu dipesan, termasuk nilai ROP dan rekomendasi jumlah pesan.
- `eda_highlights`: rentang seluruh data, rerata penjualan, dan ringkasan stockout.
- `data_notes`: asal data, asumsi perhitungan, serta batasan interpretasi.

### Integrasi Backend/Frontend

Gunakan JSON ini sebagai fixture/prototipe dasbor: backend dapat membaca payload dan menyajikannya melalui endpoint, atau frontend dapat memakai payload yang sama setelah disediakan oleh backend. Pertahankan nama field dan tipe tanggal ISO `YYYY-MM-DD`; angka stok dan pemakaian menggunakan satuan pada `unit`.

Payload memiliki field inti yang sama dengan `DashboardResponse`, ditambah `sales_trend`, `critical_ingredients`, `rop_alerts_summary`, dan `eda_highlights`. Schema Pydantic backend dan tipe frontend saat ini hanya mendefinisikan field inti; tambahkan definisi field tambahan tersebut sebelum mengirim keseluruhan JSON melalui endpoint `/api/v1/analytics/dashboard`, karena respons endpoint saat ini dihitung dari log stok dan belum membaca file fixture ini.

JSON publik menggunakan data dummy. `closing_stock` pada hasil generator bersumber dari `initial_stock` di master bahan dan rekonstruksi tren, bukan catatan stok closing aktual. Jangan gunakan angka stok atau rekomendasi pesan dari fixture sebagai kondisi operasional; ganti sumber stok dengan log aktual saat integrasi produksi. Resep/lead time berlabel asumsi juga harus tetap ditampilkan atau ditangani sebagai asumsi.
