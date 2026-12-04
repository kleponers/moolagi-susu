"""Modul perhitungan Safety Stock (SS) & Reorder Point (ROP) — Moolagi Susu (Tim A26-CS226).

Mengikuti kontrak modul Python DS pada docs/api-contract.md Bagian 5.2 agar siap
diintegrasikan langsung ke backend/ tanpa ketergantungan library berat (pure Python stdlib).
"""

from __future__ import annotations

import math
import statistics
from typing import Any, Mapping, Sequence

# Bahan yang pemakaiannya ikut terhenti (0) ketika Es Krim Vanila mengalami stockout
# karena menu Moo Float & Add-on Es Krim tidak dapat dijual.
ICE_CREAM_DEPENDENT_INGREDIENTS: frozenset[str] = frozenset(
    {
        "ING-ESKRIM",
        "ING-LID-DOME",
        "ING-SEDOTAN-SENDOK",
    }
)


def _linear_percentile(values: Sequence[float], quantile: float) -> float:
    """Hitung persentil empiris dengan interpolasi linear (identik dengan numpy method='linear')."""
    ordered = sorted(float(v) for v in values)
    n = len(ordered)
    if n == 1:
        return ordered[0]
    pos = (n - 1) * quantile
    low = math.floor(pos)
    high = math.ceil(pos)
    if low == high:
        return ordered[int(pos)]
    return ordered[low] * (high - pos) + ordered[high] * (pos - low)


def filter_normal_usage(
    daily_usage: Sequence[float],
    is_stockout_flags: Sequence[bool],
) -> list[float]:
    """Saring hari normal (bukan stockout) agar hari kehabisan tidak menekan estimasi permintaan.

    Jika panjang kedua sequence tidak sama, ValueError dilempar. Bila seluruh hari
    berstatus stockout, seluruh nilai dikembalikan sebagai cadangan.
    """
    if len(daily_usage) != len(is_stockout_flags):
        raise ValueError("Panjang daily_usage dan is_stockout_flags harus sama.")
    normal = [float(u) for u, is_so in zip(daily_usage, is_stockout_flags) if not bool(is_so)]
    return normal if normal else [float(u) for u in daily_usage]


def calculate_rop(
    daily_usage: list[float],
    lead_time_days: int,
    predicted_daily_demand: float | None = None,
    service_level: float = 0.95,
    method: str = "empirical_percentile",
) -> dict[str, Any]:
    """Hitung rata-rata permintaan harian, Safety Stock (SS), dan Reorder Point (ROP).

    Kontrak sesuai docs/api-contract.md Bagian 5.2:
    Returns:
      {
        "avg_daily_demand": float,
        "safety_stock": float,
        "reorder_point": float,
        "method_used": str,
        "formula_explanation": str
      }
    """
    if not daily_usage:
        raise ValueError("daily_usage tidak boleh kosong.")
    clean_usage = [float(v) for v in daily_usage]
    if any(v < 0 or math.isnan(v) or math.isinf(v) for v in clean_usage):
        raise ValueError("Seluruh nilai daily_usage harus angka valid >= 0.")
    if lead_time_days < 0:
        raise ValueError("lead_time_days tidak boleh negatif.")
    if not (0.0 < service_level < 1.0):
        raise ValueError("service_level harus berada di antara 0 dan 1 (eksklusif).")
    if predicted_daily_demand is not None and (
        predicted_daily_demand < 0 or math.isnan(predicted_daily_demand) or math.isinf(predicted_daily_demand)
    ):
        raise ValueError("predicted_daily_demand harus angka valid >= 0.")

    hist_mean = sum(clean_usage) / len(clean_usage)
    avg_daily_demand = float(predicted_daily_demand) if predicted_daily_demand is not None else hist_mean

    normalized_method = method.strip().lower()
    lt_factor = math.sqrt(lead_time_days) if lead_time_days > 0 else 0.0

    if normalized_method == "empirical_percentile":
        p_target = _linear_percentile(clean_usage, service_level)
        daily_buffer = max(0.0, p_target - hist_mean)
        safety_stock = daily_buffer * lt_factor
        method_used = "empirical_percentile"
        pct_label = int(round(service_level * 100))
        ss_detail = (
            f"SS = max(0, P{pct_label}({p_target:.4f}) - rata2_hist({hist_mean:.4f})) "
            f"x sqrt({lead_time_days}) = {safety_stock:.4f}"
        )
    elif normalized_method in {"normal_z", "parametric_normal"}:
        z_score = statistics.NormalDist().inv_cdf(service_level)
        std_daily = statistics.stdev(clean_usage) if len(clean_usage) > 1 else 0.0
        safety_stock = z_score * std_daily * lt_factor
        method_used = "normal_z"
        ss_detail = (
            f"SS = Z({z_score:.2f}) x std({std_daily:.4f}) x sqrt({lead_time_days}) "
            f"= {safety_stock:.4f}"
        )
    else:
        raise ValueError(
            f"Metode '{method}' tidak dikenal. Gunakan 'empirical_percentile' atau 'normal_z'."
        )

    reorder_point = (avg_daily_demand * lead_time_days) + safety_stock

    avg_rounded = round(avg_daily_demand, 4)
    ss_rounded = round(safety_stock, 4)
    rop_rounded = round(reorder_point, 4)

    demand_source = "prediksi ML" if predicted_daily_demand is not None else "rata-rata historis"
    explanation = (
        f"ROP = ({avg_rounded:.4f}/hari [{demand_source}] x {lead_time_days} hari lead time) "
        f"+ {ss_detail} -> ROP = {rop_rounded:.4f} [metode: {method_used}, SL {service_level:.0%}]."
    )

    return {
        "avg_daily_demand": avg_rounded,
        "safety_stock": ss_rounded,
        "reorder_point": rop_rounded,
        "method_used": method_used,
        "formula_explanation": explanation,
    }


def calculate_rop_from_history(
    history: Sequence[Mapping[str, Any]],
    lead_time_days: int,
    predicted_daily_demand: float | None = None,
    service_level: float = 0.95,
    method: str = "empirical_percentile",
    exclude_stockout: bool = True,
) -> dict[str, Any]:
    """Hitung ROP langsung dari daftar riwayat harian berformat {'usage', 'is_stockout_day'}."""
    if not history:
        raise ValueError("history tidak boleh kosong.")
    usages = [float(item["usage"]) for item in history]
    if exclude_stockout:
        flags = [bool(item.get("is_stockout_day", False)) for item in history]
        usages = filter_normal_usage(usages, flags)

    return calculate_rop(
        daily_usage=usages,
        lead_time_days=lead_time_days,
        predicted_daily_demand=predicted_daily_demand,
        service_level=service_level,
        method=method,
    )
