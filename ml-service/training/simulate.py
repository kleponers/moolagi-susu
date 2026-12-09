from __future__ import annotations

import numpy as np
import pandas as pd

SEED = 42
WEEKDAY_FACTOR = {0: 1.12, 1: 1.10, 2: 1.06, 3: 0.88, 4: 0.84}
EVENT_PROB = 0.05
EVENT_FACTOR = 1.35
UTS_FACTOR = 0.80
STOCKOUT_PER_WEEK = (1, 2)
STOCKOUT_KEEP = 0.55


def simulate(base: pd.DataFrame, n_days: int = 100, seed: int = SEED,
             start: str = "2026-07-06") -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range(start, periods=n_days)
    weeks = dates.isocalendar().week.to_numpy()
    week_index = weeks - weeks.min()
    mid = int(week_index.max() // 2)
    is_uts = np.isin(week_index, [mid, mid + 1])
    is_event = rng.random(n_days) < EVENT_PROB
    is_event &= ~is_uts

    stockout_day = np.zeros(n_days, dtype=bool)
    for w in np.unique(week_index):
        idx = np.where(week_index == w)[0]
        k = rng.integers(STOCKOUT_PER_WEEK[0], STOCKOUT_PER_WEEK[1] + 1)
        stockout_day[rng.choice(idx, size=min(k, len(idx)), replace=False)] = True

    rows = []
    for ing_id, grp in base.groupby("ingredient_id"):
        normal = grp.loc[~grp["is_stockout_day"], "usage"]
        level = float(normal.mean()) if len(normal) else float(grp["usage"].mean())
        cv = float(normal.std() / level) if level > 0 and len(normal) > 1 else 0.2
        cv = float(np.clip(cv, 0.08, 0.35))
        trend = np.linspace(0.95, 1.05, n_days)
        dow = np.array([WEEKDAY_FACTOR[d.weekday()] for d in dates])
        factor = trend * dow * np.where(is_event, EVENT_FACTOR, 1.0) * np.where(is_uts, UTS_FACTOR, 1.0)
        noise = rng.lognormal(mean=-0.5 * cv**2, sigma=cv, size=n_days)
        demand = level * factor * noise
        affected = ing_id == "ING-ESKRIM"
        out = stockout_day if affected else np.zeros(n_days, dtype=bool)
        usage = np.where(out, demand * STOCKOUT_KEEP, demand)
        for i in range(n_days):
            rows.append({
                "date": dates[i],
                "ingredient_id": ing_id,
                "usage": round(float(usage[i]), 4),
                "is_stockout_day": bool(out[i]),
                "is_event_day": bool(is_event[i]),
                "is_uts": bool(is_uts[i]),
                "true_demand": round(float(demand[i]), 4),
                "is_simulated": True,
            })
    return pd.DataFrame(rows).sort_values(["ingredient_id", "date"]).reset_index(drop=True)


if __name__ == "__main__":
    import argparse
    from pathlib import Path

    from data import load_usage

    p = argparse.ArgumentParser(description="Buat data simulasi jembatan dari data DS")
    p.add_argument("--days", type=int, default=100)
    p.add_argument("--out", type=Path, default=Path(__file__).resolve().parent / "simulated_usage.csv")
    args = p.parse_args()
    sim = simulate(load_usage(), n_days=args.days)
    sim.to_csv(args.out, index=False)
    print(f"Tersimpan {len(sim)} baris ke {args.out}")
