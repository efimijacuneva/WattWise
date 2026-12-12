"""Keyword routing of questions to analysis topics, market detection and the answer language.

Deliberately simple and transparent. English and a few Macedonian keywords (Cyrillic and Latin
script) are matched; with an LLM configured, questions in any language are answered from the full
context anyway.
"""

import enum
import re

from app.data.markets import DEFAULT_MARKET


class Intent(str, enum.Enum):
    DATA = "data"
    SOLAR = "solar"
    ANOMALIES = "anomalies"
    FORECAST = "forecast"
    COMPARISON = "comparison"
    PATTERNS = "patterns"
    LATEST = "latest"
    OVERVIEW = "overview"


# Checked in order: the first matching topic wins.
_KEYWORDS: tuple[tuple[Intent, tuple[str, ...]], ...] = (
    (
        Intent.DATA,
        (
            "data source",
            "dataset",
            "where does the data",
            "where is the data",
            "licen",
            "methodolog",
            "how do you calculate",
            "how is it calculated",
            "how reliable",
            "податоци",
            "извор",
            "podatoc",
            "izvor",
        ),
    ),
    (
        Intent.SOLAR,
        (
            "solar",
            " pv",
            "pv ",
            "photovolt",
            "plant",
            "sunny",
            "yield",
            "capture",
            "соларн",
            "сонц",
            "solarn",
            "sonc",
        ),
    ),
    (
        Intent.ANOMALIES,
        (
            "anomal",
            "unusual",
            "spike",
            "abnormal",
            "outlier",
            "strange",
            "surge",
            "jump",
            "аномал",
            "невообичаен",
            "необичн",
            "neobicn",
            "neobičn",
            "nevoobicaen",
        ),
    ),
    (
        Intent.FORECAST,
        (
            "forecast",
            "predict",
            "next week",
            "next days",
            "coming days",
            "tomorrow",
            "will prices",
            "will the price",
            "going to",
            "expect",
            "future",
            "прогноз",
            "предвид",
            "утре",
            "prognoz",
            "predvid",
            " utre",
        ),
    ),
    (
        Intent.COMPARISON,
        (
            "compare",
            "comparison",
            "versus",
            " vs",
            "neighbo",
            "difference between",
            "cheaper than",
            "more expensive than",
            "other markets",
            "region",
            "correlat",
            "спореди",
            "споредба",
            "соседн",
            "sporedi",
            "sporedb",
            "sosedn",
        ),
    ),
    (
        Intent.PATTERNS,
        (
            "cheapest",
            "most expensive",
            "best time",
            "best hour",
            "which hour",
            "what time",
            "when",
            "peak",
            "pattern",
            "weekend",
            "weekday",
            "night",
            "midday",
            "negative",
            "lowest",
            "highest",
            "најевтин",
            "најскап",
            "кога",
            "najevtin",
            "najskap",
            " koga ",
        ),
    ),
    (
        Intent.LATEST,
        (
            "latest",
            "today",
            "yesterday",
            "last day",
            "current",
            "right now",
            "recent",
            "денес",
            "вчера",
            "последн",
            "denes",
            "vchera",
            "vcera",
            "včera",
            "posledn",
        ),
    ),
)

_MARKET_NAMES: dict[str, tuple[str, ...]] = {
    "MK": ("macedonia", "memo", "македониј", "мемо", "makedonij"),
    "RS": ("serbia", "serbian", "seepex", "србиј", "srbij"),
    "BG": ("bulgaria", "bulgarian", "ibex", "бугариј", "bugarij"),
    "GR": ("greece", "greek", "henex", "грциј", "grcij", "grčij"),
    "HU": ("hungary", "hungarian", "hupx", "унгариј", "ungarij"),
    "RO": ("romania", "romanian", "opcom", "романиј", "romanij"),
}


def detect_markets(question: str) -> list[str]:
    """Markets mentioned in the question, in order of first mention."""
    text = question.lower()
    found: list[tuple[int, str]] = []
    for code, names in _MARKET_NAMES.items():
        positions = [text.find(name) for name in names if name in text]
        match = re.search(rf"\b{code.lower()}\b", text)
        if match:
            positions.append(match.start())
        if positions:
            found.append((min(positions), code))
    return [code for _, code in sorted(found)]


def classify_intent(question: str) -> Intent:
    text = f" {question.lower()} "
    for intent, keywords in _KEYWORDS:
        if any(keyword in text for keyword in keywords):
            return intent
    if len(detect_markets(question)) >= 2:
        return Intent.COMPARISON
    return Intent.OVERVIEW


_CYRILLIC = re.compile(r"[\u0400-\u04FF]")


def detect_language(question: str) -> str:
    """Return "mk" for a question written in Cyrillic, otherwise "en".

    Only picks the language of the deterministic (fallback) answer; the LLM answers in the
    question's language by itself.
    """
    return "mk" if _CYRILLIC.search(question) else "en"


def primary_market(question: str, requested: str | None) -> str:
    mentioned = detect_markets(question)
    if mentioned:
        return mentioned[0]
    return (requested or DEFAULT_MARKET).upper()
