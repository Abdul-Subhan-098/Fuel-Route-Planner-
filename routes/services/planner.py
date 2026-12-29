import logging
import time

from django.core.cache import cache

from routes.constants import DEFAULT_CORRIDOR_MILES, FALLBACK_CORRIDOR_MILES
from routes.services.catalog import load_fuel_stations, serialize_station
from routes.services.corridor import find_stations_near_route
from routes.services.locations import LocationError, resolve_location
from routes.services.optimizer import FuelPlanError, optimize_fuel_stops
from routes.services.routing import RoutingError, fetch_driving_route

logger = logging.getLogger(__name__)
PLAN_CACHE_TTL_SECONDS = 60 * 60 * 6


class PlannerError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.status_code = status_code


def _plan_cache_key(start: dict, finish: dict) -> str:
    return (
        "plan:v6:"
        f"{start['longitude']:.5f},{start['latitude']:.5f}:"
        f"{finish['longitude']:.5f},{finish['latitude']:.5f}"
    )


def _map_url(start: dict, finish: dict) -> str:
    return (
        "/api/route/map/"
        f"?start={start['query']}&finish={finish['query']}"
    )


def plan_route(start_value, finish_value) -> dict:
    started = time.perf_counter()
    try:
        start = resolve_location(start_value)
        finish = resolve_location(finish_value)
    except LocationError as exc:
        raise PlannerError(str(exc), status_code=400) from exc

    if (
        abs(start["latitude"] - finish["latitude"]) < 1e-5
        and abs(start["longitude"] - finish["longitude"]) < 1e-5
    ):
        raise PlannerError("Start and finish must be different locations.")

    cache_key = _plan_cache_key(start, finish)
    cached = cache.get(cache_key)
    if cached:
        cached = {
            **cached,
            "cached": True,
            "routing_api_calls": 0,
            "timing_ms": round((time.perf_counter() - started) * 1000, 1),
        }
        return cached

    routing_started = time.perf_counter()
    try:
        route = fetch_driving_route(start, finish)
        stations = load_fuel_stations()
    except RoutingError as exc:
        raise PlannerError(str(exc), status_code=exc.status_code) from exc
    except FileNotFoundError as exc:
        raise PlannerError(str(exc), status_code=500) from exc
    routing_ms = (time.perf_counter() - routing_started) * 1000

    matching_started = time.perf_counter()
    corridor_used = DEFAULT_CORRIDOR_MILES
    nearby = find_stations_near_route(
        route["geometry"]["coordinates"],
        stations,
        route["distance_miles"],
        corridor_used,
    )
    matching_ms = (time.perf_counter() - matching_started) * 1000

    optimizing_started = time.perf_counter()
    try:
        fuel_plan = optimize_fuel_stops(route["distance_miles"], nearby)
    except FuelPlanError:
        corridor_used = FALLBACK_CORRIDOR_MILES
        nearby = find_stations_near_route(
            route["geometry"]["coordinates"],
            stations,
            route["distance_miles"],
            corridor_used,
        )
        matching_ms = (time.perf_counter() - matching_started) * 1000
        try:
            fuel_plan = optimize_fuel_stops(route["distance_miles"], nearby)
        except FuelPlanError as exc:
            raise PlannerError(str(exc), status_code=422) from exc
    optimizing_ms = (time.perf_counter() - optimizing_started) * 1000

    result = {
        "start": start,
        "finish": finish,
        "route": {
            "distance_miles": round(route["distance_miles"], 2),
            "duration_minutes": round(route["duration_seconds"] / 60, 1),
            "geometry": route["geometry"],
        },
        "fuel_stops": [serialize_station(stop) for stop in fuel_plan["fuel_stops"]],
        "total_fuel_cost": fuel_plan["total_fuel_cost"],
        "total_gallons_purchased": fuel_plan["total_gallons_purchased"],
        "trip_gallons": fuel_plan["trip_gallons"],
        "vehicle": {
            "max_range_miles": 500,
            "miles_per_gallon": 10,
            "starting_tank": "full",
        },
        "assumptions": {
            "starting_tank_billed": False,
            "station_location": "city centroid",
            "corridor_miles": corridor_used,
            "duplicate_station_prices": "lowest listed price",
        },
        "map_url": _map_url(start, finish),
        "map": {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {"role": "route"},
                    "geometry": route["geometry"],
                },
                {
                    "type": "Feature",
                    "properties": {
                        "role": "start",
                        "label": start["label"],
                    },
                    "geometry": {
                        "type": "Point",
                        "coordinates": [start["longitude"], start["latitude"]],
                    },
                },
                {
                    "type": "Feature",
                    "properties": {
                        "role": "finish",
                        "label": finish["label"],
                    },
                    "geometry": {
                        "type": "Point",
                        "coordinates": [finish["longitude"], finish["latitude"]],
                    },
                },
                *[
                    {
                        "type": "Feature",
                        "properties": {
                            "role": "fuel_stop",
                            "stop_number": index,
                            "name": stop["truckstop_name"],
                            "price": float(stop["retail_price"]),
                            "gallons": stop["gallons"],
                            "cost": stop["cost"],
                        },
                        "geometry": {
                            "type": "Point",
                            "coordinates": [
                                stop["longitude"],
                                stop["latitude"],
                            ],
                        },
                    }
                    for index, stop in enumerate(fuel_plan["fuel_stops"], start=1)
                ],
            ],
        },
        "cached": False,
        "routing_api_calls": 0 if route.get("cached") else 1,
        "timing_ms": round((time.perf_counter() - started) * 1000, 1),
        "timing": {
            "routing_ms": round(routing_ms, 1),
            "matching_ms": round(matching_ms, 1),
            "optimizing_ms": round(optimizing_ms, 1),
        },
    }
    cache.set(cache_key, result, PLAN_CACHE_TTL_SECONDS)
    logger.info(
        "Planned %s -> %s in %.1f ms with %s stops.",
        start["label"],
        finish["label"],
        result["timing_ms"],
        len(result["fuel_stops"]),
    )
    return result
