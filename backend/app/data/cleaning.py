"""Documented cleaning rules applied when the bundled FINKI files are loaded.

The bundled files hold the FINKI values unchanged. Every rule below is reported (with the
number of affected hours) on the Data Sources page and by ``GET /api/sources``, so nothing is
cleaned silently. Gaps stay gaps: no rule interpolates or invents a value.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.core.config import MARKET_TIMEZONE

# --- Day-ahead prices -------------------------------------------------------------------------
# The first weeks of the Serbian series (from 2016-12-01) repeat one constant value.
SERBIA_RELIABLE_FROM = pd.Timestamp("2017-01-01", tz=MARKET_TIMEZONE)
# A local day whose hours are ALL exactly 0 EUR/MWh is a publication placeholder, not a price
# (FINKI found four such days for MEMO). Single zero hours are real and are kept.
MIN_HOURS_FOR_ZERO_DAY = 20

# --- PV production (SolarMagix, kWh per kW of configured inverter capacity) --------------------
# One hour cannot produce much more than ~1 kWh per kW of capacity; FINKI documents counter
# artefacts of up to 138 kWh/kW. 1.2 keeps the plausible clear-sky hours slightly above 1
# that FINKI kept.
ARTEFACT_KWH_PER_KWP = 1.2
# An hour whose meter missed more than 10 % of the hour undercounts production.
MAX_MISSING_SECONDS = 360
# Night hours are blank for plants whose inverters stop reporting after sunset. The plant
# locations are masked in the dataset, so the sun position is computed for the centre of
# North Macedonia; at this latitude that is accurate to a few minutes for sunrise and sunset.
SITE_LATITUDE = 41.6
SITE_LONGITUDE = 21.7


@dataclass(frozen=True)
class CleaningStep:
    dataset: str  # "prices" or "solar"
    series: str  # market code or plant id
    rule: str
    affected_hours: int


def clean_prices(raw: pd.DataFrame) -> tuple[pd.DataFrame, list[CleaningStep]]:
    """``raw``: hourly UTC index, one column per market code, EUR/MWh."""
    prices = raw.copy()
    steps: list[CleaningStep] = []
    local_dates = np.array(prices.index.tz_convert(MARKET_TIMEZONE).date)

    if "RS" in prices.columns:
        mask = prices.index < SERBIA_RELIABLE_FROM
        affected = int(prices.loc[mask, "RS"].notna().sum())
        if affected:
            prices.loc[mask, "RS"] = np.nan
            steps.append(
                CleaningStep(
                    "prices",
                    "RS",
                    "Values before 2017-01-01 removed: the first weeks of the series repeat one "
                    "constant placeholder value.",
                    affected,
                )
            )

    for code in prices.columns:
        series = prices[code]
        present = series.notna().groupby(local_dates).sum()
        zeros = (series == 0).groupby(local_dates).sum()
        zero_days = present.index[(present >= MIN_HOURS_FOR_ZERO_DAY) & (zeros == present)]
        if len(zero_days) == 0:
            continue
        mask = np.isin(local_dates, np.array(zero_days))
        affected = int(series[mask].notna().sum())
        prices.loc[mask, code] = np.nan
        steps.append(
            CleaningStep(
                "prices",
                code,
                f"{len(zero_days)} whole day(s) published as exactly 0 EUR/MWh treated as missing "
                f"({', '.join(str(day) for day in zero_days[:6])}"
                f"{', …' if len(zero_days) > 6 else ''}).",
                affected,
            )
        )
    return prices, steps


def solar_elevation_deg(timestamps: pd.DatetimeIndex) -> np.ndarray:
    """Approximate solar elevation (NOAA formulas) at the given instants for the site above."""
    utc = timestamps.tz_convert("UTC")
    day_of_year = utc.dayofyear.to_numpy()
    hour = utc.hour.to_numpy() + utc.minute.to_numpy() / 60
    gamma = 2 * np.pi / 365 * (day_of_year - 1 + (hour - 12) / 24)
    eq_time = 229.18 * (
        0.000075
        + 0.001868 * np.cos(gamma)
        - 0.032077 * np.sin(gamma)
        - 0.014615 * np.cos(2 * gamma)
        - 0.040849 * np.sin(2 * gamma)
    )
    declination = (
        0.006918
        - 0.399912 * np.cos(gamma)
        + 0.070257 * np.sin(gamma)
        - 0.006758 * np.cos(2 * gamma)
        + 0.000907 * np.sin(2 * gamma)
        - 0.002697 * np.cos(3 * gamma)
        + 0.00148 * np.sin(3 * gamma)
    )
    true_solar_minutes = hour * 60 + eq_time + 4 * SITE_LONGITUDE
    hour_angle = np.radians(true_solar_minutes / 4 - 180)
    lat = np.radians(SITE_LATITUDE)
    cos_zenith = np.sin(lat) * np.sin(declination) + np.cos(lat) * np.cos(declination) * np.cos(
        hour_angle
    )
    return 90 - np.degrees(np.arccos(np.clip(cos_zenith, -1, 1)))


def sun_up_during_hour(hour_starts: pd.DatetimeIndex) -> np.ndarray:
    """True when the sun is above the horizon at any point of the hour [start, start + 1 h)."""
    elevations = [
        solar_elevation_deg(hour_starts + pd.Timedelta(minutes=minutes))
        for minutes in (0, 15, 30, 45, 60)
    ]
    return np.max(np.vstack(elevations), axis=0) > -0.5


def clean_solar_plant(
    plant: str, energy: pd.Series, missing_seconds: pd.Series
) -> tuple[pd.Series, list[CleaningStep]]:
    """Clean one plant's hourly kWh/kW (UTC index). Returns a complete hourly grid where NaN
    means "unknown"."""
    grid = pd.date_range(energy.index.min(), energy.index.max(), freq="h")
    values = energy.reindex(grid).astype(float)
    missing = missing_seconds.reindex(grid).fillna(3600)
    sun_up = sun_up_during_hour(grid)
    steps: list[CleaningStep] = []

    artefact = (values > ARTEFACT_KWH_PER_KWP).to_numpy()
    if artefact.any():
        values[artefact] = np.nan
        steps.append(
            CleaningStep(
                "solar",
                plant,
                f"Hours above {ARTEFACT_KWH_PER_KWP} kWh/kW removed (meter counter artefacts "
                "documented by FINKI).",
                int(artefact.sum()),
            )
        )

    partial = sun_up & values.notna().to_numpy() & (missing > MAX_MISSING_SECONDS).to_numpy()
    if partial.any():
        values[partial] = np.nan
        steps.append(
            CleaningStep(
                "solar",
                plant,
                f"Daylight hours whose meter missed more than {MAX_MISSING_SECONDS // 60} minutes "
                "treated as unknown (the value would undercount production).",
                int(partial.sum()),
            )
        )

    night_blank = ~sun_up & values.isna().to_numpy()
    if night_blank.any():
        values[night_blank] = 0.0
        steps.append(
            CleaningStep(
                "solar",
                plant,
                "Blank hours with the sun below the horizon set to 0 (inverters stop reporting "
                "after sunset; sun position computed for 41.6° N, 21.7° E).",
                int(night_blank.sum()),
            )
        )
    return values.rename(plant), steps
