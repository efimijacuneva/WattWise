"""Checks of the REAL FINKI data in data/finki/ (skipped unless all its files are present).

The price bundle is in the repository; the SolarMagix files are downloaded separately
(``python -m scripts.prepare_finki_data --download``, see README.md).
"""

from datetime import date

import pytest

from app.core.config import get_settings
from app.data.store import PLANTS_META_FILE, PRICES_FILE, SOLAR_FILE, DataStore, load_store
from app.services.anomalies import events_in_period
from app.services.forecasting import forecast_prices
from app.services.periods import Period

DATA_DIR = get_settings().data_dir
pytestmark = pytest.mark.skipif(
    not all((DATA_DIR / name).exists() for name in (PRICES_FILE, SOLAR_FILE, PLANTS_META_FILE)),
    reason="dataset files not present (see README.md, 'Get the data')",
)


@pytest.fixture(scope="module")
def real_store() -> DataStore:
    return load_store(DATA_DIR)


def test_bundle_markets_and_coverage(real_store: DataStore) -> None:
    assert real_store.available_markets == ["MK", "RS", "BG", "GR", "HU", "RO"]
    mk = real_store.market_coverage("MK")
    assert mk.first.date() == date(2023, 5, 11)  # first MEMO auction delivery day
    assert mk.last.date() >= date(2026, 11, 26)
    # Prices are in EUR/MWh: MEMO never goes negative and stays below the auction cap.
    prices = real_store.price_series("MK")
    assert prices.min() >= 0 and prices.max() < 4000


def test_bundle_cleaning_is_reported(real_store: DataStore) -> None:
    mk_steps = [s for s in real_store.cleaning if s.series == "MK"]
    assert mk_steps and mk_steps[0].affected_hours == 96  # four placeholder zero days
    assert any(s.series == "plant_01" and "artefact" in s.rule for s in real_store.cleaning)


def test_bundle_solar_plants(real_store: DataStore) -> None:
    assert real_store.default_plant == "plant_05"
    assert "plant_04" not in real_store.analysed_plants  # under four weeks of data
    daily_max = real_store.solar["plant_05"].max()
    assert daily_max <= 1.2  # kWh per kWp in one hour


def test_bundle_analytics_run(real_store: DataStore) -> None:
    forecast = forecast_prices(real_store, "MK")
    assert forecast.accuracy is not None and forecast.accuracy.skill_vs_naive > 0
    last = real_store.market_coverage("MK").last.date()
    events = events_in_period(real_store, "MK", Period(date(2026, 1, 1), last))
    assert events and all(e.explanation for e in events)
