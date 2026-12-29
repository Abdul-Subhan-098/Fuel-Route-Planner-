from django.apps import AppConfig


class RoutesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "routes"

    def ready(self):
        from routes.services.catalog import get_city_index, load_fuel_stations

        try:
            get_city_index()
            load_fuel_stations()
            from routes.services.corridor import get_station_spatial_index

            get_station_spatial_index()
        except Exception:
            # Startup should not crash management commands that run before data is present.
            pass
