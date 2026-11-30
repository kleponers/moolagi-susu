-- ============================================================================
-- Migrasi Pemisahan Cup 14oz/22oz & Sedotan Biasa/Sendok — Sesuai Sheet Kak Fahmi (30 Nov 2026)
-- Jalankan di Supabase SQL Editor (aman dijalankan berulang kali / idempoten).
-- ============================================================================

-- 1. Nonaktifkan ID gabungan lama tanpa menghapus log historis (jaga FK stock_logs)
UPDATE ingredients
SET is_active = FALSE, updated_at = NOW()
WHERE id IN ('ING-CUP', 'ING-SEDOTAN');

-- 2. Upsert 4 bahan terpisah + perjelas label Lid Sealer (total bahan aktif: 17)
INSERT INTO ingredients (id, code, name, unit, lead_time_days, is_critical, is_assumption, is_active) VALUES
    ('ING-CUP-14',          'ING-CUP-14',          'Cup 14oz - Small (1 pack = 50 pcs)',  'pack', 2, FALSE, FALSE, TRUE),
    ('ING-CUP-22',          'ING-CUP-22',          'Cup 22oz - Large (1 pack = 50 pcs)',  'pack', 2, FALSE, FALSE, TRUE),
    ('ING-SEDOTAN-BIASA',   'ING-SEDOTAN-BIASA',   'Sedotan Biasa',                       'pack', 2, FALSE, FALSE, TRUE),
    ('ING-SEDOTAN-SENDOK',  'ING-SEDOTAN-SENDOK',  'Sedotan Sendok',                      'pack', 2, FALSE, FALSE, TRUE),
    ('ING-SEALER',          'ING-SEALER',          'Lid Sealer (0 = roll terakhir dipakai)', 'roll', 3, FALSE, FALSE, TRUE)
ON CONFLICT (id) DO UPDATE SET
    name = EXCLUDED.name,
    unit = EXCLUDED.unit,
    lead_time_days = EXCLUDED.lead_time_days,
    is_critical = EXCLUDED.is_critical,
    is_assumption = EXCLUDED.is_assumption,
    is_active = TRUE,
    updated_at = NOW();

-- 3. Seed stok awal untuk 4 bahan baru jika belum ada log stok
INSERT INTO stock_logs (log_date, ingredient_id, closing_stock, restock_qty, is_stockout_day, notes, recorded_by)
SELECT '2026-11-30'::date, v.ingredient_id, v.closing_stock, 0, FALSE, 'Seed awal pemisahan item (sheet Kak Fahmi)', 'usr-karyawan-01'
FROM (VALUES
    ('ING-CUP-14',          10.0),
    ('ING-CUP-22',          10.0),
    ('ING-SEDOTAN-BIASA',    3.0),
    ('ING-SEDOTAN-SENDOK',   3.0)
) AS v(ingredient_id, closing_stock)
WHERE NOT EXISTS (
    SELECT 1 FROM stock_logs sl
    WHERE sl.ingredient_id = v.ingredient_id
);
