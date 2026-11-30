-- ============================================================================
-- Migrasi Master Bahan Satuan Bulat & Lead Time — Hasil Meet Kak Dida (27 Nov 2026)
-- Jalankan di Supabase SQL Editor (aman dijalankan berulang kali / idempoten).
-- ============================================================================

-- 1. Nonaktifkan bahan placeholder lama tanpa menghapus log historis
UPDATE ingredients
SET is_active = FALSE, updated_at = NOW()
WHERE id IN ('ING-GULA', 'ING-PERISA');

-- 2. Upsert 15 bahan baku sesuai satuan bulat & lead time Moolagi Susu (27 Nov 2026)
INSERT INTO ingredients (id, code, name, unit, lead_time_days, is_critical, is_assumption, is_active) VALUES
    ('ING-ESKRIM',         'ING-ESKRIM',         'Es Krim Vanila (1 ember = 8L)',   'ember',  1, TRUE,  FALSE, TRUE),
    ('ING-SUSU',           'ING-SUSU',           'Susu Pasteurisasi',               'liter',  1, TRUE,  FALSE, TRUE),
    ('ING-POWDER',         'ING-POWDER',         'Powder Minuman (All Varian)',     'kg',     2, TRUE,  FALSE, TRUE),
    ('ING-CRUMBLE-CNC',    'ING-CRUMBLE-CNC',    'Crumble Cookies & Cream',         'kg',     1, TRUE,  FALSE, TRUE),
    ('ING-CRUMBLE-MATCHA', 'ING-CRUMBLE-MATCHA', 'Crumble Matcha',                  'kg',     1, TRUE,  FALSE, TRUE),
    ('ING-CRUMBLE-RV',     'ING-CRUMBLE-RV',     'Crumble Red Velvet',              'kg',     1, FALSE, FALSE, TRUE),
    ('ING-CRUMBLE-TIRA',   'ING-CRUMBLE-TIRA',   'Crumble Tiramisu',                'kg',     1, FALSE, FALSE, TRUE),
    ('ING-ESBATU',         'ING-ESBATU',         'Es Batu (1 bal = 10kg)',          'bal',    1, TRUE,  FALSE, TRUE),
    ('ING-SKM',            'ING-SKM',            'Susu Kental Manis (SKM)',         'kaleng', 2, FALSE, FALSE, TRUE),
    ('ING-CHEESE',         'ING-CHEESE',         'Cheese Foam',                     'pack',   3, FALSE, FALSE, TRUE),
    ('ING-CUP',            'ING-CUP',            'Cup Minuman (1 pack = 50 pcs)',   'pack',   2, FALSE, FALSE, TRUE),
    ('ING-LID-DOME',       'ING-LID-DOME',       'Lid Dome (Tutup Moo Float)',      'pack',   2, FALSE, FALSE, TRUE),
    ('ING-SEDOTAN',        'ING-SEDOTAN',        'Sedotan (Biasa & Sendok)',        'pack',   2, FALSE, FALSE, TRUE),
    ('ING-PLASTIK',        'ING-PLASTIK',        'Plastik T',                       'pack',   2, FALSE, FALSE, TRUE),
    ('ING-SEALER',         'ING-SEALER',         'Lid Sealer',                      'roll',   3, FALSE, FALSE, TRUE)
ON CONFLICT (id) DO UPDATE SET
    name = EXCLUDED.name,
    unit = EXCLUDED.unit,
    lead_time_days = EXCLUDED.lead_time_days,
    is_critical = EXCLUDED.is_critical,
    is_assumption = EXCLUDED.is_assumption,
    is_active = TRUE,
    updated_at = NOW();

-- 3. Seed stok awal (27 Nov 2026) untuk bahan baru yang belum punya log stok
INSERT INTO stock_logs (log_date, ingredient_id, closing_stock, restock_qty, is_stockout_day, notes, recorded_by)
SELECT '2026-11-27'::date, v.ingredient_id, v.closing_stock, 0, FALSE, 'Seed awal satuan bulat (meet 27 Nov)', 'usr-karyawan-01'
FROM (VALUES
    ('ING-ESKRIM',         1.0),
    ('ING-SUSU',          35.0),
    ('ING-POWDER',         2.0),
    ('ING-CRUMBLE-CNC',    1.0),
    ('ING-CRUMBLE-MATCHA', 1.5),
    ('ING-CRUMBLE-RV',     3.0),
    ('ING-CRUMBLE-TIRA',   3.0),
    ('ING-ESBATU',         1.0),
    ('ING-SKM',           12.0),
    ('ING-CHEESE',         8.0),
    ('ING-CUP',           10.0),
    ('ING-LID-DOME',      12.0),
    ('ING-SEDOTAN',        3.0),
    ('ING-PLASTIK',        6.0),
    ('ING-SEALER',         2.0)
) AS v(ingredient_id, closing_stock)
WHERE NOT EXISTS (
    SELECT 1 FROM stock_logs sl
    WHERE sl.log_date = '2026-11-27'::date AND sl.ingredient_id = v.ingredient_id
);
