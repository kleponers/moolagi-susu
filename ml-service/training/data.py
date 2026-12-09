from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from features import CALENDAR_FLAGS

REPO_ROOT = Path(__file__).resolve().parents[2]
DS_DATA = REPO_ROOT / "ds" / "data"


def _first_existing(*names: str) -> Path:
    return next((DS_DATA / n for n in names if (DS_DATA / n).exists()), DS_DATA / names[0])


DEFAULT_USAGE = _first_existing("daily_ingredient_usage_dummy.csv", "daily_ingredient_usage.csv")
DEFAULT_MASTER = DS_DATA / "ingredients_master.csv"
DEFAULT_SALES = _first_existing("sales_penjualan_dummy.csv", "sales_penjualan.csv")
DEFAULT_RECIPES = DS_DATA / "recipes_master.csv"

CRITICAL_INGREDIENTS = ["ING-ESKRIM", "ING-SUSU", "ING-POWDER", "ING-CUP-14", "ING-CUP-22"]


def _as_bool(series: pd.Series) -> pd.Series:
    return series.astype(str).str.strip().str.lower().isin(["true", "1", "yes"])


def load_usage(
    usage_csv: Path = DEFAULT_USAGE,
    master_csv: Path = DEFAULT_MASTER,
    sales_csv: Path | None = DEFAULT_SALES,
    recipes_csv: Path | None = DEFAULT_RECIPES,
) -> pd.DataFrame:
    wide = pd.read_csv(usage_csv)
    master = pd.read_csv(master_csv)
    name_to_id = dict(zip(master["ingredient_name"], master["ingredient_id"]))

    unknown = [c for c in wide.columns if c != "tanggal" and c not in name_to_id]
    if unknown:
        raise ValueError(f"Kolom bahan tidak ada di ingredients_master.csv: {unknown}")

    wide = wide.sort_values("tanggal").reset_index(drop=True)
    parsed = pd.to_datetime(wide["tanggal"])
    if (parsed.dt.weekday < 5).all():
        business_dates = pd.DatetimeIndex(parsed)
    else:
        start = parsed.iloc[0]
        first_monday = start + pd.offsets.Week(weekday=0) if start.weekday() != 0 else start
        business_dates = pd.bdate_range(first_monday, periods=len(wide))
    original_to_business = dict(zip(wide["tanggal"], business_dates))

    stockout_pairs: set[tuple[str, str]] = set()
    calendar = pd.DataFrame(columns=CALENDAR_FLAGS)
    if sales_csv is not None and Path(sales_csv).exists():
        sales = pd.read_csv(sales_csv)
        needed = {"tanggal", "menu_id", "is_stockout_day"}
        if not needed.issubset(sales.columns):
            raise ValueError(f"Kolom {sorted(needed - set(sales.columns))} tidak ada di {Path(sales_csv).name}")
        flag_cols = [c for c in CALENDAR_FLAGS if c in sales.columns]
        if flag_cols:
            calendar = sales[["tanggal"] + flag_cols].copy()
            for c in flag_cols:
                calendar[c] = _as_bool(calendar[c])
            calendar = calendar.groupby("tanggal")[flag_cols].max()
        if recipes_csv is not None and Path(recipes_csv).exists():
            recipes = pd.read_csv(recipes_csv)
            out = sales[_as_bool(sales["is_stockout_day"])]
            merged = out.merge(recipes[["menu_id", "ingredient_id"]], on="menu_id", how="inner")
            stockout_pairs = set(zip(merged["tanggal"], merged["ingredient_id"]))
            for tanggal in out.loc[out["menu_id"].str.contains("ES-KRIM", na=False), "tanggal"]:
                stockout_pairs.add((tanggal, "ING-ESKRIM"))

    long = wide.melt(id_vars="tanggal", var_name="ingredient_name", value_name="usage")
    long["ingredient_id"] = long["ingredient_name"].map(name_to_id)
    long["is_stockout_day"] = [
        (t, i) in stockout_pairs for t, i in zip(long["tanggal"], long["ingredient_id"])
    ]
    for flag in CALENDAR_FLAGS:
        if flag in calendar.columns:
            long[flag] = long["tanggal"].map(calendar[flag]).fillna(False).astype(bool)
        else:
            long[flag] = False
    long["date"] = long["tanggal"].map(original_to_business)
    long["usage"] = long["usage"].astype(float).clip(lower=0)
    return (
        long[["date", "ingredient_id", "usage", "is_stockout_day"] + CALENDAR_FLAGS]
        .sort_values(["ingredient_id", "date"])
        .reset_index(drop=True)
    )
