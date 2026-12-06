"""Pipeline Feature Engineering & Time-Based Train/Test Split (Tanpa Data Leakage) — Moolagi Susu.

Menyiapkan dataset terproses siap latih model prediksi pemakaian bahan baku harian untuk
diserahkan ke tim AI Engineer (Faizah / `ml-service/`).

Prinsip anti-data-leakage yang dijaga ketat:
1. Seluruh fitur lag & rolling dihitung per `ingredient_id` secara kronologis dengan `.shift(1)`
   (hanya memakai informasi strictly `< t`).
2. Penanganan hari stockout untuk fitur lag memakai forward-fill kausal (`ffill` dari hari normal
   sebelumnya, tidak pernah `bfill`).
3. Kolom `is_stockout_day` dan `is_ingredient_stockout` pada hari `t` adalah metadata target /
   filter latih (`is_trainable_target`), BUKAN fitur prediksi X untuk hari `t`. Fitur stockout yang
   boleh dipakai sebagai X adalah versi lag (`stockout_lag_1`, `stockout_count_5d`, `days_since_stockout`).
4. Pembagian train/test dilakukan secara kronologis (strict temporal split, tanpa shuffle) dilengkapi
   indeks `walk_forward_fold` untuk expanding-window walk-forward validation.

Jalankan:
    python3 ds/feature_engineering.py
"""

from __future__ import annotations

import json
import math
import statistics
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

DS_DIR = Path(__file__).resolve().parent
if str(DS_DIR) not in sys.path:
    sys.path.insert(0, str(DS_DIR))

from rop import ICE_CREAM_DEPENDENT_INGREDIENTS, INGREDIENT_PARAMETERS  # noqa: E402

DATA_DIR = DS_DIR / "data"
PROCESSED_DIR = DATA_DIR / "processed"

WARMUP_DAYS = 20
TEST_RATIO = 0.20
WALK_FORWARD_FOLDS = 4

# Daftar kolom fitur input (X) yang 100% aman dipakai untuk melatih model (nol data leakage)
FEATURE_COLUMNS: tuple[str, ...] = (
    # Kalender & hari dalam minggu (outlet buka Senin-Jumat)
    "day_of_week",
    "is_mon_to_wed",
    "is_friday",
    "day_of_month",
    "month",
    "week_of_year",
    "dow_sin",
    "dow_cos",
    "month_sin",
    "month_cos",
    # Konteks kalender akademik IPB & iklim Bogor (diketahui sebelum hari t)
    "is_exam_week",
    "is_campus_break",
    "is_holiday",
    "is_event_day",
    "musim_hujan",
    "musim_panas",
    "musim_transisi",
    # Lag & rolling pemakaian mentah (strictly < t)
    "usage_lag_1",
    "usage_lag_2",
    "usage_lag_5",
    "usage_lag_7",
    "usage_lag_10",
    "rolling_mean_5d",
    "rolling_mean_7d",
    "rolling_std_7d",
    "rolling_mean_20d",
    # Lag & rolling bebas bias stockout secara kausal (strictly < t)
    "usage_clean_lag_1",
    "usage_clean_lag_5",
    "usage_clean_lag_7",
    "rolling_clean_mean_7d",
    "rolling_clean_std_7d",
    # Lag indikator stockout (strictly < t — bukan stockout hari t!)
    "stockout_lag_1",
    "stockout_count_5d",
    "days_since_stockout",
)

# Metadata & target (jangan masukkan ke matriks X!)
METADATA_COLUMNS: tuple[str, ...] = (
    "date",
    "ingredient_id",
    "ingredient_name",
    "unit",
    "lead_time_days",
    "is_critical",
    "musim",
    "periode_akademik",
    "day_name",
    "is_stockout_day",
    "is_ingredient_stockout",
    "is_trainable_target",
    "split",
    "walk_forward_fold",
)

TARGET_COLUMN = "usage"

_INDONESIAN_DAYS = {
    0: "Senin",
    1: "Selasa",
    2: "Rabu",
    3: "Kamis",
    4: "Jumat",
    5: "Sabtu",
    6: "Minggu",
}


def _compute_causal_clean_rolling(
    usages: np.ndarray,
    is_ing_stockout: np.ndarray,
    window: int = 7,
) -> tuple[np.ndarray, np.ndarray]:
    """Hitung rata-rata & std sampel dari maksimal `window` hari normal terakhir SEBELUM hari t.

    Logika ini 100% kausal (strictly `< t`) dan identik dengan baseline `moving_average_7d`
    pada `ml-service/main.py` (`hitung_baseline`).
    """
    n = len(usages)
    means = np.full(n, np.nan, dtype=float)
    stds = np.full(n, np.nan, dtype=float)
    normal_buffer: list[float] = []
    all_buffer: list[float] = []

    for i in range(n):
        if i > 0:
            src = normal_buffer if normal_buffer else all_buffer
            recent = src[-window:]
            means[i] = sum(recent) / len(recent)
            stds[i] = statistics.stdev(recent) if len(recent) > 1 else 0.0

        # Tambahkan observasi hari i SETELAH fitur hari i dihitung (mencegah leakage!)
        val = float(usages[i])
        all_buffer.append(val)
        if not bool(is_ing_stockout[i]):
            normal_buffer.append(val)

    return means, stds


def _compute_days_since_stockout(is_stockout: np.ndarray) -> np.ndarray:
    """Hitung jarak hari kerja sejak stockout terakhir SEBELUM hari t (strictly `< t`).

    Jika belum pernah terjadi stockout sebelum hari t, isi dengan jumlah hari kerja yang telah berlalu (i).
    """
    n = len(is_stockout)
    out = np.zeros(n, dtype=float)
    last_so_idx: int | None = None

    for i in range(n):
        out[i] = float(i - last_so_idx) if last_so_idx is not None else float(i)
        if bool(is_stockout[i]):
            last_so_idx = i

    return out


def build_feature_dataframe(
    sales_df: pd.DataFrame,
    usage_df: pd.DataFrame,
    *,
    warmup_days: int = WARMUP_DAYS,
    test_ratio: float = TEST_RATIO,
    n_walk_forward_folds: int = WALK_FORWARD_FOLDS,
) -> pd.DataFrame:
    """Bangun tabel fitur panjang (1 baris = 1 bahan x 1 hari kerja) tanpa data leakage."""
    # 1. Ekstrak metadata harian dari sales_df (agregasi stockout dengan .any() agar akurat!)
    sales_meta = (
        sales_df.groupby("tanggal", as_index=False)
        .agg(
            is_stockout_day=("is_stockout_day", "any"),
            musim=("musim", "first"),
            periode_akademik=("periode_akademik", "first"),
            is_exam_week=("is_exam_week", "first"),
            is_campus_break=("is_campus_break", "first"),
            is_holiday=("is_holiday", "first"),
            is_event_day=("is_event_day", "first"),
        )
        .sort_values("tanggal")
        .reset_index(drop=True)
    )

    # 2. Ubah usage_df (wide) -> long format (tanggal, ingredient_id, usage)
    name_to_id = {spec.ingredient_name: ing_id for ing_id, spec in INGREDIENT_PARAMETERS.items()}
    usage_sorted = usage_df.sort_values("tanggal").reset_index(drop=True)

    missing_cols = [name for name in name_to_id if name not in usage_sorted.columns]
    if missing_cols:
        raise ValueError(f"Kolom bahan tidak ditemukan di daily_ingredient_usage: {missing_cols}")

    long_frames: list[pd.DataFrame] = []
    for ing_id, spec in INGREDIENT_PARAMETERS.items():
        sub = pd.DataFrame(
            {
                "date": usage_sorted["tanggal"].astype(str),
                "ingredient_id": ing_id,
                "ingredient_name": spec.ingredient_name,
                "unit": spec.unit,
                "lead_time_days": spec.lead_time_days,
                "is_critical": int(spec.is_critical),
                TARGET_COLUMN: usage_sorted[spec.ingredient_name].astype(float),
            }
        )
        long_frames.append(sub)

    panel = pd.concat(long_frames, ignore_index=True)
    panel = panel.merge(sales_meta, left_on="date", right_on="tanggal", how="left").drop(columns=["tanggal"])

    # 3. Urutkan kronologis per ingredient_id
    panel["date_dt"] = pd.to_datetime(panel["date"])
    panel = panel.sort_values(["ingredient_id", "date_dt"]).reset_index(drop=True)

    # 4. Flag stockout & target training filter
    panel["is_stockout_day"] = panel["is_stockout_day"].astype(int)
    panel["is_ingredient_stockout"] = (
        (panel["is_stockout_day"] == 1) & (panel["ingredient_id"].isin(ICE_CREAM_DEPENDENT_INGREDIENTS))
    ).astype(int)
    panel["is_trainable_target"] = (panel["is_ingredient_stockout"] == 0).astype(int)

    # 5. Fitur kalender & hari dalam minggu (diketahui sebelum hari t)
    panel["day_of_week"] = panel["date_dt"].dt.dayofweek.astype(int)
    panel["day_name"] = panel["day_of_week"].map(_INDONESIAN_DAYS)
    panel["is_mon_to_wed"] = panel["day_of_week"].isin([0, 1, 2]).astype(int)
    panel["is_friday"] = (panel["day_of_week"] == 4).astype(int)
    panel["day_of_month"] = panel["date_dt"].dt.day.astype(int)
    panel["month"] = panel["date_dt"].dt.month.astype(int)
    panel["week_of_year"] = panel["date_dt"].dt.isocalendar().week.astype(int)

    # Encoding siklikal (5 hari kerja operasional & 12 bulan)
    panel["dow_sin"] = np.round(np.sin(2.0 * math.pi * panel["day_of_week"] / 5.0), 6)
    panel["dow_cos"] = np.round(np.cos(2.0 * math.pi * panel["day_of_week"] / 5.0), 6)
    panel["month_sin"] = np.round(np.sin(2.0 * math.pi * (panel["month"] - 1) / 12.0), 6)
    panel["month_cos"] = np.round(np.cos(2.0 * math.pi * (panel["month"] - 1) / 12.0), 6)

    # Konteks IPB & Musim Bogor (0/1)
    for col in ("is_exam_week", "is_campus_break", "is_holiday", "is_event_day"):
        panel[col] = panel[col].astype(int)
    panel["musim_hujan"] = (panel["musim"] == "hujan").astype(int)
    panel["musim_panas"] = (panel["musim"] == "panas").astype(int)
    panel["musim_transisi"] = (panel["musim"] == "transisi").astype(int)

    # 6. Fitur lag & rolling per ingredient_id (STRICTLY CAUSAL — .shift(1))
    engineered_groups: list[pd.DataFrame] = []
    for ing_id, grp in panel.groupby("ingredient_id", sort=True):
        g = grp.sort_values("date_dt").copy()
        u = g[TARGET_COLUMN]
        so_ing = g["is_ingredient_stockout"]
        so_outlet = g["is_stockout_day"]

        # Raw lags & rolling (strictly < t)
        g["usage_lag_1"] = u.shift(1)
        g["usage_lag_2"] = u.shift(2)
        g["usage_lag_5"] = u.shift(5)
        g["usage_lag_7"] = u.shift(7)
        g["usage_lag_10"] = u.shift(10)

        u_prev = u.shift(1)
        g["rolling_mean_5d"] = u_prev.rolling(5, min_periods=5).mean()
        g["rolling_mean_7d"] = u_prev.rolling(7, min_periods=7).mean()
        g["rolling_std_7d"] = u_prev.rolling(7, min_periods=7).std(ddof=1)
        g["rolling_mean_20d"] = u_prev.rolling(20, min_periods=20).mean()

        # Causal stockout-clean series: ganti hari stockout bahan dgn NaN -> ffill kausal (NO bfill!)
        clean_series = u.where(so_ing == 0, np.nan).ffill()
        g["usage_clean_lag_1"] = clean_series.shift(1)
        g["usage_clean_lag_5"] = clean_series.shift(5)
        g["usage_clean_lag_7"] = clean_series.shift(7)

        rc_mean, rc_std = _compute_causal_clean_rolling(
            u.to_numpy(dtype=float),
            so_ing.to_numpy(dtype=bool),
            window=7,
        )
        g["rolling_clean_mean_7d"] = rc_mean
        g["rolling_clean_std_7d"] = rc_std

        # Lag indikator stockout (strictly < t)
        g["stockout_lag_1"] = so_outlet.shift(1)
        g["stockout_count_5d"] = so_outlet.shift(1).rolling(5, min_periods=5).sum()
        g["days_since_stockout"] = _compute_days_since_stockout(so_outlet.to_numpy(dtype=bool))

        engineered_groups.append(g)

    full_df = pd.concat(engineered_groups, ignore_index=True)

    # 7. Pembagian berbasis waktu (strict temporal split + expanding walk-forward folds)
    unique_dates = sorted(full_df["date"].unique())
    n_dates = len(unique_dates)
    if n_dates <= warmup_days + 10:
        raise ValueError(f"Jumlah hari ({n_dates}) terlalu sedikit untuk warmup_days={warmup_days}.")

    warmup_dates = set(unique_dates[:warmup_days])
    usable_dates = unique_dates[warmup_days:]
    n_test = max(1, int(round(len(usable_dates) * test_ratio)))
    n_train = len(usable_dates) - n_test

    train_dates = usable_dates[:n_train]
    test_dates = usable_dates[n_train:]
    train_set = set(train_dates)
    test_set = set(test_dates)

    def _assign_split(dt: str) -> str:
        if dt in warmup_dates:
            return "warmup"
        if dt in train_set:
            return "train"
        return "test"

    full_df["split"] = full_df["date"].map(_assign_split)

    # Expanding walk-forward folds di dalam train set (0 = initial train only, 1..K = validation fold k)
    # Minimal blok awal ~40% train, sisanya dibagi merata ke K fold validasi berurutan waktu
    init_block = max(20, int(round(n_train * 0.40)))
    remaining = n_train - init_block
    fold_size = max(1, remaining // n_walk_forward_folds)
    wf_map: dict[str, int] = {}
    for idx, dt in enumerate(train_dates):
        if idx < init_block:
            wf_map[dt] = 0
        else:
            fold_num = min(n_walk_forward_folds, 1 + (idx - init_block) // fold_size)
            wf_map[dt] = fold_num
    for dt in warmup_dates:
        wf_map[dt] = -1
    for dt in test_dates:
        wf_map[dt] = n_walk_forward_folds + 1  # holdout test set

    full_df["walk_forward_fold"] = full_df["date"].map(wf_map).astype(int)

    # Pembulatan rapi 6 desimal untuk kolom float fitur & target
    float_cols = [
        TARGET_COLUMN,
        "usage_lag_1",
        "usage_lag_2",
        "usage_lag_5",
        "usage_lag_7",
        "usage_lag_10",
        "rolling_mean_5d",
        "rolling_mean_7d",
        "rolling_std_7d",
        "rolling_mean_20d",
        "usage_clean_lag_1",
        "usage_clean_lag_5",
        "usage_clean_lag_7",
        "rolling_clean_mean_7d",
        "rolling_clean_std_7d",
    ]
    for col in float_cols:
        full_df[col] = full_df[col].round(6)

    ordered_cols = list(METADATA_COLUMNS) + [TARGET_COLUMN] + list(FEATURE_COLUMNS)
    full_df = full_df[ordered_cols].sort_values(["ingredient_id", "date"]).reset_index(drop=True)
    return full_df


def evaluate_baseline_ma7(test_df: pd.DataFrame) -> pd.DataFrame:
    """Hitung metrik baseline `moving_average_7d` (`rolling_clean_mean_7d`) pada test set untuk acuan Faizah.

    Evaluasi dilakukan pada hari non-stockout (`is_trainable_target == 1`) sesuai rancangan eksperimen.
    """
    eval_df = test_df[test_df["is_trainable_target"] == 1].copy()
    rows: list[dict[str, Any]] = []
    for ing_id, grp in eval_df.groupby("ingredient_id", sort=True):
        y_true = grp[TARGET_COLUMN].to_numpy(dtype=float)
        y_pred = grp["rolling_clean_mean_7d"].to_numpy(dtype=float)
        err = y_true - y_pred
        mae = float(np.mean(np.abs(err)))
        rmse = float(np.sqrt(np.mean(err ** 2)))
        pos_mask = y_true > 0
        mape = float(np.mean(np.abs(err[pos_mask]) / y_true[pos_mask]) * 100.0) if np.any(pos_mask) else float("nan")
        denom = np.abs(y_true) + np.abs(y_pred)
        smape = float(np.mean(np.where(denom > 0, 2.0 * np.abs(err) / denom, 0.0)) * 100.0)
        rows.append(
            {
                "ingredient_id": ing_id,
                "ingredient_name": grp["ingredient_name"].iloc[0],
                "unit": grp["unit"].iloc[0],
                "is_critical": bool(grp["is_critical"].iloc[0]),
                "n_test_days": len(grp),
                "mae": round(mae, 4),
                "rmse": round(rmse, 4),
                "mape_pct": round(mape, 2),
                "smape_pct": round(smape, 2),
            }
        )
    return pd.DataFrame(rows)


def run_pipeline(
    sales_path: Path = DATA_DIR / "sales_penjualan_dummy.csv",
    usage_path: Path = DATA_DIR / "daily_ingredient_usage_dummy.csv",
    output_dir: Path = PROCESSED_DIR,
) -> dict[str, Any]:
    """Jalankan pipeline penuh: build fitur, split temporal, verifikasi, simpan CSV + metadata JSON."""
    sales_df = pd.read_csv(sales_path)
    usage_df = pd.read_csv(usage_path)

    full_df = build_feature_dataframe(sales_df, usage_df)
    train_df = full_df[full_df["split"] == "train"].reset_index(drop=True)
    test_df = full_df[full_df["split"] == "test"].reset_index(drop=True)

    # Verifikasi tegas sebelum menyimpan
    assert train_df["date"].max() < test_df["date"].min(), "Data leakage terdeteksi: tanggal train >= test!"
    assert int(train_df[list(FEATURE_COLUMNS)].isna().sum().sum()) == 0, "Train set masih mengandung NaN!"
    assert int(test_df[list(FEATURE_COLUMNS)].isna().sum().sum()) == 0, "Test set masih mengandung NaN!"

    output_dir.mkdir(parents=True, exist_ok=True)
    full_path = output_dir / "ml_dataset_full.csv"
    train_path = output_dir / "ml_train.csv"
    test_path = output_dir / "ml_test.csv"
    meta_path = output_dir / "dataset_metadata.json"

    full_df.to_csv(full_path, index=False)
    train_df.to_csv(train_path, index=False)
    test_df.to_csv(test_path, index=False)

    baseline_df = evaluate_baseline_ma7(test_df)

    # Ringkasan rentang tanggal & fold untuk dokumentasi
    wf_summary = []
    for k in range(1, WALK_FORWARD_FOLDS + 1):
        tr_sub = train_df[train_df["walk_forward_fold"] < k]
        va_sub = train_df[train_df["walk_forward_fold"] == k]
        wf_summary.append(
            {
                "fold": k,
                "train_start": tr_sub["date"].min(),
                "train_end": tr_sub["date"].max(),
                "train_days": int(tr_sub["date"].nunique()),
                "val_start": va_sub["date"].min(),
                "val_end": va_sub["date"].max(),
                "val_days": int(va_sub["date"].nunique()),
            }
        )

    metadata = {
        "source_files": {
            "sales": str(sales_path.relative_to(DS_DIR.parent)),
            "daily_usage": str(usage_path.relative_to(DS_DIR.parent)),
        },
        "total_rows_full": int(len(full_df)),
        "total_ingredients": int(full_df["ingredient_id"].nunique()),
        "total_days_full": int(full_df["date"].nunique()),
        "warmup_days": WARMUP_DAYS,
        "splits": {
            "warmup": {
                "rows": int((full_df["split"] == "warmup").sum()),
                "days": int(full_df[full_df["split"] == "warmup"]["date"].nunique()),
                "date_min": full_df[full_df["split"] == "warmup"]["date"].min(),
                "date_max": full_df[full_df["split"] == "warmup"]["date"].max(),
            },
            "train": {
                "rows": int(len(train_df)),
                "days": int(train_df["date"].nunique()),
                "date_min": train_df["date"].min(),
                "date_max": train_df["date"].max(),
                "exam_days": int(train_df.drop_duplicates("date")["is_exam_week"].sum()),
                "event_days": int(train_df.drop_duplicates("date")["is_event_day"].sum()),
                "stockout_days": int(train_df.drop_duplicates("date")["is_stockout_day"].sum()),
            },
            "test": {
                "rows": int(len(test_df)),
                "days": int(test_df["date"].nunique()),
                "date_min": test_df["date"].min(),
                "date_max": test_df["date"].max(),
                "exam_days": int(test_df.drop_duplicates("date")["is_exam_week"].sum()),
                "event_days": int(test_df.drop_duplicates("date")["is_event_day"].sum()),
                "stockout_days": int(test_df.drop_duplicates("date")["is_stockout_day"].sum()),
            },
        },
        "walk_forward_folds": wf_summary,
        "target_column": TARGET_COLUMN,
        "feature_columns": list(FEATURE_COLUMNS),
        "metadata_columns": list(METADATA_COLUMNS),
        "baseline_ma7_test_metrics": baseline_df.to_dict(orient="records"),
    }
    meta_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    return {
        "full_path": full_path,
        "train_path": train_path,
        "test_path": test_path,
        "meta_path": meta_path,
        "metadata": metadata,
        "baseline_df": baseline_df,
    }


def main() -> None:
    out = run_pipeline()
    meta = out["metadata"]
    tr = meta["splits"]["train"]
    te = meta["splits"]["test"]
    print(f"[OK] Full dataset : {out['full_path']} ({meta['total_rows_full']} baris, {meta['total_days_full']} hari)")
    print(f"[OK] Train split  : {out['train_path']} ({tr['rows']} baris, {tr['days']} hari: {tr['date_min']} s.d. {tr['date_max']})")
    print(f"[OK] Test split   : {out['test_path']} ({te['rows']} baris, {te['days']} hari: {te['date_min']} s.d. {te['date_max']})")
    print(f"[OK] Metadata     : {out['meta_path']}")
    print(f"[OK] Jumlah fitur : {len(FEATURE_COLUMNS)} fitur bebas data leakage (0 NaN di train & test)")
    print("\nBenchmark Baseline moving_average_7d pada Test Set (bahan kritis):")
    crit = out["baseline_df"][out["baseline_df"]["ingredient_id"].isin(
        ["ING-SUSU", "ING-ESKRIM", "ING-POWDER", "ING-CRUMBLE-CNC", "ING-CRUMBLE-MATCHA", "ING-CUP-14", "ING-CUP-22"]
    )]
    print(crit[["ingredient_id", "unit", "n_test_days", "mae", "rmse", "mape_pct", "smape_pct"]].to_string(index=False))


if __name__ == "__main__":
    main()
