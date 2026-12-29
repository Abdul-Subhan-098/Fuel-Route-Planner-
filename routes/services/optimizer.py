from decimal import Decimal, ROUND_HALF_UP

from routes.constants import (
    FUEL_EFFICIENCY_MPG,
    MAX_RANGE_MILES,
    TANK_GALLONS,
    THREEPLACES,
    TWOPLACES,
    ZERO,
)


class FuelPlanError(ValueError):
    pass


EXTRA_STOP_ALLOWANCE = 1
INF_STOPS = 10**9


def _as_decimal(value) -> Decimal:
    return Decimal(str(value))


def _money(value: Decimal) -> float:
    return float(value.quantize(TWOPLACES, rounding=ROUND_HALF_UP))


def _gallons(value: Decimal) -> float:
    return float(value.quantize(THREEPLACES, rounding=ROUND_HALF_UP))


def _price(station: dict) -> Decimal:
    return _as_decimal(station["retail_price"])


def _dedupe_stations(stations: list[dict]) -> list[dict]:
    best_by_mile: dict[float, dict] = {}
    for station in stations:
        mile = round(float(station["route_position_miles"]), 2)
        current = best_by_mile.get(mile)
        if current is None or _price(station) < _price(current):
            best_by_mile[mile] = {**station, "route_position_miles": mile}
    return [best_by_mile[mile] for mile in sorted(best_by_mile)]


def _build_stop(station: dict, gallons: Decimal, cost: Decimal) -> dict:
    return {
        **station,
        "gallons": _gallons(gallons),
        "cost": _money(cost),
        "retail_price": float(station["retail_price"]),
        "route_position_miles": round(float(station["route_position_miles"]), 2),
        "distance_from_route_miles": station.get("distance_from_route_miles", 0),
    }


def _purchase_for_miles(miles: float, price: Decimal) -> tuple[Decimal, Decimal]:
    gallons = _as_decimal(max(0.0, miles)) / _as_decimal(FUEL_EFFICIENCY_MPG)
    return gallons, gallons * price


def _leg_cost(miles: float, price: float) -> float:
    return max(0.0, miles) / FUEL_EFFICIENCY_MPG * price


def _reachable_indexes(candidates: list[dict], start_index: int) -> range:
    start_mile = (
        0.0 if start_index < 0 else candidates[start_index]["route_position_miles"]
    )
    end_index = start_index + 1
    limit = start_mile + MAX_RANGE_MILES
    while (
        end_index < len(candidates)
        and candidates[end_index]["route_position_miles"] <= limit + 1e-9
    ):
        end_index += 1
    return range(start_index + 1, end_index)


def _minimum_finish_stops(candidates: list[dict], destination_miles: float) -> int:
    count = len(candidates)
    fill_stops = [INF_STOPS] * count
    for index in _reachable_indexes(candidates, -1):
        fill_stops[index] = 1

    for index, stops in enumerate(fill_stops):
        if stops == INF_STOPS:
            continue
        for next_index in _reachable_indexes(candidates, index):
            fill_stops[next_index] = min(fill_stops[next_index], stops + 1)

    best = INF_STOPS
    for index in _reachable_indexes(candidates, -1):
        if destination_miles - candidates[index]["route_position_miles"] <= (
            MAX_RANGE_MILES + 1e-9
        ):
            best = min(best, 1)

    for index, stops in enumerate(fill_stops):
        if stops == INF_STOPS:
            continue
        for last_index in _reachable_indexes(candidates, index):
            if destination_miles - candidates[last_index]["route_position_miles"] <= (
                MAX_RANGE_MILES + 1e-9
            ):
                best = min(best, stops + 1)

    return best


def optimize_fuel_stops(
    route_distance_miles: float,
    stations: list[dict],
) -> dict:
    if route_distance_miles <= 0:
        raise FuelPlanError("Route distance must be positive.")

    trip_gallons = _as_decimal(route_distance_miles) / _as_decimal(
        FUEL_EFFICIENCY_MPG
    )
    empty_plan = {
        "fuel_stops": [],
        "total_fuel_cost": 0.0,
        "total_gallons_purchased": 0.0,
        "trip_gallons": _gallons(trip_gallons),
        "starting_tank_gallons": TANK_GALLONS,
    }
    if route_distance_miles <= MAX_RANGE_MILES:
        return empty_plan

    candidates = _dedupe_stations(
        [
            station
            for station in stations
            if 0 < float(station["route_position_miles"]) < route_distance_miles
        ]
    )
    if not any(
        station["route_position_miles"] <= MAX_RANGE_MILES for station in candidates
    ):
        raise FuelPlanError(
            "No fuel stations were found along this route within vehicle range."
        )

    minimum_stops = _minimum_finish_stops(candidates, route_distance_miles)
    if minimum_stops == INF_STOPS:
        raise FuelPlanError(
            "The destination cannot be reached with a 500-mile range "
            "using fuel stations along this route."
        )
    max_stops = minimum_stops + EXTRA_STOP_ALLOWANCE

    count = len(candidates)
    fill_cost = [[None] * (max_stops + 1) for _ in range(count)]
    fill_prev = [[None] * (max_stops + 1) for _ in range(count)]

    for index in _reachable_indexes(candidates, -1):
        station = candidates[index]
        fill_cost[index][1] = _leg_cost(
            station["route_position_miles"],
            float(station["retail_price"]),
        )

    for index, station in enumerate(candidates):
        for stops in range(1, max_stops):
            cost = fill_cost[index][stops]
            if cost is None:
                continue
            next_stops = stops + 1
            for next_index in _reachable_indexes(candidates, index):
                next_station = candidates[next_index]
                distance = (
                    next_station["route_position_miles"]
                    - station["route_position_miles"]
                )
                candidate_cost = cost + _leg_cost(
                    distance,
                    float(next_station["retail_price"]),
                )
                current = fill_cost[next_index][next_stops]
                if current is None or candidate_cost < current:
                    fill_cost[next_index][next_stops] = candidate_cost
                    fill_prev[next_index][next_stops] = (index, stops)

    best = None

    def consider(cost, stops, last_index, previous, buy_miles):
        nonlocal best
        if stops < minimum_stops or stops > max_stops:
            return
        candidate = {
            "cost": cost,
            "stops": stops,
            "last_index": last_index,
            "previous": previous,
            "buy_miles": buy_miles,
        }
        if best is None or (cost, stops) < (best["cost"], best["stops"]):
            best = candidate

    for index in _reachable_indexes(candidates, -1):
        station = candidates[index]
        remaining = route_distance_miles - station["route_position_miles"]
        if remaining > MAX_RANGE_MILES + 1e-9:
            continue
        arrive_fuel = MAX_RANGE_MILES - station["route_position_miles"]
        buy_miles = max(0.0, remaining - arrive_fuel)
        consider(
            _leg_cost(buy_miles, float(station["retail_price"])),
            1 if buy_miles > 1e-9 else 0,
            index,
            None,
            buy_miles,
        )

    for previous_index, station in enumerate(candidates):
        for stops in range(1, max_stops + 1):
            cost = fill_cost[previous_index][stops]
            if cost is None:
                continue
            for last_index in _reachable_indexes(candidates, previous_index):
                last_station = candidates[last_index]
                remaining = route_distance_miles - last_station["route_position_miles"]
                if remaining > MAX_RANGE_MILES + 1e-9:
                    continue
                distance = (
                    last_station["route_position_miles"]
                    - station["route_position_miles"]
                )
                arrive_fuel = MAX_RANGE_MILES - distance
                buy_miles = max(0.0, remaining - arrive_fuel)
                consider(
                    cost + _leg_cost(buy_miles, float(last_station["retail_price"])),
                    stops + (1 if buy_miles > 1e-9 else 0),
                    last_index,
                    (previous_index, stops),
                    buy_miles,
                )

    if best is None:
        raise FuelPlanError(
            "The destination cannot be reached with a 500-mile range "
            "using fuel stations along this route."
        )

    fill_chain = []
    cursor = best["previous"]
    while cursor is not None:
        index, stops = cursor
        fill_chain.append(index)
        cursor = fill_prev[index][stops]
    fill_chain.reverse()

    stops = []
    previous_mile = 0.0
    total_gallons = ZERO
    total_cost = ZERO
    for index in fill_chain:
        station = candidates[index]
        miles = station["route_position_miles"] - previous_mile
        gallons, cost = _purchase_for_miles(miles, _price(station))
        stops.append(_build_stop(station, gallons, cost))
        total_gallons += gallons
        total_cost += cost
        previous_mile = station["route_position_miles"]

    last_station = candidates[best["last_index"]]
    last_gallons, last_cost = _purchase_for_miles(
        best["buy_miles"],
        _price(last_station),
    )
    if last_gallons > Decimal("0.0005"):
        stops.append(_build_stop(last_station, last_gallons, last_cost))
        total_gallons += last_gallons
        total_cost += last_cost

    return {
        "fuel_stops": stops,
        "total_fuel_cost": _money(total_cost),
        "total_gallons_purchased": _gallons(total_gallons),
        "trip_gallons": _gallons(trip_gallons),
        "starting_tank_gallons": TANK_GALLONS,
    }
