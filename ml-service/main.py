import datetime as dt
import json
import logging
import math
import statistics
import warnings
from pathlib import Path
from typing import List, Optional

import joblib
import numpy as np
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from features import MIN_HISTORY, AcademicCalendar, clean_usage, feature_row

SERVICE = "moolagi-ml-service"
VERSI = "0.3.0"
BASELINE = "moving_average_7d"
WINDOW = 7
MODELS_DIR = Path(__file__).resolve().parent / "models"
SARIMA_MIN_HISTORY = 15

logger = logging.getLogger(SERVICE)
app = FastAPI(title="Moolagi ML Service", version=VERSI)


def load_models(models_dir: Path = MODELS_DIR) -> dict:
    state = {"active_model": BASELINE, "ingredients": {}, "estimators": {}, "trained_on": None,
             "calendar": AcademicCalendar()}
    meta_path = models_dir / "metadata.json"
    if not meta_path.exists():
        return state
    try:
        meta = json.loads(meta_path.read_text())
        estimators = {}
        for ing, info in meta.get("ingredients", {}).items():
            if info.get("model_file"):
                est = joblib.load(models_dir / info["model_file"])
                if hasattr(est, "n_jobs"):
                    est.n_jobs = 1
                estimators[ing] = est
        state.update(
            active_model=meta.get("active_model", BASELINE),
            ingredients=meta.get("ingredients", {}),
            estimators=estimators,
            trained_on=meta.get("trained_on"),
            calendar=AcademicCalendar.load(models_dir / "calendar.json"),
        )
    except Exception as exc:
        logger.warning("Gagal memuat model, memakai baseline: %s", exc)
        state = {"active_model": BASELINE, "ingredients": {}, "estimators": {}, "trained_on": None,
                 "calendar": AcademicCalendar()}
    return state


MODELS = load_models()


class HistoryItem(BaseModel):
    date: dt.date
    usage: float = Field(..., ge=0)
    is_event_day: bool = False
    is_stockout_day: bool = False


class PredictRequest(BaseModel):
    ingredient_id: str = Field(..., min_length=1)
    horizon_days: int = Field(7, ge=1, le=30)
    history: List[HistoryItem] = Field(..., min_length=1)

    @field_validator("ingredient_id")
    @classmethod
    def ingredient_id_tidak_kosong(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("ingredient_id tidak boleh kosong")
        return v


class PredictionItem(BaseModel):
    date: dt.date
    predicted_usage: float


class PredictResponse(BaseModel):
    ingredient_id: str
    model_used: str
    horizon_days: int
    avg_daily_demand: float
    std_daily_demand: float
    predictions: List[PredictionItem]


def next_business_days(last: dt.date, n: int) -> List[dt.date]:
    days, d = [], last
    while len(days) < n:
        d += dt.timedelta(days=1)
        if d.weekday() < 5:
            days.append(d)
    return days


def baseline(history: List[HistoryItem]):
    normal = [h.usage for h in history if not h.is_stockout_day]
    window = (normal or [h.usage for h in history])[-WINDOW:]
    avg = sum(window) / len(window)
    std = statistics.stdev(window) if len(window) > 1 else 0.0
    return avg, std


def model_forecast(ingredient_id: str, history: List[HistoryItem], dates: List[dt.date]) -> Optional[List[float]]:
    family = MODELS["active_model"]
    if family == BASELINE or ingredient_id not in MODELS["ingredients"]:
        return None
    cleaned = clean_usage([h.usage for h in history], [h.is_stockout_day for h in history])
    try:
        if family in ("random_forest", "xgboost"):
            estimator = MODELS["estimators"].get(ingredient_id)
            if estimator is None or len(cleaned) < MIN_HISTORY:
                return None
            series, preds = list(cleaned), []
            for d in dates:
                x = feature_row(series, d.weekday(), MODELS["calendar"].flags(d))
                y = max(0.0, float(estimator.predict(np.array([x]))[0]))
                preds.append(y)
                series.append(y)
            return preds
        if family == "sarima":
            fitted = MODELS["estimators"].get(ingredient_id)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                if fitted is not None and len(cleaned) >= MIN_HISTORY:
                    result = fitted.apply(np.array(cleaned))
                elif len(cleaned) >= SARIMA_MIN_HISTORY:
                    from statsmodels.tsa.statespace.sarimax import SARIMAX

                    result = SARIMAX(np.array(cleaned), order=(1, 0, 0), seasonal_order=(1, 0, 0, 5), trend="c",
                                     enforce_stationarity=False, enforce_invertibility=False).fit(disp=False)
                else:
                    return None
            preds = [max(0.0, float(v)) for v in result.forecast(len(dates))]
            return preds if all(math.isfinite(p) for p in preds) else None
    except Exception as exc:
        logger.warning("Model gagal untuk %s, memakai baseline: %s", ingredient_id, exc)
    return None


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": SERVICE,
        "active_model": MODELS["active_model"],
        "version": VERSI,
        "model_ingredients": sorted(MODELS["ingredients"]),
        "trained_on": MODELS["trained_on"],
        "calendar_days": len(MODELS["calendar"].days),
    }


@app.post("/predict", response_model=PredictResponse)
def predict(req: PredictRequest):
    history = sorted(req.history, key=lambda h: h.date)
    dates = next_business_days(history[-1].date, req.horizon_days)

    preds = model_forecast(req.ingredient_id, history, dates)
    if preds is not None:
        model_used = MODELS["active_model"]
        avg = sum(preds) / len(preds)
        std = float(MODELS["ingredients"][req.ingredient_id]["residual_std"])
    else:
        model_used = BASELINE
        avg, std = baseline(history)
        preds = [avg] * len(dates)

    return PredictResponse(
        ingredient_id=req.ingredient_id,
        model_used=model_used,
        horizon_days=req.horizon_days,
        avg_daily_demand=round(avg, 2),
        std_daily_demand=round(std, 2),
        predictions=[PredictionItem(date=d, predicted_usage=round(p, 2)) for d, p in zip(dates, preds)],
    )


@app.exception_handler(RequestValidationError)
async def validasi_handler(request: Request, exc: RequestValidationError):
    rincian = []
    for e in exc.errors():
        field = ".".join(str(p) for p in e["loc"] if p != "body")
        rincian.append({"field": field, "message": e["msg"]})
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "Input tidak valid. Periksa ingredient_id, horizon_days, dan history.",
                "details": rincian,
            }
        },
    )
