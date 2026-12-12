"""Macedonian versions of the deterministic answers, for questions written in Cyrillic.

Only the topics in ``COMPOSERS`` have a Macedonian version; the other topics are answered in
English (``fallback.py``). Every number comes from the same context as the English answers.
"""

from collections.abc import Callable

from app.schemas.anomalies import AnomalyEvent
from app.services.ai_agent.context import AssistantContext, eur
from app.services.ai_agent.intents import Intent
from app.services.anomalies import REGIONAL_MOVE_PCT

MARKET_NAMES = {
    "MK": "Северна Македонија",
    "RS": "Србија",
    "BG": "Бугарија",
    "GR": "Грција",
    "HU": "Унгарија",
    "RO": "Романија",
}

_DIRECTION = {"spike": "скок", "drop": "пад"}
_SCOPE = {"regional": "регионално движење", "local": "локално движење", "unknown": "непознат опсег"}
_SEVERITY = {"low": "низок", "medium": "среден", "high": "висок"}


def _name(code: str) -> str:
    return MARKET_NAMES.get(code, code)


def _comparison(ctx: AssistantContext) -> str:
    comparison = ctx.numbers.get("comparison")
    if comparison is None:
        return "Нема доволно заеднички часови за да се споредат пазарите во последниот период."
    period = ctx.numbers["period"]
    lines = [
        f"Од {period.start} до {period.end} (истите {comparison.common_hours} часа на секој "
        "пазар) просечните цени на пазарот ден-однапред беа:"
    ]
    for stat in sorted(comparison.stats, key=lambda s: s.average):
        delta = (
            ""
            if stat.difference_vs_reference is None
            else f" ({stat.difference_vs_reference:+.2f} во однос на {ctx.market})"
        )
        lines.append(f"- {_name(stat.code)} ({stat.code}): {eur(stat.average)}{delta}")
    corr = [c for c in comparison.correlations if ctx.market in (c.a, c.b)]
    if corr:
        best = max(corr, key=lambda c: c.r)
        other = best.b if best.a == ctx.market else best.a
        lines.append(
            f"Цените во {_name(ctx.market)} најмногу се движеа заедно со цените во "
            f"{_name(other)} (корелација {best.r:.2f})."
        )
    return "\n".join(lines)


def _describe_event(event: AnomalyEvent) -> str:
    return (
        f"- {event.start:%Y-%m-%d %H:%M}–{event.end:%H:%M}: {_DIRECTION[event.direction]}, врв "
        f"{eur(event.peak_price)} наспроти вообичаени {eur(event.expected_price)} "
        f"({_SCOPE[event.scope]}, {_SEVERITY[event.severity]} интензитет)"
    )


def _explain(event: AnomalyEvent) -> str:
    """The Macedonian counterpart of the event's English ``explanation``."""
    pct = f" ({event.deviation_pct:+.0f}%)" if event.deviation_pct is not None else ""
    parts = [
        f"Кај најизразениот настан цената во {event.peak_timestamp:%H:%M} беше "
        f"{eur(event.peak_price)} наспроти вообичаени {eur(event.expected_price)} за тој ден "
        f"во неделата и час{pct}; отстапувањето е {abs(event.z_score):.1f} пати поголемо од "
        "типичната варијација во претходните две недели."
    ]
    if event.scope == "regional":
        sign = 1 if event.direction == "spike" else -1
        same_way = [
            m
            for m in event.regional_moves
            if m.deviation_pct is not None and m.deviation_pct * sign >= REGIONAL_MOVE_PCT
        ]
        names = ", ".join(f"{m.code} {m.deviation_pct:+.0f}%" for m in same_way[:4])
        parts.append(
            f"Соседните пазари се движеа во иста насока во тие часови ({names}), па ова личи на "
            "регионално движење на цените, а не на нешто специфично за овој пазар."
        )
    elif event.scope == "local":
        parts.append(
            "Повеќето други пазари останаа блиску до своето вообичаено ниво во тие часови, па "
            "движењето главно беше специфично за овој пазар."
        )
    parts.append("Невообичаено не значи погрешно: податоците не ја покажуваат причината.")
    return " ".join(parts)


def _anomalies(ctx: AssistantContext) -> str:
    events: list[AnomalyEvent] = ctx.numbers["events"]
    period = ctx.numbers["period"]
    name = _name(ctx.market)
    if not events:
        return (
            f"Не се откриени невообичаени ценовни настани за {name} од {period.start} до "
            f"{period.end}: цените останаа во рамките на вообичаениот образец за денот во "
            "неделата и часот."
        )
    top = sorted(events, key=lambda e: abs(e.z_score), reverse=True)[:3]
    lines = [
        f"Број на откриени невообичаени ценовни настани за {name} од {period.start} до "
        f"{period.end}: {len(events)}. Најизразени:",
        *[_describe_event(e) for e in top],
        _explain(top[0]),
    ]
    return "\n".join(lines)


def _solar(ctx: AssistantContext) -> str:
    snapshot = ctx.numbers.get("solar")
    if snapshot is None or snapshot.latest_day is None:
        return "Нема достапни податоци за соларното производство."
    plant = snapshot.plant
    text = (
        f"Централата {plant.plant_id} ({plant.capacity_kw:,.0f} kW конфигуриран капацитет на "
        f"инверторите) на {snapshot.latest_day.date}, нејзиниот последен целосен ден, произведе "
        f"{snapshot.latest_day.yield_kwh_per_kwp:.2f} kWh по kW од тој капацитет (пресметано од "
        "измереното часовно производство)"
    )
    if snapshot.last_30_days_average is not None:
        text += (
            f"; во нејзините последни 30 дена со податоци просекот беше "
            f"{snapshot.last_30_days_average:.2f} kWh/kW"
        )
    if snapshot.same_30_days_last_year_average is not None:
        text += (
            f" ({snapshot.same_30_days_last_year_average:.2f} во истите денови една година "
            "порано)"
        )
    text += "."
    capture = ctx.numbers.get("capture")
    if capture is not None:
        text += (
            " Проценета остварена цена на соларната енергија (цената ден-однапред пондерирана со "
            f"производството) за {plant.plant_id} по цените на МЕМО, од {capture.first_day} до "
            f"{capture.last_day} ({capture.days} дена со целосни податоци за производството и "
            f"цените): {eur(capture.capture_price)} наспроти просечна цена од "
            f"{eur(capture.baseload_average)} (однос {capture.capture_rate:.0%}). Ова е проценка."
        )
    text += " Деновите со ниско производство обично се должат на времето, а не на дефекти."
    return text


COMPOSERS: dict[Intent, Callable[[AssistantContext], str]] = {
    Intent.SOLAR: _solar,
    Intent.ANOMALIES: _anomalies,
    Intent.COMPARISON: _comparison,
}
