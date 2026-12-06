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
- Seluruh takaran resep atau parameter yang masih asumsi ditandai `is_assumption = true`.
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
