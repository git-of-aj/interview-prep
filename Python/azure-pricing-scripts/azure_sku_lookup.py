
import json
import sys
from datetime import datetime, timezone

from azure.identity import DefaultAzureCredential
from azure.mgmt.compute import ComputeManagementClient
from azure.core.exceptions import AzureError


# ============================================================
# CONFIGURATION
# ============================================================

SUBSCRIPTION_ID = "38e274f8-10b9-4348-bd1d-62d18e5458d1"

REGION = "uaenorth"

SERVICE_NAME = "virtualMachines"

# Mandatory SKU filters
VCPU_FILTER = 4
RAM_FILTER_GB = 16

# Optional SKU name filter
SKU_NAME_FILTER = None
# Example: "Standard_D"

INCLUDE_RESTRICTED = False

OUTPUT_FILE = "azure_filtered_skus.json"


# ============================================================
# VALIDATE CONFIGURATION
# ============================================================

def validate_config():

    if not SUBSCRIPTION_ID or SUBSCRIPTION_ID == "YOUR_SUBSCRIPTION_ID":
        raise ValueError("Subscription ID is mandatory.")

    if not REGION:
        raise ValueError("Azure region is mandatory.")

    if not SERVICE_NAME:
        raise ValueError("Service name is mandatory.")

    if VCPU_FILTER is None or VCPU_FILTER <= 0:
        raise ValueError("A valid vCPU filter is mandatory.")

    if RAM_FILTER_GB is None or RAM_FILTER_GB <= 0:
        raise ValueError("A valid RAM filter is mandatory.")


# ============================================================
# EXTRACT SKU CAPABILITIES
# ============================================================

def get_capability_value(sku, capability_name):

    for capability in (sku.capabilities or []):

        if capability.name.lower() == capability_name.lower():
            return capability.value

    return None


# ============================================================
# CONVERT SKU TO JSON
# ============================================================

def serialize_sku(sku):

    return {
        "name": sku.name,
        "resource_type": sku.resource_type,
        "tier": sku.tier,
        "size": sku.size,
        "family": sku.family,
        "locations": sku.locations or [],

        "vcpu": get_capability_value(sku, "vCPUs"),
        "ram_gb": get_capability_value(sku, "MemoryGB"),

        "capabilities": [
            {
                "name": capability.name,
                "value": capability.value
            }
            for capability in (sku.capabilities or [])
        ],

        "location_info": [
            {
                "location": location.location,
                "zones": location.zones or []
            }
            for location in (sku.location_info or [])
        ],

        "restrictions": [
            {
                "type": restriction.type,
                "reason_code": restriction.reason_code,
                "values": restriction.values or []
            }
            for restriction in (sku.restrictions or [])
        ]
    }


# ============================================================
# MAIN SKU LOOKUP
# ============================================================

def get_azure_skus():

    credential = None

    try:

        validate_config()

        credential = DefaultAzureCredential()

        client = ComputeManagementClient(
            credential=credential,
            subscription_id=SUBSCRIPTION_ID
        )

        sku_iterator = client.resource_skus.list(
            filter=f"location eq '{REGION}'"
        )

        sku_results = []

        for sku in sku_iterator:

            # Filter resource type
            if (
                (sku.resource_type or "").lower()
                != SERVICE_NAME.lower()
            ):
                continue

            # Optional SKU name filter
            if (
                SKU_NAME_FILTER
                and SKU_NAME_FILTER.lower()
                not in (sku.name or "").lower()
            ):
                continue

            # Exclude restricted SKUs
            if not INCLUDE_RESTRICTED and sku.restrictions:
                continue

            # Extract vCPU and RAM capabilities
            vcpu = get_capability_value(sku, "vCPUs")
            ram = get_capability_value(sku, "MemoryGB")

            # Skip SKUs without these capabilities
            if vcpu is None or ram is None:
                continue

            try:
                vcpu_value = float(vcpu)
                ram_value = float(ram)
            except (ValueError, TypeError):
                continue

            # Mandatory exact matching
            if vcpu_value != VCPU_FILTER:
                continue

            if ram_value != RAM_FILTER_GB:
                continue

            sku_results.append(serialize_sku(sku))

        response = {
            "status": "success",
            "subscription_id": SUBSCRIPTION_ID,
            "region": REGION,
            "service_name": SERVICE_NAME,

            "filters": {
                "vcpu": VCPU_FILTER,
                "ram_gb": RAM_FILTER_GB,
                "sku_name": SKU_NAME_FILTER
            },

            "sku_count": len(sku_results),

            "retrieved_at": datetime.now(
                timezone.utc
            ).isoformat(),

            "skus": sku_results
        }

        return response

    except AzureError as error:

        return {
            "status": "error",
            "error_type": "AzureAPIError",
            "message": str(error)
        }

    except Exception as error:

        return {
            "status": "error",
            "error_type": type(error).__name__,
            "message": str(error)
        }

    finally:

        if credential:
            credential.close()


# ============================================================
# EXECUTION
# ============================================================

if __name__ == "__main__":

    result = get_azure_skus()

    json_output = json.dumps(
        result,
        indent=4
    )

    with open(
        OUTPUT_FILE,
        "w",
        encoding="utf-8"
    ) as file:

        file.write(json_output)

    print(json_output)

    if result["status"] == "error":
        sys.exit(1)
