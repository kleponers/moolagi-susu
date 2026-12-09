# ML Service — Moolagi Susu (REST API Prediksi Kebutuhan Bahan)

**PJ:** Faizah (Next-Gen AI Engineer).

## Acuan Wajib
- Layanan **terpisah** dari `backend/` (Python FastAPI) lengkap dengan `requirements.txt` berversi jelas (disarankan Python 3.12).
- Ikuti kontrak endpoint di [docs/api-contract.md](../docs/api-contract.md) Bagian 4:
  - `GET /health` → status layanan & nama model aktif
  - `POST /predict` → prediksi kebutuhan bahan harian (tolak input tidak lengkap dengan `422` + pesan jelas)
- Bandingkan minimal 2 model dengan validasi berbasis waktu (*walk-forward*), metrik MAE/RMSE/MAPE, dan tulis tabel perbandingan + alasan pemilihan model di `README.md`.

## Masalah yang Diselesaikan
Bagian pembelian Moolagi Susu sering terlambat mengetahui bahan baku menipis, sehingga bahan seperti es krim untuk produk unggulan **Moo Float** habis 1–2 kali per minggu. Menu tidak bisa dilayani, pelanggan kecewa, dan penjualan hilang.

Layanan ini memprediksi **pemakaian harian tiap bahan baku** untuk beberapa hari kerja ke depan. Hasilnya (`avg_daily_demand` dan `std_daily_demand`) dipakai backend untuk menghitung *safety stock* dan *reorder point* (ROP), lalu menandai bahan yang perlu dipesan.

**Pengguna sasaran**
- **Bagian pembelian (CFO):** menerima sinyal kapan bahan harus dipesan.
- **Pemilik usaha:** melihat ringkasan kondisi stok harian.
- **Karyawan outlet:** mencatat stok akhir saat closing; data ini menjadi riwayat pemakaian untuk model.

**Penanganan sebelum ada solusi**
Penjualan tercatat di aplikasi kasir Loyverse, tetapi stok bahan dilaporkan terpisah secara manual lewat Google Form saat closing. Pemakaian bahan tidak terhubung dengan penjualan, tidak ada perkiraan kebutuhan, dan bagian pembelian harus membuka formulir untuk mengecek stok sendiri.

## Cara Kerja
```
Backend  --POST /predict (ingredient_id, horizon_days, history[])-->  ML Service
         <-- avg_daily_demand, std_daily_demand, predictions[] ------
Backend  : ROP = avg_daily_demand x lead_time + safety_stock(std_daily_demand)
```
1. **Preprocessing** (`features.py`, dipakai sama persis saat latih dan saat prediksi):
   - pemakaian hari stockout diganti rata-rata 5 hari normal sebelumnya, karena pemakaian hari itu terpotong dan lebih rendah dari permintaan sebenarnya;
   - fitur riwayat: `lag_1`, `lag_2`, `lag_5` (hari yang sama minggu lalu), rata-rata dan simpangan 5 hari, hari dalam minggu;
   - fitur kalender akademik dari data DS: `is_event_day`, `is_exam_week`, `is_campus_break`, `is_holiday`;
   - hanya memakai data sebelum hari yang diprediksi (tanpa *data leakage*).
2. **Kalender akademik saat prediksi:** penanda kalender disimpan di `models/calendar.json`. Untuk tanggal di luar periode data, layanan memakai penanda pada hari yang sama 52 minggu sebelumnya (asumsi kalender akademik berulang tiap tahun).
3. **Model per bahan kritis:** `ING-ESKRIM`, `ING-SUSU`, `ING-POWDER`, `ING-CUP-14`, `ING-CUP-22`. Bahan lain memakai baseline rata-rata bergerak.
4. **Prediksi berantai:** prediksi hari pertama dipakai sebagai riwayat untuk hari berikutnya. Tanggal prediksi melewati Sabtu–Minggu (outlet buka Senin–Jumat).
5. **`std_daily_demand`** = RMSE model pada data uji walk-forward bahan tersebut, yaitu ukuran galat prediksi untuk *safety stock*.
6. **Fallback:** bila riwayat kurang dari 6 hari, bahan bukan bahan kritis, file model tidak ada, atau model gagal, layanan otomatis memakai baseline `moving_average_7d`. Bila layanan mati, backend juga punya fallback sendiri.

## Data
- **Sumber:** data dummy 1 tahun dari tim DS di `ds/data/`: `daily_ingredient_usage_dummy.csv` (pemakaian harian 17 bahan) dan `sales_penjualan_dummy.csv` (penjualan per menu beserta penanda stockout, ujian, libur kuliah, libur nasional, dan event), ditambah `recipes_master.csv` dan `ingredients_master.csv`.
- Periode **1 Desember 2025 – 30 November 2026, 261 hari kerja** (Senin–Jumat), memodelkan kalender akademik IPB dan iklim Bogor.
- Hari stockout per bahan diturunkan dari menu yang ditandai `is_stockout_day` beserta resepnya.
- **Ini data simulasi**, bukan transaksi aktual satu tahun. Data asli UMKM baru mencakup satu bulan. Hasil di bawah adalah bukti alur dan metode, bukan klaim performa di outlet Moolagi.

## Perbandingan Model
**Validasi walk-forward:** 120 hari kerja terakhir (16 Juni – 30 November 2026) dipakai sebagai data uji. Untuk setiap hari uji, model hanya memakai data sebelum hari itu; model dilatih ulang setiap 5 hari uji (seminggu kerja). Hari stockout tidak dinilai. Periode uji sengaja dipilih 120 hari agar mencakup **36 hari libur kuliah, 19 hari ujian, dan 12 hari event**, karena pemakaian bahan di outlet kampus sangat dipengaruhi kalender akademik (saat libur kuliah, pemakaian susu turun sekitar separuh).

Model yang dibandingkan (semua dilatih sendiri, bukan model siap pakai atau AutoML):
| Model | Library | Keterangan |
|---|---|---|
| `moving_average_7d` | — | Baseline: rata-rata 7 hari normal terakhir |
| `random_forest` | scikit-learn | Rata-rata banyak pohon keputusan pada fitur riwayat dan kalender |
| `xgboost` | xgboost | Pohon berurutan yang memperbaiki galat pohon sebelumnya, fitur sama |
| `sarima` | statsmodels | SARIMA(1,0,0)(1,0,0,5), musiman 5 hari kerja, hanya dari deret pemakaian |

### MAE per bahan (angka tebal = terbaik)
**MAE relatif** = MAE model ÷ MAE baseline, dirata-rata semua bahan; di bawah 1 berarti lebih baik dari baseline.

| Bahan | Baseline MA7 | Random Forest | XGBoost | SARIMA |
|---|---|---|---|---|
| ING-CUP-14 | 0.3082 | **0.2752** | 0.2805 | 0.2833 |
| ING-CUP-22 | 0.4804 | 0.4412 | **0.4269** | 0.4589 |
| ING-ESKRIM | 0.1319 | 0.1245 | **0.1238** | 0.1258 |
| ING-POWDER | 1.0214 | 0.9264 | **0.8935** | 0.9248 |
| ING-SUSU | 7.9685 | 7.2417 | **7.1251** | 7.4011 |
| **MAE relatif rata-rata** | 1.0 | 0.9142 | 0.9013 | 0.9325 |

### RMSE / MAPE per bahan
| Bahan | Baseline MA7 | Random Forest | XGBoost | SARIMA |
|---|---|---|---|---|
| ING-CUP-14 | 0.3824 / 37.31% | 0.363 / 28.73% | 0.3682 / 29.77% | 0.3702 / 33.57% |
| ING-CUP-22 | 0.6005 / 32.7% | 0.5373 / 27.46% | 0.5413 / 26.03% | 0.5654 / 30.45% |
| ING-ESKRIM | 0.1643 / 39.43% | 0.1589 / 31.61% | 0.1609 / 31.9% | 0.1605 / 33.33% |
| ING-POWDER | 1.2766 / 33.41% | 1.1623 / 27.67% | 1.1461 / 26.12% | 1.1823 / 30.04% |
| ING-SUSU | 9.783 / 32.19% | 8.7845 / 27.01% | 8.9862 / 25.75% | 9.1598 / 28.89% |

### Pengaruh tuning
Tuning memakai grid kecil pada 20 hari validasi **sebelum** periode uji, sehingga data uji tidak dipakai untuk memilih parameter.

| Model | Parameter default | Parameter hasil tuning | MAE relatif (default) | MAE relatif (tuned) |
|---|---|---|---|---|
| random_forest | `{'n_estimators': 100, 'max_depth': None, 'min_samples_leaf': 1}` | `{'n_estimators': 100, 'max_depth': 6, 'min_samples_leaf': 1}` | 0.9213 | 0.9142 |
| xgboost | `{'n_estimators': 150, 'max_depth': 3, 'learning_rate': 0.1}` | `{'n_estimators': 150, 'max_depth': 2, 'learning_rate': 0.05}` | 0.9629 | 0.9013 |

### Model terpilih: `xgboost`
Alasan:
1. **MAE relatif terendah** (0.9013), artinya galat rata-rata sekitar 10% lebih kecil dari baseline, dan terbaik pada 4 dari 5 bahan kritis (susu, powder, es krim, cup 22oz).
2. **Memakai kalender akademik**, sehingga prediksi langsung turun saat memasuki libur kuliah dan naik saat ujian atau event, tanpa menunggu riwayat beberapa hari. SARIMA hanya membaca deret pemakaian, sehingga terlambat menyesuaikan diri saat kalender berganti.
3. **Ringan dilayani:** model dimuat sekali saat layanan menyala dan prediksi 7 hari untuk satu bahan sekitar 4 ms (diukur lokal), jauh di bawah batas waktu panggilan backend (4 detik).

Catatan jujur:
- Selisih antarmodel kecil (MAE relatif 0.9013–0.9325). Pada periode uji yang lebih pendek (48 hari terakhir, tanpa libur kuliah), SARIMA sedikit lebih baik. Model dipilih berdasarkan periode yang mencakup satu siklus libur–ujian–kuliah aktif karena lebih mewakili operasional outlet sepanjang tahun.
- Tuning memberi perbaikan nyata pada XGBoost (0.9629 → 0.9013) dan kecil pada Random Forest.
- Penanda kalender untuk tanggal di luar periode data adalah asumsi (diulang dari tahun sebelumnya). Libur yang tanggalnya bergeser tiap tahun, seperti Lebaran, perlu diperbarui di `models/calendar.json` bila kalender resmi tersedia.
- Bila data asli UMKM tersedia, jalankan ulang pelatihan. Bila tidak ada model yang mengalahkan baseline, `train.py` otomatis memilih `moving_average_7d`.

## Melatih Ulang Model
```bash
cd ml-service
python training/train.py --save
python -m pytest -q
```
- Default membaca data DS di `ds/data/` dan memakai 120 hari uji bila data mencapai 240 hari atau lebih.
- Pakai `--usage` dan `--sales` untuk menunjuk file data lain, misalnya data asli UMKM dengan format yang sama.
- `--save` menulis model terpilih, `metadata.json`, dan `calendar.json` ke `models/`. Laporan perbandingan ditulis ke `reports/`. Restart layanan setelah melatih ulang.

## Menjalankan Secara Lokal
```bash
cd ml-service
python -m venv .venv
pip install -r requirements.txt
uvicorn main:app --reload --port 8001
```
Aktifkan venv sebelum `pip install`: di Windows `.venv\Scripts\Activate.ps1`, di Mac/Linux `source .venv/bin/activate`. Buka `http://127.0.0.1:8001/docs` untuk mencoba endpoint.

## Deploy (Railway)
- Root directory: `ml-service`
- Start command (sudah ada di `Procfile`): `uvicorn main:app --host 0.0.0.0 --port $PORT`
- Python 3.12 (`runtime.txt`)
- Setelah online, isi `ML_SERVICE_URL` di environment backend dengan URL layanan ini.

## Sumber
| Item | Fungsi | Sumber |
|---|---|---|
| Data dummy Moolagi 1 tahun | Data latih dan uji | Tim DS, `ds/data/` (simulasi, bukan data asli UMKM) |
| FastAPI, Pydantic, Uvicorn | REST API dan validasi input | https://fastapi.tiangolo.com |
| pandas, NumPy | Pengolahan data | https://pandas.pydata.org, https://numpy.org |
| scikit-learn | Random Forest | https://scikit-learn.org |
| XGBoost | Gradient boosting | https://xgboost.readthedocs.io |
| statsmodels | SARIMA | https://www.statsmodels.org |
| joblib | Menyimpan model | https://joblib.readthedocs.io |
| pytest | Pengujian | https://pytest.org |
