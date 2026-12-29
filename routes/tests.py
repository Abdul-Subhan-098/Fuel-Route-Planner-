from decimal import Decimal
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase

from routes.services.catalog import load_fuel_stations
from routes.services.locations import LocationError, resolve_location
from routes.services.optimizer import FuelPlanError, optimize_fuel_stops


class OptimizerTests(SimpleTestCase):
    def test_short_trip_needs_no_purchase(self):
        result = optimize_fuel_stops(420, [])
        self.assertEqual(result["fuel_stops"], [])
        self.assertEqual(result["total_fuel_cost"], 0.0)
        self.assertEqual(result["total_gallons_purchased"], 0.0)

    def test_single_stop_bills_only_fuel_after_starting_tank(self):
        stations = [
            {
                "truckstop_id": "1",
                "truckstop_name": "Midway",
                "retail_price": Decimal("3.00"),
                "route_position_miles": 500,
                "distance_from_route_miles": 1.2,
                "latitude": 40.0,
                "longitude": -90.0,
                "city": "Midway",
                "state": "IL",
                "address": "I-55",
            }
        ]
        result = optimize_fuel_stops(800, stations)
        self.assertEqual(len(result["fuel_stops"]), 1)
        self.assertEqual(result["total_gallons_purchased"], 30.0)
        self.assertEqual(result["total_fuel_cost"], 90.0)
        self.assertEqual(result["fuel_stops"][0]["gallons"], 30.0)

    def test_chooses_cheaper_reachable_station(self):
        stations = [
            {
                "retail_price": Decimal("4.00"),
                "route_position_miles": 200,
                "truckstop_name": "Expensive",
            },
            {
                "retail_price": Decimal("2.50"),
                "route_position_miles": 450,
                "truckstop_name": "Cheap",
            },
            {
                "retail_price": Decimal("3.10"),
                "route_position_miles": 700,
                "truckstop_name": "Later",
            },
        ]
        result = optimize_fuel_stops(900, stations)
        names = [stop["truckstop_name"] for stop in result["fuel_stops"]]
        self.assertEqual(names, ["Cheap"])
        self.assertEqual(result["total_gallons_purchased"], 40.0)
        self.assertEqual(result["total_fuel_cost"], 100.0)

    def test_unreachable_route_raises(self):
        stations = [
            {
                "retail_price": Decimal("3.00"),
                "route_position_miles": 100,
                "truckstop_name": "Only Stop",
            }
        ]
        with self.assertRaises(FuelPlanError):
            optimize_fuel_stops(1200, stations)

    def test_avoids_tiny_refuels_when_prices_dip_slightly(self):
        stations = [
            {
                "retail_price": Decimal("3.00"),
                "route_position_miles": 400,
                "truckstop_name": "First",
            },
            {
                "retail_price": Decimal("2.99"),
                "route_position_miles": 450,
                "truckstop_name": "Second",
            },
            {
                "retail_price": Decimal("2.98"),
                "route_position_miles": 500,
                "truckstop_name": "Third",
            },
        ]
        result = optimize_fuel_stops(900, stations)
        names = [stop["truckstop_name"] for stop in result["fuel_stops"]]
        self.assertEqual(names, ["Third"])
        self.assertEqual(result["total_gallons_purchased"], 40.0)
        self.assertEqual(result["total_fuel_cost"], 119.2)

    def test_adds_one_extra_stop_when_it_lowers_cost(self):
        stations = [
            {
                "retail_price": Decimal("2.90"),
                "route_position_miles": 320,
                "truckstop_name": "Early Cheap",
            },
            {
                "retail_price": Decimal("3.10"),
                "route_position_miles": 490,
                "truckstop_name": "Late Finish",
            },
        ]
        result = optimize_fuel_stops(960, stations)
        names = [stop["truckstop_name"] for stop in result["fuel_stops"]]
        self.assertEqual(names, ["Early Cheap", "Late Finish"])
        self.assertEqual(result["total_gallons_purchased"], 46.0)
        self.assertLess(result["total_fuel_cost"], 142.6)


class LocationTests(SimpleTestCase):
    def test_city_state_resolves_inside_usa(self):
        location = resolve_location("Chicago, IL")
        self.assertEqual(location["state"], "IL")
        self.assertGreater(location["latitude"], 41)
        self.assertLess(location["longitude"], -87)

    def test_lon_lat_pair_is_accepted(self):
        location = resolve_location([-87.6298, 41.8781])
        self.assertAlmostEqual(location["latitude"], 41.8781, places=3)

    def test_canadian_city_is_rejected(self):
        with self.assertRaises(LocationError):
            resolve_location("Toronto, ON")

    def test_coordinates_outside_usa_are_rejected(self):
        with self.assertRaises(LocationError):
            resolve_location([-0.1276, 51.5072])


class CatalogTests(SimpleTestCase):
    def test_catalog_loads_us_stations_with_coordinates(self):
        stations = load_fuel_stations()
        self.assertGreater(len(stations), 5000)
        sample = stations[0]
        self.assertIn("latitude", sample)
        self.assertIn("longitude", sample)
        self.assertGreater(sample["retail_price"], 0)


class RouteApiTests(TestCase):
    def test_missing_locations_return_400(self):
        response = self.client.post(
            "/api/route/",
            data={},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

    def test_health_endpoint(self):
        response = self.client.get("/api/health/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")

    @patch("routes.services.planner.fetch_driving_route")
    def test_route_endpoint_returns_map_and_fuel_plan(self, mock_route):
        mock_route.return_value = {
            "distance_meters": 160934.4,
            "distance_miles": 100.0,
            "duration_seconds": 7200,
            "cached": False,
            "geometry": {
                "type": "LineString",
                "coordinates": [
                    [-87.6298, 41.8781],
                    [-87.6500, 41.9000],
                    [-87.7000, 42.0000],
                ],
            },
        }
        response = self.client.post(
            "/api/route/",
            data={"start": "Chicago, IL", "finish": "Evanston, IL"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["status"], "success")
        self.assertEqual(payload["total_fuel_cost"], 0.0)
        self.assertEqual(payload["route"]["geometry"]["type"], "LineString")
        self.assertIn("map_url", payload)
        self.assertIn("timing", payload)
        self.assertEqual(mock_route.call_count, 1)
