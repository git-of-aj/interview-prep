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
OS_TARGET = "linux"  # "linux" excludes Windows & licensed OS/software meters

# Optional filters
PRICE_TYPE = "Consumption"  # "Consumption", "Reservation", or None for all
CURRENCY_CODE = "USD"
SKU_NAME_FILTER: str | None = None
INCLUDE_SPOT_OR_LOW_PRIORITY = True

# Exclude commercial/licensed OS or software meters when looking for base Linux rates
EXCLUDED_LICENSE_KEYWORDS = (
    "windows",
    "red hat",
    "rhel",
    "suse",
    "sles",
    "sql",
)

MONTHLY_HOURS = 730.0

FIELDS_TO_KEEP = (
    "serviceName",
    "productName",
    "armSkuName",
    "armRegionName",
    "unitOfMeasure",
    "retailPrice",
    "type",
)

OUTPUT_FILE = "azure_linux_nearest_memory_skus.json"
REQUEST_TIMEOUT_SECONDS = 30.0

EXACT_SKU_MEMORY_GIB: dict[str, float] = {
    "Standard_B1ls": 0.5,
    "Standard_B1s": 1.0,
    "Standard_B1ms": 2.0,
    "Standard_B2s": 4.0,
    "Standard_B2ms": 8.0,
    "Standard_B4ms": 16.0,
    "Standard_B8ms": 32.0,
    "Standard_B12ms": 48.0,
    "Standard_B16ms": 64.0,
    "Standard_B20ms": 80.0,
    "Standard_DC1s_v2": 4.0,
    "Standard_DC2s_v2": 8.0,
    "Standard_DC4s_v2": 16.0,
    "Standard_DC8s_v2": 32.0,
}


# ============================================================
# VALIDATE & PARSE INPUTS
# ============================================================

def validate_config() -> None:
    if not REGION or not REGION.strip():
        raise ValueError("Azure region (armRegionName) is mandatory.")
    if not SERVICE_NAME or not SERVICE_NAME.strip():
        raise ValueError("Service name (serviceName) is mandatory.")
    if MONTHLY_HOURS <= 0:
        raise ValueError("MONTHLY_HOURS must be greater than 0.")


def parse_memory_gib(raw_input: str) -> float:
    cleaned = raw_input.strip().lower()
    match = re.search(r"(\d+(?:\.\d+)?)", cleaned)
    if not match:
        raise ValueError(f"Could not parse a positive number from '{raw_input}'.")

    value = float(match.group(1))
    if value <= 0:
        raise ValueError("Target memory size must be greater than 0 GiB.")

    if "tib" in cleaned or re.search(r"\btb\b", cleaned):
        return value * 1024.0
    if "mib" in cleaned:
        return value / 1024.0
    return value


# ============================================================
# ESTIMATE VM MEMORY (GiB) FROM ARM SKU NAME
# ============================================================

def estimate_vm_memory_gib(arm_sku_name: str | None) -> float | None:
    if not arm_sku_name:
        return None

    sku = arm_sku_name.strip()
    if sku in EXACT_SKU_MEMORY_GIB:
        return EXACT_SKU_MEMORY_GIB[sku]

    match = re.match(r"^Standard_([A-Z]+)(\d+)[a-z]*?(?:_v\d+)?$", sku, re.IGNORECASE)
    if not match:
        return None

    series = match.group(1).upper()
    vcpus = float(match.group(2))

    if series.startswith("E"):
        gib_per_vcpu = 8.0
    elif series.startswith("F"):
        gib_per_vcpu = 2.0
    elif series.startswith("L"):
        gib_per_vcpu = 8.0
    elif series.startswith("D"):
        gib_per_vcpu = 4.0
    else:
        return None

    return vcpus * gib_per_vcpu


# ============================================================
# MONTHLY COST CALCULATION (730 HOURS)
# ============================================================

def calculate_monthly_cost_730h(
    retail_price: Any,
    unit_of_measure: str | None,
) -> float | None:
    if retail_price is None:
        return None

    price = float(retail_price)
    uom = (unit_of_measure or "").strip().lower()

    if uom in {"1 hour", "hour"}:
        hourly_rate = price
    elif uom.startswith("10/") and "hour" in uom:
        hourly_rate = price / 10.0
    elif uom.startswith("100/") and "hour" in uom:
        hourly_rate = price / 100.0
    elif "1/month" in uom or uom == "month":
        return round(price, 4)
    else:
        hourly_rate = price

    return round(hourly_rate * MONTHLY_HOURS, 4)


# ============================================================
# BUILD ODATA FILTER & FETCH PAGINATED ITEMS
# ============================================================

def build_odata_filter() -> str:
    clauses = [
        f"serviceName eq '{SERVICE_NAME}'",
        f"armRegionName eq '{REGION}'",
    ]
    if PRICE_TYPE:
        clauses.append(f"priceType eq '{PRICE_TYPE}'")
    if SKU_NAME_FILTER:
        clauses.append(f"contains(armSkuName, '{SKU_NAME_FILTER}')")
    return " and ".join(clauses)


def fetch_retail_price_items() -> list[dict[str, Any]]:
    odata_filter = build_odata_filter()
    safe_chars = " ='(),"
    query_params = [
        f"api-version={API_VERSION}",
        f"$filter={quote(odata_filter, safe=safe_chars)}",
    ]
    if CURRENCY_CODE:
        query_params.append(f"currencyCode={quote(CURRENCY_CODE)}")

    next_url: str | None = f"{API_BASE_URL}?{'&'.join(query_params)}"
    all_items: list[dict[str, Any]] = []

    with httpx.Client(timeout=REQUEST_TIMEOUT_SECONDS) as client:
        while next_url:
            response = client.get(next_url)
            response.raise_for_status()
            payload = response.json()
            all_items.extend(payload.get("Items") or [])
            next_url = payload.get("NextPageLink")

    return all_items


def is_linux_base_vm(item: dict[str, Any]) -> bool:
    if OS_TARGET.lower() != "linux":
        return True

    combined = " ".join(
        str(item.get(k) or "")
        for k in ("productName", "skuName", "meterName")
    ).lower()

    return not any(keyword in combined for keyword in EXCLUDED_LICENSE_KEYWORDS)


def matches_filters(item: dict[str, Any]) -> bool:
    if not is_linux_base_vm(item):
        return False

    arm_sku = (item.get("armSkuName") or "").lower()
    sku_name = (item.get("skuName") or "").lower()
    meter_name = (item.get("meterName") or "").lower()

    if SKU_NAME_FILTER:
        needle = SKU_NAME_FILTER.lower()
        if needle not in arm_sku and needle not in sku_name:
            return False

    if not INCLUDE_SPOT_OR_LOW_PRIORITY:
        if "spot" in sku_name or "low priority" in sku_name or "spot" in meter_name:
            return False

    return True


def build_enriched_record(
    item: dict[str, Any],
    target_memory_gib: float,
) -> dict[str, Any] | None:
    memory_gib = estimate_vm_memory_gib(item.get("armSkuName"))
    if memory_gib is None:
        return None

    record: dict[str, Any] = {field: item.get(field) for field in FIELDS_TO_KEEP}
    record["os"] = "Linux" if OS_TARGET.lower() == "linux" else "Any"
    record["memoryGiB"] = memory_gib
    record["memoryDiffGiB"] = round(abs(memory_gib - target_memory_gib), 4)
    record["monthlyCost730Hours"] = calculate_monthly_cost_730h(
        item.get("retailPrice"),
        item.get("unitOfMeasure"),
    )
    return record


# ============================================================
# MAIN LOOKUP
# ============================================================

def get_nearest_linux_memory_skus(raw_memory_input: str | None = None) -> dict[str, Any]:
    try:
        validate_config()

        if raw_memory_input is None:
            raw_memory_input = input("Enter target Linux VM memory size in GiB (e.g., 16 GiB): ")

        target_memory_gib = parse_memory_gib(raw_memory_input)
        raw_items = fetch_retail_price_items()

        enriched: list[dict[str, Any]] = []
        for item in raw_items:
            if not matches_filters(item):
                continue
            rec = build_enriched_record(item, target_memory_gib)
            if rec is not None:
                enriched.append(rec)

        if not enriched:
            nearest_neighbors: list[dict[str, Any]] = []
            min_diff: float | None = None
        else:
            min_diff = min(rec["memoryDiffGiB"] for rec in enriched)
            nearest_neighbors = sorted(
                (rec for rec in enriched if rec["memoryDiffGiB"] == min_diff),
                key=lambda r: (
                    r.get("armSkuName") or "",
                    r.get("monthlyCost730Hours") if r.get("monthlyCost730Hours") is not None else float("inf"),
                ),
            )

        return {
            "status": "success",
            "api_endpoint": API_BASE_URL,
            "api_version": API_VERSION,
            "region": REGION,
            "service_name": SERVICE_NAME,
            "os": "Linux",
            "currency_code": CURRENCY_CODE,
            "target_memory_gib": target_memory_gib,
            "nearest_memory_diff_gib": min_diff,
            "monthly_hours": MONTHLY_HOURS,
            "filters": {
                "price_type": PRICE_TYPE,
                "sku_name": SKU_NAME_FILTER,
                "include_spot_or_low_priority": INCLUDE_SPOT_OR_LOW_PRIORITY,
                "excluded_license_keywords": list(EXCLUDED_LICENSE_KEYWORDS),
            },
            "item_count": len(nearest_neighbors),
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "items": nearest_neighbors,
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
    result = get_nearest_linux_memory_skus()
    json_output = json.dumps(result, indent=2)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        file.write(json_output)

    print(json_output)

    if result.get("status") == "error":
        sys.exit(1)