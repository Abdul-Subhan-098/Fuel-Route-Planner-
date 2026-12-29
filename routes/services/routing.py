import os

import requests
from django.conf import settings
from django.core.cache import cache

ROUTING_URL = (
    "https://api.heigit.org/openrouteservice/v2/directions/driving-car/geojson"
)
REQUEST_TIMEOUT = 30
CACHE_TTL_SECONDS = 60 * 60 * 6
SESSION = requests.Session()


class RoutingError(Exception):
    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


def _cache_key(start: dict, finish: dict) -> str:
    return (
        "route:v2:"
        f"{start['longitude']:.5f},{start['latitude']:.5f}:"
        f"{finish['longitude']:.5f},{finish['latitude']:.5f}"
    )


def fetch_driving_route(start: dict, finish: dict) -> dict:
    cache_key = _cache_key(start, finish)
    cached = cache.get(cache_key)
    if cached:
        return {**cached, "cached": True}

    api_key = os.getenv("OPENROUTESERVICE_API_KEY") or getattr(
        settings, "OPENROUTESERVICE_API_KEY", ""
    )
    if not api_key:
        raise RoutingError(
            "OpenRouteService API key is not configured.",
            status_code=500,
        )

    try:
        response = SESSION.post(
            ROUTING_URL,
            headers={
                "Authorization": api_key,
                "Content-Type": "application/json",
            },
            json={
                "coordinates": [
                    [start["longitude"], start["latitude"]],
                    [finish["longitude"], finish["latitude"]],
                ],
                "instructions": False,
                "geometry_simplify": True,
            },
            timeout=REQUEST_TIMEOUT,
        )
    except requests.Timeout as exc:
        raise RoutingError("The routing service timed out.") from exc
    except requests.RequestException as exc:
        raise RoutingError("The routing service is unavailable.") from exc

    if response.status_code == 404:
        raise RoutingError(
            "No driving route was found between those locations.",
            status_code=400,
        )
    if response.status_code >= 400:
        raise RoutingError("The routing service rejected the request.")

    payload = response.json()
    features = payload.get("features") or []
    if not features:
        raise RoutingError(
            "No driving route was found between those locations.",
            status_code=400,
        )

    feature = features[0]
    geometry = feature.get("geometry") or {}
    coordinates = geometry.get("coordinates") or []
    properties = feature.get("properties") or {}
    summary = properties.get("summary") or {}

    if geometry.get("type") != "LineString" or len(coordinates) < 2:
        raise RoutingError("The routing service returned an invalid route.")

    distance_meters = float(summary.get("distance") or 0)
    duration_seconds = float(summary.get("duration") or 0)
    if distance_meters <= 0:
        raise RoutingError("The routing service returned an empty route.")

    result = {
        "distance_meters": distance_meters,
        "distance_miles": distance_meters / 1609.344,
        "duration_seconds": duration_seconds,
        "geometry": {
            "type": "LineString",
            "coordinates": [
                [round(pair[0], 5), round(pair[1], 5)]
                for pair in coordinates
            ],
        },
        "cached": False,
    }
    cache.set(cache_key, result, CACHE_TTL_SECONDS)
    return result
