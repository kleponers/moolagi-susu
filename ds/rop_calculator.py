"""Wrapper kompatibilitas untuk modul final `rop.py` — Moolagi Susu (Tim A26-CS226).

Seluruh implementasi resmi kini berada di `ds/rop.py`. File ini mempertahankan
kompatibilitas impor bagi notebook `ds/eda_rop.ipynb` dan skrip uji lama.
"""

from rop import (  # noqa: F401
    CRITICAL_VALIDATION_INGREDIENTS,
    ICE_CREAM_DEPENDENT_INGREDIENTS,
    INGREDIENT_PARAMETERS,
    KAK_DIDA_SAFETY_FLOORS,
    IngredientSpec,
    _linear_percentile,
    calculate_rop,
    calculate_rop_from_history,
    estimate_expected_stock,
    estimate_usage_for_day,
    estimate_usage_from_sales,
    evaluate_ingredient_rop,
    filter_normal_usage,
    get_ingredient_spec,
    load_recipes_csv,
    load_sales_csv,
    moving_average_forecast,
)
