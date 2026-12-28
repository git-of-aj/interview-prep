from datetime import datetime, timezone
import json
import re
import sys
from typing import Any
from urllib.parse import quote

import httpx

# ============================================================
# CONFIGURATION (NO SUBSCRIPTION ID OR AUTH REQUIRED)
# ============================================================

API_BASE_URL = "https://prices.azure.com/api/retail/prices"
API_VERSION = "2023-01-01-preview"

REGION = "uaenorth"
SERVICE_NAME = "Virtual Machines"

# Optional exact ARM SKU filter (e.g., "Standard_D4s_v5") or None for all VMs in region
ARM_SKU_NAME: str | None = "Standard_D2ds_v5"

# Optional reservation term filter: "1 Year", "3 Years", or None for all terms
RESERVATION_TERM: str | None = "1 Year"

CURRENCY_CODE = "USD"
MONTHLY_HOURS = 730.0
HOURS_PER_YEAR = 8760.0

OUTPUT_FILE = "azure_vm_reserved_730h.json"
REQUEST_TIMEOUT_SECONDS = 30.0


# ============================================================
# VALIDATE CONFIGURATION
# ============================================================

def validate_config() -> None:
    if not REGION or not REGION.strip():
        raise ValueError("REGION (armRegionName) is mandatory.")
    if not SERVICE_NAME or not SERVICE_NAME.strip():
        raise ValueError("SERVICE_NAME (serviceName) is mandatory.")
    if MONTHLY_HOURS <= 0:
        raise ValueError("MONTHLY_HOURS must be greater than 0.")


# ============================================================
# FETCH PAGINATED RESERVATION ITEMS
# ============================================================

def build_odata_filter() -> str:
    clauses = [
        f"serviceName eq '{SERVICE_NAME}'",
        f"armRegionName eq '{REGION}'",
        "priceType eq 'Reservation'",
    ]
    if ARM_SKU_NAME:
        clauses.append(f"armSkuName eq '{ARM_SKU_NAME}'")
    if RESERVATION_TERM:
        clauses.append(f"reservationTerm eq '{RESERVATION_TERM}'")
    return " and ".join(clauses)


def fetch_reservation_items() -> list[dict[str, Any]]:
    odata_filter = build_odata_filter()
    safe_chars = " ='(),"
    query_params = [
        f"api-version={API_VERSION}",
        f"$filter={quote(odata_filter, safe=safe_chars)}",
    ]
    if CURRENCY_CODE:
        query_params.append(f"currencyCode={quote(CURRENCY_CODE)}")

    next_url: str | None = f"{API_BASE_URL}?{'&'.join(query_params)}"
    items: list[dict[str, Any]] = []

    with httpx.Client(timeout=REQUEST_TIMEOUT_SECONDS) as client:
        while next_url:
            response = client.get(next_url)
            response.raise_for_status()
            payload = response.json()

            page_items = payload.get("Items") or []
            items.extend(page_items)
            next_url = payload.get("NextPageLink")

    return items


# ============================================================
# CALCULATE 730-HOUR MONTHLY COST
# ============================================================

def infer_term_hours(reservation_term: str | None) -> float | None:
    if not reservation_term:
        return None

    normalized = reservation_term.strip().lower()
    if normalized in {"1 year", "1 years"}:
        return HOURS_PER_YEAR
    if normalized in {"3 year", "3 years"}:
        return 3.0 * HOURS_PER_YEAR

    match = re.search(r"(\d+(?:\.\d+)?)\s*year", normalized)
    if match:
        years = float(match.group(1))
        return years * HOURS_PER_YEAR

    return None


def calculate_reservation_record(item: dict[str, Any]) -> dict[str, Any]:
    raw_price = item.get("retailPrice")
    if raw_price is None:
        raw_price = item.get("unitPrice")

    reservation_term = item.get("reservationTerm")
    term_hours = infer_term_hours(reservation_term)

    effective_hourly_rate: float | None = None
    monthly_cost_730h: float | None = None

    if raw_price is not None and term_hours and term_hours > 0:
        total_price = float(raw_price)
        effective_hourly_rate = total_price / term_hours
        monthly_cost_730h = effective_hourly_rate * MONTHLY_HOURS

    return {
        "meterId": item.get("meterId"),
        "meterName": item.get("meterName"),
        "serviceName": item.get("serviceName"),
        "armSkuName": item.get("armSkuName"),
        "skuName": item.get("skuName"),
        "productName": item.get("productName"),
        "armRegionName": item.get("armRegionName"),
        "type": item.get("type"),
        "reservationTerm": reservation_term,
        "unitOfMeasure": item.get("unitOfMeasure"),
        "currencyCode": item.get("currencyCode") or CURRENCY_CODE,
        "reservationTermTotalPrice": round(float(raw_price), 6) if raw_price is not None else None,
        "termHours": term_hours,
        "effectiveHourlyRate": round(effective_hourly_rate, 6) if effective_hourly_rate is not None else None,
        "monthlyHours": MONTHLY_HOURS,
        "monthlyCost730Hours": round(monthly_cost_730h, 4) if monthly_cost_730h is not None else None,
    }


# ============================================================
# MAIN ENTRYPOINT
# ============================================================

def get_vm_reserved_monthly_costs() -> dict[str, Any]:
    try:
        validate_config()
        raw_items = fetch_reservation_items()
        calculated_items = [calculate_reservation_record(item) for item in raw_items]

        return {
            "status": "success",
            "api_endpoint": API_BASE_URL,
            "api_version": API_VERSION,
            "region": REGION,
            "service_name": SERVICE_NAME,
            "filters": {
                "armSkuName": ARM_SKU_NAME,
                "reservationTerm": RESERVATION_TERM,
                "currencyCode": CURRENCY_CODE,
            },
            "monthly_hours_basis": MONTHLY_HOURS,
            "item_count": len(calculated_items),
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "items": calculated_items,
        }

    except httpx.HTTPError as error:
        return {
            "status": "error",
            "error_type": type(error).__name__,
            "message": str(error),
        }
    except Exception as error:
        return {
            "status": "error",
            "error_type": type(error).__name__,
            "message": str(error),
        }


if __name__ == "__main__":
    result = get_vm_reserved_monthly_costs()
    json_output = json.dumps(result, indent=2)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        file.write(json_output)

    print(json_output)

    if result.get("status") == "error":
        sys.exit(1)