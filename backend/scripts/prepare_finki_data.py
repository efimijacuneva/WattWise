"""Build the small dataset bundle in data/finki/ from the FINKI Energy Time Series repository.

The public WattWise repository contains the day-ahead price bundle but not the SolarMagix files,
which have no stated redistribution licence. Run this script once after cloning to download
them from the FINKI repository (pinned commit below); it also documents and reproduces how the
whole bundle was made. It needs Python 3.11+ and only the standard library.

    cd backend
    python -m scripts.prepare_finki_data --download   # fetch the 3 source files (~13 MB)
    python -m scripts.prepare_finki_data              # rebuild data/finki/ from data/raw/finki/

What it does, without changing any value:
* day-ahead prices: keeps ``timestamp_utc`` and the columns of six markets (MK, RS, BG, GR, HU,
  RO); the text of every cell is copied unchanged, then gzip-compressed;
* SolarMagix plant production (kWh/kWp) and plant metadata: copied unchanged (gzip for the
  production table);
* writes SOURCE.json with the repository commit, the source paths and SHA-256 checksums.

Cleaning (placeholder zero days, meter artefacts, night hours) happens when the app loads the
bundle, in app/data/cleaning.py, and is reported on the Data Sources page.
"""

import argparse
import csv
import gzip
import hashlib
import io
import json
import shutil
import sys
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

REPOSITORY = "https://github.com/eftim-magix/finki-time-series-datasets"
COMMIT = "c342d2c58b69b3c5d37bdcd140ac62e548e7e19d"  # main on 2026-12-10
RAW_BASE = f"https://raw.githubusercontent.com/eftim-magix/finki-time-series-datasets/{COMMIT}"

SOURCES = {
    "day_ahead_prices_hourly.csv": "datasets/energy-prices/processed/day_ahead_prices_hourly.csv",
    "plants_hourly_energy_per_kwp.csv": (
        "datasets/solarmagix/processed/pv/normalized/plants_hourly_energy_per_kwp.csv"
    ),
    "plants_meta.csv": "datasets/solarmagix/processed/plants_meta.csv",
}
PRICE_COLUMNS = ["timestamp_utc"] + [
    f"price_{code}_eur_per_mwh" for code in ("MK", "RS", "BG", "GR", "HU", "RO")
]

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RAW_DIR = ROOT / "data" / "raw" / "finki"
DEFAULT_OUT_DIR = ROOT / "data" / "finki"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download(raw_dir: Path, force: bool) -> None:
    raw_dir.mkdir(parents=True, exist_ok=True)
    for name, source in SOURCES.items():
        target = raw_dir / name
        if target.exists() and not force:
            print(f"skip   {name} (exists; use --force to download again)")
            continue
        url = f"{RAW_BASE}/{source}"
        print(f"fetch  {url}")
        request = urllib.request.Request(url, headers={"User-Agent": "wattwise-data-prep"})
        with urllib.request.urlopen(request, timeout=120) as response:  # noqa: S310 (fixed host)
            data = response.read()
        target.write_bytes(data)


def write_gzip(target: Path, text_bytes: bytes) -> None:
    # mtime=0 keeps the output byte-identical between runs.
    with target.open("wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as gz:
        gz.write(text_bytes)


def build(raw_dir: Path, out_dir: Path) -> None:
    missing = [name for name in SOURCES if not (raw_dir / name).exists()]
    if missing:
        sys.exit(f"Missing source files in {raw_dir}: {', '.join(missing)}. Use --download.")
    out_dir.mkdir(parents=True, exist_ok=True)

    # Prices: column subset, cell text unchanged.
    buffer = io.StringIO()
    with (raw_dir / "day_ahead_prices_hourly.csv").open(newline="", encoding="utf-8") as source:
        reader = csv.DictReader(source)
        absent = [c for c in PRICE_COLUMNS if c not in (reader.fieldnames or [])]
        if absent:
            sys.exit(f"Unexpected price file layout, missing columns: {absent}")
        writer = csv.DictWriter(buffer, fieldnames=PRICE_COLUMNS, lineterminator="\n")
        writer.writeheader()
        price_rows = 0
        for row in reader:
            writer.writerow({column: row[column] for column in PRICE_COLUMNS})
            price_rows += 1
    write_gzip(out_dir / "day_ahead_prices_hourly.csv.gz", buffer.getvalue().encode("utf-8"))

    solar_bytes = (raw_dir / "plants_hourly_energy_per_kwp.csv").read_bytes()
    write_gzip(out_dir / "solarmagix_plants_hourly_energy_per_kwp.csv.gz", solar_bytes)
    shutil.copyfile(raw_dir / "plants_meta.csv", out_dir / "solarmagix_plants_meta.csv")

    manifest = {
        "repository": REPOSITORY,
        "commit": COMMIT,
        "prepared_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "files": {
            "day_ahead_prices_hourly.csv.gz": {
                "source": SOURCES["day_ahead_prices_hourly.csv"],
                "source_sha256": sha256(raw_dir / "day_ahead_prices_hourly.csv"),
                "rows": price_rows,
                "columns": PRICE_COLUMNS,
                "transformation": "column subset, values unchanged, gzip",
            },
            "solarmagix_plants_hourly_energy_per_kwp.csv.gz": {
                "source": SOURCES["plants_hourly_energy_per_kwp.csv"],
                "source_sha256": sha256(raw_dir / "plants_hourly_energy_per_kwp.csv"),
                "rows": solar_bytes.count(b"\n") - 1,
                "transformation": "unchanged, gzip",
            },
            "solarmagix_plants_meta.csv": {
                "source": SOURCES["plants_meta.csv"],
                "source_sha256": sha256(raw_dir / "plants_meta.csv"),
                "transformation": "unchanged",
            },
        },
    }
    (out_dir / "SOURCE.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    for path in sorted(out_dir.iterdir()):
        print(f"wrote  {path.relative_to(ROOT)} ({path.stat().st_size / 1024:.0f} KiB)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--download", action="store_true", help="fetch the source files first")
    parser.add_argument("--force", action="store_true", help="download even if files exist")
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    args = parser.parse_args()
    if args.download:
        download(args.raw_dir, args.force)
    build(args.raw_dir, args.out_dir)


if __name__ == "__main__":
    main()
