import datetime as dt

import pytest
from fastapi.testclient import TestClient

import main
from features import AcademicCalendar, clean_usage, feature_row

client = TestClient(main.app)


def history(n, ing_usage=30.0, start="2026-11-02", stockout_at=()):
    days, d = [], dt.date.fromisoformat(start)
    while len(days) < n:
        if d.weekday() < 5:
            days.append(d)
        d += dt.timedelta(days=1)
    return [
        {"date": x.isoformat(), "usage": ing_usage + (i % 5), "is_event_day": False,
         "is_stockout_day": i in stockout_at}
        for i, x in enumerate(days)
    ]


def test_health_contract():
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["service"] == "moolagi-ml-service"
    assert "active_model" in body and "version" in body


def test_contract_example_short_history_uses_baseline():
    payload = {"ingredient_id": "ING-ESKRIM", "horizon_days": 7, "history": [
        {"date": "2026-11-16", "usage": 20.0, "is_event_day": False, "is_stockout_day": False},
        {"date": "2026-11-17", "usage": 24.0, "is_event_day": True, "is_stockout_day": False},
    ]}
    body = client.post("/predict", json=payload).json()
    assert body["model_used"] == "moving_average_7d"
    assert body["avg_daily_demand"] == 22.0
    assert body["std_daily_demand"] == 2.83
    assert len(body["predictions"]) == 7
    assert body["predictions"][0]["date"] == "2026-11-18"


def test_predictions_skip_weekend():
    payload = {"ingredient_id": "ING-LAIN", "horizon_days": 3,
               "history": [{"date": "2026-11-20", "usage": 5.0}]}
    dates = [p["date"] for p in client.post("/predict", json=payload).json()["predictions"]]
    assert dates == ["2026-11-23", "2026-11-24", "2026-11-25"]


def test_trained_model_used_for_critical_ingredient():
    if main.MODELS["active_model"] == "moving_average_7d":
        pytest.skip("model terpilih adalah baseline")
    payload = {"ingredient_id": "ING-SUSU", "horizon_days": 5, "history": history(10)}
    body = client.post("/predict", json=payload).json()
    assert body["model_used"] == main.MODELS["active_model"]
    assert len(body["predictions"]) == 5
    assert all(p["predicted_usage"] >= 0 for p in body["predictions"])
    assert body["std_daily_demand"] == round(main.MODELS["ingredients"]["ING-SUSU"]["residual_std"], 2)


def test_non_critical_ingredient_uses_baseline():
    payload = {"ingredient_id": "ING-SEALER", "horizon_days": 3, "history": history(10, 0.1)}
    assert client.post("/predict", json=payload).json()["model_used"] == "moving_average_7d"


def test_fallback_when_models_missing(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "MODELS", main.load_models(tmp_path))
    payload = {"ingredient_id": "ING-SUSU", "horizon_days": 3, "history": history(10)}
    body = client.post("/predict", json=payload).json()
    assert body["model_used"] == "moving_average_7d"


def test_fallback_when_model_errors(monkeypatch):
    class Broken:
        def predict(self, X):
            raise RuntimeError("rusak")

    state = dict(main.MODELS)
    state.update(active_model="random_forest", calendar=AcademicCalendar(),
                 ingredients={"ING-SUSU": {"residual_std": 1.0, "model_file": "x"}},
                 estimators={"ING-SUSU": Broken()})
    monkeypatch.setattr(main, "MODELS", state)
    body = client.post("/predict", json={"ingredient_id": "ING-SUSU", "horizon_days": 2,
                                         "history": history(10)}).json()
    assert body["model_used"] == "moving_average_7d"


@pytest.mark.parametrize("payload, field", [
    ({"ingredient_id": "", "horizon_days": 7, "history": [{"date": "2026-11-16", "usage": 1}]}, "ingredient_id"),
    ({"ingredient_id": "X", "horizon_days": 0, "history": [{"date": "2026-11-16", "usage": 1}]}, "horizon_days"),
    ({"ingredient_id": "X", "horizon_days": 7, "history": []}, "history"),
    ({"ingredient_id": "X", "horizon_days": 7, "history": [{"date": "2026-11-16", "usage": -3}]}, "history.0.usage"),
])
def test_invalid_input_returns_standard_error(payload, field):
    r = client.post("/predict", json=payload)
    assert r.status_code == 422
    err = r.json()["error"]
    assert err["code"] == "VALIDATION_ERROR"
    assert err["details"][0]["field"] == field


def test_stockout_day_does_not_lower_lags():
    cleaned = clean_usage([10, 10, 10, 10, 10, 2], [False] * 5 + [True])
    assert cleaned[-1] == 10


def test_feature_row_uses_only_past():
    row = feature_row([1, 2, 3, 4, 5, 6], day_of_week=2, flags={"is_campus_break": True})
    assert row[:3] == [6.0, 5.0, 2.0]
    assert row[-4:] == [0.0, 0.0, 1.0, 0.0]


def test_calendar_uses_same_weekday_last_year():
    cal = AcademicCalendar({"2025-12-08": {"is_campus_break": True}})
    assert cal.flags(dt.date(2025, 12, 8))["is_campus_break"] is True
    assert cal.flags(dt.date(2026, 12, 7))["is_campus_break"] is True
    assert cal.flags(dt.date(2026, 12, 8))["is_campus_break"] is False


def test_health_reports_calendar():
    assert "calendar_days" in client.get("/health").json()
