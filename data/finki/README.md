# FINKI Energy Time Series: WattWise bundle

These files are an unmodified subset of the
[FINKI Energy Time Series](https://github.com/eftim-magix/finki-time-series-datasets) (Faculty
of Computer Science and Engineering, Ss. Cyril and Methodius University in Skopje, with
Magix.AI), taken at the commit recorded in `SOURCE.json` together with sha256 checksums. Values
are copied verbatim. The only changes are a column subset and gzip compression. WattWise applies
its cleaning rules in memory when it loads the data, and lists them on the Data Sources page.

| File | In the public repository? | Content | Licence and attribution |
|---|---|---|---|
| `day_ahead_prices_hourly.csv.gz` | **Yes** | Hourly day-ahead prices, EUR/MWh, for MK (MEMO), RS (SEEPEX), BG (IBEX), GR (HEnEx), HU (HUPX) and RO (OPCOM). UTC, interval start. | **CC BY 4.0.** Ember, European wholesale electricity price data, based on ENTSO-E Transparency Platform data; prepared by the FINKI Energy Time Series project. Changes: six market columns kept, values unchanged, gzip. |
| `solarmagix_plants_hourly_energy_per_kwp.csv.gz` | **No, download it** (see below) | Hourly PV production of 5 plants in North Macedonia (names masked), per kW of configured inverter capacity (inverter count × inverter rating; FINKI's column name says kWp). From FINKI's SolarMagix database export, which FINKI documents as newer and separate from the files published with the article below. UTC, interval start. | SolarMagix (FINKI, Magix.AI). **No licence or redistribution terms are stated**, only a request to cite the article below, so WattWise does not redistribute it. |
| `solarmagix_plants_meta.csv` | **No, download it** | Plant metadata (configured inverter capacity, coverage, totals) | As above |

## Get the SolarMagix files

The app needs all three files. With Docker (locally or on RepoRun) there is nothing to do: the
backend image runs the download script below at build time and checks the files' sha256
checksums. To run without Docker, download the SolarMagix files from the FINKI repository at
the pinned commit. This also rebuilds the price file byte for byte and rewrites
`SOURCE.json` (only its `prepared_at` time changes):

```bash
cd backend
python -m scripts.prepare_finki_data --download   # Python 3.11+, standard library only
```

## Citation

Please cite the related SolarMagix publication:

> Daskalov, A., Dimitrova, M., Atanasovska, T., Lameski, P., Risteska Stojkoska, B., &
> Zdravevski, E. (2026). SolarMagix: An integrated multi-station photovoltaic and weather dataset
> for solar energy forecasting, fault detection, and anomaly analysis. *Data in Brief*, 67,
> 112830. https://doi.org/10.1016/j.dib.2026.112830

All values are real historical data (measurements, market results and plant metadata), copied
unchanged. None of them are synthetic.
