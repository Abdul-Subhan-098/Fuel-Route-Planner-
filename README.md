# Fuel Route Optimizer

Django API that plans a driving route between two USA locations and chooses cost-effective fuel stops along that route.

The vehicle has a **500-mile range** and averages **10 miles per gallon**. Fuel prices come from `data/fuel-prices-for-be-assessment.csv`. Routing uses the free [OpenRouteService](https://openrouteservice.org/) API, with **one directions call per uncached trip**.

## What the API returns

`POST /api/route/` returns:

- the driving route as GeoJSON
- optimal fuel stops along the route
- gallons purchased and total money spent on fuel
- a map URL and GeoJSON that can be drawn immediately

Open `/` or `/api/route/map/?start=Chicago, IL&finish=Dallas, TX` to see the route and numbered fuel stops on a Leaflet map.

## Screenshots

Chicago to Milwaukee, 100.3 miles, no fuel stop:

![Chicago to Milwaukee route with no fuel stops](docs/screenshots/chicago-milwaukee.png)

Chicago to Dallas, 966.3 miles, 2 fuel stops, $134.92:

![Chicago to Dallas route with fuel stops](docs/screenshots/chicago-dallas.png)

Los Angeles to Dallas, 1455.4 miles, 3 fuel stops, $267.25:

![Los Angeles to Dallas route with fuel stops](docs/screenshots/los-angeles-dallas.png)

New York to Los Angeles, 2805.2 miles, 6 fuel stops, $705.13:

![New York to Los Angeles route with fuel stops](docs/screenshots/new-york-los-angeles.png)

## Assumptions

- The tank starts full. The starting 50 gallons are not billed.
- A trip of 500 miles or less needs no fuel stop and costs `$0`.
- Intermediate stops fill the tank. The last stop buys only enough fuel to finish. Dynamic programming finds the fewest-stop plan, then may add one extra stop when that lowers the fuel bill.
- Stations are placed at the city/state centroid from the bundled US gazetteer, because the price file has highway-exit addresses and no coordinates.
- Duplicate truck-stop IDs keep the lowest listed price.
- Canadian rows in the price file are ignored.
- Stations within 15 miles of the route are treated as on-route. If that corridor cannot cover the 500-mile range, the search widens to 25 miles.
- Detour miles off the highway are not added to the fuel bill.

## Setup

Python 3.12+ is required. This project uses Django 6.1.4.

```powershell
py -3.13 -m venv .venv313
.\.venv313\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

Add an OpenRouteService key to `.env`:

```
OPENROUTESERVICE_API_KEY=your-key
```

Then run:

```powershell
python manage.py migrate
python manage.py runserver
```

## API examples

Health check:

```http
GET /api/health/
```

Plan a route with city names:

```http
POST /api/route/
Content-Type: application/json

{
  "start": "Chicago, IL",
  "finish": "Dallas, TX"
}
```

Coordinates are also accepted as `[longitude, latitude]`, `[latitude, longitude]`, or `{"lat": 41.8781, "lng": -87.6298}`.

A successful response includes `route.geometry`, `fuel_stops`, `total_fuel_cost`, `total_gallons_purchased`, and `map`.

## Tests

```powershell
python manage.py test
```

## Data sources

- Fuel prices: assessment CSV supplied with the task
- City coordinates: Simplemaps US Cities database, used under CC BY 4.0
- Map tiles: OpenStreetMap
- Routing: OpenRouteService

## Performance notes

Station data, city coordinates, and the projected station spatial index are loaded once at startup. Route matching uses a simplified corridor, so local work on a cross-country trip stays around a few hundred milliseconds. Repeated trips are served from Django's in-memory cache and do not call OpenRouteService again. OpenRouteService is asked for simplified geometry and no turn-by-turn instructions, which keeps the single routing call smaller and faster.
