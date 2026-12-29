
from django.test import SimpleTestCase
from routes.services.fuel_data import load_fuel_stations


class FuelDataTests(SimpleTestCase):

    def test_fuel_stations_load_successfully(self):
        stations = load_fuel_stations()

        self.assertGreater(len(stations), 0)
        self.assertIn("name", stations[0])
        self.assertIn("price", stations[0])
