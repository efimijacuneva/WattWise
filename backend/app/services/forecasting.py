"""Day-ahead price forecast: a transparent seasonal-profile model with an honest backtest.

Model ("blended seasonal profile"), fitted on the hours before the forecast origin:

* A: the median price of each weekday × hour over the last 4 weeks, shifted by the average
  difference between the last 7 days and that profile (follows the recent price level; an
  additive shift works with zero and negative prices).
* B: the median price of each hour of the day over the last 7 days (the most recent daily shape).
* Forecast = (A + B) / 2.

It was chosen over the alternatives tested on 26 past weeks of MEMO, HUPX and SEEPEX prices
because it beat the seasonal-naive benchmark ("same hour last week") in all three markets.

Accuracy: a rolling-origin backtest re-runs the model on each of the ``BACKTEST_FOLDS`` weeks
before the origin, using only the data available at that time. The 80 % range comes from the
backtest errors (10th and 90th percentile, per day ahead), so it is empirical, not a guarantee.
"""

from datetime import date, timedelta

import numpy as np
import pandas as pd

from app.core.config import MARKET_TIMEZONE
from app.core.errors import InsufficientDataError, InvalidRequestError
from app.data.markets import get_market
from app.data.store import DataStore
from app.schemas.forecast import (
    ForecastAccuracy,
    ForecastActualCheck,
    ForecastPoint,
    HistoryPoint,
    PriceForecast,
)
from app.services.prices import market_info
from app.utils.numbers import rounded, rounded_required

PROFILE_WEEKS = 4
LEVEL_DAYS = 7
SHAPE_DAYS = 7
MIN_TRAINING_DAYS = 28
MAX_HORIZON_DAYS = 7
BACKTEST_FOLDS = 8
INTERVAL_QUANTILES = (0.10, 0.90)
MIN_RESIDUALS_PER_DAY = 100
HISTORY_DAYS = 14
MODEL_NAME = "Blended seasonal profile"


def predict(train: pd.Series, index: pd.DatetimeIndex) -> np.ndarray:
    """Forecast ``index`` (local hours) from ``train`` (local hours before the origin)."""
    last = train.index[-1]
    recent = train[train.index > last - pd.Timedelta(weeks=PROFILE_WEEKS)]
    profile = recent.groupby([recent.index.dayofweek, recent.index.hour]).median()
    by_hour = recent.groupby(recent.index.hour).median()

    def profile_at(idx: pd.DatetimeIndex) -> np.ndarray:
        slots = pd.MultiIndex.from_arrays([idx.dayofweek, idx.hour])
        values = profile.reindex(slots).to_numpy(dtype=float)
        fallback = by_hour.reindex(idx.hour).to_numpy(dtype=float)
        values = np.where(np.isnan(values), fallback, values)
        return np.where(np.isnan(values), float(recent.median()), values)

    level_window = train[train.index > last - pd.Timedelta(days=LEVEL_DAYS)]
    shift = float(np.nanmean(level_window.to_numpy() - profile_at(level_window.index)))
    part_a = profile_at(index) + shift

    shape_window = train[train.index > last - pd.Timedelta(days=SHAPE_DAYS)]
    shape = shape_window.groupby(shape_window.index.hour).median()
    part_b = shape.reindex(index.hour).to_numpy(dtype=float)
    part_b = np.where(np.isnan(part_b), part_a, part_b)
    return (part_a + part_b) / 2


def _origin(day: date) -> pd.Timestamp:
    return pd.Timestamp(day, tz=MARKET_TIMEZONE)


def _horizon_index(origin: pd.Timestamp, days: int) -> pd.DatetimeIndex:
    # Build in UTC so daylight-saving days get their real 23 or 25 hours.
    end = _origin((origin + pd.Timedelta(days=days, hours=12)).date())
    return pd.date_range(
        origin.tz_convert("UTC"), end.tz_convert("UTC"), freq="h", inclusive="left"
    ).tz_convert(MARKET_TIMEZONE)


def _day_ahead(index: pd.DatetimeIndex, origin: pd.Timestamp) -> np.ndarray:
    """1 for the first forecast day, 2 for the second, … (local days)."""
    return np.array([(ts.date() - origin.date()).days + 1 for ts in index])


def _backtest(prices: pd.Series, origin: pd.Timestamp, days: int):
    errors: list[np.ndarray] = []
    naive_errors: list[np.ndarray] = []
    day_ahead: list[np.ndarray] = []
    folds = 0
    for fold in range(1, BACKTEST_FOLDS + 1):
        fold_origin = _origin((origin - pd.Timedelta(weeks=fold)).date())
        train = prices[prices.index < fold_origin]
        if train.empty or train.index[-1] - train.index[0] < pd.Timedelta(days=MIN_TRAINING_DAYS):
            break
        index = _horizon_index(fold_origin, days)
        actual = prices.reindex(index)
        valid = actual.notna().to_numpy()
        if valid.sum() < 24:
            continue
        forecast = predict(train, index)
        naive = prices.reindex(index - pd.Timedelta(weeks=1)).to_numpy()
        both = valid & ~np.isnan(naive)
        errors.append((actual.to_numpy() - forecast)[both])
        naive_errors.append((actual.to_numpy() - naive)[both])
        day_ahead.append(_day_ahead(index, fold_origin)[both])
        folds += 1
    if folds == 0:
        return None
    return folds, np.concatenate(errors), np.concatenate(naive_errors), np.concatenate(day_ahead)


def forecast_prices(
    store: DataStore, code: str, as_of: date | None = None, horizon_days: int = MAX_HORIZON_DAYS
) -> PriceForecast:
    if not 1 <= horizon_days <= MAX_HORIZON_DAYS:
        raise InvalidRequestError(f"horizon_days must be between 1 and {MAX_HORIZON_DAYS}.")
    market = get_market(code)
    key = ("forecast", market.code, as_of, horizon_days)
    return store.memo(key, lambda: _forecast(store, market.code, as_of, horizon_days))


def _forecast(store: DataStore, code: str, as_of: date | None, horizon_days: int) -> PriceForecast:
    prices = store.price_series(code)
    data_end = prices.index[-1]
    after_data = data_end + pd.Timedelta(hours=1)
    # The first whole local day without prices (a partly published last day is used for fitting).
    first_day_after_data = after_data.date()
    if after_data != after_data.normalize():
        first_day_after_data += timedelta(days=1)
    start_day = as_of or first_day_after_data
    if start_day > first_day_after_data:
        raise InvalidRequestError(
            f"The forecast can start at the latest on {first_day_after_data}, the day after the "
            "data ends."
        )
    origin = _origin(start_day)
    train = prices[prices.index < origin]
    if train.empty or train.index[-1] - train.index[0] < pd.Timedelta(days=MIN_TRAINING_DAYS):
        raise InsufficientDataError(
            f"The forecast needs at least {MIN_TRAINING_DAYS} days of prices before {start_day}."
        )

    index = _horizon_index(origin, horizon_days)
    values = predict(train, index)
    backtest = _backtest(prices, origin, horizon_days)

    lower = upper = None
    accuracy = None
    interval_level = None
    if backtest is not None:
        folds, errors, naive_errors, day_ahead = backtest
        mae = float(np.mean(np.abs(errors)))
        naive_mae = float(np.mean(np.abs(naive_errors)))
        by_day = [
            rounded_required(float(np.mean(np.abs(errors[day_ahead == d]))), 2)
            for d in range(1, horizon_days + 1)
            if np.any(day_ahead == d)
        ]
        accuracy = ForecastAccuracy(
            folds=folds,
            evaluated_hours=int(errors.size),
            mae=rounded_required(mae, 2),
            rmse=rounded_required(float(np.sqrt(np.mean(errors**2))), 2),
            naive_mae=rounded_required(naive_mae, 2),
            skill_vs_naive=rounded_required(1 - mae / naive_mae, 3) if naive_mae else 0.0,
            mae_by_day_ahead=by_day,
        )
        target_days = _day_ahead(index, origin)
        lower = np.full(len(index), np.nan)
        upper = np.full(len(index), np.nan)
        for d in np.unique(target_days):
            residuals = errors[day_ahead == d]
            if residuals.size < MIN_RESIDUALS_PER_DAY:
                residuals = errors  # pool all days when one day has too few errors
            low_q, high_q = np.quantile(residuals, INTERVAL_QUANTILES)
            lower[target_days == d] = values[target_days == d] + low_q
            upper[target_days == d] = values[target_days == d] + high_q
        interval_level = round(INTERVAL_QUANTILES[1] - INTERVAL_QUANTILES[0], 2)

    actual = prices.reindex(index)
    is_backtest = bool(actual.notna().any())
    actual_check = None
    if is_backtest:
        observed = actual.to_numpy()
        valid = ~np.isnan(observed)
        naive = prices.reindex(index - pd.Timedelta(weeks=1)).to_numpy()
        naive_valid = valid & ~np.isnan(naive)
        naive_mae = (
            float(np.mean(np.abs(observed[naive_valid] - naive[naive_valid])))
            if naive_valid.any()
            else None
        )
        actual_check = ForecastActualCheck(
            hours=int(valid.sum()),
            mae=rounded_required(float(np.mean(np.abs(observed[valid] - values[valid]))), 2),
            naive_mae=rounded(naive_mae, 2) if naive_mae is not None else None,
        )

    history = train[train.index >= origin - pd.Timedelta(days=HISTORY_DAYS)]
    points = [
        ForecastPoint(
            timestamp=ts.to_pydatetime(),
            forecast=rounded_required(values[i], 2),
            lower=rounded(lower[i], 2) if lower is not None else None,
            upper=rounded(upper[i], 2) if upper is not None else None,
            actual=rounded(actual.iloc[i], 2),
        )
        for i, ts in enumerate(index)
    ]

    return PriceForecast(
        market=market_info(store, code),
        issued_at=(train.index[-1] + pd.Timedelta(hours=1)).to_pydatetime(),
        as_of=start_day,
        horizon_hours=len(index),
        is_backtest=is_backtest,
        model=MODEL_NAME,
        method=(
            f"Average of (a) the median price of each weekday and hour over the last "
            f"{PROFILE_WEEKS} weeks, shifted to the level of the last {LEVEL_DAYS} days, and (b) "
            f"the median price of each hour over the last {SHAPE_DAYS} days. Fitted only on prices "
            "published before the first forecast day."
        ),
        interval_level=interval_level,
        history=[
            HistoryPoint(timestamp=ts.to_pydatetime(), price=rounded_required(v, 2))
            for ts, v in history.items()
        ],
        points=points,
        accuracy=accuracy,
        actual_check=actual_check,
        limitations=_limitations(accuracy, interval_level, start_day, data_end),
    )


def _limitations(
    accuracy: ForecastAccuracy | None,
    interval_level: float | None,
    start_day: date,
    data_end: pd.Timestamp,
) -> list[str]:
    notes = [
        "The model only knows past prices. It does not see weather, demand, fuel or carbon "
        "prices, hydro levels, outages or holidays, so sudden price spikes and drops are not "
        "anticipated.",
        f"The horizon is at most {MAX_HORIZON_DAYS} days: beyond that a repeating weekly pattern "
        "carries no useful information.",
    ]
    if accuracy is not None:
        verdict = "better" if accuracy.skill_vs_naive > 0 else "not better"
        notes.append(
            f"In the backtest over {accuracy.folds} past weeks the average error was "
            f"{accuracy.mae:.1f} EUR/MWh, {verdict} than repeating last week's prices "
            f"({accuracy.naive_mae:.1f} EUR/MWh)."
        )
    if interval_level is not None:
        notes.append(
            f"The shaded {interval_level:.0%} range is empirical: it comes from past forecast "
            "errors and assumes future errors look like recent ones. Real prices can leave it."
        )
    else:
        notes.append("There is not enough history for a backtest, so no range is shown.")
    if start_day > data_end.date():
        notes.append(
            f"The last price in the dataset is for {data_end:%Y-%m-%d %H:%M}–"
            f"{data_end + timedelta(hours=1):%H:%M} local time, so this forecast covers the days "
            "right after it. Those prices are already published in reality but are not in this "
            "dataset: this is not a live forecast."
        )
    return notes
