"""PV production indicators of the SolarMagix plants, per kW of configured inverter capacity.

FINKI divides each plant's energy by its configured inverter capacity (inverter count × inverter
rating; the DC panel rating is not published), so plants of different size can be compared: the
daily yield is kWh per kW of that capacity (kWh/kW), and the capacity factor is yield / 24 h.
Only COMPLETE local days (every hour known after cleaning) count in daily statistics; a day
with an unknown hour would otherwise look like a dull day.
"""

from datetime import date, timedelta

import numpy as np
import pandas as pd

from app.core.errors import InsufficientDataError
from app.data.markets import ENERGY_UNIT, get_market
from app.data.store import DataStore
from app.schemas.solar import (
    CapturePrice,
    PlantLatest,
    PlantSummary,
    SolarAnalysis,
    SolarDay,
    SolarHourPoint,
    SolarMonth,
    SolarSnapshot,
)
from app.services.periods import Period
from app.utils.numbers import rounded, rounded_required


def plant_summary(store: DataStore, plant_id: str) -> PlantSummary:
    info = store.plants[plant_id]
    return PlantSummary(
        plant_id=plant_id,
        capacity_kw=info.capacity_kw,
        first_hour=info.coverage.first.to_pydatetime(),
        last_hour=info.coverage.last.to_pydatetime(),
        complete_days=info.complete_days,
        analysed=info.analysed,
    )


def daily_yields(hourly: pd.Series) -> pd.Series:
    """kWh/kW per complete local day."""
    dates = pd.Index(hourly.index.date)
    grouped = hourly.groupby(dates)
    complete = (grouped.count() == grouped.size()) & (grouped.size() >= 23)
    return grouped.sum()[complete]


def plant_daily(store: DataStore, plant_id: str) -> pd.Series:
    return store.memo(("solar_daily", plant_id), lambda: daily_yields(store.solar_series(plant_id)))


def to_day(day: date, value: float) -> SolarDay:
    return SolarDay(
        date=day,
        yield_kwh_per_kwp=rounded_required(value, 3),
        capacity_factor=rounded_required(value / 24, 4),
    )


def _window_mean(days: pd.Series, start: date, end: date) -> float | None:
    window = days[(days.index >= start) & (days.index <= end)]
    return float(window.mean()) if len(window) else None


def _same_window_last_year(days: pd.Series, start: date, end: date) -> float | None:
    try:
        prev_start, prev_end = start.replace(year=start.year - 1), end.replace(year=end.year - 1)
    except ValueError:  # 29 February
        prev_start = start - timedelta(days=365)
        prev_end = end - timedelta(days=365)
    window = days[(days.index >= prev_start) & (days.index <= prev_end)]
    # Require most of the window, otherwise the comparison is not like-for-like.
    if len(window) < 0.7 * ((end - start).days + 1):
        return None
    return float(window.mean())


def monthly(days: pd.Series) -> list[SolarMonth]:
    months = pd.Index([date(d.year, d.month, 1) for d in days.index])
    grouped = days.groupby(months).agg(["mean", "count"])
    return [
        SolarMonth(
            month=month,
            average_daily_yield=rounded_required(row["mean"], 3),
            complete_days=int(row["count"]),
        )
        for month, row in grouped.iterrows()
        if row["count"] >= 10
    ]


def capture_price(
    store: DataStore, hourly: pd.Series, market_code: str = "MK"
) -> CapturePrice | None:
    """Production-weighted day-ahead price over the days that have both PV and prices."""
    market = get_market(market_code)
    prices = store.prices[market.code].reindex(hourly.index)
    both = pd.DataFrame({"energy": hourly, "price": prices})
    # Keep whole days only, so the baseload average covers the same days as the production.
    dates = pd.Index(both.index.date)
    complete_days = both.notna().all(axis=1).groupby(dates).all()
    keep = np.isin(np.array(both.index.date), np.array(complete_days.index[complete_days]))
    both = both[keep]
    if both.empty or both["energy"].sum() <= 0:
        return None
    capture = float((both["energy"] * both["price"]).sum() / both["energy"].sum())
    baseload = float(both["price"].mean())
    used_days = sorted(set(both.index.date))
    return CapturePrice(
        market=market.code,
        hours=int(len(both)),
        first_day=used_days[0],
        last_day=used_days[-1],
        days=len(used_days),
        baseload_average=rounded_required(baseload, 2),
        capture_price=rounded_required(capture, 2),
        capture_rate=rounded_required(capture / baseload, 3) if baseload else 0.0,
        note=(
            f"Estimated: the average {market.label} day-ahead price weighted by this plant's "
            "hourly production, over days with both data sets. It shows what solar output was "
            "worth at the day-ahead price; the plant's real revenue depends on its contract, "
            "feed-in tariff and balancing costs, which are not in the data."
        ),
    )


def analyse_plant(store: DataStore, plant_id: str, period: Period) -> SolarAnalysis:
    hourly_all = store.solar_series(plant_id)
    days_all = plant_daily(store, plant_id)
    dates = np.array(hourly_all.index.date)
    hourly = hourly_all[(dates >= period.start) & (dates <= period.end)]
    days = days_all[(days_all.index >= period.start) & (days_all.index <= period.end)]
    if hourly.dropna().empty:
        raise InsufficientDataError("There is no production data in the selected period.")

    profile = hourly.groupby(hourly.index.hour).mean()
    notes = [
        f"Production of a real PV plant from the SolarMagix database export, in {ENERGY_UNIT} "
        "(energy per kW of configured inverter capacity; the DC panel rating is not published), "
        "so plants of different size can be compared. Plant names are masked in the source; "
        "locations are in North Macedonia.",
        "Only complete days count in daily figures. Cloudy days are normal, so a low day is not "
        "a fault.",
    ]
    incomplete = period.days - len(days)
    if incomplete > 0:
        notes.append(
            f"{incomplete} day(s) of the period have unknown hours (meter gaps) and are left out."
        )

    capture = capture_price(store, hourly)
    return SolarAnalysis(
        plant=plant_summary(store, plant_id),
        period=period.info(),
        complete_days=int(len(days)),
        average_daily_yield=rounded(days.mean(), 3) if len(days) else None,
        capacity_factor=rounded(days.mean() / 24, 4) if len(days) else None,
        total_kwh_per_kwp=rounded(days.sum(), 2) if len(days) else None,
        best_day=to_day(days.idxmax(), days.max()) if len(days) else None,
        worst_day=to_day(days.idxmin(), days.min()) if len(days) else None,
        same_period_last_year_average=rounded(
            _same_window_last_year(days_all, period.start, period.end), 3
        ),
        days=[to_day(day, value) for day, value in days.items()],
        monthly=monthly(days_all),
        hourly_profile=[
            SolarHourPoint(hour=int(hour), average_kwh_per_kwp=rounded_required(value, 4))
            for hour, value in profile.dropna().items()
        ],
        capture=capture,
        notes=notes,
    )


def snapshot(store: DataStore, plant_id: str | None = None) -> SolarSnapshot | None:
    plant_id = plant_id or store.default_plant
    if plant_id is None:
        return None
    days = plant_daily(store, plant_id)
    if days.empty:
        return None
    last = days.index[-1]
    window_start = last - timedelta(days=29)

    plants_latest = []
    for other in store.analysed_plants:
        other_days = plant_daily(store, other)
        plants_latest.append(
            PlantLatest(
                plant_id=other,
                capacity_kw=store.plants[other].capacity_kw,
                date=other_days.index[-1] if len(other_days) else None,
                yield_kwh_per_kwp=rounded(other_days.iloc[-1], 3) if len(other_days) else None,
            )
        )

    recent = days[days.index >= window_start]
    return SolarSnapshot(
        plant=plant_summary(store, plant_id),
        latest_day=to_day(last, days.iloc[-1]),
        last_7_days_average=rounded(_window_mean(days, last - timedelta(days=6), last), 3),
        last_30_days_average=rounded(_window_mean(days, window_start, last), 3),
        same_30_days_last_year_average=rounded(_same_window_last_year(days, window_start, last), 3),
        days=[to_day(day, value) for day, value in recent.items()],
        plants_latest=plants_latest,
    )
