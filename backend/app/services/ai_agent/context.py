"""Facts for the AI assistant, computed by the deterministic services.

The assistant (LLM or fallback) may only use these facts. Each fact carries its basis
(measured / calculated / estimated) and the service that produced it, and the UI shows the
facts under every answer so the user can check them.
"""

from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

import pandas as pd

from app.core.errors import WattWiseError
from app.data.markets import MARKETS, get_market
from app.data.store import DataStore
from app.schemas.anomalies import AnomalyEvent
from app.schemas.common import Basis
from app.services import solar as solar_service
from app.services.ai_agent.intents import Intent
from app.services.anomalies import events_in_period
from app.services.forecasting import forecast_prices
from app.services.periods import Period, slice_days
from app.services.prices import (
    compare_markets,
    hourly_profile,
    latest_day,
    summarize,
    weekday_profile,
)

RECENT_DAYS = 30


@dataclass(frozen=True)
class Fact:
    label: str
    value: str
    basis: Basis
    source: str


@dataclass
class AssistantContext:
    market: str
    market_label: str
    # Availability per data source: prices and solar production end on different dates.
    coverage: dict[str, str] = field(default_factory=dict)
    topics: dict[Intent, list[Fact]] = field(default_factory=dict)
    numbers: dict[str, Any] = field(default_factory=dict)  # raw values used by the fallback
    limitations: list[str] = field(default_factory=list)

    def facts_for(self, intent: Intent) -> list[Fact]:
        if intent == Intent.OVERVIEW:
            selected = [
                *self.topics.get(Intent.LATEST, [])[:3],
                *self.topics.get(Intent.PATTERNS, [])[:3],
                *self.topics.get(Intent.FORECAST, [])[:2],
                *self.topics.get(Intent.ANOMALIES, [])[:1],
            ]
            return selected
        return self.topics.get(intent, [])


def eur(value: float) -> str:
    return f"{value:,.2f} EUR/MWh"


def pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value:+.1f}%"


def build_context(store: DataStore, market_code: str) -> AssistantContext:
    return store.memo(("assistant_context", market_code), lambda: _build(store, market_code))


def _build(store: DataStore, market_code: str) -> AssistantContext:
    market = get_market(market_code)
    prices = store.price_series(market.code)
    last_hour = prices.index[-1]
    price_coverage = _price_range(store, market.code)
    other_markets = [code for code in store.available_markets if code != market.code]
    ctx = AssistantContext(
        market=market.code,
        market_label=market.label,
        coverage={
            "day_ahead_prices": "; ".join(
                [price_coverage, *(_price_range(store, code) for code in other_markets)]
            )
        },
    )

    # --- latest day ---
    latest = latest_day(prices)
    ctx.numbers["latest"] = latest
    ctx.topics[Intent.LATEST] = [
        Fact(
            f"{market.label} average price on {latest.date} (latest day in the data)",
            eur(latest.average),
            "calculated",
            "prices.latest_day",
        ),
        Fact(
            f"Lowest hour on {latest.date}",
            f"{eur(latest.min.price)} at {latest.min.timestamp:%H:%M}",
            "measured",
            "prices.latest_day",
        ),
        Fact(
            f"Highest hour on {latest.date}",
            f"{eur(latest.max.price)} at {latest.max.timestamp:%H:%M}",
            "measured",
            "prices.latest_day",
        ),
        Fact(
            "Change vs the previous day",
            pct(latest.change_vs_previous_day_pct),
            "calculated",
            "prices.latest_day",
        ),
        Fact(
            "Change vs the average of the previous 7 days",
            pct(latest.change_vs_previous_7_days_pct),
            "calculated",
            "prices.latest_day",
        ),
    ]

    # --- recent patterns (last 30 days of data) ---
    period = Period(latest.date - timedelta(days=RECENT_DAYS - 1), latest.date)
    recent = slice_days(prices, period)
    summary = summarize(recent, period)
    profile = hourly_profile(recent)
    by_hour = sorted(profile, key=lambda p: p.average)
    weekdays = weekday_profile(recent)
    weekday_avg = [w.average for w in weekdays if w.weekday < 5]
    weekend_avg = [w.average for w in weekdays if w.weekday >= 5]
    ctx.numbers.update(summary=summary, period=period, profile=by_hour)
    span = f"{period.start} to {period.end}"
    patterns = [
        Fact(f"Average price, {span}", eur(summary.average), "calculated", "prices.summary"),
        Fact(
            f"Cheapest hours of the day on average, {span}",
            ", ".join(f"{p.hour:02d}:00 ({eur(p.average)})" for p in by_hour[:3]),
            "calculated",
            "prices.hourly_profile",
        ),
        Fact(
            f"Most expensive hours of the day on average, {span}",
            ", ".join(f"{p.hour:02d}:00 ({eur(p.average)})" for p in by_hour[::-1][:3]),
            "calculated",
            "prices.hourly_profile",
        ),
        Fact(
            "Highest single hour in that period",
            f"{eur(summary.max.price)} on {summary.max.timestamp:%Y-%m-%d %H:%M}",
            "measured",
            "prices.summary",
        ),
        Fact(
            "Lowest single hour in that period",
            f"{eur(summary.min.price)} on {summary.min.timestamp:%Y-%m-%d %H:%M}",
            "measured",
            "prices.summary",
        ),
        Fact(
            "Hours with negative prices in that period",
            str(summary.negative_hours),
            "calculated",
            "prices.summary",
        ),
    ]
    if weekday_avg and weekend_avg:
        patterns.append(
            Fact(
                "Average on weekdays vs weekends",
                f"{eur(sum(weekday_avg) / len(weekday_avg))} vs "
                f"{eur(sum(weekend_avg) / len(weekend_avg))}",
                "calculated",
                "prices.weekday_profile",
            )
        )
    if summary.peak_average is not None and summary.offpeak_average is not None:
        patterns.append(
            Fact(
                "Peak (Mon–Fri 08–20) vs off-peak average",
                f"{eur(summary.peak_average)} vs {eur(summary.offpeak_average)}",
                "calculated",
                "prices.summary",
            )
        )
    ctx.topics[Intent.PATTERNS] = patterns

    # --- comparison with the other markets over the same 30 days ---
    comparison_facts: list[Fact] = []
    try:
        comparison = compare_markets(store, [market.code, *other_markets], market.code, period)
        ctx.numbers["comparison"] = comparison
        for stat in comparison.stats:
            if stat.code == market.code:
                # The differences below are relative to this average (the common hours only),
                # not to the market's average over all hours of the period.
                comparison_facts.insert(
                    0,
                    Fact(
                        f"{stat.label} average, {span}, over the {comparison.common_hours} hours "
                        "common to all markets (the reference for the differences)",
                        eur(stat.average),
                        "calculated",
                        "prices.compare",
                    ),
                )
                continue
            share = (
                f"; cheaper than {market.code} in {stat.share_hours_below_reference:.0%} of hours"
                if stat.share_hours_below_reference is not None
                else ""
            )
            comparison_facts.append(
                Fact(
                    f"{stat.label} average, {span} (common hours)",
                    f"{eur(stat.average)} ({stat.difference_vs_reference:+.2f} EUR/MWh vs "
                    f"{market.code}{share})",
                    "calculated",
                    "prices.compare",
                )
            )
        corr = [c for c in comparison.correlations if market.code in (c.a, c.b)]
        if corr:
            comparison_facts.append(
                Fact(
                    f"Correlation of hourly prices with {market.code}",
                    ", ".join(
                        f"{c.b if c.a == market.code else c.a} {c.r:.2f}"
                        for c in sorted(corr, key=lambda c: -c.r)
                    ),
                    "calculated",
                    "prices.compare",
                )
            )
    except WattWiseError:
        pass
    ctx.topics[Intent.COMPARISON] = comparison_facts

    # --- unusual events ---
    events = events_in_period(store, market.code, period)
    ctx.numbers["events"] = events
    anomaly_facts = [
        Fact(
            f"Unusual price events for {market.code}, {span}",
            str(len(events)),
            "calculated",
            "anomalies.detect",
        )
    ]
    for event in _top_events(events, 3):
        anomaly_facts.append(
            Fact(
                f"Event {event.start:%Y-%m-%d %H:%M}–{event.end:%H:%M} ({event.direction}, "
                f"{event.severity}, {event.scope})",
                f"peak {eur(event.peak_price)} vs usual {eur(event.expected_price)} "
                f"(z = {event.z_score:+.1f})",
                "calculated",
                "anomalies.detect",
            )
        )
    ctx.topics[Intent.ANOMALIES] = anomaly_facts

    # --- forecast after the end of the data ---
    try:
        forecast = forecast_prices(store, market.code)
        ctx.numbers["forecast"] = forecast
        daily: dict[str, list[float]] = {}
        for point in forecast.points:
            daily.setdefault(f"{point.timestamp:%Y-%m-%d}", []).append(point.forecast)
        forecast_facts = [
            Fact(
                f"Forecast daily average, {day}",
                eur(sum(values) / len(values)),
                "estimated",
                "forecasting.blended_profile",
            )
            for day, values in daily.items()
        ]
        if forecast.accuracy:
            forecast_facts.insert(
                0,
                Fact(
                    f"Backtest error of the forecast model ({forecast.accuracy.folds} past weeks)",
                    f"MAE {eur(forecast.accuracy.mae)} vs {eur(forecast.accuracy.naive_mae)} for "
                    "'same hour last week'",
                    "calculated",
                    "forecasting.backtest",
                ),
            )
        ctx.topics[Intent.FORECAST] = forecast_facts
    except WattWiseError:
        ctx.topics[Intent.FORECAST] = []

    # --- solar ---
    snapshot = solar_service.snapshot(store)
    solar_facts: list[Fact] = []
    if snapshot is not None:
        ctx.numbers["solar"] = snapshot
        plant = snapshot.plant
        solar_facts.append(
            Fact(
                f"{plant.plant_id} configured inverter capacity",
                f"{plant.capacity_kw:,.0f} kW (inverter count × inverter rating; yields are kWh "
                "per kW of this capacity, kWh/kW; the DC panel rating is not published)",
                "measured",
                "solar.snapshot",
            )
        )
        if snapshot.latest_day:
            ctx.coverage["solar_production"] = (
                f"{plant.plant_id}: {plant.first_hour:%Y-%m-%d} to {snapshot.latest_day.date} "
                "(last complete local day); the latest complete day of the other plants is "
                "given with their facts"
            )
            solar_facts.append(
                Fact(
                    f"{plant.plant_id} daily yield on {snapshot.latest_day.date} (latest complete "
                    "day; calculated from measured hourly production)",
                    f"{snapshot.latest_day.yield_kwh_per_kwp:.2f} kWh/kW",
                    "calculated",
                    "solar.snapshot",
                )
            )
        if snapshot.last_30_days_average is not None:
            solar_facts.append(
                Fact(
                    f"{plant.plant_id} average daily yield, last 30 days of its data (complete "
                    "days; calculated from measured hourly production)",
                    f"{snapshot.last_30_days_average:.2f} kWh/kW",
                    "calculated",
                    "solar.snapshot",
                )
            )
        if snapshot.same_30_days_last_year_average is not None:
            solar_facts.append(
                Fact(
                    "Same 30 days one year earlier",
                    f"{snapshot.same_30_days_last_year_average:.2f} kWh/kW",
                    "calculated",
                    "solar.snapshot",
                )
            )
        for other in snapshot.plants_latest:
            if other.plant_id != plant.plant_id and other.yield_kwh_per_kwp is not None:
                solar_facts.append(
                    Fact(
                        f"{other.plant_id} ({other.capacity_kw:,.0f} kW configured inverter "
                        f"capacity) daily yield on {other.date} (its latest complete day; "
                        "calculated from measured hourly production)",
                        f"{other.yield_kwh_per_kwp:.2f} kWh/kW",
                        "calculated",
                        "solar.snapshot",
                    )
                )
        capture = _recent_capture(store, plant.plant_id, period)
        if capture is not None:
            ctx.numbers["capture"] = capture
            solar_facts.append(
                Fact(
                    f"Solar capture price for {plant.plant_id} at MEMO prices, "
                    f"{capture.first_day} to {capture.last_day} ({capture.days} days with "
                    "complete production and prices)",
                    f"{eur(capture.capture_price)} vs {eur(capture.baseload_average)} average "
                    f"price (capture rate {capture.capture_rate:.0%})",
                    "estimated",
                    "solar.capture_price",
                )
            )
    ctx.topics[Intent.SOLAR] = solar_facts

    # --- data ---
    ctx.topics[Intent.DATA] = [
        Fact(
            "Day-ahead prices",
            "Ember (CC BY 4.0), from the ENTSO-E Transparency Platform, via the FINKI Energy "
            f"Time Series; {', '.join(store.available_markets)}; hourly; EUR/MWh",
            "measured",
            "sources",
        ),
        Fact(f"{market.code} price coverage", price_coverage, "measured", "sources"),
        Fact(
            "Solar production",
            "SolarMagix PV plant database export (Magix.AI, plant names masked), distributed by "
            f"the FINKI Energy Time Series; {len(store.analysed_plants)} plants analysed; hourly "
            "kWh per kW of configured inverter capacity. Related publication: Daskalov et al. "
            "(2026), Data in Brief; FINKI describes this export as newer and separate from the "
            "article's data files, which are not used",
            "measured",
            "sources",
        ),
        Fact(
            "Solar production coverage",
            ctx.coverage.get("solar_production", "no analysed plant"),
            "measured",
            "sources",
        ),
        Fact(
            "Calculations",
            "All statistics, unusual-event detection and forecasts are computed by the backend "
            "(pandas); the language model only phrases answers from these facts",
            "calculated",
            "sources",
        ),
    ]

    solar_end = (
        f" and solar production on {snapshot.latest_day.date} (latest complete day)"
        if snapshot is not None and snapshot.latest_day is not None
        else ""
    )
    ctx.limitations.append(
        f"Historical data: day-ahead prices end on {last_hour:%Y-%m-%d} (hour starting "
        f"{last_hour:%H:%M}){solar_end}; this is not live market data."
    )
    return ctx


def _price_range(store: DataStore, market_code: str) -> str:
    cov = store.market_coverage(market_code)
    return (
        f"{MARKETS[market_code].label}: {cov.first:%Y-%m-%d} to {cov.last:%Y-%m-%d} "
        f"(the last hour starts at {cov.last:%H:%M} local time)"
    )


def _top_events(events: list[AnomalyEvent], n: int) -> list[AnomalyEvent]:
    return sorted(events, key=lambda e: abs(e.z_score), reverse=True)[:n]


def _recent_capture(store: DataStore, plant_id: str, period: Period):
    hourly = store.solar_series(plant_id)
    dates = pd.Index(hourly.index.date)
    window = hourly[(dates >= period.start) & (dates <= period.end)]
    if window.dropna().empty:
        return None
    return solar_service.capture_price(store, window)


def context_payload(ctx: AssistantContext) -> dict[str, Any]:
    """Compact JSON for the LLM: every fact as label/value/basis, grouped by topic, and the
    coverage of each data source."""
    return {
        "market": ctx.market_label,
        "data_coverage": ctx.coverage,
        "markets_available": {code: MARKETS[code].label for code in MARKETS},
        "facts": {
            intent.value: [{"label": f.label, "value": f.value, "basis": f.basis} for f in facts]
            for intent, facts in ctx.topics.items()
            if facts
        },
        "limitations": ctx.limitations,
    }
