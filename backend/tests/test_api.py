import os
import pytest
from fastapi.testclient import TestClient

# Pastikan unit test selalu berjalan di mode memory terisolasi (tidak menyentuh Supabase/ML/Gemini)
os.environ["DATABASE_URL"] = ""
os.environ["ML_SERVICE_URL"] = ""
os.environ["GEMINI_API_KEY"] = ""
os.environ["FONNTE_TOKEN"] = ""
os.environ["WHATSAPP_TARGET"] = ""

from app.core.config import get_settings  # noqa: E402
from app.db.store import MemoryStore, get_store  # noqa: E402

get_settings.cache_clear()
get_store.cache_clear()

from app.main import app  # noqa: E402

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_memory_store() -> None:
    store = get_store()
    if isinstance(store, MemoryStore):
        store.reset()


def _login_headers(username: str = "karyawan", password: str = "moolagi123") -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_check():
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["service"] == "moolagi-backend"
    assert body["storage_mode"] == "memory"


def test_login_valid_and_me():
    resp = client.post("/api/v1/auth/login", json={"username": "karyawan", "password": "moolagi123"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["token_type"] == "bearer"
    assert data["user"]["role"] == "karyawan"

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {data['access_token']}"})
    assert me.status_code == 200
    assert me.json()["username"] == "karyawan"


def test_login_wrong_password_rejected():
    resp = client.post("/api/v1/auth/login", json={"username": "karyawan", "password": "salah"})
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_login_empty_fields_rejected():
    resp = client.post("/api/v1/auth/login", json={"username": "", "password": ""})
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "VALIDATION_ERROR"


def test_protected_endpoints_require_login():
    assert client.get("/api/v1/ingredients").status_code == 401
    assert client.get("/api/v1/stocks/history").status_code == 401
    assert (
        client.post(
            "/api/v1/stocks/closing",
            json={"log_date": "2026-11-22", "items": [{"ingredient_id": "ING-ESKRIM", "closing_stock": 10}]},
        ).status_code
        == 401
    )


def test_list_ingredients_returns_moolagi_whole_units():
    headers = _login_headers("karyawan")
    resp = client.get("/api/v1/ingredients", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 17
    ids = {i["id"] for i in body["items"]}
    assert {"ING-CUP-14", "ING-CUP-22", "ING-SEDOTAN-BIASA", "ING-SEDOTAN-SENDOK"}.issubset(ids)
    eskrim = next(i for i in body["items"] if i["id"] == "ING-ESKRIM")
    assert eskrim["unit"] == "ember"


def test_record_closing_stock_valid_and_in_history():
    headers = _login_headers("karyawan")
    before = client.get("/api/v1/stocks/history", headers=headers).json()["total"]

    payload = {
        "log_date": "2026-11-30",
        "items": [
            {"ingredient_id": "ING-ESKRIM", "closing_stock": 18.0, "notes": "Closing sore"},
            {"ingredient_id": "ING-SUSU", "closing_stock": 11.5},
        ],
    }
    resp = client.post("/api/v1/stocks/closing", json=payload, headers=headers)
    assert resp.status_code == 201
    body = resp.json()
    assert body["saved_count"] == 2
    assert body["records"][0]["recorded_by"] == "karyawan"

    after = client.get("/api/v1/stocks/history", headers=headers).json()
    assert after["total"] == before + 2
    latest_eskrim = client.get(
        "/api/v1/stocks/history?ingredient_id=ING-ESKRIM", headers=headers
    ).json()["items"][0]
    assert latest_eskrim["closing_stock"] == 18.0


def test_record_closing_stock_negative_rejected_without_saving():
    headers = _login_headers("karyawan")
    before = client.get("/api/v1/stocks/history", headers=headers).json()["total"]

    payload = {
        "log_date": "2026-11-22",
        "items": [
            {"ingredient_id": "ING-ESKRIM", "closing_stock": -3},
        ],
    }
    resp = client.post("/api/v1/stocks/closing", json=payload, headers=headers)
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "VALIDATION_ERROR"
    assert "negatif" in resp.json()["error"]["message"].lower()

    after = client.get("/api/v1/stocks/history", headers=headers).json()["total"]
    assert after == before


def test_record_closing_stock_missing_value_rejected_without_saving():
    headers = _login_headers("karyawan")
    before = client.get("/api/v1/stocks/history", headers=headers).json()["total"]

    payload = {
        "log_date": "2026-11-22",
        "items": [
            {"ingredient_id": "ING-ESKRIM", "closing_stock": None},
        ],
    }
    resp = client.post("/api/v1/stocks/closing", json=payload, headers=headers)
    assert resp.status_code == 422
    assert client.get("/api/v1/stocks/history", headers=headers).json()["total"] == before


def test_record_closing_stock_unknown_ingredient_is_atomic():
    headers = _login_headers("karyawan")
    before = client.get("/api/v1/stocks/history", headers=headers).json()["total"]

    payload = {
        "log_date": "2026-11-22",
        "items": [
            {"ingredient_id": "ING-ESKRIM", "closing_stock": 15.0},
            {"ingredient_id": "ING-TIDAK-ADA", "closing_stock": 5.0},
        ],
    }
    resp = client.post("/api/v1/stocks/closing", json=payload, headers=headers)
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "INGREDIENT_NOT_FOUND"
    # Tidak boleh ada partial write untuk ING-ESKRIM
    assert client.get("/api/v1/stocks/history", headers=headers).json()["total"] == before


def test_analytics_endpoints_block_karyawan_role():
    headers = _login_headers("karyawan")
    assert client.get("/api/v1/rop/alerts", headers=headers).status_code == 403
    assert client.get("/api/v1/stocks/variance", headers=headers).status_code == 403
    assert client.get("/api/v1/summary/daily", headers=headers).status_code == 403
    assert client.get("/api/v1/analytics/dashboard", headers=headers).status_code == 403


def test_rop_alerts_fallback_and_filter():
    headers = _login_headers("cfo")
    resp = client.get("/api/v1/rop/alerts", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["summary"]["total_ingredients"] == 17
    assert body["summary"]["critical_count"] >= 1
    # Es krim stok awal 1 ember <= ROP harus masuk daftar perlu pesan
    eskrim = next(i for i in body["items"] if i["ingredient_id"] == "ING-ESKRIM")
    assert eskrim["needs_reorder"] is True
    assert eskrim["method_used"] == "moving_average_fallback"

    only_alerts = client.get("/api/v1/rop/alerts?only_alerts=true", headers=headers).json()
    assert all(i["needs_reorder"] is True for i in only_alerts["items"])


def test_stock_variance_returns_expected_and_diff():
    headers = _login_headers("cfo")
    resp = client.get("/api/v1/stocks/variance", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 17
    assert all("variance" in item and "expected_stock" in item for item in body["items"])


def test_daily_summary_fallback_persists_to_history():
    headers = _login_headers("owner")
    resp = client.get("/api/v1/summary/daily?date=2026-11-30", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["source"] == "template_fallback"
    assert "Moolagi Susu" in body["summary_text"]

    hist = client.get("/api/v1/summary/history", headers=headers)
    assert hist.status_code == 200
    assert hist.json()["total"] >= 1
    assert hist.json()["items"][0]["summary_date"] == "2026-11-30"


def test_analytics_dashboard_kpi_and_filter():
    headers = _login_headers("cfo")
    resp = client.get("/api/v1/analytics/dashboard", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["kpi"]["total_ingredients"] == 17
    assert len(body["stock_vs_rop"]) == 17

    filtered = client.get("/api/v1/analytics/dashboard?ingredient_id=ING-ESKRIM", headers=headers).json()
    assert len(filtered["stock_vs_rop"]) == 1
    assert filtered["stock_vs_rop"][0]["ingredient_id"] == "ING-ESKRIM"


def test_whatsapp_notification_preview_and_fallback():
    karyawan_headers = _login_headers("karyawan")
    assert client.get("/api/v1/notifications/whatsapp/preview", headers=karyawan_headers).status_code == 403

    cfo_headers = _login_headers("cfo")
    preview = client.get("/api/v1/notifications/whatsapp/preview", headers=cfo_headers)
    assert preview.status_code == 200
    p_body = preview.json()
    assert p_body["fonnte_configured"] is False
    assert p_body["critical_count"] >= 1
    assert "Moolagi Susu" in p_body["message"]
    assert p_body["wa_me_url"].startswith("https://wa.me/")

    sent = client.post(
        "/api/v1/notifications/whatsapp/send",
        json={"target": "081234567890"},
        headers=cfo_headers,
    )
    assert sent.status_code == 200
    s_body = sent.json()
    assert s_body["sent"] is False
    assert s_body["provider"] == "wa_me_fallback"
    assert s_body["wa_me_url"].startswith("https://wa.me/6281234567890?text=")
