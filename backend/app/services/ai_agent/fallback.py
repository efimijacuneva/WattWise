"""Deterministic answers composed from the assistant context (used without an LLM, or when
the LLM is unavailable). Every number comes from the context's facts."""

from app.schemas.anomalies import AnomalyEvent
from app.services.ai_agent import fallback_mk
from app.services.ai_agent.context import AssistantContext, eur
from app.services.ai_agent.intents import Intent


def compose_answer(intent: Intent, ctx: AssistantContext, language: str = "en") -> str:
    """The deterministic answer; in Macedonian for the topics that have a Macedonian version
    (``fallback_mk.COMPOSERS``), otherwise in English."""
    if language == "mk" and intent in fallback_mk.COMPOSERS:
        return fallback_mk.COMPOSERS[intent](ctx)
    composer = {
        Intent.LATEST: _latest,
        Intent.PATTERNS: _patterns,
        Intent.COMPARISON: _comparison,
        Intent.ANOMALIES: _anomalies,
        Intent.FORECAST: _forecast,
        Intent.SOLAR: _solar,
        Intent.DATA: _data,
        Intent.OVERVIEW: _overview,
    }[intent]
    return composer(ctx)


def _latest(ctx: AssistantContext) -> str:
    latest = ctx.numbers["latest"]
    parts = [
        f"On {latest.date}, the latest day in the data, the {ctx.market_label} day-ahead price "
        f"averaged {eur(latest.average)}. The cheapest hour was {latest.min.timestamp:%H:%M} "
        f"({eur(latest.min.price)}) and the most expensive {latest.max.timestamp:%H:%M} "
        f"({eur(latest.max.price)})."
    ]
    changes = []
    if latest.change_vs_previous_day_pct is not None:
        changes.append(f"{latest.change_vs_previous_day_pct:+.1f}% vs the previous day")
    if latest.change_vs_previous_7_days_pct is not None:
        changes.append(
            f"{latest.change_vs_previous_7_days_pct:+.1f}% vs the average of the previous 7 days"
        )
    if changes:
        parts.append("That is " + " and ".join(changes) + ".")
    return " ".join(parts)


def _patterns(ctx: AssistantContext) -> str:
    summary, period, profile = ctx.numbers["summary"], ctx.numbers["period"], ctx.numbers["profile"]
    cheap = ", ".join(f"{p.hour:02d}:00" for p in profile[:3])
    expensive = ", ".join(f"{p.hour:02d}:00" for p in profile[::-1][:3])
    text = (
        f"Over the last 30 days of data ({period.start} to {period.end}) the {ctx.market_label} "
        f"price averaged {eur(summary.average)}. On average the cheapest hours were {cheap} "
        f"(lowest {eur(profile[0].average)}) and the most expensive {expensive} (highest "
        f"{eur(profile[-1].average)}). The single highest hour was "
        f"{summary.max.timestamp:%Y-%m-%d %H:%M} at {eur(summary.max.price)}, the lowest "
        f"{summary.min.timestamp:%Y-%m-%d %H:%M} at {eur(summary.min.price)}."
    )
    if summary.peak_average is not None and summary.offpeak_average is not None:
        text += (
            f" Peak hours (Mon–Fri 08–20) averaged {eur(summary.peak_average)} against "
            f"{eur(summary.offpeak_average)} off-peak."
        )
    if summary.negative_hours:
        text += f" Prices were negative in {summary.negative_hours} hour(s)."
    text += " Flexible consumption is cheapest when moved into the low-price hours."
    return text


def _comparison(ctx: AssistantContext) -> str:
    comparison = ctx.numbers.get("comparison")
    if comparison is None:
        return "There are not enough common hours to compare the markets in the latest period."
    period = ctx.numbers["period"]
    lines = [
        f"Over {period.start} to {period.end} (the same {comparison.common_hours} hours in every "
        f"market), average day-ahead prices were:"
    ]
    for stat in sorted(comparison.stats, key=lambda s: s.average):
        delta = (
            ""
            if stat.difference_vs_reference is None
            else f" ({stat.difference_vs_reference:+.2f} vs {ctx.market})"
        )
        lines.append(f"- {stat.label}: {eur(stat.average)}{delta}")
    corr = [c for c in comparison.correlations if ctx.market in (c.a, c.b)]
    if corr:
        best = max(corr, key=lambda c: c.r)
        other = best.b if best.a == ctx.market else best.a
        lines.append(
            f"{ctx.market} prices moved most closely with {other} (correlation {best.r:.2f})."
        )
    return "\n".join(lines)


def _describe_event(event: AnomalyEvent) -> str:
    return (
        f"- {event.start:%Y-%m-%d %H:%M}–{event.end:%H:%M}: {event.direction}, peak "
        f"{eur(event.peak_price)} vs usual {eur(event.expected_price)} "
        f"({event.scope} move, {event.severity} severity)"
    )


def _anomalies(ctx: AssistantContext) -> str:
    events: list[AnomalyEvent] = ctx.numbers["events"]
    period = ctx.numbers["period"]
    if not events:
        return (
            f"No unusual price events were detected for {ctx.market_label} between "
            f"{period.start} and {period.end}: prices stayed within their usual weekday and hour "
            "pattern."
        )
    top = sorted(events, key=lambda e: abs(e.z_score), reverse=True)[:3]
    lines = [
        f"{len(events)} unusual price event(s) were detected for {ctx.market_label} between "
        f"{period.start} and {period.end}. The most pronounced:",
        *[_describe_event(e) for e in top],
        top[0].explanation,
    ]
    return "\n".join(lines)


def _forecast(ctx: AssistantContext) -> str:
    forecast = ctx.numbers.get("forecast")
    if forecast is None:
        return "There is not enough price history to produce a forecast for this market."
    daily: dict[str, list[float]] = {}
    for point in forecast.points:
        daily.setdefault(f"{point.timestamp:%a %Y-%m-%d}", []).append(point.forecast)
    days = ", ".join(f"{day}: {sum(v) / len(v):.0f}" for day, v in daily.items())
    text = (
        f"The {forecast.model.lower()} model expects {ctx.market_label} daily average prices of "
        f"{days} EUR/MWh for the days after the data ends."
    )
    if forecast.accuracy:
        text += (
            f" Over {forecast.accuracy.folds} past weeks its average hourly error was "
            f"{eur(forecast.accuracy.mae)}, against {eur(forecast.accuracy.naive_mae)} for simply "
            "repeating last week's prices."
        )
    text += (
        " It is an estimate from past prices only: weather, outages and demand are not modelled."
    )
    return text


def _solar(ctx: AssistantContext) -> str:
    snapshot = ctx.numbers.get("solar")
    if snapshot is None or snapshot.latest_day is None:
        return "No solar production data is available."
    plant = snapshot.plant
    text = (
        f"{plant.plant_id} ({plant.capacity_kw:,.0f} kW of configured inverter capacity) produced "
        f"{snapshot.latest_day.yield_kwh_per_kwp:.2f} kWh per kW of that capacity on "
        f"{snapshot.latest_day.date}, its latest complete day (calculated from measured hourly "
        "production)"
    )
    if snapshot.last_30_days_average is not None:
        text += f"; over its last 30 days it averaged {snapshot.last_30_days_average:.2f} kWh/kW"
    if snapshot.same_30_days_last_year_average is not None:
        text += (
            f" ({snapshot.same_30_days_last_year_average:.2f} in the same days one year earlier)"
        )
    text += "."
    solar_facts = ctx.topics.get(Intent.SOLAR, [])
    capture = next((f for f in solar_facts if f.label.startswith("Solar capture price")), None)
    if capture:
        text += f" {capture.label}: {capture.value} (estimate)."
    text += " Low days are usually weather, not faults."
    return text


def _data(ctx: AssistantContext) -> str:
    facts = ctx.topics.get(Intent.DATA, [])
    return "\n".join(f"- {fact.label}: {fact.value}." for fact in facts)


def _overview(ctx: AssistantContext) -> str:
    parts = [_latest(ctx)]
    profile = ctx.numbers["profile"]
    parts.append(
        f"Over the last 30 days the cheapest hour of the day was on average "
        f"{profile[0].hour:02d}:00 and the most expensive {profile[-1].hour:02d}:00."
    )
    events = ctx.numbers["events"]
    parts.append(
        f"{len(events)} unusual price event(s) were detected in that period."
        if events
        else "No unusual price events were detected in that period."
    )
    return " ".join(parts)
