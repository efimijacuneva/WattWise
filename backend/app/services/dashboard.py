"""Everything the dashboard shows, in one response."""

from datetime import timedelta

import pandas as pd

from app.data.markets import get_market
from app.data.store import DataStore
from app.schemas.dashboard import Dashboard
from app.services import solar as solar_service
from app.services.anomalies import events_in_period
from app.services.periods import Period, slice_days
from app.services.prices import (
    day_averages,
    hourly_profile,
    latest_day,
    market_info,
    summarize,
    trend,
)

RECENT_DAYS = 30
TREND_DAYS = 90


def build_dashboard(store: DataStore, code: str) -> Dashboard:
    market = get_market(code)
    return store.memo(("dashboard", market.code), lambda: _build(store, market.code))


def _build(store: DataStore, code: str) -> Dashboard:
    prices = store.price_series(code)
    latest = latest_day(prices)

    first_day = prices.index[0].date()
    recent = Period(max(first_day, latest.date - timedelta(days=RECENT_DAYS - 1)), latest.date)
    recent_prices = slice_days(prices, recent)
    trend_period = Period(max(first_day, latest.date - timedelta(days=TREND_DAYS - 1)), latest.date)
    _, trend_points = trend(slice_days(prices, trend_period), trend_period)

    events = events_in_period(store, code, recent)
    return Dashboard(
        market=market_info(store, code),
        prices_end=(prices.index[-1] + pd.Timedelta(hours=1)).to_pydatetime(),
        latest_day=latest,
        markets_latest_day=day_averages(store, latest.date),
        recent_period=recent.info(),
        recent_summary=summarize(recent_prices, recent),
        recent_hourly_profile=hourly_profile(recent_prices),
        trend_period=trend_period.info(),
        trend=trend_points,
        recent_events=sorted(events, key=lambda e: e.start, reverse=True)[:3],
        recent_event_count=len(events),
        solar=solar_service.snapshot(store),
    )
