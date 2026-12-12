from datetime import date

import numpy as np
import pandas as pd
import pytest

from app.core.errors import InsufficientDataError, InvalidRequestError
from app.data.store import DataStore
from app.services.anomalies import anomaly_report, events_in_period
from app.services.forecasting import forecast_prices
from app.services.periods import Period
from app.services.solar import analyse_plant, capture_price, daily_yields, snapshot

APRIL = Period(date(2026, 4, 1), date(2026, 4, 30))


# --- unusual price events ---------------------------------------------------------------------


def test_planted_spikes_are_detected_as_events(store: DataStore) -> None:
    events = events_in_period(store, "MK", APRIL)
    days = {event.start.date().isoformat(): event for event in events}
    assert "2026-04-15" in days and "2026-04-22" in days
    regional, local = days["2026-04-15"], days["2026-04-22"]
    assert regional.direction == "spike" and regional.hours >= 2
    assert regional.peak_price > regional.expected_price + 100
    assert regional.scope == "regional"
    assert local.scope == "local"
    assert "Unusual does not mean wrong" in local.explanation


def test_calm_days_produce_few_events(store: DataStore) -> None:
    events = events_in_period(store, "MK", APRIL)
    # Only the planted days (and at most a couple of noise days) are flagged.
    assert len(events) <= 4


def test_anomaly_report_series_and_methodology(store: DataStore) -> None:
    report = anomaly_report(store, "MK", Period(date(2026, 4, 10), date(2026, 4, 20)))
    assert report.series is not None
    assert any(point.flagged for point in report.series)
    assert report.unusual_hours == sum(e.hours for e in report.events)
    assert "median of the same weekday and hour" in report.methodology
    long_report = anomaly_report(store, "MK", Period(date(2026, 1, 1), date(2026, 4, 30)))
    assert long_report.series is None  # too long for an hourly chart


# --- forecasting --------------------------------------------------------------------------------


def test_forecast_after_end_of_data(store: DataStore) -> None:
    forecast = forecast_prices(store, "MK")
    # The synthetic data ends at 01:00 local time on 1 May: the first whole day is 2 May.
    assert forecast.as_of == date(2026, 5, 2)
    assert forecast.horizon_hours == 168
    assert not forecast.is_backtest
    assert forecast.accuracy is not None and forecast.accuracy.folds >= 4
    assert len(forecast.accuracy.mae_by_day_ahead) == 7
    for point in forecast.points:
        assert point.lower is not None and point.upper is not None
        assert point.lower <= point.forecast <= point.upper
        assert point.actual is None
    assert any("not a live forecast" in note for note in forecast.limitations)
    assert forecast.history[-1].timestamp < forecast.points[0].timestamp


def test_forecast_beats_naive_on_seasonal_data(store: DataStore) -> None:
    accuracy = forecast_prices(store, "HU").accuracy
    assert accuracy is not None
    assert accuracy.mae < accuracy.naive_mae


def test_backtest_view_has_actuals(store: DataStore) -> None:
    forecast = forecast_prices(store, "MK", as_of=date(2026, 4, 6))
    assert forecast.is_backtest
    assert forecast.actual_check is not None and forecast.actual_check.hours == 168
    assert all(point.actual is not None for point in forecast.points)
    # The model only used prices published before the first forecast day.
    assert forecast.issued_at.date() == date(2026, 4, 6)


def test_forecast_handles_daylight_saving(store: DataStore) -> None:
    forecast = forecast_prices(store, "MK", as_of=date(2026, 3, 27), horizon_days=3)
    assert forecast.horizon_hours == 71  # 24 + 24 + 23 (2026-03-29)


def test_forecast_rejects_invalid_requests(store: DataStore) -> None:
    with pytest.raises(InvalidRequestError):
        forecast_prices(store, "MK", as_of=date(2026, 6, 1))
    with pytest.raises(InvalidRequestError):
        forecast_prices(store, "MK", horizon_days=10)
    with pytest.raises(InsufficientDataError):
        forecast_prices(store, "MK", as_of=date(2026, 1, 10))


# --- solar --------------------------------------------------------------------------------------


def test_daily_yield_counts_complete_days_only() -> None:
    index = pd.date_range("2026-05-01", periods=48, freq="h", tz="Europe/Skopje")
    hourly = pd.Series(0.1, index=index)
    hourly.iloc[30] = np.nan
    days = daily_yields(hourly)
    assert list(days.index.astype(str)) == ["2026-05-01"]
    assert days.iloc[0] == pytest.approx(2.4)


def test_capture_price_weights_prices_by_production(store: DataStore) -> None:
    index = pd.date_range("2026-04-01", periods=24, freq="h", tz="Europe/Skopje")
    production = pd.Series(np.where((index.hour >= 10) & (index.hour < 14), 1.0, 0.0), index)
    capture = capture_price(store, production)
    assert capture is not None
    midday = store.prices["MK"].reindex(index)[(index.hour >= 10) & (index.hour < 14)]
    assert capture.capture_price == pytest.approx(midday.mean(), abs=0.01)
    assert "Estimated" in capture.note
    # The period reported is the one actually used.
    assert capture.first_day == capture.last_day == date(2026, 4, 1)
    assert capture.days == 1 and capture.hours == 24


def test_capture_period_excludes_days_without_prices(store: DataStore) -> None:
    # Production for three days, prices (synthetic: to 30 April) only for the first two.
    index = pd.date_range("2026-04-29", "2026-05-01 23:00", freq="h", tz="Europe/Skopje")
    production = pd.Series(np.where((index.hour >= 10) & (index.hour < 14), 1.0, 0.0), index)
    capture = capture_price(store, production)
    assert capture is not None
    assert (capture.first_day, capture.last_day) == (date(2026, 4, 29), date(2026, 4, 30))
    assert capture.days == 2 and capture.hours == 48


def test_plant_analysis_and_snapshot(store: DataStore) -> None:
    analysis = analyse_plant(store, "plant_a", APRIL)
    assert analysis.complete_days >= 28
    assert analysis.average_daily_yield is not None and analysis.average_daily_yield > 2
    assert analysis.capacity_factor == pytest.approx(analysis.average_daily_yield / 24, abs=1e-3)
    assert max(p.average_kwh_per_kwp for p in analysis.hourly_profile) <= 0.8
    assert analysis.capture is not None

    snap = snapshot(store)
    assert snap is not None and snap.plant.plant_id == "plant_a"
    assert snap.latest_day is not None
    assert [p.plant_id for p in snap.plants_latest] == ["plant_a"]  # plant_b is too short


def test_artefact_day_is_not_complete(store: DataStore) -> None:
    analysis = analyse_plant(store, "plant_a", Period(date(2026, 3, 10), date(2026, 3, 12)))
    dates = {day.date.isoformat() for day in analysis.days}
    assert "2026-03-10" not in dates and "2026-03-12" not in dates
    assert "2026-03-11" in dates


def test_short_plant_is_not_analysed(store: DataStore) -> None:
    with pytest.raises(InsufficientDataError):
        store.solar_series("plant_b")
