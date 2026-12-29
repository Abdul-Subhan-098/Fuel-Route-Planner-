import re

from routes.constants import USA_BOUNDING_BOXES, US_STATE_CODES, US_STATE_NAMES
from routes.services.catalog import geocode_city_state

_COORDINATE_PAIR = re.compile(
    r"^\s*([+-]?\d+(?:\.\d+)?)\s*[, ]\s*([+-]?\d+(?:\.\d+)?)\s*$"
)


class LocationError(ValueError):
    pass


def is_within_usa(latitude: float, longitude: float) -> bool:
    for min_lat, max_lat, min_lng, max_lng in USA_BOUNDING_BOXES:
        if min_lat <= latitude <= max_lat and min_lng <= longitude <= max_lng:
            return True
    return False


def _as_float_pair(first, second) -> tuple[float, float]:
    try:
        return float(first), float(second)
    except (TypeError, ValueError) as exc:
        raise LocationError("Coordinates must be numeric.") from exc


def _from_lon_lat(longitude: float, latitude: float) -> dict:
    if not is_within_usa(latitude, longitude):
        raise LocationError("Locations must be within the USA.")
    return {
        "query": f"{latitude:.5f},{longitude:.5f}",
        "label": f"{latitude:.5f}, {longitude:.5f}",
        "latitude": latitude,
        "longitude": longitude,
        "source": "coordinates",
    }


def _parse_coordinate_values(first, second) -> dict:
    value_a, value_b = _as_float_pair(first, second)
    # US latitudes are positive and longitudes are negative, so order is unambiguous.
    if value_a < 0 < value_b:
        return _from_lon_lat(value_a, value_b)
    if value_b < 0 < value_a:
        return _from_lon_lat(value_b, value_a)
    raise LocationError(
        "Coordinate pairs must contain a US latitude and longitude."
    )


def _parse_place_name(value: str) -> dict:
    text = " ".join(value.replace(";", ",").split())
    if "," in text:
        city_part, state_part = [part.strip() for part in text.split(",", 1)]
    else:
        parts = text.rsplit(" ", 1)
        if len(parts) != 2:
            raise LocationError(
                'Use "City, ST" or a latitude/longitude pair for USA locations.'
            )
        city_part, state_part = parts[0].strip(), parts[1].strip()

    state_code = US_STATE_NAMES.get(state_part.casefold(), state_part.upper())
    if state_code not in US_STATE_CODES:
        raise LocationError("Locations must include a valid US state.")
    if not city_part:
        raise LocationError("City name is required.")

    coordinates = geocode_city_state(city_part, state_code)
    if coordinates is None:
        raise LocationError(
            f'Could not find "{city_part}, {state_code}" in the USA.'
        )

    latitude, longitude = coordinates
    if not is_within_usa(latitude, longitude):
        raise LocationError("Locations must be within the USA.")

    return {
        "query": f"{city_part}, {state_code}",
        "label": f"{city_part}, {state_code}",
        "city": city_part,
        "state": state_code,
        "latitude": latitude,
        "longitude": longitude,
        "source": "gazetteer",
    }


def resolve_location(value) -> dict:
    if isinstance(value, dict):
        if {"lat", "lng"} <= value.keys():
            return _parse_coordinate_values(value["lng"], value["lat"])
        if {"latitude", "longitude"} <= value.keys():
            return _parse_coordinate_values(value["longitude"], value["latitude"])
        raise LocationError("Location objects must include latitude and longitude.")

    if isinstance(value, (list, tuple)):
        if len(value) != 2:
            raise LocationError("Coordinate arrays must contain two numbers.")
        return _parse_coordinate_values(value[0], value[1])

    if isinstance(value, str):
        text = value.strip()
        if not text:
            raise LocationError("Location cannot be empty.")
        coordinate_match = _COORDINATE_PAIR.match(text)
        if coordinate_match:
            return _parse_coordinate_values(
                coordinate_match.group(1),
                coordinate_match.group(2),
            )
        return _parse_place_name(text)

    raise LocationError(
        'Each location must be "City, ST", a coordinate pair, or an object with lat/lng.'
    )
