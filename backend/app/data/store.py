"""In-memory store of the bundled FINKI datasets.

The files in ``data/finki/`` are small (a few MB compressed), so they are read once with pandas
and kept in memory: no database is needed. Prices and PV production are exposed as hourly
series with a tz-aware Europe/Skopje index; a missing hour is NaN, never 0.

Derived results that are expensive to compute (anomaly scans, forecasts, the dashboard insight)
are memoised per store, so every request after the first is fast.
"""

import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, TypeVar

import numpy as np
import pandas as pd

from app.core.config import MARKET_TIMEZONE, get_settings
from app.core.errors import DataUnavailableError, InsufficientDataError, InvalidRequestError
from app.data.cleaning import CleaningStep, clean_prices, clean_solar_plant
from app.data.markets import MARKETS, get_market

logger = logging.getLogger(__name__)

PRICES_FILE = "day_ahead_prices_hourly.csv.gz"
SOLAR_FILE = "solarmagix_plants_hourly_energy_per_kwp.csv.gz"
PLANTS_META_FILE = "solarmagix_plants_meta.csv"

# A plant needs at least four weeks of complete days to be analysed.
MIN_COMPLETE_DAYS = 28

T = TypeVar("T")


@dataclass(frozen=True)
class SeriesCoverage:
    first: pd.Timestamp  # local start of the first hour with a value
    last: pd.Timestamp  # local start of the last hour with a value
    hours_with_value: int
    missing_hours: int  # hours without a value between first and last


@dataclass(frozen=True)
class PlantInfo:
    plant_id: str
    capacity_kw: float
    coverage: SeriesCoverage
    complete_days: int

    @property
    def analysed(self) -> bool:
        return self.complete_days >= MIN_COMPLETE_DAYS


@dataclass
class DataStore:
    prices: pd.DataFrame  # hourly, local tz index, one column per market code, EUR/MWh
    solar: pd.DataFrame  # hourly, local tz index, one column per plant, kWh/kW
    plants: dict[str, PlantInfo]
    cleaning: list[CleaningStep]
    source_files: dict[str, int]  # file name -> rows read
    _memo: dict[tuple, Any] = field(default_factory=dict, repr=False)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    # --- prices ---
    def price_series(self, market_code: str) -> pd.Series:
        """Hourly prices of a market, without missing hours."""
        market = get_market(market_code)
        if market.code not in self.prices.columns:
            raise InsufficientDataError(f"No prices are loaded for {market.label}.")
        series = self.prices[market.code].dropna()
        if series.empty:
            raise InsufficientDataError(f"No prices are loaded for {market.label}.")
        return series.rename(market.code)

    def market_coverage(self, market_code: str) -> SeriesCoverage:
        return self.memo(("coverage", market_code), lambda: _coverage(self.prices[market_code]))

    @property
    def available_markets(self) -> list[str]:
        return [code for code in MARKETS if code in self.prices.columns]

    # --- solar ---
    @property
    def analysed_plants(self) -> list[str]:
        return [plant for plant, info in self.plants.items() if info.analysed]

    def solar_series(self, plant_id: str) -> pd.Series:
        """Hourly kWh/kW of a plant on a complete hourly grid (NaN = unknown hour)."""
        info = self.plants.get(plant_id)
        if info is None:
            raise InvalidRequestError(
                f"Unknown plant '{plant_id}'. Available: {', '.join(self.analysed_plants)}."
            )
        if not info.analysed:
            raise InsufficientDataError(
                f"{plant_id} has only {info.complete_days} complete day(s) of data; at least "
                f"{MIN_COMPLETE_DAYS} are needed."
            )
        series = self.solar[plant_id]
        start, end = info.coverage.first.normalize(), info.coverage.last
        return series[(series.index >= start) & (series.index <= end)]

    @property
    def default_plant(self) -> str | None:
        """The analysed plant with the most complete days."""
        plants = sorted(
            (info for info in self.plants.values() if info.analysed),
            key=lambda info: info.complete_days,
            reverse=True,
        )
        return plants[0].plant_id if plants else None

    # --- memoisation ---
    def memo(self, key: tuple, compute: Callable[[], T]) -> T:
        with self._lock:
            if key in self._memo:
                return self._memo[key]
        value = compute()
        with self._lock:
            self._memo.setdefault(key, value)
            return self._memo[key]

    def cached(self, key: tuple) -> Any:
        with self._lock:
            return self._memo.get(key)

    def cache(self, key: tuple, value: Any) -> None:
        with self._lock:
            self._memo[key] = value


def _coverage(series: pd.Series) -> SeriesCoverage:
    present = series.dropna()
    if present.empty:
        raise InsufficientDataError("The series has no values.")
    within = series[(series.index >= present.index[0]) & (series.index <= present.index[-1])]
    return SeriesCoverage(
        first=present.index[0],
        last=present.index[-1],
        hours_with_value=int(present.size),
        missing_hours=int(within.isna().sum()),
    )


def complete_days(series: pd.Series) -> int:
    """Local days whose every hour has a value."""
    if series.empty:
        return 0
    dates = np.array(series.index.date)
    counts = series.groupby(dates).count()
    sizes = series.groupby(dates).size()
    # A local day is complete with 23–25 hours present (daylight saving) and no unknown hour.
    return int(((counts == sizes) & (sizes >= 23)).sum())


def build_store(
    raw_prices: pd.DataFrame,
    raw_solar: pd.DataFrame,
    plant_capacity: dict[str, float],
    source_files: dict[str, int] | None = None,
) -> DataStore:
    """Build a store from raw frames.

    ``raw_prices``: hourly UTC index, columns = market codes (EUR/MWh).
    ``raw_solar``: long format with ``timestamp_utc`` (tz-aware UTC), ``plant``,
    ``pv_kwh_per_kwp`` and ``pv_missing_seconds``.
    """
    prices_utc, price_steps = clean_prices(raw_prices)
    prices = prices_utc.tz_convert(MARKET_TIMEZONE)

    columns: dict[str, pd.Series] = {}
    solar_steps: list[CleaningStep] = []
    for plant, rows in raw_solar.groupby("plant", sort=True):
        indexed = rows.set_index("timestamp_utc").sort_index()
        cleaned, steps = clean_solar_plant(
            str(plant), indexed["pv_kwh_per_kwp"], indexed["pv_missing_seconds"]
        )
        columns[str(plant)] = cleaned
        solar_steps.extend(steps)
    solar = pd.DataFrame(columns).tz_convert(MARKET_TIMEZONE) if columns else pd.DataFrame()

    plants: dict[str, PlantInfo] = {}
    for plant in solar.columns:
        series = solar[plant]
        present = series.dropna()
        if present.empty:
            continue
        within = series[(series.index >= present.index[0]) & (series.index <= present.index[-1])]
        plants[plant] = PlantInfo(
            plant_id=plant,
            capacity_kw=float(plant_capacity.get(plant, float("nan"))),
            coverage=_coverage(series),
            complete_days=complete_days(within),
        )

    return DataStore(
        prices=prices,
        solar=solar,
        plants=plants,
        cleaning=[*price_steps, *solar_steps],
        source_files=source_files or {},
    )


def load_store(data_dir: Path) -> DataStore:
    prices_path = data_dir / PRICES_FILE
    solar_path = data_dir / SOLAR_FILE
    meta_path = data_dir / PLANTS_META_FILE
    missing = [path.name for path in (prices_path, solar_path, meta_path) if not path.exists()]
    if missing:
        raise DataUnavailableError(
            f"Dataset files are missing in {data_dir}: {', '.join(missing)}. The SolarMagix "
            "files are not redistributed with the repository: download them from the FINKI "
            "Energy Time Series with `python -m scripts.prepare_finki_data --download` in "
            "backend/ (see README.md, 'Get the data').",
        )

    raw_prices = pd.read_csv(prices_path)
    index = pd.DatetimeIndex(pd.to_datetime(raw_prices["timestamp_utc"], utc=True))
    columns = {
        code: pd.to_numeric(raw_prices[market.column], errors="coerce").to_numpy()
        for code, market in MARKETS.items()
        if market.column in raw_prices.columns
    }
    prices = pd.DataFrame(columns, index=index).sort_index()
    prices = prices[~prices.index.duplicated(keep="first")]
    prices = prices.reindex(pd.date_range(prices.index[0], prices.index[-1], freq="h"))

    raw_solar = pd.read_csv(solar_path)
    raw_solar["timestamp_utc"] = pd.to_datetime(raw_solar["timestamp_utc"], utc=True)
    meta = pd.read_csv(meta_path)
    capacity = dict(zip(meta["plant"], meta["capacity_kw"].astype(float), strict=True))

    store = build_store(
        prices,
        raw_solar,
        capacity,
        source_files={
            PRICES_FILE: len(raw_prices),
            SOLAR_FILE: len(raw_solar),
            PLANTS_META_FILE: len(meta),
        },
    )
    logger.info(
        "Loaded %d price hours (%s) and %d PV plant(s) from %s",
        len(store.prices),
        ", ".join(store.available_markets),
        len(store.plants),
        data_dir,
    )
    return store


@lru_cache
def get_store() -> DataStore:
    """The application's store (FastAPI dependency; tests override it)."""
    return load_store(get_settings().data_dir)
