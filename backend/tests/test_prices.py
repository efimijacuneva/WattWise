from datetime import date

import pandas as pd
import pytest

from app.core.errors import InsufficientDataError, InvalidRequestError
from app.data.store import DataStore
from app.services.periods import Period, resolve_period
from app.services.prices import (
    analyse_market,
    compare_markets,
    hourly_profile,
    latest_day,
    summarize,
)


def _series(values: list[float], start: str = "2026-01-05 00:00") -> pd.Series:
    index = pd.date_range(start, periods=len(values), freq="h", tz="Europe/Skopje")
    return pd.Series(values, index=index, dtype=float)


def test_summary_statistics_and_peak_split() -> None:
    # Monday 2026-01-05: 08–19 cost 100, other hours 40.
    prices = _series([100.0 if 8 <= h < 20 else 40.0 for h in range(24)])
    period = Period(date(2026, 1, 5), date(2026, 1, 5))

    summary = summarize(prices, period)

    assert summary.hours == 24 and summary.missing_hours == 0
    assert summary.average == pytest.approx(70.0)
    assert summary.peak_average == 100.0
    assert summary.offpeak_average == 40.0
    assert summary.max.price == 100.0 and summary.max.timestamp.hour == 8
    assert summary.negative_hours == 0


def test_missing_hours_are_counted_not_filled() -> None:
    prices = _series([50.0] * 20)  # 4 hours of the day have no price
    summary = summarize(prices, Period(date(2026, 1, 5), date(2026, 1, 5)))
    assert summary.missing_hours == 4
    assert summary.average == 50.0


def test_hourly_profile_on_daylight_saving_day() -> None:
    # 2026-03-29 has 23 local hours: 02:00 does not exist.
    index = pd.date_range(
        "2026-03-29", "2026-03-30", freq="h", tz="Europe/Skopje", inclusive="left"
    )
    prices = pd.Series(range(len(index)), index=index, dtype=float)
    profile = hourly_profile(prices)
    assert len(index) == 23
    assert [p.hour for p in profile] == [h for h in range(24) if h != 2]


def test_latest_day_compares_with_previous_day_and_week() -> None:
    values = [100.0] * 24 * 7 + [120.0] * 24
    latest = latest_day(_series(values))
    assert latest.date == date(2026, 1, 12)
    assert latest.average == 120.0
    assert latest.change_vs_previous_day_pct == pytest.approx(20.0)
    assert latest.change_vs_previous_7_days_pct == pytest.approx(20.0)


def test_resolve_period_clips_to_data_and_rejects_bad_ranges() -> None:
    first = pd.Timestamp("2026-01-01 00:00", tz="Europe/Skopje")
    last = pd.Timestamp("2026-04-30 23:00", tz="Europe/Skopje")

    default = resolve_period(first, last, None, None)
    assert default.end == date(2026, 4, 30) and default.days == 30

    clipped = resolve_period(first, last, date(2025, 1, 1), date(2027, 1, 1))
    assert clipped.start == date(2026, 1, 1) and clipped.is_full_history

    with pytest.raises(InvalidRequestError):
        resolve_period(first, last, date(2026, 3, 1), date(2026, 2, 1))
    with pytest.raises(InsufficientDataError):
        resolve_period(first, last, date(2020, 1, 1), date(2020, 2, 1))


def test_market_analysis(store: DataStore) -> None:
    analysis = analyse_market(store, "MK", Period(date(2026, 4, 1), date(2026, 4, 30)))
    assert analysis.market.code == "MK"
    assert analysis.trend_resolution == "day" and len(analysis.trend) == 30
    # The planted evening spikes are the most expensive hours and days.
    assert analysis.most_expensive_hours[0].timestamp.hour in (17, 18, 19)
    assert {d.date.isoformat() for d in analysis.most_expensive_days[:2]} == {
        "2026-04-15",
        "2026-04-22",
    }
    # Weekends are cheaper in the synthetic data.
    weekday = {w.weekday: w.average for w in analysis.weekday_profile}
    assert weekday[6] < weekday[2]


def test_placeholder_zero_day_has_no_prices_after_cleaning(store: DataStore) -> None:
    with pytest.raises(InsufficientDataError):
        analyse_market(store, "MK", Period(date(2026, 2, 10), date(2026, 2, 10)))


def test_comparison_uses_common_hours_only(store: DataStore) -> None:
    period = Period(date(2026, 3, 3), date(2026, 3, 4))
    comparison = compare_markets(store, ["MK", "HU", "RS"], "MK", period)
    assert comparison.common_hours == 42  # HU has 6 missing hours on 3 March
    stats = {s.code: s for s in comparison.stats}
    assert stats["MK"].difference_vs_reference is None
    assert stats["HU"].difference_vs_reference == pytest.approx(10, abs=4)
    assert stats["RS"].share_hours_below_reference is not None
    pair = {(c.a, c.b): c.r for c in comparison.correlations}
    assert pair[("MK", "HU")] > 0.8
    assert any("left out" in note for note in comparison.notes)


def test_comparison_needs_two_markets(store: DataStore) -> None:
    with pytest.raises(InvalidRequestError):
        compare_markets(store, ["MK"], "MK", Period(date(2026, 3, 1), date(2026, 3, 31)))
