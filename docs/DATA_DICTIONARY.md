# Data dictionary

## Bundle files (`data/finki/`)

The price file is in the repository. The two SolarMagix files are downloaded with
`backend/scripts/prepare_finki_data.py --download` (see the root README, "Get the data").

### `day_ahead_prices_hourly.csv.gz`

| Column | Type | Meaning |
|---|---|---|
| `timestamp_utc` | ISO 8601, UTC | Start of the delivery hour |
| `price_MK_eur_per_mwh` | float, nullable | MEMO day-ahead price, EUR/MWh |
| `price_RS_eur_per_mwh` | float, nullable | SEEPEX day-ahead price |
| `price_BG_eur_per_mwh` | float, nullable | IBEX day-ahead price |
| `price_GR_eur_per_mwh` | float, nullable | HEnEx day-ahead price |
| `price_HU_eur_per_mwh` | float, nullable | HUPX day-ahead price |
| `price_RO_eur_per_mwh` | float, nullable | OPCOM day-ahead price |

Prices can be negative. A blank cell means the source has no price for that hour.

### `solarmagix_plants_hourly_energy_per_kwp.csv.gz`

| Column | Type | Meaning |
|---|---|---|
| `timestamp_utc` | ISO 8601, UTC | Start of the hour |
| `plant` | string | Masked plant id (`plant_01` … `plant_05`) |
| `capacity_kw` | float | Configured inverter capacity, kW: inverter count × inverter rating, from FINKI's export configuration. The DC panel rating is not published. |
| `pv_kwh_per_kwp` | float, nullable | Energy produced in the hour per kW of configured inverter capacity, kWh/kW (equal to the hour's capacity factor). FINKI's column name says kWp; the divisor is `capacity_kw`. |
| `pv_missing_seconds` | int | Seconds of the hour without a meter reading |

### `solarmagix_plants_meta.csv`

One row per plant: first and last hour, capacity, inverter count, and production totals as
published by FINKI. WattWise uses `plant` and `capacity_kw`.

## Derived values

| Value | Definition | Basis |
|---|---|---|
| Daily average price | Mean of the hours with a price on the local day | calculated |
| Peak / off-peak average | Mon–Fri 08:00–20:00 local time vs all other hours | calculated |
| Hourly profile | Per local hour of the day: mean, 10th and 90th percentile; weekday and weekend means | calculated |
| Change vs previous day / 7 days | (latest day average − reference average) / \|reference average\|, in % | calculated |
| Market difference | Market average − reference average, over the common hours | calculated |
| Share of cheaper hours | Share of common hours in which the market was below the reference | calculated |
| Correlation | Pearson r of hourly prices over the common hours | calculated |
| Usual price | Median of the same weekday and hour over the previous 4 weeks | estimated |
| z-score | (price − usual price) / rolling 14-day scale of the deviations | calculated |
| Forecast and 80% range | See [ARCHITECTURE.md](ARCHITECTURE.md#forecast-servicesforecastingpy) | estimated |
| MAE / skill | Mean absolute backtest error; 1 − MAE / benchmark MAE | calculated |
| Daily solar yield | Sum of the measured hourly kWh/kW over a complete local day | calculated |
| Capacity factor (day) | Daily yield / 24 h, relative to the configured inverter capacity | calculated |
| Capture price | Σ(production × price) / Σ production over whole local days on which both datasets are complete. The response gives the days used (`first_day`, `last_day`, `days`) and `hours`. | estimated |
| Capture rate | Capture price / average price of the same hours | estimated |

## API conventions

- **Dates** (`start`, `end`, `as_of`, `date`) are local calendar days, `YYYY-MM-DD`, in
  Europe/Skopje. `end` is inclusive.
- **Timestamps** are ISO 8601 with the local offset, for example `2026-11-26T19:00:00+01:00`,
  and give the start of the hour.
- **Units:** prices in EUR/MWh, solar in kWh/kW (kWh per kW of configured inverter capacity;
  API field names keep FINKI's `kwh_per_kwp` spelling). Units are stated in every response that
  carries values.
- **Periods** in responses (`period`) give `start`, `end`, `days` and `is_full_history`.
  - A requested range is clipped to the data.
  - A range with `start` after `end` returns `invalid_request`.
  - A range entirely outside the data returns `insufficient_data`.
