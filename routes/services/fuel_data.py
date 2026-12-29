
import csv
from decimal import Decimal, InvalidOperation
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[2]

FUEL_CSV_PATH = (
    BASE_DIR / "data" / "fuel-prices-for-be-assessment.csv"
)

REQUIRED_COLUMNS = {
    "OPIS Truckstop ID",
    "Truckstop Name",
    "Address",
    "City",
    "State",
    "Rack ID",
    "Retail Price",
}


def load_fuel_stations():
    """Load, validate and deduplicate fuel station records."""

    if not FUEL_CSV_PATH.is_file():
        raise FileNotFoundError(
            f"Fuel dataset not found: {FUEL_CSV_PATH}"
        )

    stations = []
    seen_stations = set()

    with FUEL_CSV_PATH.open(
        mode="r",
        encoding="utf-8-sig",
        newline=""
    ) as csv_file:

        reader = csv.DictReader(csv_file)

        if not reader.fieldnames:
            raise ValueError("Fuel CSV is empty or missing headers.")

        reader.fieldnames = [
            column.strip() for column in reader.fieldnames
        ]

        missing_columns = REQUIRED_COLUMNS - set(reader.fieldnames)

        if missing_columns:
            raise ValueError(
                f"Missing CSV columns: {', '.join(sorted(missing_columns))}"
            )

        for row in reader:
            if not row or None in row:
                continue

            try:
                station_id = (row.get("OPIS Truckstop ID") or "").strip()
                name = (row.get("Truckstop Name") or "").strip()
                address = (row.get("Address") or "").strip()
                city = (row.get("City") or "").strip()
                state = (row.get("State") or "").strip()
                rack_id = (row.get("Rack ID") or "").strip()

                if not all([
                    station_id,
                    name,
                    address,
                    city,
                    state
                ]):
                    continue

                price = Decimal(
                    (row.get("Retail Price") or "").strip()
                )

                if not price.is_finite() or price <= 0:
                    continue

            except (InvalidOperation, ValueError, AttributeError):
                continue

            # Identify duplicate records for the same station/rack.
            unique_key = (
                station_id,
                address.casefold(),
                city.casefold(),
                state.casefold(),
                rack_id,
            )

            if unique_key in seen_stations:
                continue

            seen_stations.add(unique_key)

            stations.append({
                "id": station_id,
                "name": name,
                "address": address,
                "city": city,
                "state": state,
                "rack_id": rack_id,
                "price": price,
            })

    return stations
