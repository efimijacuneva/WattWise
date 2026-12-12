"""Day-ahead price analytics. Every number shown in the app is computed here, never by the LLM.

Inputs are hourly price series with a tz-aware Europe/Skopje index and no missing values
(missing hours are simply absent). Days, hours and weekdays are local calendar units, so a
daylight-saving day has 23 or 25 hours.
"""

from datetime import date, timedelta

import numpy as np
import pandas as pd

from app.core.errors import InsufficientDataError, InvalidRequestError
from app.data.markets import MARKETS, PRICE_UNIT, get_market
from app.data.store import DataStore
from app.schemas.common import MarketInfo, PriceAt
from app.schemas.prices import (
    ComparisonProfilePoint,
    ComparisonTrendPoint,
    Correlation,
    DayExtreme,
    HourlyProfilePoint,
    LatestDay,
    MarketComparison,
    MarketDayAverage,
    MarketStats,
    PriceAnalysis,
    PriceSummary,
    TrendPoint,
    WeekdayProfilePoint,
)
from app.services.periods import Period, slice_days
from app.utils.numbers import rounded, rounded_required

WEEKDAY_NAMES = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
# Above this many days the trend is shown per month instead of per day.
MAX_DAILY_TREND_DAYS = 400
# A day needs at least this many priced hours to appear in day rankings.
MIN_HOURS_FOR_DAY = 20
TOP_N = 5


def market_info(store: DataStore, code: str) -> MarketInfo:
    market = get_market(code)
    coverage = store.market_coverage(market.code)
    return MarketInfo(
        code=market.code,
        country=market.country,
        exchange=market.exchange,
        label=market.label,
        unit=PRICE_UNIT,
        first_hour=coverage.first.to_pydatetime(),
        last_hour=coverage.last.to_pydatetime(),
        hours_with_price=coverage.hours_with_value,
        missing_hours=coverage.missing_hours,
    )


def price_at(timestamp: pd.Timestamp, price: float) -> PriceAt:
    return PriceAt(timestamp=timestamp.to_pydatetime(), price=rounded_required(price, 2))


def expected_hours(period: Period, tz: str) -> int:
    start = pd.Timestamp(period.start, tz=tz)
    end = pd.Timestamp(period.end + timedelta(days=1), tz=tz)
    return int((end - start) / pd.Timedelta(hours=1))


def summarize(prices: pd.Series, period: Period) -> PriceSummary:
    local = prices.index
    is_peak = (local.dayofweek < 5) & (local.hour >= 8) & (local.hour < 20)
    peak = prices[is_peak]
    offpeak = prices[~is_peak]
    total_hours = expected_hours(period, str(local.tz))
    return PriceSummary(
        hours=int(prices.size),
        missing_hours=max(0, total_hours - int(prices.size)),
        average=rounded_required(prices.mean(), 2),
        median=rounded_required(prices.median(), 2),
        std=rounded_required(prices.std(ddof=0), 2),
        p10=rounded_required(prices.quantile(0.10), 2),
        p90=rounded_required(prices.quantile(0.90), 2),
        min=price_at(prices.idxmin(), prices.min()),
        max=price_at(prices.idxmax(), prices.max()),
        peak_average=rounded(peak.mean(), 2) if not peak.empty else None,
        offpeak_average=rounded(offpeak.mean(), 2) if not offpeak.empty else None,
        negative_hours=int((prices < 0).sum()),
        zero_hours=int((prices == 0).sum()),
    )


def daily_stats(prices: pd.Series) -> pd.DataFrame:
    """Per local day: mean, min, max and number of priced hours."""
    dates = pd.Index(prices.index.date, name="date")
    return prices.groupby(dates).agg(["mean", "min", "max", "count"])


def trend(prices: pd.Series, period: Period) -> tuple[str, list[TrendPoint]]:
    resolution = "day" if period.days <= MAX_DAILY_TREND_DAYS else "month"
    if resolution == "day":
        keys = pd.Index(prices.index.date)
    else:
        keys = pd.Index([date(ts.year, ts.month, 1) for ts in prices.index])
    grouped = prices.groupby(keys).agg(["mean", "min", "max", "count"])
    points = [
        TrendPoint(
            period_start=key,
            average=rounded_required(row["mean"], 2),
            min=rounded_required(row["min"], 2),
            max=rounded_required(row["max"], 2),
            hours=int(row["count"]),
        )
        for key, row in grouped.iterrows()
    ]
    return resolution, points


def hourly_profile(prices: pd.Series) -> list[HourlyProfilePoint]:
    hours = prices.index.hour
    weekend = prices.index.dayofweek >= 5
    stats = prices.groupby(hours).agg(
        average="mean", p10=lambda x: x.quantile(0.1), p90=lambda x: x.quantile(0.9)
    )
    weekday_avg = prices[~weekend].groupby(hours[~weekend]).mean()
    weekend_avg = prices[weekend].groupby(hours[weekend]).mean()
    return [
        HourlyProfilePoint(
            hour=int(hour),
            average=rounded_required(row["average"], 2),
            p10=rounded_required(row["p10"], 2),
            p90=rounded_required(row["p90"], 2),
            weekday_average=rounded(weekday_avg.get(hour, np.nan), 2),
            weekend_average=rounded(weekend_avg.get(hour, np.nan), 2),
        )
        for hour, row in stats.iterrows()
    ]


def weekday_profile(prices: pd.Series) -> list[WeekdayProfilePoint]:
    grouped = prices.groupby(prices.index.dayofweek).agg(["mean", "count"])
    return [
        WeekdayProfilePoint(
            weekday=int(day),
            name=WEEKDAY_NAMES[int(day)],
            average=rounded_required(row["mean"], 2),
            hours=int(row["count"]),
        )
        for day, row in grouped.iterrows()
    ]


def ranked_days(prices: pd.Series, n: int = TOP_N) -> tuple[list[DayExtreme], list[DayExtreme]]:
    days = daily_stats(prices)
    days = days[days["count"] >= MIN_HOURS_FOR_DAY]

    def to_model(frame: pd.DataFrame) -> list[DayExtreme]:
        return [
            DayExtreme(
                date=day,
                average=rounded_required(row["mean"], 2),
                min=rounded_required(row["min"], 2),
                max=rounded_required(row["max"], 2),
            )
            for day, row in frame.iterrows()
        ]

    return (
        to_model(days.sort_values("mean", ascending=False).head(n)),
        to_model(days.sort_values("mean", ascending=True).head(n)),
    )


def analyse_market(store: DataStore, code: str, period: Period) -> PriceAnalysis:
    market = get_market(code)
    prices = slice_days(store.price_series(market.code), period)
    summary = summarize(prices, period)
    resolution, points = trend(prices, period)
    expensive_days, cheap_days = ranked_days(prices)

    notes = [
        f"Day-ahead prices of the {market.label} bidding zone in {PRICE_UNIT}, from Ember's copy "
        "of the ENTSO-E Transparency Platform (FINKI Energy Time Series). Historical data, not "
        "live prices.",
        "Days and hours are local time in North Macedonia (Europe/Skopje).",
    ]
    if summary.missing_hours:
        notes.append(
            f"{summary.missing_hours} hour(s) in this period have no published price; they are "
            "left out of every statistic (never treated as 0)."
        )
    if summary.negative_hours:
        notes.append(
            f"Prices were negative in {summary.negative_hours} hour(s): typical of sunny middays "
            "with a lot of solar generation in coupled markets."
        )
    if resolution == "month":
        notes.append("The period is long, so the trend shows monthly averages.")

    return PriceAnalysis(
        market=market_info(store, market.code),
        period=period.info(),
        summary=summary,
        trend_resolution=resolution,  # type: ignore[arg-type]
        trend=points,
        hourly_profile=hourly_profile(prices),
        weekday_profile=weekday_profile(prices),
        most_expensive_hours=[price_at(ts, value) for ts, value in prices.nlargest(TOP_N).items()],
        cheapest_hours=[price_at(ts, value) for ts, value in prices.nsmallest(TOP_N).items()],
        most_expensive_days=expensive_days,
        cheapest_days=cheap_days,
        notes=notes,
    )


def compare_markets(
    store: DataStore, codes: list[str], reference: str, period: Period
) -> MarketComparison:
    markets = [get_market(code) for code in dict.fromkeys(code.upper() for code in codes)]
    if len(markets) < 2:
        raise InvalidRequestError("Select at least two markets to compare.")
    ref = get_market(reference)
    if ref.code not in {m.code for m in markets}:
        markets.insert(0, ref)

    frame = pd.DataFrame({m.code: store.prices[m.code] for m in markets})
    frame = frame[_in_period(frame.index, period)]
    common = frame.dropna()
    if len(common) < 24:
        raise InsufficientDataError(
            "The selected markets share fewer than 24 hours with a price in this period. "
            "Choose a later period (North Macedonia's MEMO prices start on 2023-05-11)."
        )

    stats: list[MarketStats] = []
    for market in markets:
        series = common[market.code]
        diff = series - common[ref.code]
        is_ref = market.code == ref.code
        stats.append(
            MarketStats(
                code=market.code,
                label=market.label,
                average=rounded_required(series.mean(), 2),
                min=rounded_required(series.min(), 2),
                max=rounded_required(series.max(), 2),
                std=rounded_required(series.std(ddof=0), 2),
                negative_hours=int((series < 0).sum()),
                difference_vs_reference=None if is_ref else rounded(diff.mean(), 2),
                share_hours_below_reference=None if is_ref else rounded((diff < 0).mean(), 4),
            )
        )

    corr = common.corr()
    correlations = [
        Correlation(a=a.code, b=b.code, r=rounded_required(corr.loc[a.code, b.code], 3))
        for i, a in enumerate(markets)
        for b in markets[i + 1 :]
    ]

    resolution = "day" if period.days <= MAX_DAILY_TREND_DAYS else "month"
    if resolution == "day":
        keys = pd.Index(common.index.date)
    else:
        keys = pd.Index([date(ts.year, ts.month, 1) for ts in common.index])
    grouped = common.groupby(keys).mean()
    trend_points = [
        ComparisonTrendPoint(
            period_start=key, values={code: rounded(row[code], 2) for code in common.columns}
        )
        for key, row in grouped.iterrows()
    ]
    by_hour = common.groupby(common.index.hour).mean()
    profile = [
        ComparisonProfilePoint(
            hour=int(hour), values={code: rounded(row[code], 2) for code in common.columns}
        )
        for hour, row in by_hour.iterrows()
    ]

    dropped = int(len(frame) - len(common))
    notes = [
        "All markets are compared on the same hours (UTC instants), so every statistic covers "
        "identical delivery periods. All prices are day-ahead prices in EUR/MWh; no currency or "
        "unit conversion is needed.",
        "Correlation is Pearson's r of hourly prices. Prices moving together does not mean the "
        "markets are coupled; North Macedonia and Serbia are not part of European market coupling.",
    ]
    if dropped:
        notes.append(
            f"{dropped} hour(s) of the period are left out because at least one market had no "
            "price."
        )

    return MarketComparison(
        markets=[market_info(store, m.code) for m in markets],
        reference=ref.code,
        period=period.info(),
        common_hours=int(len(common)),
        stats=stats,
        correlations=correlations,
        trend_resolution=resolution,  # type: ignore[arg-type]
        trend=trend_points,
        hourly_profile=profile,
        notes=notes,
    )


def latest_day(prices: pd.Series) -> LatestDay:
    """The last local day with at least ``MIN_HOURS_FOR_DAY`` priced hours."""
    days = daily_stats(prices)
    full_days = days[days["count"] >= MIN_HOURS_FOR_DAY]
    day = full_days.index[-1]
    dates = np.array(prices.index.date)
    hourly = prices[dates == day]

    previous = full_days[full_days.index < day]
    prev_avg = float(previous["mean"].iloc[-1]) if not previous.empty else None
    if not previous.empty and previous.index[-1] != day - timedelta(days=1):
        prev_avg = None  # the day before is missing: no like-for-like comparison
    window = previous[previous.index >= day - timedelta(days=7)]
    week_avg = float(np.average(window["mean"], weights=window["count"])) if len(window) else None
    day_avg = float(hourly.mean())

    def change(reference: float | None) -> float | None:
        if reference is None or abs(reference) < 1e-9:
            return None
        return rounded((day_avg - reference) / abs(reference) * 100, 1)

    return LatestDay(
        date=day,
        hours=int(hourly.size),
        average=rounded_required(day_avg, 2),
        min=price_at(hourly.idxmin(), hourly.min()),
        max=price_at(hourly.idxmax(), hourly.max()),
        previous_day_average=rounded(prev_avg, 2) if prev_avg is not None else None,
        change_vs_previous_day_pct=change(prev_avg),
        previous_7_days_average=rounded(week_avg, 2) if week_avg is not None else None,
        change_vs_previous_7_days_pct=change(week_avg),
        hourly=[price_at(ts, value) for ts, value in hourly.items()],
    )


def day_averages(store: DataStore, day: date) -> list[MarketDayAverage]:
    result = []
    for code in store.available_markets:
        series = store.prices[code]
        values = series[np.array(series.index.date) == day].dropna()
        average = rounded(values.mean(), 2) if len(values) >= MIN_HOURS_FOR_DAY else None
        result.append(MarketDayAverage(code=code, label=MARKETS[code].label, average=average))
    return result


def _in_period(index: pd.DatetimeIndex, period: Period) -> np.ndarray:
    dates = np.array(index.date)
    return (dates >= period.start) & (dates <= period.end)
