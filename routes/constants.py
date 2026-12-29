from decimal import Decimal

MAX_RANGE_MILES = 500.0
FUEL_EFFICIENCY_MPG = 10.0
TANK_GALLONS = MAX_RANGE_MILES / FUEL_EFFICIENCY_MPG

DEFAULT_CORRIDOR_MILES = 15.0
FALLBACK_CORRIDOR_MILES = 25.0

METERS_PER_MILE = 1609.344

CANADIAN_PROVINCES = {
    "AB",
    "BC",
    "MB",
    "NB",
    "NL",
    "NS",
    "NT",
    "NU",
    "ON",
    "PE",
    "QC",
    "SK",
    "YT",
}

US_STATE_NAMES = {
    "alabama": "AL",
    "alaska": "AK",
    "arizona": "AZ",
    "arkansas": "AR",
    "california": "CA",
    "colorado": "CO",
    "connecticut": "CT",
    "delaware": "DE",
    "district of columbia": "DC",
    "florida": "FL",
    "georgia": "GA",
    "hawaii": "HI",
    "idaho": "ID",
    "illinois": "IL",
    "indiana": "IN",
    "iowa": "IA",
    "kansas": "KS",
    "kentucky": "KY",
    "louisiana": "LA",
    "maine": "ME",
    "maryland": "MD",
    "massachusetts": "MA",
    "michigan": "MI",
    "minnesota": "MN",
    "mississippi": "MS",
    "missouri": "MO",
    "montana": "MT",
    "nebraska": "NE",
    "nevada": "NV",
    "new hampshire": "NH",
    "new jersey": "NJ",
    "new mexico": "NM",
    "new york": "NY",
    "north carolina": "NC",
    "north dakota": "ND",
    "ohio": "OH",
    "oklahoma": "OK",
    "oregon": "OR",
    "pennsylvania": "PA",
    "rhode island": "RI",
    "south carolina": "SC",
    "south dakota": "SD",
    "tennessee": "TN",
    "texas": "TX",
    "utah": "UT",
    "vermont": "VT",
    "virginia": "VA",
    "washington": "WA",
    "west virginia": "WV",
    "wisconsin": "WI",
    "wyoming": "WY",
}

US_STATE_CODES = set(US_STATE_NAMES.values())

# WGS84 bounding boxes used to keep routing requests inside the USA.
USA_BOUNDING_BOXES = (
    (24.39, 49.39, -124.85, -66.88),  # contiguous US
    (51.20, 71.50, -179.15, -129.00),  # Alaska
    (18.80, 22.30, -160.30, -154.70),  # Hawaii
)

ZERO = Decimal("0")
TWOPLACES = Decimal("0.01")
THREEPLACES = Decimal("0.001")
