# Catatan Fitur & Handover Dataset ML — Untuk AE (Faizah)

**Dari:** Nabil (Data Science)  
**Kepada:** Faizah (AI Engineer — `ml-service/`)  
**Proyek:** Moolagi Susu (Tim A26-CS226)  
**Sumber Dataset:** `ds/data/sales_penjualan_dummy.csv` & `ds/data/daily_ingredient_usage_dummy.csv` (1 tahun penuh, 261 hari kerja Senin–Jumat, 17 bahan baku aktif sesuai pembaruan Kak Dida 27 Nov & Kak Fahmi 30 Nov 2026)  
**Skrip Reproduksi:** `python3 ds/feature_engineering.py`

> **Catatan Penting (Transparansi):** Seluruh angka pada dataset ini adalah **data dummy simulasi** yang dikalibrasi dari pola 25 SKU Moolagi Susu, iklim Kota Bogor, dan kalender akademik IPB University. Gunakan hasil evaluasi pada dataset ini sebagai **uji alur & pemilihan arsitektur model** (sesuai `ml-service/docs/rancangan_eksperimen.md` Bagian 7.4).

---

## 1. File Output Siap Latih (`ds/data/processed/`)

| File | Jumlah Baris | Rentang Tanggal | Keterangan |
|---|---:|---|---|
| `ds/data/processed/ml_train.csv` | `3.281` (193 hari × 17 bahan) | `2025-12-29` s.d. `2026-09-23` | **Data latih utama**, 0 NaN, mencakup 20 hari UTS/UAS, 9 hari event, 29 hari stockout, seluruh musim & libur kuliah/Lebaran. Dilengkapi `walk_forward_fold` (`0..4`). |
| `ds/data/processed/ml_test.csv` | `816` (48 hari × 17 bahan) | `2026-09-24` s.d. `2026-11-30` | **Data uji holdout berbasis waktu**, 0 NaN, mencakup 10 hari UTS Gasal, 6 hari event, 11 hari stockout, transisi → musim hujan. **Jangan dipakai untuk tuning.** |
| `ds/data/processed/ml_dataset_full.csv` | `4.437` (261 hari × 17 bahan) | `2025-12-01` s.d. `2026-11-30` | Dataset penuh termasuk 20 hari `warmup` (`2025-12-01`–`2025-12-26`). Berguna untuk model deret waktu murni seperti **SARIMA** yang tidak membutuhkan kolom lag tabular. |
| `ds/data/processed/dataset_metadata.json` | — | — | Ringkasan otomatis daftar kolom fitur, batas fold walk-forward, dan benchmark baseline `moving_average_7d`. |

---

## 2. Strategi Pembagian Berbasis Waktu & Walk-Forward Validation

1. **Strict Temporal Split (Tanpa Shuffle):**
   - `max(train.date) = 2026-09-23 < min(test.date) = 2026-09-24`.
   - Tidak ada satu pun tanggal atau informasi masa depan yang bocor ke data latih.
2. **Expanding-Window Walk-Forward CV (di dalam `ml_train.csv`):**
   Kolom `walk_forward_fold` membagi `ml_train.csv` menjadi blok awal (`fold = 0`) + 4 jendela validasi berurutan (`fold = 1..4`, masing-masing 29 hari kerja ≈ 6 minggu operasional):

| Fold | Train Range | Hari Train | Validation Range | Hari Val |
|---:|---|---:|---|---:|
| 1 | `2025-12-29` s.d. `2026-04-14` | 77 | `2026-04-15` s.d. `2026-05-25` | 29 |
| 2 | `2025-12-29` s.d. `2026-05-25` | 106 | `2026-05-26` s.d. `2026-07-03` | 29 |
| 3 | `2025-12-29` s.d. `2026-07-03` | 135 | `2026-07-06` s.d. `2026-08-13` | 29 |
| 4 | `2025-12-29` s.d. `2026-08-13` | 164 | `2026-08-14` s.d. `2026-09-23` | 29 |

Cara memakai fold `k` (`k in [1, 2, 3, 4]`):
- **Train fold `k`:** `train_df[train_df["walk_forward_fold"] < k]`
- **Val fold `k`:** `train_df[train_df["walk_forward_fold"] == k]`

---

## 3. Kamus Kolom & Daftar 34 Fitur Bebas Data Leakage

### 3.1 Target & Metadata (JANGAN masukkan ke matriks `X`!)

| Kolom | Tipe | Penjelasan |
|---|---|---|
| `date` | string (`YYYY-MM-DD`) | Tanggal operasional (hanya Senin–Jumat). |
| `ingredient_id` | string | ID 17 bahan aktif (`ING-ESKRIM`, `ING-SUSU`, dst.). |
| `ingredient_name`, `unit`, `lead_time_days`, `is_critical` | metadata | Atribut master bahan baku (Kak Dida 27 Nov & Kak Fahmi 30 Nov). |
| `musim`, `periode_akademik`, `day_name` | kategori | Label teks konteks (versi numerik/one-hot sudah tersedia di fitur `X`). |
| `usage` | float | **TARGET (`y`)** — pemakaian harian bahan baku dalam satuan bulat operasional (`>= 0`). |
| `is_stockout_day` | int (`0/1`) | Flag apakah **outlet** mengalami stockout Es Krim pada hari `t` (sesuai kontrak `/predict`). **Bukan fitur `X` untuk hari `t`** karena baru diketahui setelah hari `t` berjalan! |
| `is_ingredient_stockout` | int (`0/1`) | `1` **hanya** jika `is_stockout_day == 1` DAN `ingredient_id ∈ {ING-ESKRIM, ING-LID-DOME, ING-SEDOTAN-SENDOK}`. Pada 14 bahan lain nilainya selalu `0`. |
| `is_trainable_target` | int (`0/1`) | `1` jika `is_ingredient_stockout == 0`. **Sangat disarankan** memfilter `df[df["is_trainable_target"] == 1]` saat fitting & evaluasi agar angka `0` saat kehabisan es krim tidak menekan prediksi model! |
| `split`, `walk_forward_fold` | string / int | Penanda split (`warmup` / `train` / `test`) dan fold walk-forward (`-1`, `0..4`, `5`). |

### 3.2 Fitur Prediktif `X` (34 Fitur — Seluruhnya Terverifikasi Nol Data Leakage)

#### A. Kalender & Hari dalam Minggu (10 fitur)
- `day_of_week` (`0`=Senin .. `4`=Jumat), `is_mon_to_wed` (`1` Senin–Rabu, pola lebih ramai sesuai info Kak Fahmi), `is_friday` (`1` Jumat).
- `day_of_month` (`1..31`), `month` (`1..12`), `week_of_year` (`1..53`).
- Encoding siklikal: `dow_sin`, `dow_cos` (periode 5 hari kerja), `month_sin`, `month_cos` (periode 12 bulan).

#### B. Konteks Kalender Akademik IPB & Iklim Bogor (7 fitur — diketahui sebelum hari `t`)
- `is_exam_week` (`0/1`): minggu UTS/UAS IPB (`8–19 Des 2025`, `1–14 Apr`, `11–26 Jun`, `7–20 Okt 2026`).
- `is_campus_break` (`0/1`): libur semester & libur Lebaran.
- `is_holiday` (`0/1`): hari libur nasional.
- `is_event_day` (`0/1`): Wisuda IPB & event kampus (sesuai kontrak `history.is_event_day`).
- `musim_hujan`, `musim_panas`, `musim_transisi` (`0/1`): one-hot iklim Kota Bogor.

#### C. Lag & Rolling Pemakaian Mentah (9 fitur — strictly `< t`, memakai `.shift(1)`)
- `usage_lag_1`, `usage_lag_2`: pemakaian 1 & 2 hari kerja sebelumnya.
- `usage_lag_5`: pemakaian **1 minggu operasional sebelumnya** (5 hari kerja, karena outlet buka Senin–Jumat!).
- `usage_lag_7`: pemakaian 7 hari kerja sebelumnya (sesuai `rancangan_eksperimen.md`).
- `usage_lag_10`: pemakaian 2 minggu operasional sebelumnya.
- `rolling_mean_5d`, `rolling_mean_7d`, `rolling_std_7d`, `rolling_mean_20d`: rata-rata & std sampel jendela 5, 7, dan 20 hari kerja sebelum hari `t`.

#### D. Lag & Rolling Bebas Bias Stockout Secara Kausal (5 fitur — strictly `< t`)
- `usage_clean_lag_1`, `usage_clean_lag_5`, `usage_clean_lag_7`: lag dari seri pemakaian di mana hari `is_ingredient_stockout == 1` di-forward-fill secara kausal dari hari normal terakhir sebelumnya (`ffill`, tanpa `bfill`).
- `rolling_clean_mean_7d`, `rolling_clean_std_7d`: rata-rata & std sampel dari maksimal **7 hari normal terakhir sebelum hari `t`** (mengabaikan hari stockout bahan).
  - **Penting:** Nilai `rolling_clean_mean_7d` **identik secara matematis** dengan baseline `moving_average_7d` di `ml-service/main.py` (`hitung_baseline`)!

#### E. Lag Indikator Stockout (3 fitur — strictly `< t`)
- `stockout_lag_1`: apakah hari kerja sebelumnya (`t-1`) terjadi stockout Es Krim (`0/1`).
- `stockout_count_5d`: jumlah hari stockout dalam 5 hari kerja sebelumnya (`t-5..t-1`).
- `days_since_stockout`: jumlah hari kerja sejak stockout terakhir sebelum hari `t`.

---

## 4. Jaminan Anti-Data-Leakage

Keamanan fitur telah diverifikasi otomatis melalui unit test `ds/test_feature_engineering.py`:
1. **Perturbation Test (`test_perturbation_zero_future_leakage_exact`):** Seluruh target `usage` pada hari pertama test (`2026-09-24`) dan seluruh hari setelahnya diubah ekstrem menjadi `999999.0`, lalu seluruh fitur dibangun ulang. Hasilnya: seluruh 34 kolom fitur pada seluruh baris `<= 2026-09-24` **100% identik (selisih = 0.0)**.
2. **Strict Chronological Split (`test_strict_temporal_split_without_overlap`):** Terverifikasi `max(train.date) < min(test.date)` dan setiap fold walk-forward `max(train_fold.date) < min(val_fold.date)`.
3. **Zero Missing Values:** `ml_train.csv` dan `ml_test.csv` memiliki **0 NaN** di seluruh 34 kolom fitur.

---

## 5. Benchmark Baseline `moving_average_7d` pada Test Set (`ml_test.csv`)

Sebagai patokan awal sebelum Faizah melatih Random Forest / XGBoost / SARIMA (dievaluasi pada `is_trainable_target == 1`, sesuai `rancangan_eksperimen.md` Bagian 5):

| Bahan Kritis | ID | Satuan | n Uji | MAE | RMSE | MAPE (%) | sMAPE (%) |
|---|---|---|---:|---:|---:|---:|---:|
| Susu Pasteurisasi | `ING-SUSU` | liter | 48 | 8.5232 | 10.3153 | 32.10 | 28.25 |
| Es Krim Vanila (1 ember = 8L) | `ING-ESKRIM` | ember | 37 | 0.1300 | 0.1605 | 35.24 | 29.53 |
| Powder Minuman (All Varian) | `ING-POWDER` | kg | 48 | 1.0617 | 1.3100 | 31.86 | 28.30 |
| Crumble Cookies & Cream | `ING-CRUMBLE-CNC` | kg | 48 | 0.1405 | 0.1797 | 44.82 | 36.17 |
| Crumble Matcha | `ING-CRUMBLE-MATCHA` | kg | 48 | 0.0899 | 0.1073 | 42.25 | 35.79 |
| Cup 14oz - Small | `ING-CUP-14` | pack | 48 | 0.3192 | 0.3869 | 35.13 | 29.99 |
| Cup 22oz - Large | `ING-CUP-22` | pack | 48 | 0.5418 | 0.6516 | 35.09 | 30.65 |

> **Target Eksperimen:** Model kandidat (Random Forest / XGBoost / SARIMA) dikatakan mengalahkan baseline jika mampu menurunkan MAE/RMSE secara konsisten di 4 fold walk-forward DAN di holdout `ml_test.csv` — terutama pada hari transisi ujian (`is_exam_week`), hari event (`is_event_day`), dan pola awal minggu (`is_mon_to_wed`).

---

## 6. Contoh Cepat Memuat Dataset & Integrasi ke `/predict`

```python
import json
import pandas as pd

with open("ds/data/processed/dataset_metadata.json") as f:
    meta = json.load(f)

FEATURES = meta["feature_columns"]
TARGET = meta["target_column"]

train_df = pd.read_csv("ds/data/processed/ml_train.csv")
test_df = pd.read_csv("ds/data/processed/ml_test.csv")

# Contoh latih model per bahan (mis. ING-ESKRIM) sambil menyaring hari stockout tersensor
ing_id = "ING-ESKRIM"
tr = train_df[(train_df["ingredient_id"] == ing_id) & (train_df["is_trainable_target"] == 1)]
te = test_df[(test_df["ingredient_id"] == ing_id) & (test_df["is_trainable_target"] == 1)]

X_train, y_train = tr[FEATURES], tr[TARGET]
X_test, y_test = te[FEATURES], te[TARGET]

# Contoh walk-forward CV (4 fold)
for fold in (1, 2, 3, 4):
    f_tr = tr[tr["walk_forward_fold"] < fold]
    f_va = tr[tr["walk_forward_fold"] == fold]
    # model.fit(f_tr[FEATURES], f_tr[TARGET])
    # preds = model.predict(f_va[FEATURES])
```

### Catatan Pemetaan ke Inference Online (`POST /predict`)
Saat inference di `ml-service/main.py`, payload request mengirim `ingredient_id`, `horizon_days`, dan `history` (`date`, `usage`, `is_event_day`, `is_stockout_day`):
- Fitur kalender (`day_of_week`, `is_mon_to_wed`, `month`, `dow_sin/cos`, `musim_*`) dapat dihitung langsung dari tanggal target prediksi.
- Fitur lag (`usage_clean_lag_1/5/7`, `rolling_clean_mean_7d`, `rolling_clean_std_7d`, `stockout_lag_1`) dapat dihitung langsung dari `req.history` (untuk horizon > 1 hari, lakukan *recursive forecasting* dengan memasukkan prediksi hari sebelumnya sebagai lag).
- Bila `req.history` kurang dari 20 hari (seperti kondisi awal produksi saat backend mengirim 7–14 hari log), pastikan model di `ml-service` memakai subset fitur yang tersedia pada `history` pendek (mis. kalender + `rolling_clean_mean_7d` + `usage_clean_lag_1/5/7`) atau otomatis fallback ke baseline `moving_average_7d`.
