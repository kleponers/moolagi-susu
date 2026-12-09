from __future__ import annotations

import datetime as dt
import json
import math
from pathlib import Path
from typing import Mapping, Sequence

CALENDAR_FLAGS = ["is_event_day", "is_exam_week", "is_campus_break", "is_holiday"]
FEATURE_NAMES = ["lag_1", "lag_2", "lag_5", "rolling_mean_5", "rolling_std_5", "day_of_week"] + CALENDAR_FLAGS
MIN_HISTORY = 6


def clean_usage(usage: Sequence[float], stockout: Sequence[bool]) -> list[float]:
    cleaned: list[float] = []
    for value, is_out in zip(usage, stockout):
        if is_out and cleaned:
            window = cleaned[-5:]
            cleaned.append(max(float(value), sum(window) / len(window)))
        else:
            cleaned.append(float(value))
    return cleaned


def feature_row(past: Sequence[float], day_of_week: int, flags: Mapping[str, bool]) -> list[float]:
    if len(past) < MIN_HISTORY:
        raise ValueError(f"butuh minimal {MIN_HISTORY} hari riwayat, ada {len(past)}")
    last5 = list(past[-5:])
    mean5 = sum(last5) / 5
    std5 = math.sqrt(sum((x - mean5) ** 2 for x in last5) / 4)
    return [
        float(past[-1]),
        float(past[-2]),
        float(past[-5]),
        mean5,
        std5,
        float(day_of_week),
    ] + [1.0 if flags.get(name) else 0.0 for name in CALENDAR_FLAGS]


class AcademicCalendar:
    def __init__(self, days: Mapping[str, Mapping[str, bool]] | None = None):
        self.days = {k: dict(v) for k, v in (days or {}).items()}

    @classmethod
    def load(cls, path: Path) -> "AcademicCalendar":
        if not Path(path).exists():
            return cls()
        return cls(json.loads(Path(path).read_text()))

    def save(self, path: Path) -> None:
        Path(path).write_text(json.dumps(self.days, indent=1, sort_keys=True))

    def flags(self, day: dt.date) -> dict[str, bool]:
        for years_back in range(0, 4):
            key = (day - dt.timedelta(days=364 * years_back)).isoformat()
            if key in self.days:
                return {name: bool(self.days[key].get(name, False)) for name in CALENDAR_FLAGS}
        return {name: False for name in CALENDAR_FLAGS}
