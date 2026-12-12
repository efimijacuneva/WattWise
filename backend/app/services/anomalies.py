"""Unusual day-ahead price patterns: seasonal baseline + rolling z-score, grouped into events.

* Usual price ("baseline") of an hour = MEDIAN price at the same local weekday and wall-clock
  hour in the previous 4 weeks (at least 2 of them). The median keeps one extreme week from
  distorting the baseline; wall-clock lags stay correct across daylight-saving changes.
* Typical variation = rolling standard deviation of (price − baseline) over the previous 14
  days, with a floor so that very calm periods do not produce absurd scores.
* An hour is unusual when it is at least ``Z_THRESHOLD`` typical variations away from the
  baseline AND the difference is practically relevant (≥ 30 EUR/MWh and ≥ 30 % of the baseline).
* Unusual hours of the same local day and direction form one event. Each event is compared
  with the other markets over the same hours, to tell a regional move from a local one.

Unusual is not the same as wrong or problematic: a cold evening, low wind, a holiday or a
power-plant outage all move prices. The data alone cannot say which cause applied.
"""

from dataclasses import dataclass
from datetime import timedelta

import numpy as np
import pandas as pd

from app.data.markets import MARKETS, get_market
from app.data.store import DataStore
from app.schemas.anomalies import AnomalyEvent, AnomalyPoint, AnomalyReport, RegionalMove
from app.services.periods import Period, slice_days
from app.services.prices import WEEKDAY_NAMES, market_info
from app.utils.numbers import rounded, rounded_required

BASELINE_WEEKS = 4
MIN_BASELINE_WEEKS = 2
SCALE_WINDOW = "14D"
MIN_SCALE_SAMPLES = 72
SCALE_FLOOR_RELATIVE = 0.10
SCALE_FLOOR_ABSOLUTE = 5.0  # EUR/MWh
Z_THRESHOLD = 3.5
MIN_DEVIATION_ABSOLUTE = 30.0  # EUR/MWh
MIN_DEVIATION_RELATIVE = 0.30
# Another market "moved the same way" when its own deviation has the same sign and ≥ 15 %.
REGIONAL_MOVE_PCT = 15.0
MAX_SERIES_DAYS = 62

DISCLAIMER = (
    "Unusual means far from the recent pattern for that weekday and hour. It is not "
    "necessarily a problem: weather, demand, holidays, outages or cross-border conditions can "
    "all explain it, and this data alone cannot tell which applied."
)


@dataclass(frozen=True)
class Scored:
    """Per-hour scores of one market (index: local hours with a price)."""

    price: pd.Series
    expected: pd.Series
    z: pd.Series
    flagged: pd.Series


def score(prices: pd.Series) -> Scored:
    wall_clock = prices.index.tz_localize(None)
    # Average the repeated wall-clock hour of the autumn daylight-saving change.
    by_wall_clock = pd.Series(prices.to_numpy(), index=wall_clock).groupby(level=0).mean()
    lagged = np.column_stack(
        [
            by_wall_clock.reindex(wall_clock - pd.Timedelta(weeks=week)).to_numpy()
            for week in range(1, BASELINE_WEEKS + 1)
        ]
    )
    weeks_used = np.sum(~np.isnan(lagged), axis=1)
    with np.errstate(all="ignore"):
        median = np.nanmedian(np.where(weeks_used[:, None] > 0, lagged, 0.0), axis=1)
    expected = pd.Series(
        np.where(weeks_used >= MIN_BASELINE_WEEKS, median, np.nan), index=prices.index
    )

    residual = prices - expected
    utc_residual = residual.copy()
    utc_residual.index = residual.index.tz_convert("UTC")
    rolling = (
        utc_residual.rolling(SCALE_WINDOW, min_periods=MIN_SCALE_SAMPLES).std().shift(1).to_numpy()
    )
    floor = np.maximum(expected.abs().to_numpy() * SCALE_FLOOR_RELATIVE, SCALE_FLOOR_ABSOLUTE)
    scale = pd.Series(np.where(np.isnan(rolling), np.nan, np.maximum(rolling, floor)), prices.index)

    z = residual / scale
    min_deviation = np.maximum(
        MIN_DEVIATION_ABSOLUTE, MIN_DEVIATION_RELATIVE * expected.abs().to_numpy()
    )
    flagged = (z.abs() >= Z_THRESHOLD) & (residual.abs() >= min_deviation)
    flagged = flagged.fillna(False).astype(bool)
    return Scored(price=prices, expected=expected, z=z, flagged=flagged)


def scored_market(store: DataStore, code: str) -> Scored:
    return store.memo(("anomaly_scores", code), lambda: score(store.price_series(code)))


def _group_events(scored: Scored) -> list[np.ndarray]:
    """Positions (into ``scored.price``) of unusual hours grouped per local day and direction."""
    positions = np.flatnonzero(scored.flagged.to_numpy())
    if positions.size == 0:
        return []
    days = np.array(scored.price.index[positions].date)
    signs = np.sign((scored.price - scored.expected).to_numpy()[positions])
    new_group = np.ones(positions.size, dtype=bool)
    new_group[1:] = (days[1:] != days[:-1]) | (signs[1:] != signs[:-1])
    return np.split(positions, np.flatnonzero(new_group)[1:])


def _severity(z: float) -> str:
    magnitude = abs(z)
    if magnitude >= 6:
        return "high"
    if magnitude >= 4.5:
        return "medium"
    return "low"


def relative_deviation(store: DataStore, code: str) -> pd.Series:
    """(price − usual price) / |usual price| per hour, NaN where the usual price is ~0."""

    def compute() -> pd.Series:
        scored = scored_market(store, code)
        expected = scored.expected.where(scored.expected.abs() > 1)
        return ((scored.price - expected) / expected.abs()).dropna()

    return store.memo(("relative_deviation", code), compute)


def _regional_moves(store: DataStore, code: str, hours: pd.DatetimeIndex) -> list[RegionalMove]:
    moves = []
    for other in store.available_markets:
        if other == code:
            continue
        values = relative_deviation(store, other).reindex(hours).dropna()
        pct = float(values.mean() * 100) if len(values) else None
        moves.append(
            RegionalMove(code=other, label=MARKETS[other].label, deviation_pct=rounded(pct, 1))
        )
    return moves


def _build_event(
    store: DataStore, code: str, scored: Scored, positions: np.ndarray
) -> AnomalyEvent:
    hours = scored.price.index[positions]
    deviations = (scored.price.iloc[positions] - scored.expected.iloc[positions]).abs()
    peak = deviations.idxmax()
    observed = float(scored.price[peak])
    expected = float(scored.expected[peak])
    deviation = observed - expected
    deviation_pct = deviation / abs(expected) * 100 if abs(expected) > 1 else None
    z = float(scored.z[peak])
    direction = "spike" if deviation > 0 else "drop"
    moves = _regional_moves(store, code, hours)

    sign = 1 if deviation > 0 else -1
    known = [m for m in moves if m.deviation_pct is not None]
    same_way = [m for m in known if m.deviation_pct * sign >= REGIONAL_MOVE_PCT]
    if not known:
        scope = "unknown"
    elif len(same_way) * 2 >= len(known):
        scope = "regional"
    else:
        scope = "local"

    market = MARKETS[code]
    start, last = hours[0], hours[-1]
    end = last + timedelta(hours=1)
    end_text = "24:00" if end.date() != start.date() else f"{end:%H:%M}"
    when = f"{WEEKDAY_NAMES[start.dayofweek]} {start:%Y-%m-%d} between {start:%H:%M} and {end_text}"
    pct_text = f" ({deviation_pct:+.0f}%)" if deviation_pct is not None else ""
    count = f"{len(hours)} unusual hour{'s' if len(hours) != 1 else ''}"
    parts = [
        f"{market.label} prices were unusually {'high' if sign > 0 else 'low'} on {when} "
        f"({count}). At {peak:%H:%M} the price was "
        f"{observed:.2f} EUR/MWh against a usual {expected:.2f} EUR/MWh for that weekday and "
        f"hour{pct_text}, {abs(z):.1f}× the typical variation of the previous two weeks."
    ]
    if scope == "regional":
        names = ", ".join(f"{m.code} {m.deviation_pct:+.0f}%" for m in same_way[:4])
        parts.append(
            f"Neighbouring markets moved the same way over these hours ({names}), so this looks "
            "like a regional price move rather than something specific to this market."
        )
    elif scope == "local":
        parts.append(
            "Most other markets stayed close to their usual level over these hours, so the move "
            "was largely specific to this market."
        )
    parts.append("Unusual does not mean wrong: the data does not show the cause.")

    return AnomalyEvent(
        id=f"{code}-{start.tz_convert('UTC'):%Y%m%dT%H}",
        market=code,
        start=start.to_pydatetime(),
        end=end.to_pydatetime(),
        hours=len(hours),
        direction=direction,  # type: ignore[arg-type]
        severity=_severity(z),  # type: ignore[arg-type]
        peak_timestamp=peak.to_pydatetime(),
        peak_price=rounded_required(observed, 2),
        expected_price=rounded_required(expected, 2),
        deviation=rounded_required(deviation, 2),
        deviation_pct=rounded(deviation_pct, 1) if deviation_pct is not None else None,
        z_score=rounded_required(z, 2),
        scope=scope,  # type: ignore[arg-type]
        regional_moves=moves,
        explanation=" ".join(parts),
    )


def _event_groups(store: DataStore, code: str) -> list[np.ndarray]:
    return store.memo(("anomaly_groups", code), lambda: _group_events(scored_market(store, code)))


def events_in_period(store: DataStore, code: str, period: Period) -> list[AnomalyEvent]:
    """Events starting within the period (built lazily and memoised one by one)."""
    scored = scored_market(store, code)
    index = scored.price.index
    events = []
    for positions in _event_groups(store, code):
        start_day = index[positions[0]].date()
        if not period.start <= start_day <= period.end:
            continue
        key = ("anomaly_event", code, int(positions[0]))
        events.append(store.memo(key, lambda p=positions: _build_event(store, code, scored, p)))
    return events


def anomaly_report(store: DataStore, code: str, period: Period) -> AnomalyReport:
    market = get_market(code)
    scored = scored_market(store, market.code)
    prices = slice_days(scored.price, period)
    in_period = (
        scored.expected.reindex(prices.index).notna() & scored.z.reindex(prices.index).notna()
    )
    events = events_in_period(store, market.code, period)

    series = None
    if period.days <= MAX_SERIES_DAYS:
        expected = scored.expected.reindex(prices.index)
        flagged = scored.flagged.reindex(prices.index).fillna(False)
        series = [
            AnomalyPoint(
                timestamp=ts.to_pydatetime(),
                price=rounded_required(price, 2),
                expected=rounded(expected[ts], 2),
                flagged=bool(flagged[ts]),
            )
            for ts, price in prices.items()
        ]

    return AnomalyReport(
        market=market_info(store, market.code),
        period=period.info(),
        evaluated_hours=int(in_period.sum()),
        unusual_hours=int(sum(event.hours for event in events)),
        events=sorted(events, key=lambda e: e.start, reverse=True),
        series=series,
        methodology=(
            f"Usual price = median of the same weekday and hour over the previous "
            f"{BASELINE_WEEKS} weeks. An hour is unusual when it is at least {Z_THRESHOLD:g}× "
            "the typical variation of the previous 14 days away from it, and the difference is "
            f"at least {MIN_DEVIATION_ABSOLUTE:g} EUR/MWh and {MIN_DEVIATION_RELATIVE:.0%} of the "
            "usual price. Unusual hours of the same day and direction form one event, which is "
            "compared with the other markets over the same hours."
        ),
        disclaimer=DISCLAIMER,
    )
