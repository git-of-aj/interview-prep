#!/usr/bin/env python3

"""Calculate Azure VM pricing and export s1.json."""

import argparse
import logging
import sys
import json
from typing import Any

import requests

API_URL = "https://prices.azure.com/api/retail/prices"
API_VERSION = "2023-01-01-preview"

HOURS_PER_MONTH = 730
RESERVATION_MONTHS = 12
REQUEST_TIMEOUT = 30

logging.basicConfig(
    level=logging.WARNING,
    format="%(levelname)s: %(message)s",
    stream=sys.stderr,
)

logger = logging.getLogger(__name__)


def escape_odata(value: str) -> str:
    return value.replace("'", "''")


def get_prices(
    region: str,
    sku: str,
    price_type: str,
    session: requests.Session,
) -> list[dict[str, Any]]:

    query = (
        "serviceName eq 'Virtual Machines' "
        f"and armRegionName eq '{escape_odata(region)}' "
        f"and armSkuName eq '{escape_odata(sku)}' "
        f"and priceType eq '{escape_odata(price_type)}'"
    )

    params = {
        "api-version": API_VERSION,
        "$filter": query,
    }

    results = []
    url = API_URL

    while url:
        response = session.get(
            url,
            params=params,
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()

        data = response.json()
        results.extend(data.get("Items", []))

        url = data.get("NextPageLink")
        params = None

    return results


def filter_os(
    prices: list[dict[str, Any]],
    os_name: str,
) -> list[dict[str, Any]]:

    filtered = []

    for item in prices:
        product = item.get("productName", "").lower()
        meter = item.get("meterName", "").lower()

        is_windows = (
            "windows" in product
            or "windows" in meter
        )

        if os_name.lower() == "windows" and is_windows:
            filtered.append(item)

        elif os_name.lower() == "linux" and not is_windows:
            filtered.append(item)

    return filtered


def get_lowest_price(
    prices: list[dict[str, Any]],
) -> dict[str, Any] | None:

    if not prices:
        return None

    primary = [
        item for item in prices
        if item.get("isPrimaryMeterRegion") is True
    ]

    candidates = primary if primary else prices

    return min(
        candidates,
        key=lambda item: float(item.get("retailPrice", 0)),
    )


def get_hourly_price(
    prices: list[dict[str, Any]],
    os_name: str,
) -> dict[str, Any] | None:

    filtered = filter_os(prices, os_name)

    filtered = [
        item for item in filtered
        if item.get("unitOfMeasure", "").lower() == "1 hour"
        and "spot" not in item.get("meterName", "").lower()
        and "low priority" not in item.get("meterName", "").lower()
    ]

    return get_lowest_price(filtered)


def get_reservation_price(
    prices: list[dict[str, Any]],
) -> dict[str, Any] | None:

    filtered = [
        item for item in prices
        if item.get("reservationTerm") == "1 Year"
        and item.get("unitOfMeasure", "").lower() == "1 hour"
        and "spot" not in item.get("meterName", "").lower()
    ]

    return get_lowest_price(filtered)


def calculate_monthly_price(
    hourly_price: dict[str, Any],
) -> float:

    return (
        float(hourly_price["retailPrice"])
        * HOURS_PER_MONTH
    )


def calculate_windows_license_cost(
    windows_hourly_price: dict[str, Any],
    linux_hourly_price: dict[str, Any],
) -> float:

    license_hourly = (
        float(windows_hourly_price["retailPrice"])
        - float(linux_hourly_price["retailPrice"])
    )

    return max(0.0, license_hourly) * HOURS_PER_MONTH


def build_output(
    region: str,
    sku: str,
    requested_os: str,
    consumption: list[dict[str, Any]],
    reservations: list[dict[str, Any]],
) -> dict[str, Any]:

    linux_payg = get_hourly_price(consumption, "Linux")
    windows_payg = get_hourly_price(consumption, "Windows")

    if linux_payg is None or windows_payg is None:
        raise ValueError(
            "Could not find both Linux and Windows PAYG prices."
        )

    currency = linux_payg.get("currencyCode", "USD")

    if windows_payg.get("currencyCode", currency) != currency:
        raise ValueError(
            "Linux and Windows PAYG prices have different currencies."
        )

    linux_monthly = calculate_monthly_price(linux_payg)
    windows_monthly = calculate_monthly_price(windows_payg)

    license_monthly = calculate_windows_license_cost(
        windows_payg,
        linux_payg,
    )

    # Get Linux 1-year reservation price.
    linux_reservation = get_reservation_price(
        filter_os(reservations, "Linux")
    )

    if linux_reservation is not None:

        reservation_currency = linux_reservation.get(
            "currencyCode",
            currency,
        )

        if reservation_currency != currency:
            raise ValueError(
                "Reservation and PAYG prices have different currencies."
            )

        linux_reserved_monthly = (
            float(linux_reservation["retailPrice"])
            / RESERVATION_MONTHS
        )

        windows_reserved_monthly = (
            linux_reserved_monthly + license_monthly
        )

    else:
        raise ValueError(
            "Linux 1-year reservation pricing was not found."
        )

    # Select pricing according to requested OS.
    if requested_os == "Windows":
        estimated_monthly_cost = round(windows_monthly, 4)
        estimated_reservation_cost = round(
            windows_reserved_monthly, 4
        )
    else:
        estimated_monthly_cost = round(linux_monthly, 4)
        estimated_reservation_cost = round(
            linux_reserved_monthly, 4
        )

    # Final requested JSON structure.
    return {
        "Service category": "Compute",
        "Service type": "Virtual Machines",
        "Custom name": "VM1",
        "OS": requested_os,
        "Region": region,
        "Description": sku,
        "Estimated monthly cost": estimated_monthly_cost,
        "Estimated 1 year reservation cost": estimated_reservation_cost,
        "Estimated upfront cost": 0
    }


def main() -> None:

    parser = argparse.ArgumentParser(
        description="Azure VM pricing calculator"
    )

    parser.add_argument(
        "--os",
        required=True,
        choices=["Linux", "Windows"],
        help="Operating system",
    )

    parser.add_argument(
        "--region",
        required=True,
        help="Azure ARM region name",
    )

    parser.add_argument(
        "--armskuname",
        required=True,
        help="Azure VM ARM SKU",
    )

    args = parser.parse_args()

    try:
        with requests.Session() as session:

            consumption = get_prices(
                args.region,
                args.armskuname,
                "Consumption",
                session,
            )

            reservations = get_prices(
                args.region,
                args.armskuname,
                "Reservation",
                session,
            )

            result = build_output(
                region=args.region,
                sku=args.armskuname,
                requested_os=args.os,
                consumption=consumption,
                reservations=reservations,
            )

        # Write valid JSON to s1.json.
        with open("outputs/s1.json", "w", encoding="utf-8") as json_file:
            json.dump(
                result,
                json_file,
                indent=4,
                ensure_ascii=False,
            )

            json_file.write("\n")

        logger.warning("Successfully generated s1.json")

    except (
        requests.RequestException,
        ValueError,
        KeyError,
        OSError,
    ) as error:
        logger.error("%s", error)
        sys.exit(1)


if __name__ == "__main__":
    main()