# Data sources and provenance

All data in WattWise is real and historical. Its origin is the
[FINKI Energy Time Series](https://github.com/eftim-magix/finki-time-series-datasets) (Faculty
of Computer Science and Engineering, Ss. Cyril and Methodius University in Skopje, with
Magix.AI), pinned to commit `c342d2c58b69b3c5d37bdcd140ac62e548e7e19d`.

The app's **Data Sources** page (`GET /api/sources`) shows the live version of everything below:
coverage per series and the exact number of hours each cleaning rule affected.

## Used

### 1. Hourly day-ahead prices (`datasets/energy-prices`)

| | |
|---|---|
| Markets | MK (MEMO), RS (SEEPEX), BG (IBEX), GR (HEnEx), HU (HUPX), RO (OPCOM) |
| Original source | [Ember, European wholesale electricity price data](https://ember-energy.org/data/european-wholesale-electricity-price-data/), based on the ENTSO-E Transparency Platform |
| Licence | CC BY 4.0 (Ember). Attribution to Ember and ENTSO-E is required. |
| Unit | EUR/MWh. After 1 Oct 2025, 15-minute products are averaged to the hour by Ember. |
| Coverage | MK from 11 May 2023 (first MEMO auction). The other markets have longer histories (RS from 2017 after cleaning). All series end on 26 Nov 2026, 23:00 local time. |
| Used for | Dashboard, Price Analysis, comparison, unusual events, forecast, assistant, solar capture price |

### 2. SolarMagix PV plant production (`datasets/solarmagix`)

| | |
|---|---|
| Content | Hourly energy per kW of configured inverter capacity (kWh/kW) for 5 PV plants in North Macedonia (names and locations masked). The capacity is the inverter count × inverter rating from FINKI's export configuration; the DC panel rating is not published. |
| Source | The SolarMagix plant database export (Magix.AI) in the FINKI Energy Time Series, `datasets/solarmagix/processed/` ([FINKI's description of the export](https://github.com/eftim-magix/finki-time-series-datasets/blob/main/datasets/solarmagix/README.md#database-export-hourly-plant-inverter-and-weather-data)). FINKI documents this export as newer and separate from the files published with the *Data in Brief* article; WattWise does not use the article's data files. |
| Related publication (please cite) | Daskalov, A., Dimitrova, M., Atanasovska, T., Lameski, P., Risteska Stojkoska, B., & Zdravevski, E. (2026). *SolarMagix: An integrated multi-station photovoltaic and weather dataset for solar energy forecasting, fault detection, and anomaly analysis.* Data in Brief, 67, 112830. https://doi.org/10.1016/j.dib.2026.112830 |
| Licence | **No licence or redistribution terms are stated** (the FINKI repository has no LICENSE file; the SolarMagix README only asks users to cite the related article). Published for the FINKI / Magix.AI challenge. WattWise therefore does **not** redistribute these files: the public repository leaves them out, and `prepare_finki_data.py --download` fetches them from the FINKI repository. |
| Coverage | Up to 6 Dec 2026, the last complete day. `plant_04` has fewer than 28 complete days and is listed but not analysed. |
| Used for | Dashboard solar indicators, solar capture price (estimate), assistant |

## Bundle (`data/finki/`)

Built by `backend/scripts/prepare_finki_data.py` from the pinned commit. The values are copied
verbatim, without rounding or resampling. `SOURCE.json` records the source paths, the
transformation and sha256 checksums.

| File | Source | Transformation | In the public repository |
|---|---|---|---|
| `day_ahead_prices_hourly.csv.gz` | `datasets/energy-prices/processed/day_ahead_prices_hourly.csv` | The six market columns only; values unchanged; gzip | Yes (CC BY 4.0) |
| `solarmagix_plants_hourly_energy_per_kwp.csv.gz` | `datasets/solarmagix/processed/pv/normalized/plants_hourly_energy_per_kwp.csv` | Unchanged; gzip | No: downloaded by the script |
| `solarmagix_plants_meta.csv` | `datasets/solarmagix/processed/plants_meta.csv` | Unchanged | No: downloaded by the script |

To download the SolarMagix files and rebuild the bundle:
`cd backend && python -m scripts.prepare_finki_data --download` (Python 3.11+, standard library
only; the root README shows a Docker alternative). The price file is rebuilt byte for byte; only
the `prepared_at` time in `SOURCE.json` changes. Raw files go to `data/raw/finki/`, which is
git-ignored.

## Cleaning, applied at load time and reported

| Dataset | Rule | Why |
|---|---|---|
| Prices, RS | Values before 2017-01-01 removed (743 hours) | The first weeks repeat one constant placeholder |
| Prices, MK | Whole local days published as exactly 0 EUR/MWh treated as missing (4 days, 96 hours) | A whole day at exactly 0 is a publication gap, not a price |
| Solar | Hours above 1.2 kWh/kW removed | Meter-counter artefacts documented by FINKI |
| Solar | Daylight hours whose meter missed more than 6 minutes treated as unknown | The value would undercount production |
| Solar | Blank hours with the sun below the horizon set to 0 | Inverters stop reporting after sunset. Sun position uses the NOAA equations at 41.6° N, 21.7° E. |

Missing values are never interpolated. Missing prices and missing or partial daylight solar hours
stay unknown; a solar day with an unknown hour is left out of daily figures. The only values
filled in are blank solar hours with the sun below the horizon (computed solar elevation),
which are set to 0.

## Considered but not used

- **MEPSO balancing data (imbalance prices, aFRR / mFRR).** A different product from day-ahead
  prices, and not needed for the current features. A natural next step would be the imbalance
  cost of solar forecasts.
- **ENTSO-E hourly load, generation and flows.** Ends in June 2026. North Macedonia's load has
  9.6% missing hours and whole days reported as 0.
- **SolarMagix inverter-level data and Open-Meteo weather.** Large files (48–95 MB each). Weather
  would be the main input for a future solar forecast.
- **Low Carbon London smart-meter data (2011–2014).** London household consumption. It says
  nothing about Macedonian prices or solar production, so it would add no value. It is not used,
  and nothing in the app presents London data as Macedonian.

## Rules for adding a source

1. Inspect the structure, size, time zone, unit, resolution and licence first.
2. Copy only the needed columns, verbatim, and record the commit and checksums in `SOURCE.json`.
3. Add a `DataSource` entry in `backend/app/services/sources.py`, with licence, attribution,
   coverage and what it is used for.
4. Do not combine it with other data unless units, time zones and resolution are compatible.
   State the assumption next to every combined number.
