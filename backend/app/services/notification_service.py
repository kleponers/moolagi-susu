from __future__ import annotations

import logging
from datetime import date
from typing import Any
from urllib.parse import quote

import httpx

from app.core.config import get_settings
from app.db.store import get_store
from app.services.rop_service import compute_rop_for_ingredients

logger = logging.getLogger(__name__)


def _normalize_phone(raw: str) -> str:
    digits = "".join(ch for ch in raw if ch.isdigit())
    if digits.startswith("0"):
        return "62" + digits[1:]
    return digits


def build_whatsapp_alert_message(
    rop_items: list[dict[str, Any]],
    ref_date: date,
    frontend_url: str = "https://moolagi-susu.vercel.app",
) -> str:
    critical = [i for i in rop_items if i["status"] == "KRITIS"]
    reorder = [i for i in rop_items if i["status"] == "PERLU_PESAN"]

    header = f"*[Moolagi Susu] Peringatan Stok ({ref_date.strftime('%d/%m/%Y')})*"
    if not critical and not reorder:
        return (
            f"{header}\n\n"
            "Semua 17 bahan baku berada di atas batas aman (ROP). "
            "Belum ada bahan yang perlu dipesan hari ini.\n\n"
            f"Detail: {frontend_url.rstrip('/')}/alerts"
        )

    lines: list[str] = [header]
    if critical:
        lines.append("\n*KRITIS (segera order):*")
        for item in critical:
            lines.append(
                f"- {item['ingredient_name']}: sisa {item['closing_stock']} {item['unit']} "
                f"(ROP {item['reorder_point']}) -> saran pesan +{item['recommended_order_qty']} {item['unit']}"
            )

    if reorder:
        lines.append("\n*PERLU DIPESAN:*")
        for item in reorder:
            lines.append(
                f"- {item['ingredient_name']}: sisa {item['closing_stock']} {item['unit']} "
                f"(ROP {item['reorder_point']}) -> saran pesan +{item['recommended_order_qty']} {item['unit']}"
            )

    lines.append(f"\nDetail lengkap: {frontend_url.rstrip('/')}/alerts")
    return "\n".join(lines)


def build_wa_me_url(message: str, target: str = "") -> str:
    encoded = quote(message, safe="")
    first_target = target.split(",")[0].strip() if target else ""
    phone = _normalize_phone(first_target)
    if phone:
        return f"https://wa.me/{phone}?text={encoded}"
    return f"https://wa.me/?text={encoded}"


def send_whatsapp_via_fonnte(
    message: str,
    target_override: str | None = None,
) -> dict[str, Any]:
    """Kirim pesan WhatsApp lewat Fonnte API. Tidak melempar exception agar tidak mengganggu closing."""
    settings = get_settings()
    token = settings.fonnte_token.strip()
    target = (target_override or settings.whatsapp_target).strip()
    wa_me_url = build_wa_me_url(message, target)

    if not token:
        return {
            "sent": False,
            "provider": "wa_me_fallback",
            "target": target or None,
            "reason": "FONNTE_TOKEN belum dikonfigurasi di server.",
            "message": message,
            "wa_me_url": wa_me_url,
        }

    if not target:
        return {
            "sent": False,
            "provider": "wa_me_fallback",
            "target": None,
            "reason": "WHATSAPP_TARGET belum diisi.",
            "message": message,
            "wa_me_url": wa_me_url,
        }

    try:
        with httpx.Client(timeout=8.0) as client:
            resp = client.post(
                "https://api.fonnte.com/send",
                headers={"Authorization": token},
                data={
                    "target": target,
                    "message": message,
                    "countryCode": "62",
                },
            )
        body = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
        ok = resp.status_code == 200 and bool(body.get("status", False))
        return {
            "sent": ok,
            "provider": "fonnte",
            "target": target,
            "reason": None if ok else str(body.get("reason") or f"HTTP {resp.status_code}"),
            "message": message,
            "wa_me_url": wa_me_url,
        }
    except Exception as exc:
        logger.warning("Gagal mengirim notifikasi WhatsApp via Fonnte: %s", exc)
        return {
            "sent": False,
            "provider": "fonnte",
            "target": target,
            "reason": f"Koneksi Fonnte gagal: {exc}",
            "message": message,
            "wa_me_url": wa_me_url,
        }


def trigger_closing_alert_notification(log_date: date) -> dict[str, Any] | None:
    """Dipanggil di background setelah stok closing tersimpan. Hanya kirim jika ada bahan kritis/perlu pesan."""
    settings = get_settings()
    if not settings.fonnte_token.strip() or not settings.whatsapp_target.strip():
        return None

    store = get_store()
    ingredients = store.list_ingredients()
    logs = store.list_stock_history(limit=200)
    rop_items, _ = compute_rop_for_ingredients(ingredients, logs)

    urgent = [i for i in rop_items if i["needs_reorder"]]
    if not urgent:
        return None

    msg = build_whatsapp_alert_message(rop_items, log_date, settings.frontend_url)
    return send_whatsapp_via_fonnte(msg)
