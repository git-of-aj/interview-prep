from __future__ import annotations

import argparse
from dataclasses import dataclass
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

DEFAULT_REGION_DISPLAY = "UAE North"
DEFAULT_REGION_ARM = "uaenorth"
PRICE_TYPE = "Consumption"
CURRENCY_CODE = "USD"
OUTPUT_FILE = "azure_managed_disks_by_size.json"
REQUEST_TIMEOUT_SECONDS = 30.0
HOURS_PER_MONTH = 730.0

REGION_NAME_TO_ARM: dict[str, str] = {
    "uae north": "uaenorth",
    "uaenorth": "uaenorth",
    "uae central": "uaecentral",
    "uaecentral": "uaecentral",
    "east us": "eastus",
    "eastus": "eastus",
    "east us 2": "eastus2",
    "eastus2": "eastus2",
    "west us": "westus",
    "westus": "westus",
    "west us 2": "westus2",
    "westus2": "westus2",
    "west us 3": "westus3",
    "westus3": "westus3",
    "west europe": "westeurope",
    "westeurope": "westeurope",
    "north europe": "northeurope",
    "northeurope": "northeurope",
    "uk south": "uksouth",
    "uksouth": "uksouth",
    "central india": "centralindia",
    "centralindia": "centralindia",
    "southeast asia": "southeastasia",
    "southeastasia": "southeastasia",
}

REGION_ARM_TO_DISPLAY: dict[str, str] = {
    "uaenorth": "UAE North",
    "uaecentral": "UAE Central",
    "eastus": "East US",
    "eastus2": "East US 2",
    "westus": "West US",
    "westus2": "West US 2",
    "westus3": "West US 3",
    "westeurope": "West Europe",
    "northeurope": "North Europe",
    "uksouth": "UK South",
    "centralindia": "Central India",
    "southeastasia": "Southeast Asia",
}

# Fixed P / E / S managed disk tiers in GiB (Microsoft Learn managed disk sizes)
FIXED_TIER_GIB: dict[int, tuple[list[str], list[str], list[str]]] = {
    4: (["P1"], ["E1"], []),
    8: (["P2"], ["E2"], []),
    16: (["P3"], ["E3"], []),
    32: (["P4"], ["E4"], ["S4"]),
    64: (["P6"], ["E6"], ["S6"]),
    128: (["P10"], ["E10"], ["S10"]),
    256: (["P15"], ["E15"], ["S15"]),
    512: (["P20"], ["E20"], ["S20"]),
    1024: (["P30"], ["E30"], ["S30"]),
    2048: (["P40"], ["E40"], ["S40"]),
    4096: (["P50"], ["E50"], ["S50"]),
    8192: (["P60"], ["E60"], ["S60"]),
    16384: (["P70"], ["E70"], ["S70"]),
    32767: (["P80"], ["E80"], ["S80"]),
}


@dataclass(frozen=True)
class DiskEstimateRequest:
    service: str = "Azure Managed disk"
    region: str | None = None
    size: str = "128 GiB"
    tier: str = "premium"
    redundancy: str = "LRS"
    custom_name: str = "Disk-1"


def is_supported_service(service_name: str) -> bool:
    normalized = re.sub(r"\s+", " ", service_name.strip().lower())
    return normalized in {
        "azure managed disk",
        "azure managed disks",
        "managed disk",
        "managed disks",
    }


def normalize_region(raw_region: str | None) -> tuple[str, str]:
    if not raw_region or not raw_region.strip():
        return DEFAULT_REGION_ARM, DEFAULT_REGION_DISPLAY

    cleaned = re.sub(r"\s+", " ", raw_region.strip().lower())
    if cleaned in REGION_NAME_TO_ARM:
        arm_region = REGION_NAME_TO_ARM[cleaned]
        display_region = REGION_ARM_TO_DISPLAY.get(arm_region, raw_region.strip())
        return arm_region, display_region

    # Fallback for unmapped ARM region codes or display names
    arm_guess = cleaned.replace(" ", "")
    display_guess = REGION_ARM_TO_DISPLAY.get(arm_guess, raw_region.strip())
    return arm_guess, display_guess


def normalize_tier(raw_tier: str) -> str:
    cleaned = re.sub(r"\s+", " ", raw_tier.strip().lower())
    if "standard" in cleaned and "hdd" in cleaned:
        return "standard_hdd"
    if "standard" in cleaned and ("ssd" in cleaned or cleaned == "standard"):
        return "standard_ssd"
    if "premium" in cleaned:
        return "premium"
    raise ValueError(
        f"Unsupported disk tier '{raw_tier}'. Use 'premium', 'standard' (Standard SSD), or 'standard hdd'."
    )


def normalize_redundancy(raw_redundancy: str) -> str:
    cleaned = raw_redundancy.strip().upper()
    if cleaned in {"LRS", "ZRS"}:
        return cleaned
    raise ValueError(f"Unsupported redundancy '{raw_redundancy}'. Use 'LRS' or 'ZRS'.")


def parse_size_gib(raw_input: str) -> float:
    cleaned = raw_input.strip().lower()
    match = re.search(r"(\d+(?:\.\d+)?)", cleaned)
    if not match:
        raise ValueError(f"Could not parse a positive number from '{raw_input}'.")

    value = float(match.group(1))
    if value <= 0:
        raise ValueError("Disk size must be greater than 0 GiB.")

    if "tib" in cleaned or re.search(r"\btb\b", cleaned):
        return value * 1024.0
    return value


def resolve_tier_code(requested_gib: float, normalized_tier: str) -> tuple[str, int]:
    tier_index = {"premium": 0, "standard_hdd": 1, "standard_ssd": 2}[normalized_tier]
    for gib_size in sorted(FIXED_TIER_GIB.keys()):
        if gib_size >= requested_gib:
            codes_for_type = FIXED_TIER_GIB[gib_size][tier_index]
            if codes_for_type:
                return codes_for_type[0], gib_size
    raise ValueError(f"Requested size {requested_gib:g} GiB exceeds supported tier sizes for '{normalized_tier}'.")


def fetch_disk_items(arm_region: str) -> list[dict[str, Any]]:
    odata_filter = (
        f"armRegionName eq '{arm_region}' "
        "and contains(productName, 'Managed Disks') "
        f"and priceType eq '{PRICE_TYPE}'"
    )
    safe_chars = " ='(),"
    query_params = [
        f"api-version={API_VERSION}",
        f"$filter={quote(odata_filter, safe=safe_chars)}",
        f"currencyCode={quote(CURRENCY_CODE)}",
    ]
    next_url: str | None = f"{API_BASE_URL}?{'&'.join(query_params)}"
    items: list[dict[str, Any]] = []

    with httpx.Client(timeout=REQUEST_TIMEOUT_SECONDS) as client:
        while next_url:
            response = client.get(next_url)
            response.raise_for_status()
            payload = response.json()
            items.extend(payload.get("Items") or [])
            next_url = payload.get("NextPageLink")

    return items


def select_best_item(
    items: list[dict[str, Any]],
    tier_code: str,
    normalized_tier: str,
    redundancy: str,
) -> dict[str, Any] | None:
    tier_prefix = tier_code[0].upper()  # P, E, or S
    expected_product_keyword = {
        "premium": "premium ssd",
        "standard_ssd": "standard ssd",
        "standard_hdd": "standard hdd",
    }[normalized_tier]

    scored_candidates: list[tuple[int, dict[str, Any]]] = []

    for item in items:
        product_name = (item.get("productName") or "").lower()
        sku_name = (item.get("skuName") or "").upper()
        arm_sku = (item.get("armSkuName") or "").upper()
        meter_name = (item.get("meterName") or "").upper()

        if expected_product_keyword not in product_name:
            continue
        if redundancy not in sku_name and redundancy not in meter_name:
            continue

        tokens = {t.upper() for t in re.findall(r"[A-Za-z]+\d+", f"{arm_sku} {sku_name} {meter_name}")}
        score = 0
        if tier_code.upper() in tokens:
            score += 100
        elif any(t.startswith(tier_prefix) for t in tokens):
            score += 50
        elif "v2" not in product_name and "ultra" not in product_name:
            score += 10

        if item.get("isPrimaryMeterRegion") is True:
            score += 5

        if score > 0:
            scored_candidates.append((score, item))

    if not scored_candidates:
        return None

    scored_candidates.sort(key=lambda pair: pair[0], reverse=True)
    return scored_candidates[0][1]


def compute_monthly_cost(item: dict[str, Any], requested_gib: float) -> float:
    retail_price = float(item.get("retailPrice") or 0.0)
    uom = (item.get("unitOfMeasure") or "").strip().lower()

    if "1/month" in uom or uom == "1 month":
        if "gib" in uom or "gb" in uom:
            return round(retail_price * requested_gib, 2)
        return round(retail_price, 2)

    if "1 hour" in uom:
        return round(retail_price * HOURS_PER_MONTH, 2)

    return round(retail_price, 2)


def build_estimate(req: DiskEstimateRequest) -> dict[str, Any] | str:
    if not is_supported_service(req.service):
        return "Unsupported service : Sorry can't provide cost estimate right now"

    arm_region, display_region = normalize_region(req.region)
    normalized_tier = normalize_tier(req.tier)
    redundancy = normalize_redundancy(req.redundancy)
    requested_gib = parse_size_gib(req.size)
    tier_code, _tier_gib = resolve_tier_code(requested_gib, normalized_tier)

    items = fetch_disk_items(arm_region)
    matched_item = select_best_item(items, tier_code, normalized_tier, redundancy)

    service_type_map = {
        "premium": "Premium SSD Managed Disks",
        "standard_ssd": "Standard SSD Managed Disks",
        "standard_hdd": "Standard HDD Managed Disks",
    }

    monthly_cost = compute_monthly_cost(matched_item, requested_gib) if matched_item else 0.0
    service_type = (
        matched_item.get("productName")
        if matched_item and matched_item.get("productName")
        else service_type_map[normalized_tier]
    )

    return {
        "Service category": "Storage",
        "Service type": service_type,
        "Custom name": req.custom_name,
        "Region": display_region,
        "Description": f"{tier_code} {redundancy}",
        "Estimated monthly cost": monthly_cost,
        "Estimated upfront cost": 0,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Azure Managed Disk pricing calculator")
    parser.add_argument("--service", default="Azure Managed disk", help="Target Azure service name")
    parser.add_argument("--region", default=None, help="Azure region (defaults to UAE North)")
    parser.add_argument("--size", default=None, help="Disk size (e.g., '128 GiB', '4 GiB', '1 TiB')")
    parser.add_argument("--tier", default=None, help="Disk tier (e.g., 'premium', 'standard', 'standard hdd')")
    parser.add_argument("--redundancy", default="LRS", help="Redundancy option: LRS or ZRS (default: LRS)")
    parser.add_argument("--name", default="Disk-1", help="Custom disk name (default: Disk-1)")
    parser.add_argument("--save", action="store_true", help=f"Also write output JSON to {OUTPUT_FILE}")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    try:
        service = args.service
        region = args.region
        size = args.size
        tier = args.tier

        # Interactive fallback only when running without CLI size/tier arguments
        if size is None and sys.stdin.isatty():
            size = input("Enter disk size (e.g., 4 GiB, 128 GiB): ").strip() or "128 GiB"
        elif size is None:
            size = "128 GiB"

        if tier is None and sys.stdin.isatty():
            tier = input("Enter disk tier (premium, standard, standard hdd): ").strip() or "premium"
        elif tier is None:
            tier = "premium"

        estimate = build_estimate(
            DiskEstimateRequest(
                service=service,
                region=region,
                size=size,
                tier=tier,
                redundancy=args.redundancy,
                custom_name=args.name,
            )
        )

        if isinstance(estimate, str):
            print(estimate)
            return 0

        payload = {
            **estimate,
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
        }
        # Keep strictly the skills.md keys in printed output
        formatted_json = json.dumps(estimate, indent=2)
        if args.save:
            with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
                f.write(json.dumps(payload, indent=2))
        print(formatted_json)
        return 0
    except Exception as exc:
        error_payload = {
            "status": "error",
            "error_type": type(exc).__name__,
            "message": str(exc),
        }
        print(json.dumps(error_payload, indent=2))
        return 1


if __name__ == "__main__":
    sys.exit(main())