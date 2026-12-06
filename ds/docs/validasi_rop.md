# Laporan Validasi Rumus ROP, Perkiraan Pemakaian, & Uji Skenario Ekstrem

**Proyek:** Moolagi Susu (Tim A26-CS226)  
**Penanggung Jawab:** Nabil (Data Science)  
**Modul yang Divalidasi:** `ds/rop.py`  
**Acuan Parameter:** Master 17 bahan aktif hasil meet Kak Dida (27 Nov 2026) & pemisahan item sheet Kak Fahmi (30 Nov 2026)  
**Acuan Dataset:** `ds/data/sales_penjualan_dummy.csv`, `ds/data/recipes_master.csv`, `ds/data/daily_ingredient_usage_dummy.csv` (261 hari kerja, 1 tahun penuh)

---

## Ringkasan Eksekutif Validasi

| Aspek Pengujian | Cakupan | Toleransi | Hasil |
|---|---|---|---|
| 1. Perkiraan Pemakaian (`penjualan x takaran`) | 4,437 sel (261 hari x 17 bahan) + rincian manual 7 bahan kritis | <= 0.0001 | **LULUS** (max error = `0.000000`) |
| 2. Perkiraan Stok Akhir & Variance | 7 bahan kritis (normal, susut, surplus) | <= 0.0001 | **LULUS** (100% cocok manual) |
| 3. Rumus SS & ROP (`empirical_percentile` + batas aman Kak Dida) | 7 bahan kritis (data 1 tahun, filter stockout Es Krim) | <= 0.0001 | **LULUS** (100% cocok manual) |
| 4. Rumus SS & ROP Fallback Rata-Rata Bergerak 7 Hari (`moving_average_fallback`) | 7 bahan kritis (7 hari normal terakhir) | <= 0.0001 | **LULUS** (100% cocok manual) |
| 5. Uji Skenario Ekstrem (Acuan Bagian F) | 10 skenario batas & error | Exact match | **LULUS** (10/10) |

---

## 1. Validasi Perkiraan Pemakaian (`penjualan x takaran`)

**Rumus:**
$$\text{Pemakaian}_{i,t} = \sum_{m \in \text{Menu}} \left(\text{qty\_terjual}_{m,t} \times \text{takaran}_{m,i}\right)$$

Verifikasi silang pada seluruh **4,437 sel** (`261` hari x `17` bahan) terhadap `ds/data/daily_ingredient_usage_dummy.csv` menghasilkan selisih maksimum **`0.000000`**.

### Rincian Validasi Manual Tanggal Sampel (`2025-12-01`) — Bahan Kritis

| Bahan Baku | ID | Satuan | SKU Terlibat | Hitungan Manual | Output `rop.py` | Selisih | Status |
|---|---|---|---:|---:|---:|---:|---|
| Susu Pasteurisasi | `ING-SUSU` | liter | 18 | 25.8500 | 25.8500 | 0.000000 | **COCOK** |
| Es Krim Vanila (1 ember = 8L) | `ING-ESKRIM` | ember | 7 | 0.2550 | 0.2550 | 0.000000 | **COCOK** |
| Powder Minuman (All Varian) | `ING-POWDER` | kg | 16 | 3.3800 | 3.3800 | 0.000000 | **COCOK** |
| Crumble Cookies & Cream | `ING-CRUMBLE-CNC` | kg | 5 | 0.3850 | 0.3850 | 0.000000 | **COCOK** |
| Crumble Matcha | `ING-CRUMBLE-MATCHA` | kg | 4 | 0.0650 | 0.0650 | 0.000000 | **COCOK** |
| Cup 14oz - Small (1 pack = 50 pcs) | `ING-CUP-14` | pack | 8 | 0.5800 | 0.5800 | 0.000000 | **COCOK** |
| Cup 22oz - Large (1 pack = 50 pcs) | `ING-CUP-22` | pack | 10 | 1.7200 | 1.7200 | 0.000000 | **COCOK** |

---

## 2. Validasi Perkiraan Stok Akhir & Selisih (`variance`)

**Rumus:**
$$\text{expected\_stock} = \max\left(0,\; \text{stok\_sebelumnya} + \text{restock} - \text{pemakaian}\right)$$
$$\text{variance} = \text{stok\_fisik\_closing} - \text{expected\_stock}$$

| ID Bahan | Satuan | Stok Awal | Restock | Pemakaian | Expected (Manual) | Expected (`rop.py`) | Fisik | Variance (Manual) | Variance (`rop.py`) | Catatan Status |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `ING-SUSU` | liter | 35.00 | 20.00 | 25.8500 | 29.1500 | 29.1500 | 29.00 | -0.1500 | -0.1500 | Sesuai perkiraan |
| `ING-ESKRIM` | ember | 1.00 | 0.00 | 0.2550 | 0.7450 | 0.7450 | 0.50 | -0.2450 | -0.2450 | Sesuai perkiraan |
| `ING-POWDER` | kg | 2.00 | 4.00 | 3.3800 | 2.6200 | 2.6200 | 2.50 | -0.1200 | -0.1200 | Sesuai perkiraan |
| `ING-CRUMBLE-CNC` | kg | 1.00 | 1.00 | 0.3850 | 1.6150 | 1.6150 | 1.00 | -0.6150 | -0.6150 | Fisik lebih rendah dari perkiraan (cek pemakaian/susut) |
| `ING-CRUMBLE-MATCHA` | kg | 1.50 | 0.00 | 0.0650 | 1.4350 | 1.4350 | 1.40 | -0.0350 | -0.0350 | Sesuai perkiraan |
| `ING-CUP-14` | pack | 10.00 | 0.00 | 0.5800 | 9.4200 | 9.4200 | 9.50 | +0.0800 | +0.0800 | Sesuai perkiraan |
| `ING-CUP-22` | pack | 10.00 | 0.00 | 1.7200 | 8.2800 | 8.2800 | 9.50 | +1.2200 | +1.2200 | Fisik lebih tinggi dari perkiraan |

---

## 3. Validasi Safety Stock (SS) & Reorder Point (ROP) vs Hitungan Manual

**Rumus Final (`ds/rop.py` dengan Lead Time & Batas Aman Kak Dida):**
- **Metode Utama (`empirical_percentile`, SL 95%):**
  $$SS_{\text{stat}} = \max(0, P_{95} - \bar{d}) \times \sqrt{L}$$
- **Metode Parametrik / Fallback (`normal_z` & `moving_average_fallback`, SL 95%, $Z = 1.6449$):**
  $$SS_{\text{stat}} = Z_{0.95} \times s_d \times \sqrt{L}$$
- **Penerapan Batas Aman Kak Dida & ROP Final:**
  $$SS_{\text{final}} = \max\left(SS_{\text{batas\_aman}}, SS_{\text{stat}}\right), \qquad ROP = (\bar{d} \times L) + SS_{\text{final}}$$
- **Catatan Filter Stockout:** Khusus bahan dependen Es Krim (`ING-ESKRIM`, `ING-LID-DOME`, `ING-SEDOTAN-SENDOK`), 43 hari stockout disaring (`n = 218` hari normal) agar angka 0 saat kehabisan tidak menekan estimasi permintaan.

### 3.1 Validasi Manual — Metode `empirical_percentile` (Data 1 Tahun + Batas Aman Kak Dida)

| ID Bahan | Satuan | LT (hari) | n Hari | Avg/hari (Manual) | P95 (Manual) | SS Stat | Batas Aman Kak Dida | SS Final (Manual) | ROP (Manual) | ROP (`rop.py`) | Selisih | Status (Stok Awal) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `ING-SUSU` | liter | 1 | 261 | 25.8027 | 45.9500 | 20.1473 | 10.00 | 20.1473 | 45.9500 | 45.9500 | 0.000000 | **PERLU_PESAN** (stok=35) |
| `ING-ESKRIM` | ember | 1 | 218 | 0.3513 | 0.6772 | 0.3260 | 1.00 | 1.0000 *(batas aman)* | 1.3513 | 1.3513 | 0.000000 | **KRITIS** (stok=1) |
| `ING-POWDER` | kg | 2 | 261 | 3.2470 | 5.7400 | 3.5256 | 2.00 | 3.5256 | 10.0197 | 10.0197 | 0.000000 | **KRITIS** (stok=2) |
| `ING-CRUMBLE-CNC` | kg | 1 | 261 | 0.3301 | 0.6650 | 0.3349 | 1.00 | 1.0000 *(batas aman)* | 1.3301 | 1.3301 | 0.000000 | **KRITIS** (stok=1) |
| `ING-CRUMBLE-MATCHA` | kg | 1 | 261 | 0.2241 | 0.4325 | 0.2084 | 1.00 | 1.0000 *(batas aman)* | 1.2241 | 1.2241 | 0.000000 | **AMAN** (stok=1.5) |
| `ING-CUP-14` | pack | 2 | 261 | 0.8835 | 1.6000 | 1.0132 | 5.00 | 5.0000 *(batas aman)* | 6.7670 | 6.7670 | 0.000000 | **AMAN** (stok=10) |
| `ING-CUP-22` | pack | 2 | 261 | 1.5341 | 2.7000 | 1.6488 | 5.00 | 5.0000 *(batas aman)* | 8.0682 | 8.0682 | 0.000000 | **AMAN** (stok=10) |

### 3.2 Validasi Manual — Fallback Rata-Rata Bergerak 7 Hari (`moving_average_fallback`)

Digunakan otomatis ketika ML Service tidak aktif/timeout (`predicted_daily_demand = None`), memakai 7 hari normal terakhir dari dataset 1 tahun.

| ID Bahan | Satuan | LT | Avg 7d (Manual) | Std 7d (Manual) | SS Stat | Batas Aman | SS Final | ROP (Manual) | ROP (`rop.py`) | Selisih | Saran Order (Stok Awal) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `ING-SUSU` | liter | 1 | 32.2929 | 8.8604 | 14.5740 | 10.00 | 14.5740 | 46.8669 | 46.8669 | 0.000000 | 44.1598 (PERLU_PESAN) |
| `ING-ESKRIM` | ember | 1 | 0.4157 | 0.1041 | 0.1712 | 1.00 | 1.0000 | 1.4157 | 1.4157 | 0.000000 | 0.8314 (KRITIS) |
| `ING-POWDER` | kg | 2 | 4.0743 | 1.0516 | 2.4462 | 2.00 | 2.4462 | 10.5947 | 10.5947 | 0.000000 | 12.6690 (KRITIS) |
| `ING-CRUMBLE-CNC` | kg | 1 | 0.4571 | 0.1774 | 0.2918 | 1.00 | 1.0000 | 1.4571 | 1.4571 | 0.000000 | 0.9142 (KRITIS) |
| `ING-CRUMBLE-MATCHA` | kg | 1 | 0.2736 | 0.0826 | 0.1359 | 1.00 | 1.0000 | 1.2736 | 1.2736 | 0.000000 | 0.0000 (AMAN) |
| `ING-CUP-14` | pack | 2 | 1.2200 | 0.4710 | 1.0957 | 5.00 | 5.0000 | 7.4400 | 7.4400 | 0.000000 | 0.0000 (AMAN) |
| `ING-CUP-22` | pack | 2 | 1.8514 | 0.5476 | 1.2738 | 5.00 | 5.0000 | 8.7029 | 8.7029 | 0.000000 | 0.0000 (AMAN) |

---

## 4. Hasil Uji Skenario Ekstrem (Acuan Uji Bagian F)

Tabel berikut dapat langsung digunakan sebagai **test oracle / acuan verifikasi Bagian F (Pengujian Fungsional & Keandalan)**.

| ID Uji | Skenario Ekstrem | Input Uji | Ekspektasi | Hasil Aktual (`rop.py`) | Status |
|---|---|---|---|---|---|
| `E1` | Pemakaian nol terus-menerus (`[0]*7`) | usage=0 semua, ING-SUSU closing=5 L | Raw ROP=0; dgn batas aman Kak Dida SS=10, ROP=10, status=KRITIS | raw_ROP=0.0, floor_SS=10.0, status=KRITIS | **LULUS** |
| `E2` | Pemakaian konstan tanpa variasi (`[25.0]*10`, LT=2) | usage=25.0 konstan, LT=2, tanpa batas aman | SS=0.0, ROP=50.0 di metode empirical maupun normal_z | emp_ROP=50.0 (SS=0.0), z_ROP=50.0 | **LULUS** |
| `E3` | Lonjakan ekstrem event/wisuda (outlier 4x normal: `[25]*9 + [100]`) | 9 hari 25 L + 1 hari 100 L, LT=1 | SS naik signifikan (>20 L) & ROP > rata-rata harian (32.5 L) | emp: SS=33.75, ROP=66.25; z: SS=39.0111, ROP=71.5111 | **LULUS** |
| `E4` | Seluruh hari riwayat berstatus stockout (`is_stockout_day=True` semua) | 5 hari ING-ESKRIM usage=0, stockout=True, closing=0.5 | Tidak crash/division-by-zero; fallback memakai seluruh hari + batas aman 1.0 -> KRITIS | len_fallback=5, SS=1.0, ROP=1.0, status=KRITIS | **LULUS** |
| `E5` | Riwayat kosong / 1 hari (< 3 hari minimum — outlet baru) | ING-ESKRIM history=[] & len=1, closing=1.0; plus raw n=1 normal_z | Fallback referensi Kak Dida (avg=2.0, SS=1.0, ROP=3.0); n=1 tidak crash stdev | source=reference_fallback, ROP=3.0, raw_n1_SS=0.0 | **LULUS** |
| `E6` | Lead time ekstrem (`LT=0` hari vs `LT=14` hari) | usage=[20,22,25,28,30], LT=0 & LT=14 | LT=0 -> SS=0 & ROP=0; LT=14 -> ROP > 14*avg (350.0) + SS skala sqrt(14) | LT0_ROP=0.0; LT14_SS=17.2116, LT14_ROP=367.2116 | **LULUS** |
| `E7` | Stok closing = 0 (habis total di outlet) | ING-POWDER closing=0.0 kg | status=KRITIS, needs_reorder=True, recommended_order = ROP + avg_daily | status=KRITIS, needs_reorder=True, order=5.0 kg | **LULUS** |
| `E8` | Uji batas persis (`closing == SS`, `closing == ROP`, `closing == ROP + 0.01`) | ING-ESKRIM (SS=1.0, ROP=3.0): closing=1.0, 3.0, 3.01 | 1.0 -> KRITIS; 3.0 -> PERLU_PESAN; 3.01 -> AMAN (order=0) | 1.0=KRITIS, 3.0=PERLU_PESAN, 3.01=AMAN (order=0.0) | **LULUS** |
| `E9` | ML Service mati/timeout (`predicted_daily_demand=None`) vs aktif | 10 hari riwayat ING-SUSU (21..30 L); ML=42 L vs ML=None | ML aktif -> ml_prediction (42.0); ML mati -> moving_average_fallback (avg 7 hari = 27.0) | ml=ml_prediction(42.0), fb=moving_average_fallback(27.0) | **LULUS** |
| `E10` | Input tidak valid (kosong, negatif, NaN, Inf, LT<0, SL di luar 0..1) | 9 variasi input invalid | Seluruh 9 kasus ditolak dengan ValueError | 9/9 ditolak ValueError | **LULUS** |

---

## 5. Cara Menjalankan Ulang Validasi

```bash
# Jalankan validasi manual & generate ulang laporan ini
python3 ds/validate_rop.py

# Jalankan seluruh unit test modul DS
python3 -m unittest discover -s ds -p "test_*.py" -v
```
