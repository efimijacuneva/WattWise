"""Test fixtures.

Unit and API tests run on a small SYNTHETIC store built in code (clearly not real data), so
they are fast, deterministic and independent of the bundled files. ``test_bundle.py`` checks
the real FINKI bundle separately.
"""

import os
from collections.abc import Iterator

# Tests never call a real LLM, whatever the local .env says.
os.environ["LITELLM_API_KEY"] = ""
os.environ["QWEN_MODEL"] = ""

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.api.deps import get_assistant  # noqa: E402
from app.data.store import DataStore, build_store, get_store  # noqa: E402
from app.main import app  # noqa: E402

START = "2026-01-01T00:00:00Z"
END = "2026-04-30T23:00:00Z"
# Planted events (local dates): a regional spike in every market and a spike in MK only.
REGIONAL_SPIKE_DAY = "2026-04-15"
LOCAL_SPIKE_DAY = "2026-04-22"
MK_ZERO_DAY = "2026-02-10"


def synthetic_prices(seed: int = 7) -> pd.DataFrame:
    """Hourly prices with a daily shape, cheaper weekends, regional co-movement and noise."""
    rng = np.random.default_rng(seed)
    index = pd.date_range(START, END, freq="h", tz="UTC")
    local = index.tz_convert("Europe/Skopje")
    hour = local.hour.to_numpy()
    shape = 30 * np.sin((hour - 6) / 24 * 2 * np.pi) + 20 * ((hour >= 17) & (hour <= 20))
    weekend = np.where(local.dayofweek.to_numpy() >= 5, -15.0, 0.0)
    regional = rng.normal(0, 6, len(index))
    frame = {}
    for code, base in {"MK": 100, "RS": 95, "BG": 102, "GR": 98, "HU": 110, "RO": 108}.items():
        frame[code] = base + shape + weekend + regional + rng.normal(0, 4, len(index))
    prices = pd.DataFrame(frame, index=index)

    dates = np.array(local.date).astype(str)
    evening = (hour >= 17) & (hour <= 19)
    prices.loc[(dates == REGIONAL_SPIKE_DAY) & evening, :] += 220
    prices.loc[(dates == LOCAL_SPIKE_DAY) & evening, "MK"] += 220
    prices.loc[dates == MK_ZERO_DAY, "MK"] = 0.0
    # A few missing hours in HU (they must stay missing).
    prices.loc[(dates == "2026-03-03") & (hour < 6), "HU"] = np.nan
    return prices.round(2)


def synthetic_solar() -> tuple[pd.DataFrame, dict[str, float]]:
    """Two plants: 'plant_a' with three months of data, 'plant_b' with only five days."""
    from app.data.cleaning import solar_elevation_deg, sun_up_during_hour

    rows = []
    for plant, start, end in (
        ("plant_a", "2026-02-01T00:00:00Z", "2026-04-30T23:00:00Z"),
        ("plant_b", "2026-04-20T00:00:00Z", "2026-04-24T23:00:00Z"),
    ):
        index = pd.date_range(start, end, freq="h", tz="UTC")
        elevation = solar_elevation_deg(index + pd.Timedelta(minutes=30))
        energy = np.clip(np.sin(np.radians(elevation)), 0, None) * 0.8
        sun_up = sun_up_during_hour(index)  # like real inverters: blank while the sun is down
        frame = pd.DataFrame(
            {
                "timestamp_utc": index,
                "plant": plant,
                "pv_kwh_per_kwp": np.where(sun_up, energy, np.nan),
                "pv_missing_seconds": np.where(sun_up, 0, 3600),
            }
        )
        rows.append(frame)
    solar = pd.concat(rows, ignore_index=True)
    # One meter artefact and one partial daylight hour in plant_a.
    artefact = (solar["plant"] == "plant_a") & (
        solar["timestamp_utc"] == pd.Timestamp("2026-03-10T11:00:00Z")
    )
    partial = (solar["plant"] == "plant_a") & (
        solar["timestamp_utc"] == pd.Timestamp("2026-03-12T10:00:00Z")
    )
    solar.loc[artefact, "pv_kwh_per_kwp"] = 150.0
    solar.loc[partial, "pv_missing_seconds"] = 1800
    return solar, {"plant_a": 1000.0, "plant_b": 100.0}


@pytest.fixture
def store() -> DataStore:
    solar, capacity = synthetic_solar()
    return build_store(synthetic_prices(), solar, capacity)


@pytest.fixture
def client(store: DataStore) -> Iterator[TestClient]:
    app.dependency_overrides[get_store] = lambda: store
    get_assistant.cache_clear()
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    get_assistant.cache_clear()
