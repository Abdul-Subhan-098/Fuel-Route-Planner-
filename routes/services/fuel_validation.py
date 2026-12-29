
from decimal import Decimal, InvalidOperation


REQUIRED_FIELDS = {
    "OPIS Truckstop ID",
    "Truckstop Name",
    "Address",
    "City",
    "State",
    "Rack ID",
    "Retail Price",
}


def validate_fuel_record(record: dict) -> dict:
    missing_fields = REQUIRED_FIELDS - record.keys()

    if missing_fields:
        raise ValueError(
            f"Missing CSV fields: {', '.join(sorted(missing_fields))}"
        )

    try:
        price = Decimal(record["Retail Price"].strip())
    except (InvalidOperation, AttributeError):
        raise ValueError("Invalid retail price.")

    if not price.is_finite() or price <= 0:
        raise ValueError("Retail price must be a positive number.")

    return {
        "truckstop_id": record["OPIS Truckstop ID"].strip(),
        "truckstop_name": record["Truckstop Name"].strip(),
        "address": record["Address"].strip(),
        "city": record["City"].strip(),
        "state": record["State"].strip().upper(),
        "rack_id": record["Rack ID"].strip(),
        "retail_price": price,
    }
