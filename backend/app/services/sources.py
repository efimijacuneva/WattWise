"""The Data Sources page: what is used, from where, under which licence, and how it was cleaned."""

import json
from pathlib import Path

from app.core.config import get_settings
from app.data.markets import MARKETS
from app.data.store import MIN_COMPLETE_DAYS, PLANTS_META_FILE, PRICES_FILE, SOLAR_FILE, DataStore
from app.schemas.sources import (
    CleaningRule,
    CoverageRow,
    DataSource,
    Provenance,
    SourcesResponse,
    UnusedSource,
)

FINKI_REPOSITORY = "https://github.com/eftim-magix/finki-time-series-datasets"
SOLARMAGIX_CITATION = (
    "Daskalov, A., Dimitrova, M., Atanasovska, T., Lameski, P., Risteska Stojkoska, B., & "
    "Zdravevski, E. (2026). SolarMagix: An integrated multi-station photovoltaic and weather "
    "dataset for solar energy forecasting, fault detection, and anomaly analysis. Data in Brief, "
    "67, 112830. https://doi.org/10.1016/j.dib.2026.112830"
)
# FINKI's description of the database export that WattWise uses (not the article's files).
SOLARMAGIX_EXPORT_DOCS = (
    f"{FINKI_REPOSITORY}/blob/main/datasets/solarmagix/README.md"
    "#database-export-hourly-plant-inverter-and-weather-data"
)

NOT_USED = [
    UnusedSource(
        name="MEPSO balancing data (imbalance prices, aFRR / mFRR), FINKI Energy Time Series",
        url=f"{FINKI_REPOSITORY}/tree/main/datasets/mepso",
        reason=(
            "Imbalance prices are a different product from day-ahead prices and need their own "
            "explanation; the 41 MB table is not needed for the current features. A natural next "
            "step: the imbalance cost of solar forecasts."
        ),
    ),
    UnusedSource(
        name="ENTSO-E hourly load, generation and flows (energy-volumes), FINKI Energy Time Series",
        url=f"{FINKI_REPOSITORY}/tree/main/datasets/energy-volumes",
        reason=(
            "Ends in June 2026 and North Macedonia's hourly load has 9.6 % missing hours and "
            "whole days reported as 0, so it would need its own cleaning; not needed for the "
            "price and solar features."
        ),
    ),
    UnusedSource(
        name="SolarMagix inverter-level data and Open-Meteo weather",
        url=f"{FINKI_REPOSITORY}/tree/main/datasets/solarmagix",
        reason=(
            "48–95 MB per file; plant-level production is enough for the indicators shown. "
            "Weather forecasts would be the main input for a future solar forecast."
        ),
    ),
    UnusedSource(
        name="Low Carbon London smart-meter data (UK Power Networks, 2011–2014)",
        url="https://doi.org/10.4121/FBBE775B-48D8-469F-A39B-B64488BFD6FD",
        reason=(
            "London household consumption from 2011–2014. It says nothing about Macedonian "
            "market prices or solar production, so it would not add value here and is not used."
        ),
    ),
]


def _provenance(data_dir: Path) -> Provenance:
    try:
        manifest = json.loads((data_dir / "SOURCE.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return Provenance(repository=FINKI_REPOSITORY, commit=None, prepared_at=None)
    return Provenance(
        repository=manifest.get("repository"),
        commit=manifest.get("commit"),
        prepared_at=manifest.get("prepared_at"),
    )


def describe_sources(store: DataStore) -> SourcesResponse:
    price_coverage = []
    for code in store.available_markets:
        cov = store.market_coverage(code)
        price_coverage.append(
            CoverageRow(
                series=code,
                label=MARKETS[code].label,
                first_hour=cov.first.to_pydatetime(),
                last_hour=cov.last.to_pydatetime(),
                hours_with_value=cov.hours_with_value,
                missing_hours=cov.missing_hours,
            )
        )
    solar_coverage = [
        CoverageRow(
            series=info.plant_id,
            label=f"{info.plant_id} ({info.capacity_kw:,.0f} kW configured inverter capacity)",
            first_hour=info.coverage.first.to_pydatetime(),
            last_hour=info.coverage.last.to_pydatetime(),
            hours_with_value=info.coverage.hours_with_value,
            missing_hours=info.coverage.missing_hours,
            note=(
                f"{info.complete_days} complete days"
                if info.analysed
                else f"only {info.complete_days} complete days: listed but not analysed "
                f"(minimum {MIN_COMPLETE_DAYS})"
            ),
        )
        for info in store.plants.values()
    ]

    sources = [
        DataSource(
            id="day-ahead-prices",
            name="Hourly day-ahead electricity prices: MEMO, SEEPEX, IBEX, HEnEx, HUPX, OPCOM",
            data_type="real",
            provider="Ember, European wholesale electricity price data (from the ENTSO-E "
            "Transparency Platform)",
            distributed_by="FINKI Energy Time Series (Faculty of Computer Science and "
            "Engineering, Ss. Cyril and Methodius University in Skopje, with Magix.AI), "
            "datasets/energy-prices",
            dataset_url=f"{FINKI_REPOSITORY}/tree/main/datasets/energy-prices",
            original_source_url=(
                "https://ember-energy.org/data/european-wholesale-electricity-price-data/"
            ),
            license="CC BY 4.0 (Ember). Attribution to Ember and the ENTSO-E Transparency "
            "Platform required.",
            attribution="Day-ahead prices: Ember (CC BY 4.0), based on ENTSO-E Transparency "
            "Platform data; prepared by the FINKI Energy Time Series project.",
            citation=None,
            unit="EUR/MWh (day-ahead; 15-minute products after 1 Oct 2025 averaged to the hour "
            "by Ember)",
            resolution="Hourly",
            time_zone="Stored in UTC (interval start). Shown in Europe/Skopje local time; "
            "markets are aligned by UTC instant, including BG, GR and RO, which use EET.",
            used_for=[
                "Dashboard",
                "Price Analysis",
                "Market comparison",
                "Unusual price events",
                "Forecasting",
                "AI Energy Assistant",
                "Solar capture price (estimate)",
            ],
            files=[f"data/finki/{PRICES_FILE}"],
            coverage=price_coverage,
            notes=[
                "North Macedonia (MEMO) prices start with the first MEMO auction in May 2023.",
                "Historical data: the latest price in the bundle is from the date shown above; "
                "the app does not show live prices.",
                "Missing hours in the table are hours the source has no price for (for example "
                "days not yet published when the dataset was built).",
            ],
        ),
        DataSource(
            id="solarmagix",
            name="SolarMagix PV plant production (hourly energy per kW of configured inverter "
            "capacity)",
            data_type="real",
            provider="SolarMagix PV plant database (Magix.AI), exported by the FINKI Energy Time "
            "Series project with plant names masked",
            distributed_by="FINKI Energy Time Series, datasets/solarmagix: the database export "
            "(processed/pv/normalized/plants_hourly_energy_per_kwp.csv and "
            "processed/plants_meta.csv)",
            dataset_url=f"{FINKI_REPOSITORY}/tree/main/datasets/solarmagix",
            original_source_url=SOLARMAGIX_EXPORT_DOCS,
            license="No explicit licence file in the repository; published for the FINKI / "
            "Magix.AI forecasting challenge with a request to cite the related article. The "
            "licence and redistribution terms are not verified: confirm them with the organisers "
            "before redistributing the data.",
            attribution="PV production: SolarMagix (FINKI, Magix.AI), database export via the "
            "FINKI Energy Time Series.",
            citation=SOLARMAGIX_CITATION,
            unit="kWh per kW of configured inverter capacity (kWh/kW; equals the capacity factor "
            "of the hour). The capacity is the plant's inverter count × inverter rating from "
            "FINKI's export configuration; the DC panel rating is not published. FINKI names the "
            "column per kWp.",
            resolution="Hourly",
            time_zone="Stored in UTC (interval start). Shown in Europe/Skopje local time.",
            used_for=["Dashboard (solar indicators)", "AI Energy Assistant"],
            files=[f"data/finki/{SOLAR_FILE}", f"data/finki/{PLANTS_META_FILE}"],
            coverage=solar_coverage,
            notes=[
                "WattWise uses FINKI's SolarMagix database export. FINKI documents it as newer "
                "than and separate from the files published with the Data in Brief article, so "
                "the article is cited as the related publication; its data files are not used.",
                "Real production of plants in North Macedonia; exact locations are not "
                "published.",
                "A missing or partial daylight hour stays unknown, and a day with an unknown hour "
                "is left out of daily figures. A blank hour with the sun below the horizon "
                "(computed solar elevation) is set to 0, because the inverters stop reporting "
                "after sunset.",
                "Low production on a day usually means clouds, not a fault.",
            ],
        ),
    ]

    return SourcesResponse(
        sources=sources,
        not_used=NOT_USED,
        cleaning=[
            CleaningRule(
                dataset=step.dataset,
                series=step.series,
                rule=step.rule,
                affected_hours=step.affected_hours,
            )
            for step in store.cleaning
        ],
        provenance=_provenance(get_settings().data_dir),
        conventions=[
            "Every value shown is real data from the files above, a calculation on them, or a "
            "clearly labelled estimate. The app contains no synthetic data.",
            "Missing price hours stay missing: they are never filled with 0 or interpolated, and "
            "they are excluded from averages.",
            "Missing solar hours: a missing daylight hour stays unknown (never interpolated), "
            "and a day with an unknown hour is left out of daily figures. A missing night hour, "
            "when the computed sun elevation is below the horizon throughout the hour (checked "
            "every 15 minutes), is set to 0.",
            "Days, hours and weekdays are local time in North Macedonia (Europe/Skopje, CET/CEST); "
            "daylight-saving days have 23 or 25 hours.",
            "All prices are in EUR/MWh; no currency conversion is applied.",
            "Prices and solar production are only combined in the capture-price estimate, on "
            "whole local days where both are complete; the period used and its assumption are "
            "stated with the number.",
        ],
        derived_values=[
            "Calculated: averages, minima, maxima, percentiles, hourly and weekday profiles, "
            "market differences and correlations, daily solar yields (summed from the measured "
            "hourly production).",
            "Estimated: price forecasts and their 80 % range (statistical model, backtested), "
            "the 'usual price' baseline of unusual-event detection, the solar capture price.",
        ],
    )
