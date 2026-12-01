from __future__ import annotations

from datetime import date
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.core.security import require_roles
from app.db.store import get_store
from app.services.notification_service import (
    build_wa_me_url,
    build_whatsapp_alert_message,
    send_whatsapp_via_fonnte,
)
from app.services.rop_service import compute_rop_for_ingredients

router = APIRouter(prefix="/api/v1/notifications", tags=["Notifications"])


class WhatsAppSendRequest(BaseModel):
    target: str | None = Field(
        default=None,
        description="Opsional: nomor WA tujuan (mis. 0812xxx / 62812xxx). Default memakai WHATSAPP_TARGET di env.",
    )


class WhatsAppPreviewResponse(BaseModel):
    fonnte_configured: bool
    default_target: str | None
    critical_count: int
    reorder_count: int
    message: str
    wa_me_url: str


class WhatsAppSendResponse(BaseModel):
    sent: bool
    provider: str
    target: str | None
    reason: str | None = None
    critical_count: int
    reorder_count: int
    message: str
    wa_me_url: str


@router.get("/whatsapp/preview", response_model=WhatsAppPreviewResponse)
def preview_whatsapp_alert(
    _: dict[str, Any] = Depends(require_roles("cfo", "owner")),
) -> WhatsAppPreviewResponse:
    settings = get_settings()
    store = get_store()
    ingredients = store.list_ingredients()
    logs = store.list_stock_history(limit=200)
    rop_items, _ = compute_rop_for_ingredients(ingredients, logs)

    critical_count = sum(1 for i in rop_items if i["status"] == "KRITIS")
    reorder_count = sum(1 for i in rop_items if i["status"] == "PERLU_PESAN")
    msg = build_whatsapp_alert_message(rop_items, date.today(), settings.frontend_url)
    target = settings.whatsapp_target.strip()

    return WhatsAppPreviewResponse(
        fonnte_configured=bool(settings.fonnte_token.strip()),
        default_target=target or None,
        critical_count=critical_count,
        reorder_count=reorder_count,
        message=msg,
        wa_me_url=build_wa_me_url(msg, target),
    )


@router.post("/whatsapp/send", response_model=WhatsAppSendResponse)
def send_whatsapp_alert(
    payload: WhatsAppSendRequest | None = None,
    _: dict[str, Any] = Depends(require_roles("cfo", "owner")),
) -> WhatsAppSendResponse:
    settings = get_settings()
    store = get_store()
    ingredients = store.list_ingredients()
    logs = store.list_stock_history(limit=200)
    rop_items, _ = compute_rop_for_ingredients(ingredients, logs)

    critical_count = sum(1 for i in rop_items if i["status"] == "KRITIS")
    reorder_count = sum(1 for i in rop_items if i["status"] == "PERLU_PESAN")
    msg = build_whatsapp_alert_message(rop_items, date.today(), settings.frontend_url)
    target_override = payload.target if payload else None
    result = send_whatsapp_via_fonnte(msg, target_override=target_override)

    return WhatsAppSendResponse(
        sent=result["sent"],
        provider=result["provider"],
        target=result["target"],
        reason=result["reason"],
        critical_count=critical_count,
        reorder_count=reorder_count,
        message=result["message"],
        wa_me_url=result["wa_me_url"],
    )
