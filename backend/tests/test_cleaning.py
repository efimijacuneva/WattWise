import numpy as np
import pandas as pd

from app.data.cleaning import (
    clean_prices,
    clean_solar_plant,
    solar_elevation_deg,
    sun_up_during_hour,
)
from app.data.store import DataStore, complete_days


def test_whole_zero_day_becomes_missing_but_single_zero_hours_stay() -> None:
    index = pd.date_range("2026-02-09T23:00:00Z", periods=72, freq="h", tz="UTC")
    prices = pd.DataFrame({"MK": np.full(72, 50.0)}, index=index)
    prices.iloc[0:24, 0] = 0.0  # local day 2026-02-10 entirely at 0
    prices.iloc[30, 0] = 0.0  # one genuine zero hour on the next day

    cleaned, steps = clean_prices(prices)

    assert cleaned["MK"].iloc[0:24].isna().all()
    assert cleaned["MK"].iloc[30] == 0.0
    assert len(steps) == 1
    assert steps[0].affected_hours == 24
    assert "2026-02-10" in steps[0].rule


def test_serbian_placeholder_weeks_are_removed() -> None:
    index = pd.date_range("2016-12-30T00:00:00Z", periods=96, freq="h", tz="UTC")
    prices = pd.DataFrame({"RS": np.full(96, 53.14)}, index=index)

    cleaned, steps = clean_prices(prices)

    local = cleaned.index.tz_convert("Europe/Skopje")
    assert cleaned["RS"][local < pd.Timestamp("2017-01-01", tz="Europe/Skopje")].isna().all()
    assert cleaned["RS"][local >= pd.Timestamp("2017-01-01", tz="Europe/Skopje")].notna().all()
    assert steps[0].series == "RS"


def test_solar_elevation_is_plausible_for_skopje() -> None:
    summer_noon = pd.DatetimeIndex([pd.Timestamp("2026-06-21T10:30:00Z")])
    midnight = pd.DatetimeIndex([pd.Timestamp("2026-06-21T22:00:00Z")])
    assert 65 < solar_elevation_deg(summer_noon)[0] < 75  # 90 − 41.6 + 23.4 ≈ 71.8°
    assert solar_elevation_deg(midnight)[0] < -15


def test_sunrise_hour_counts_as_daylight() -> None:
    # Sunrise in Skopje on 21 June is around 03:10 UTC.
    hours = pd.DatetimeIndex(pd.to_datetime(["2026-06-21T02:00Z", "2026-06-21T03:00Z"]))
    assert sun_up_during_hour(hours).tolist() == [False, True]


def test_solar_cleaning_rules() -> None:
    index = pd.date_range("2026-06-21T00:00:00Z", periods=24, freq="h", tz="UTC")
    energy = pd.Series(np.nan, index=index)
    missing = pd.Series(3600.0, index=index)
    daylight = sun_up_during_hour(index)
    energy[daylight] = 0.5
    missing[daylight] = 0
    energy.iloc[10] = 150.0  # counter artefact
    missing.iloc[11] = 1800  # half the hour missing: undercounts

    cleaned, steps = clean_solar_plant("p", energy, missing)

    assert np.isnan(cleaned.iloc[10])
    assert np.isnan(cleaned.iloc[11])
    assert (cleaned[~daylight] == 0).all()  # blank nights become 0
    rules = " ".join(step.rule for step in steps)
    assert "artefact" in rules and "missed" in rules and "below the horizon" in rules


def test_complete_days_require_every_hour() -> None:
    index = pd.date_range("2026-03-01", periods=48, freq="h", tz="Europe/Skopje")
    series = pd.Series(1.0, index=index)
    series.iloc[30] = np.nan
    assert complete_days(series) == 1


def test_store_keeps_missing_hours_missing(store: DataStore) -> None:
    hu = store.prices["HU"]
    day = np.array(hu.index.date).astype(str) == "2026-03-03"
    assert hu[day].isna().sum() == 6
    assert store.price_series("HU").notna().all()


def test_store_reports_cleaning_steps(store: DataStore) -> None:
    rules = {(step.series, step.rule.split(" ")[0]) for step in store.cleaning}
    assert ("MK", "1") in rules  # one zero day
    assert any(step.series == "plant_a" and "artefact" in step.rule for step in store.cleaning)
    assert store.plants["plant_a"].analysed
    assert not store.plants["plant_b"].analysed
