from __future__ import annotations

import re
from datetime import date
from typing import Any

import httpx

from app.core.config import get_settings


def _fmt_num(val: float) -> str:
    if float(val).is_integer():
        return str(int(val))
    return f"{val:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def _strip_markdown(text: str) -> str:
    cleaned = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    cleaned = re.sub(r"`([^`]*)`", r"\1", cleaned)
    cleaned = re.sub(r"^#+\s*", "", cleaned, flags=re.MULTILINE)
    return cleaned.strip()


def _build_template_summary(
    summary_date: date,
    rop_items: list[dict[str, Any]],
) -> str:
    kritis = [x for x in rop_items if x["status"] == "KRITIS"]
    perlu = [x for x in rop_items if x["status"] == "PERLU_PESAN"]
    aman_count = sum(1 for x in rop_items if x["status"] == "AMAN")

    if not kritis and not perlu:
        return (
            f"1. Semua {aman_count} bahan baku Moolagi Susu berada di atas batas aman (ROP) "
            f"per {summary_date.strftime('%d/%m/%Y')}.\n"
            "2. Belum ada bahan yang perlu dipesan hari ini — pantau kembali saat closing berikutnya."
        )

    lines: list[str] = []
    step = 1

    if kritis:
        kritis_list = ", ".join(
            f"{x['ingredient_name']} (sisa {_fmt_num(x['closing_stock'])} {x['unit']}, "
            f"pesan +{_fmt_num(x['recommended_order_qty'])} {x['unit']})"
            for x in kritis[:6]
        )
        lines.append(f"{step}. Prioritas order hari ini ({len(kritis)} kritis): {kritis_list}.")
        step += 1

    if perlu:
        perlu_list = ", ".join(
            f"{x['ingredient_name']} (sisa {_fmt_num(x['closing_stock'])} {x['unit']}, "
            f"ROP {_fmt_num(x['reorder_point'])} {x['unit']})"
            for x in perlu[:6]
        )
        lines.append(f"{step}. Siapkan untuk besok ({len(perlu)} perlu dipesan): {perlu_list}.")
        step += 1

    lines.append(
        f"{step}. Stok aman: {aman_count} bahan baku lainnya masih mencukupi operasional Moolagi Susu."
    )
    return "\n".join(lines)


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
        f"- {x['ingredient_name']}: sisa {_fmt_num(x['closing_stock'])} {x['unit']}, "
        f"ROP {_fmt_num(x['reorder_point'])} {x['unit']}, status {x['status']}, "
        f"saran pesan +{_fmt_num(x['recommended_order_qty'])} {x['unit']}"
        for x in rop_items
    ]
    prompt = (
        "Kamu adalah asisten operasional untuk pemilik dan bagian pembelian UMKM minuman Moolagi Susu. "
        f"Buat ringkasan kondisi stok harian tanggal {summary_date.strftime('%d/%m/%Y')} dalam Bahasa Indonesia "
        "yang singkat, natural, dan langsung bisa ditindaklanjuti.\n"
        "ATURAN FORMAT WAJIB:\n"
        "- Tulis tepat 3 poin bernomor (1., 2., 3.), masing-masing dipisahkan newline (\\n).\n"
        "- DILARANG memakai simbol markdown (jangan pakai **, *, #, atau bullet -).\n"
        "- Poin 1: bahan berstatus KRITIS yang harus segera dipesan hari ini beserta saran jumlah pesan.\n"
        "- Poin 2: bahan berstatus PERLU_PESAN yang perlu dipantau besok.\n"
        "- Poin 3: ringkasan singkat jumlah bahan yang masih AMAN.\n\n"
        "Data stok agregat:\n" + "\n".join(ringkas_data)
    )

    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-3.5-flash-lite:generateContent?key={api_key}"
    )
    try:
        with httpx.Client(timeout=8.0) as client:
            resp = client.post(
                url,
                json={"contents": [{"parts": [{"text": prompt}]}]},
            )
            if resp.status_code == 200:
                data = resp.json()
                raw_text = (
                    data.get("candidates", [{}])[0]
                    .get("content", {})
                    .get("parts", [{}])[0]
                    .get("text", "")
                    .strip()
                )
                cleaned = _strip_markdown(raw_text)
                if cleaned:
                    return cleaned, "gemini", None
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
