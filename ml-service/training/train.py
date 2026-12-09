from __future__ import annotations

import argparse
import itertools
import json
import math
import sys
import warnings
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
import statsmodels
import xgboost
from sklearn.ensemble import RandomForestRegressor
from statsmodels.tsa.statespace.sarimax import SARIMAX
from xgboost import XGBRegressor

ML_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ML_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from features import CALENDAR_FLAGS, FEATURE_NAMES, MIN_HISTORY, AcademicCalendar, clean_usage, feature_row
from data import CRITICAL_INGREDIENTS, DEFAULT_MASTER, DEFAULT_SALES, DEFAULT_RECIPES, DEFAULT_USAGE, load_usage
from simulate import SEED, simulate

MODELS_DIR = ML_ROOT / "models"
REPORTS_DIR = ML_ROOT / "reports"
FAMILIES = ["moving_average_7d", "random_forest", "xgboost", "sarima"]
SARIMA_ORDER = (1, 0, 0)
SARIMA_SEASONAL = (1, 0, 0, 5)

RF_GRID = {"n_estimators": [100, 300], "max_depth": [None, 6], "min_samples_leaf": [1, 3]}
XGB_GRID = {"n_estimators": [150, 300], "max_depth": [2, 3], "learning_rate": [0.05, 0.1]}
RF_DEFAULT = {"n_estimators": 100, "max_depth": None, "min_samples_leaf": 1}
XGB_DEFAULT = {"n_estimators": 150, "max_depth": 3, "learning_rate": 0.1}


def make_estimator(family: str, params: dict):
    if family == "random_forest":
        return RandomForestRegressor(random_state=SEED, n_jobs=-1, **params)
    if family == "xgboost":
        return XGBRegressor(random_state=SEED, n_jobs=1, objective="reg:squarederror", **params)
    raise ValueError(family)


def training_rows(series: dict, end: int):
    X, y = [], []
    for i in range(MIN_HISTORY, end):
        if series["stockout"][i]:
            continue
        X.append(feature_row(series["cleaned"][:i], series["dates"][i].weekday(), series["flags"][i]))
        y.append(series["cleaned"][i])
    return np.array(X), np.array(y)


def moving_average(series: dict, end: int) -> float:
    raw, stockout = series["raw"], series["stockout"]
    vals = [v for v, s in zip(raw[:end], stockout[:end]) if not s] or raw[:end]
    window = vals[-7:]
    return float(sum(window) / len(window))


def fit_sarima(values):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return SARIMAX(np.array(values), order=SARIMA_ORDER, seasonal_order=SARIMA_SEASONAL, trend="c",
                       enforce_stationarity=False, enforce_invertibility=False).fit(disp=False)


def fit_model(family: str, params: dict, series: dict, t: int):
    if family == "moving_average_7d":
        return None
    if family == "sarima":
        return fit_sarima(series["cleaned"][:t])
    X, y = training_rows(series, t)
    return make_estimator(family, params).fit(X, y)


def predict_with(model, family: str, series: dict, t: int) -> float:
    if family == "moving_average_7d" or model is None:
        return moving_average(series, t)
    if family == "sarima":
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                pred = float(model.apply(np.array(series["cleaned"][:t])).forecast(1)[0])
            if not math.isfinite(pred):
                raise ValueError("prediksi tidak hingga")
            return max(0.0, pred)
        except Exception:
            return moving_average(series, t)
    x_t = feature_row(series["cleaned"][:t], series["dates"][t].weekday(), series["flags"][t])
    return max(0.0, float(model.predict(np.array([x_t]))[0]))


def metrics(actual: list[float], pred: list[float]) -> dict:
    a, p = np.array(actual), np.array(pred)
    err = a - p
    nz = a > 0
    return {
        "MAE": round(float(np.mean(np.abs(err))), 4),
        "RMSE": round(float(np.sqrt(np.mean(err**2))), 4),
        "MAPE": round(float(np.mean(np.abs(err[nz] / a[nz])) * 100), 2) if nz.any() else None,
        "n": int(len(a)),
    }


def walk_forward(family: str, params: dict, series: dict, start: int, end: int, refit_every: int) -> dict:
    actual, pred, model = [], [], None
    for step, t in enumerate(range(start, end)):
        if step % refit_every == 0:
            try:
                model = fit_model(family, params, series, t)
            except Exception:
                model = None
        if series["stockout"][t]:
            continue
        actual.append(series["raw"][t])
        pred.append(predict_with(model, family, series, t))
    return metrics(actual, pred)


def build_series(df: pd.DataFrame) -> dict:
    df = df.sort_values("date")
    raw = df["usage"].astype(float).tolist()
    stockout = df["is_stockout_day"].astype(bool).tolist()
    if "is_uts" in df.columns and "is_exam_week" not in df.columns:
        df = df.assign(is_exam_week=df["is_uts"])
    flag_frame = pd.DataFrame({f: (df[f].astype(bool) if f in df.columns else False) for f in CALENDAR_FLAGS},
                              index=df.index)
    return {
        "raw": raw,
        "cleaned": clean_usage(raw, stockout),
        "stockout": stockout,
        "flags": flag_frame.to_dict("records"),
        "dates": pd.DatetimeIndex(df["date"]),
    }


def relative_mae(results: dict, family: str) -> float:
    ratios = []
    for ing, res in results.items():
        base = res["moving_average_7d"]["MAE"]
        if base > 0:
            ratios.append(res[family]["MAE"] / base)
    return round(float(np.mean(ratios)), 4) if ratios else float("nan")


def tune(family: str, grid: dict, all_series: dict, val_start: dict, val_end: dict, refit_every: int):
    trials = []
    keys = list(grid)
    baseline = {ing: walk_forward("moving_average_7d", {}, s, val_start[ing], val_end[ing], refit_every)["MAE"]
                for ing, s in all_series.items()}
    for combo in itertools.product(*(grid[k] for k in keys)):
        params = dict(zip(keys, combo))
        ratios = []
        for ing, s in all_series.items():
            m = walk_forward(family, params, s, val_start[ing], val_end[ing], refit_every)["MAE"]
            if baseline[ing] > 0:
                ratios.append(m / baseline[ing])
        trials.append({"params": params, "val_relative_mae": round(float(np.mean(ratios)), 4)})
    best = min(trials, key=lambda r: r["val_relative_mae"])
    return best["params"], trials


def markdown_report(source: str, results: dict, rel: dict, chosen: str, tuning: dict,
                    test_days: int, refit_every: int) -> str:
    lines = [f"## Perbandingan model — data: {source}", "",
             f"Walk-forward, {test_days} hari kerja terakhir per bahan sebagai data uji, model dilatih ulang "
             f"setiap {refit_every} hari uji (hari stockout tidak dinilai).", ""]
    lines.append("| Bahan | Model | MAE | RMSE | MAPE (%) |")
    lines.append("|---|---|---|---|---|")
    for ing, res in results.items():
        for fam in FAMILIES:
            m = res[fam]
            mape = "-" if m["MAPE"] is None else m["MAPE"]
            lines.append(f"| {ing} | {fam} | {m['MAE']} | {m['RMSE']} | {mape} |")
    lines += ["", "**MAE relatif terhadap baseline** (rata-rata semua bahan, < 1 berarti lebih baik dari baseline):", "",
              "| Model | MAE relatif |", "|---|---|"]
    for fam in FAMILIES:
        lines.append(f"| {fam} | {rel[fam]} |")
    if tuning:
        lines += ["", "**Pengaruh tuning** (MAE relatif pada data uji):", "",
                  "| Model | Parameter default | Parameter hasil tuning | Default | Tuned |", "|---|---|---|---|---|"]
        for fam, t in tuning.items():
            lines.append(f"| {fam} | `{t['default_params']}` | `{t['best_params']}` | "
                         f"{t['test_relative_mae_default']} | {t['test_relative_mae_tuned']} |")
    lines += ["", f"**Model terpilih:** `{chosen}`"]
    return "\n".join(lines) + "\n"


def main(argv=None):
    p = argparse.ArgumentParser(description="Latih dan bandingkan model prediksi pemakaian bahan")
    p.add_argument("--source", choices=["simulated", "ds"], default="ds")
    p.add_argument("--usage", type=Path, default=DEFAULT_USAGE, help="CSV pemakaian harian (format DS)")
    p.add_argument("--master", type=Path, default=DEFAULT_MASTER)
    p.add_argument("--sales", type=Path, default=DEFAULT_SALES)
    p.add_argument("--recipes", type=Path, default=DEFAULT_RECIPES)
    p.add_argument("--sim-days", type=int, default=100)
    p.add_argument("--test-days", type=int, default=None, help="default: 120 hari bila data >= 240 hari (mencakup libur kuliah dan ujian)")
    p.add_argument("--refit-every", type=int, default=5, help="latih ulang model setiap N hari uji (default 5)")
    p.add_argument("--no-tune", action="store_true")
    p.add_argument("--save", action="store_true", help="simpan model terpilih ke models/")
    args = p.parse_args(argv)

    base = load_usage(args.usage, args.master, args.sales, args.recipes)
    df = simulate(base, n_days=args.sim_days) if args.source == "simulated" else base
    df = df[df["ingredient_id"].isin(CRITICAL_INGREDIENTS)]

    all_series = {ing: build_series(g) for ing, g in df.groupby("ingredient_id")}
    n = {ing: len(s["raw"]) for ing, s in all_series.items()}
    shortest = min(n.values())
    if args.test_days:
        test_days = args.test_days
    elif args.source == "simulated":
        test_days = 20
    elif shortest >= 240:
        test_days = 120
    else:
        test_days = max(8, min(48, shortest // 5))
    test_start = {ing: n[ing] - test_days for ing in all_series}
    if min(test_start.values()) < MIN_HISTORY + 4:
        raise SystemExit("Data terlalu pendek untuk jumlah hari uji ini. Kurangi --test-days.")
    print(f"[data] {args.source}: {shortest} hari kerja per bahan, {test_days} hari uji, "
          f"latih ulang tiap {args.refit_every} hari")

    params = {"random_forest": RF_DEFAULT, "xgboost": XGB_DEFAULT}
    tuning_report = {}
    if not args.no_tune:
        val_days = min(20, min(test_start.values()) - MIN_HISTORY - 4)
        val_start = {ing: test_start[ing] - val_days for ing in all_series}
        for fam, grid, default in [("random_forest", RF_GRID, RF_DEFAULT), ("xgboost", XGB_GRID, XGB_DEFAULT)]:
            best, trials = tune(fam, grid, all_series, val_start, test_start, args.refit_every)
            params[fam] = best
            tuning_report[fam] = {"default_params": default, "best_params": best, "trials": trials}
            print(f"[tuning] {fam}: {best}")

    results = {}
    for ing, s in all_series.items():
        results[ing] = {fam: walk_forward(fam, params.get(fam, {}), s, test_start[ing], n[ing], args.refit_every)
                        for fam in FAMILIES}
        print(f"[uji] {ing}: " + ", ".join(f"{f}={results[ing][f]['MAE']}" for f in FAMILIES))
    rel = {fam: relative_mae(results, fam) for fam in FAMILIES}

    for fam, t in tuning_report.items():
        default_res = {ing: {"moving_average_7d": results[ing]["moving_average_7d"],
                             fam: walk_forward(fam, t["default_params"], s, test_start[ing], n[ing], args.refit_every)}
                       for ing, s in all_series.items()}
        t["test_relative_mae_default"] = relative_mae(default_res, fam)
        t["test_relative_mae_tuned"] = rel[fam]

    candidates = [f for f in FAMILIES if f != "moving_average_7d"]
    best_family = min(candidates, key=lambda f: rel[f])
    chosen = best_family if rel[best_family] < 1.0 else "moving_average_7d"
    print(f"[hasil] MAE relatif: {rel} -> terpilih: {chosen}")

    REPORTS_DIR.mkdir(exist_ok=True)
    report = {
        "source": args.source,
        "usage_file": str(args.usage.name),
        "days_per_ingredient": shortest,
        "simulated_days": args.sim_days if args.source == "simulated" else None,
        "test_days": test_days,
        "refit_every": args.refit_every,
        "features": FEATURE_NAMES,
        "results": results,
        "relative_mae": rel,
        "tuning": tuning_report,
        "params": params,
        "chosen": chosen,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    (REPORTS_DIR / f"metrics_{args.source}.json").write_text(json.dumps(report, indent=2, default=str))
    (REPORTS_DIR / f"comparison_{args.source}.md").write_text(
        markdown_report(args.source, results, rel, chosen, tuning_report, test_days, args.refit_every))
    print(f"[laporan] reports/metrics_{args.source}.json dan reports/comparison_{args.source}.md")

    if args.save:
        save_models(chosen, params.get(chosen, {}), all_series, results, args.source)


def save_models(chosen: str, params: dict, all_series: dict, results: dict, source: str):
    MODELS_DIR.mkdir(exist_ok=True)
    for old in MODELS_DIR.glob("*.joblib"):
        old.unlink()
    meta = {
        "active_model": chosen,
        "features": FEATURE_NAMES,
        "min_history": MIN_HISTORY,
        "params": params,
        "trained_on": source,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "versions": {"scikit-learn": sklearn.__version__, "xgboost": xgboost.__version__,
                     "statsmodels": statsmodels.__version__, "numpy": np.__version__},
        "ingredients": {},
    }
    calendar_days = {}
    for ing, s in all_series.items():
        for d, f in zip(s["dates"], s["flags"]):
            calendar_days[d.date().isoformat()] = {k: bool(v) for k, v in f.items()}
        entry = {"residual_std": results[ing][chosen]["RMSE"], "model_file": None}
        if chosen in ("random_forest", "xgboost"):
            X, y = training_rows(s, len(s["raw"]))
            model = make_estimator(chosen, params).fit(X, y)
        elif chosen == "sarima":
            model = fit_sarima(s["cleaned"])
        else:
            model = None
        if model is not None:
            fname = f"{ing}.joblib"
            joblib.dump(model, MODELS_DIR / fname)
            entry["model_file"] = fname
        meta["ingredients"][ing] = entry
    AcademicCalendar(calendar_days).save(MODELS_DIR / "calendar.json")
    (MODELS_DIR / "metadata.json").write_text(json.dumps(meta, indent=2))
    print(f"[simpan] model '{chosen}' untuk {len(all_series)} bahan + kalender akademik -> models/")


if __name__ == "__main__":
    main()
