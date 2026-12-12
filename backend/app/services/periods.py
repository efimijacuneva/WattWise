"""Resolution of user-selected periods against the available data.

Periods are inclusive ranges of LOCAL (Europe/Skopje) calendar days. A period that reaches
beyond the data is clipped to it; a period entirely outside the data is an error.
"""

from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
import pandas as pd

from app.core.errors import InsufficientDataError, InvalidRequestError
from app.schemas.common import PeriodInfo


@dataclass(frozen=True)
class Period:
    start: date
    end: date
    is_full_history: bool = False

    @property
    def days(self) -> int:
        return (self.end - self.start).days + 1

    def info(self) -> PeriodInfo:
        return PeriodInfo(
            start=self.start, end=self.end, days=self.days, is_full_history=self.is_full_history
        )


def resolve_period(
    first: pd.Timestamp,
    last: pd.Timestamp,
    start: date | None,
    end: date | None,
    default_days: int = 30,
) -> Period:
    """``first``/``last``: local timestamps of the first and last hour with data."""
    if start and end and start > end:
        raise InvalidRequestError("The start date must be on or before the end date.")
    first_day, last_day = first.date(), last.date()
    resolved_end = min(end, last_day) if end else last_day
    resolved_start = start if start else resolved_end - timedelta(days=default_days - 1)
    resolved_start = max(resolved_start, first_day)
    if resolved_start > resolved_end or resolved_end < first_day:
        raise InsufficientDataError(
            f"There is no data in the selected period. Data is available from {first_day} to "
            f"{last_day}."
        )
    return Period(
        resolved_start,
        resolved_end,
        is_full_history=resolved_start == first_day and resolved_end == last_day,
    )


def slice_days(series: pd.Series, period: Period) -> pd.Series:
    """Points whose local date lies within the period."""
    dates = np.array(series.index.date)
    sliced = series[(dates >= period.start) & (dates <= period.end)]
    if sliced.dropna().empty:
        raise InsufficientDataError("There is no data in the selected period.")
    return sliced
