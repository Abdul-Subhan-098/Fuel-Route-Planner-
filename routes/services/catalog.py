import csv
import logging
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from django.conf import settings

from routes.constants import CANADIAN_PROVINCES
from routes.services.fuel_validation import validate_fuel_record
from routes.services.names import compact_place_name, normalize_place_name

logger = logging.getLogger(__name__)

FUEL_CSV = Path(settings.BASE_DIR) / "data" / "fuel-prices-for-be-assessment.csv"
CITIES_CSV = Path(settings.BASE_DIR) / "data" / "uscities.csv"


def _load_city_index() -> tuple[dict, dict]:
    if not CITIES_CSV.exists():
        raise FileNotFoundError("US cities gazetteer was not found.")

    by_name: dict[tuple[str, str], tuple[float, float, float]] = {}
    by_compact: dict[tuple[str, str], tuple[float, float, float]] = {}

    with CITIES_CSV.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            state = (row.get("state_id") or "").strip().upper()
            if not state:
                continue
            try:
                latitude = float(row["lat"])
                longitude = float(row["lng"])
            except (KeyError, TypeError, ValueError):
                continue
            population = float(row.get("population") or 0)
            record = (latitude, longitude, population)
            for raw_name in {row.get("city"), row.get("city_ascii")}:
                if not raw_name:
                    continue
                name_key = (normalize_place_name(raw_name), state)
                compact_key = (compact_place_name(raw_name), state)
                previous = by_name.get(name_key)
                if previous is None or population > previous[2]:
                    by_name[name_key] = record
                previous = by_compact.get(compact_key)
                if previous is None or population > previous[2]:
                    by_compact[compact_key] = record

    return by_name, by_compact


def geocode_city_state(city: str, state: str) -> tuple[float, float] | None:
    by_name, by_compact = get_city_index()
    state_code = state.strip().upper()
    match = by_name.get((normalize_place_name(city), state_code))
    if match is None:
        match = by_compact.get((compact_place_name(city), state_code))
    if match is None:
        return None
    return match[0], match[1]


@lru_cache(maxsize=1)
def get_city_index() -> tuple[dict, dict]:
    return _load_city_index()


def _merge_station(existing: dict | None, record: dict) -> dict:
    if existing is None:
        return record
    if record["retail_price"] < existing["retail_price"]:
        return record
    return existing


@lru_cache(maxsize=1)
def load_fuel_stations() -> tuple[dict, ...]:
    if not FUEL_CSV.exists():
        raise FileNotFoundError("Fuel price CSV file was not found.")

    merged: dict[str, dict] = {}
    skipped_canada = 0
    skipped_unmatched = 0

    with FUEL_CSV.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError("Fuel price CSV headers are missing.")

        for row_number, row in enumerate(reader, start=2):
            try:
                record = validate_fuel_record(row)
            except (ValueError, TypeError) as exc:
                raise ValueError(
                    f"Invalid CSV record at row {row_number}: {exc}"
                ) from exc

            if record["state"] in CANADIAN_PROVINCES:
                skipped_canada += 1
                continue

            coordinates = geocode_city_state(record["city"], record["state"])
            if coordinates is None:
                skipped_unmatched += 1
                continue

            record["latitude"] = coordinates[0]
            record["longitude"] = coordinates[1]
            merged[record["truckstop_id"]] = _merge_station(
                merged.get(record["truckstop_id"]),
                record,
            )

    stations = tuple(
        sorted(
            merged.values(),
            key=lambda station: (
                station["state"],
                station["city"],
                station["truckstop_id"],
            ),
        )
    )
    logger.info(
        "Loaded %s US fuel stations (%s Canadian rows skipped, %s unmatched cities).",
        len(stations),
        skipped_canada,
        skipped_unmatched,
    )
    return stations


def serialize_station(station: dict) -> dict:
    price = station["retail_price"]
    if isinstance(price, Decimal):
        price = float(price)
    payload = {
        "truckstop_id": station["truckstop_id"],
        "name": station["truckstop_name"],
        "address": station["address"],
        "city": station["city"],
        "state": station["state"],
        "retail_price": round(float(price), 3),
        "latitude": station["latitude"],
        "longitude": station["longitude"],
    }
    for key in (
        "route_position_miles",
        "distance_from_route_miles",
        "gallons",
        "cost",
    ):
        if key in station:
            payload[key] = station[key]
    return payload
