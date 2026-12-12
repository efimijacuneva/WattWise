"""Markets and their identity in the bundled day-ahead price file."""

from dataclasses import dataclass

from app.core.errors import InvalidRequestError


@dataclass(frozen=True)
class Market:
    code: str  # ISO 3166-1 alpha-2, as in the FINKI column names
    country: str
    exchange: str  # power exchange running the day-ahead auction

    @property
    def label(self) -> str:
        return f"{self.country} ({self.exchange})"

    @property
    def column(self) -> str:
        return f"price_{self.code}_eur_per_mwh"


# North Macedonia first, then its neighbours, then the regional reference exchange (HUPX).
MARKETS: dict[str, Market] = {
    m.code: m
    for m in (
        Market("MK", "North Macedonia", "MEMO"),
        Market("RS", "Serbia", "SEEPEX"),
        Market("BG", "Bulgaria", "IBEX"),
        Market("GR", "Greece", "HEnEx"),
        Market("HU", "Hungary", "HUPX"),
        Market("RO", "Romania", "OPCOM"),
    )
}

DEFAULT_MARKET = "MK"
PRICE_UNIT = "EUR/MWh"
ENERGY_UNIT = "kWh/kW"  # per kW of configured inverter capacity


def get_market(code: str) -> Market:
    market = MARKETS.get(code.upper())
    if market is None:
        raise InvalidRequestError(
            f"Unknown market '{code}'. Available: {', '.join(MARKETS)}.",
            details=[{"available": list(MARKETS)}],
        )
    return market
