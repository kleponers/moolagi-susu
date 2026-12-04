# Kamus Data (Data Dictionary) - Moolagi Susu

Dokumen ini berisi penjelasan struktur data *dummy* dan asumsi bisnis yang digunakan dalam *pipeline* analisis. Data asli dari klien bersifat **CONFIDENTIAL** dan tidak diunggah ke repositori ini.

## A. sales_penjualan_dummy.csv
Tabel simulasi transaksi penjualan harian.
* **tanggal**: Tanggal transaksi (Format: YYYY-MM-DD).
* **hari_ke**: Urutan hari simulasi (1, 2, 3, dst).
* **menu_id**: Kode unik gabungan dari kategori, rasa, dan ukuran (Misal: MOO-BASIC-COKELAT-S).
* **kategori**: Kategori minuman (Moo Basic, Moo Special, Moo Float).
* **varian_rasa**: Rasa minuman (Original, Cokelat, Taro, Tiramisu, Red Velvet, Cookies & Cream, Matcha).
* **ukuran**: Ukuran cup. S = 14 oz (Small), L = 22 oz (Large).
* **qty**: Jumlah cup yang terjual.
* **is_stockout_day**: Bendera (True/False) yang menandai apakah pada hari tersebut terjadi kehabisan stok bahan baku kritis (terutama es krim/cup).

## B. daily_ingredient_usage.csv
Tabel *pivot* hasil konversi jumlah cup terjual menjadi total pemakaian bahan baku per hari.
* **Satuan Susu Pasteurisasi**: Liter (L). Kebutuhan harian rata-rata ~50 L.
* **Satuan Es Krim**: Ember/Tub (1 tub = 8 kg). 1 scoop = 60 gram.
* **Satuan Es Batu**: Bal (1 bal = 10 kg).
* **Satuan Powder & Crumble**: Kilogram (kg).
* **Satuan SKM**: Kaleng (490 gram).
* **Satuan Cup, Sedotan, Tutup**: Pcs (1 pack = 50 pcs).

*Catatan: Parameter batas aman, resep, dan lead time diatur dalam variabel `master_data` di script Python.*