from __future__ import annotations

from datetime import date
from typing import Any

import httpx

from app.core.config import get_settings


def _build_template_summary(
    summary_date: date,
    rop_items: list[dict[str, Any]],
) -> str:
    kritis = [x for x in rop_items if x["status"] == "KRITIS"]
    perlu = [x for x in rop_items if x["status"] == "PERLU_PESAN"]
    aman_count = sum(1 for x in rop_items if x["status"] == "AMAN")

    if not kritis and not perlu:
        return (
            f"Ringkasan Stok Moolagi Susu ({summary_date.isoformat()}): "
            f"Seluruh {aman_count} bahan baku berada dalam kondisi AMAN di atas titik pemesanan (ROP). "
            f"Belum ada bahan yang perlu segera dipesan hari ini."
        )

    parts = [f"Ringkasan Stok Moolagi Susu ({summary_date.isoformat()}):"]
    if kritis:
        kritis_list = ", ".join(
            f"{x['ingredient_name']} (sisa {x['closing_stock']} {x['unit']}, ROP {x['reorder_point']} {x['unit']})"
            for x in kritis[:5]
        )
        parts.append(f"KRITIS ({len(kritis)} bahan, segera pesan hari ini): {kritis_list}.")
    if perlu:
        perlu_list = ", ".join(
            f"{x['ingredient_name']} (sisa {x['closing_stock']} {x['unit']}, ROP {x['reorder_point']} {x['unit']})"
            for x in perlu[:5]
        )
        parts.append(f"PERLU DIPESAN ({len(perlu)} bahan): {perlu_list}.")
    parts.append(f"Sebanyak {aman_count} bahan lainnya masih dalam status AMAN.")
    return " ".join(parts)


def generate_daily_summary(
    summary_date: date,
    rop_items: list[dict[str, Any]],
) -> tuple[str, str, str | None]:
    """
    Menghasilkan ringkasan stok harian berbahasa natural lewat Gemini API (server-side).
    Otomatis fallback ke template aturan bila GEMINI_API_KEY kosong, timeout, atau gagal.
    Returns: (summary_text, source, fallback_reason)
    """
    settings = get_settings()
    api_key = settings.gemini_api_key.strip()
    if not api_key:
        return (
            _build_template_summary(summary_date, rop_items),
            "template_fallback",
            "GEMINI_API_KEY belum dikonfigurasi di server.",
        )

    # Kirim HANYA data stok agregat (tanpa data pribadi/omzet) sesuai Project Plan Bagian D
    ringkas_data = [
        f"- {x['ingredient_name']}: sisa {x['closing_stock']} {x['unit']}, "
        f"ROP {x['reorder_point']} {x['unit']}, status {x['status']}, "
        f"saran pesan {x['recommended_order_qty']} {x['unit']}"
        for x in rop_items
    ]
    prompt = (
        "Kamu adalah asisten operasional untuk pemilik dan bagian pembelian UMKM minuman Moolagi Susu. "
        f"Buat ringkasan kondisi stok harian tanggal {summary_date.isoformat()} dalam Bahasa Indonesia "
        "yang singkat, jelas, sopan, dan langsung bisa ditindaklanjuti (maksimal 4 kalimat, tanpa markdown rumit). "
        "Sebutkan bahan yang berstatus KRITIS atau PERLU_PESAN terlebih dahulu beserta saran aksinya, "
        "lalu tutup dengan jumlah bahan yang masih AMAN.\n\n"
        "Data stok agregat:\n" + "\n".join(ringkas_data)
    )

    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.5-flash:generateContent?key={api_key}"
    )
    try:
        with httpx.Client(timeout=8.0) as client:
            resp = client.post(
                url,
                json={"contents": [{"parts": [{"text": prompt}]}]},
            )
            if resp.status_code == 200:
                data = resp.json()
                text = (
                    data.get("candidates", [{}])[0]
                    .get("content", {})
                    .get("parts", [{}])[0]
                    .get("text", "")
                    .strip()
                )
                if text:
                    return text, "gemini", None
            return (
                _build_template_summary(summary_date, rop_items),
                "template_fallback",
                f"Gemini API mengembalikan status {resp.status_code}.",
            )
    except Exception as exc:
        return (
            _build_template_summary(summary_date, rop_items),
            "template_fallback",
            f"Layanan Gemini tidak dapat diakses ({type(exc).__name__}).",
        )
