from functools import lru_cache

from pyproj import Transformer
from shapely import LineString, STRtree, points

from routes.constants import METERS_PER_MILE
from routes.services.catalog import load_fuel_stations

PROJECTOR = Transformer.from_crs(
    "EPSG:4326",
    "EPSG:5070",
    always_xy=True,
)
MATCH_SIMPLIFY_METERS = 400


@lru_cache(maxsize=1)
def get_station_spatial_index():
    stations = load_fuel_stations()
    longitudes = [station["longitude"] for station in stations]
    latitudes = [station["latitude"] for station in stations]
    xs, ys = PROJECTOR.transform(longitudes, latitudes)
    geometries = points(xs, ys)
    return stations, geometries, STRtree(geometries)


def _project_route(coordinates: list[list[float]]) -> LineString:
    longitudes = [pair[0] for pair in coordinates]
    latitudes = [pair[1] for pair in coordinates]
    xs, ys = PROJECTOR.transform(longitudes, latitudes)
    return LineString(zip(xs, ys))


def find_stations_near_route(
    coordinates: list[list[float]],
    stations: tuple[dict, ...] | list[dict],
    route_distance_miles: float,
    corridor_miles: float,
) -> list[dict]:
    if len(coordinates) < 2:
        raise ValueError("Route geometry is missing.")

    indexed_stations, geometries, tree = get_station_spatial_index()
    if stations is not indexed_stations and len(stations) != len(indexed_stations):
        indexed_stations = tuple(stations)
        longitudes = [station["longitude"] for station in indexed_stations]
        latitudes = [station["latitude"] for station in indexed_stations]
        xs, ys = PROJECTOR.transform(longitudes, latitudes)
        geometries = points(xs, ys)
        tree = STRtree(geometries)

    projected_route = _project_route(coordinates)
    match_route = projected_route.simplify(
        MATCH_SIMPLIFY_METERS,
        preserve_topology=False,
    )
    projected_length_miles = projected_route.length / METERS_PER_MILE
    if projected_length_miles <= 0:
        raise ValueError("Route geometry is invalid.")

    scale = route_distance_miles / projected_length_miles
    corridor_meters = corridor_miles * METERS_PER_MILE
    candidate_indexes = tree.query(match_route.buffer(corridor_meters))

    nearby = []
    for index in candidate_indexes:
        station_index = int(index)
        point = geometries[station_index]
        distance_meters = match_route.distance(point)
        if distance_meters > corridor_meters:
            continue

        route_position = (
            match_route.project(point) / METERS_PER_MILE
        ) * scale
        if route_position <= 0 or route_position >= route_distance_miles:
            continue

        nearby.append(
            {
                **indexed_stations[station_index],
                "distance_from_route_miles": round(
                    distance_meters / METERS_PER_MILE, 2
                ),
                "route_position_miles": round(route_position, 2),
            }
        )

    nearby.sort(key=lambda station: station["route_position_miles"])
    return nearby
