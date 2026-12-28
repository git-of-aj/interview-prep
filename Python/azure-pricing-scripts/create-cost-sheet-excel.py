import json
import pandas as pd

from datetime import datetime, timedelta, timezone
from pathlib import Path

from azure.identity import DefaultAzureCredential
from azure.storage.blob import (
    BlobServiceClient,
    BlobSasPermissions,
    generate_blob_sas
)


STORAGE_ACCOUNT_URL = "https://sopcoforge.blob.core.windows.net"
CONTAINER_NAME = "output"


def upload_blob_and_generate_user_delegation_sas(
    output_file,
    expiry_hours=1
):
    """
    Upload Excel file to Azure Blob Storage and generate
    a read-only User Delegation SAS URL.
    """

    credential = DefaultAzureCredential()

    blob_service_client = BlobServiceClient(
        account_url=STORAGE_ACCOUNT_URL,
        credential=credential
    )

    try:
        container_client = blob_service_client.get_container_client(
            CONTAINER_NAME
        )

        blob_name = Path(output_file).name

        blob_client = container_client.get_blob_client(blob_name)

        # Upload Excel file
        with open(output_file, "rb") as file:
            blob_client.upload_blob(
                file,
                overwrite=True
            )

        print(f"Excel uploaded successfully: {blob_name}")

        # SAS validity period
        start_time = datetime.now(timezone.utc)
        expiry_time = start_time + timedelta(hours=expiry_hours)

        # Request User Delegation Key
        user_delegation_key = (
            blob_service_client.get_user_delegation_key(
                key_start_time=start_time,
                key_expiry_time=expiry_time
            )
        )

        print("User Delegation Key generated successfully.")

        # Generate read-only SAS
        sas_token = generate_blob_sas(
            account_name=blob_service_client.account_name,
            container_name=CONTAINER_NAME,
            blob_name=blob_name,
            user_delegation_key=user_delegation_key,
            permission=BlobSasPermissions(read=True),
            start=start_time,
            expiry=expiry_time
        )

        sas_url = f"{blob_client.url}?{sas_token}"

        print(
            f"\nUser Delegation SAS URL "
            f"(valid for {expiry_hours} hour(s)):"
        )
        print(sas_url)

        return sas_url

    finally:
        blob_service_client.close()
        credential.close()


def create_cost_estimate_excel(
    json_file,
    output_file="CostEstimate.xlsx"
):

    # Read JSON file
    with open(json_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    # Required Excel columns and order
    columns = [
        "Service category",
        "Service type",
        "Custom name",
        "OS",
        "Region",
        "Description",
        "Estimated monthly cost",
        "Estimated 1 year reservation cost",
        "Estimated upfront cost"
    ]

    # Create DataFrame (supports both single object and list of objects)
    if isinstance(data, dict):
        df = pd.DataFrame([data])
    elif isinstance(data, list):
        df = pd.DataFrame(data)
    else:
        raise ValueError(
            "Invalid JSON format. Expected a JSON object or list of objects."
        )

    # Ensure all required columns exist and follow specified order
    df = df.reindex(columns=columns)

    # Generate Excel file
    with pd.ExcelWriter(output_file, engine="openpyxl") as writer:

        df.to_excel(
            writer,
            sheet_name="Estimate",
            index=False
        )

        worksheet = writer.sheets["Estimate"]

        # Freeze header row
        worksheet.freeze_panes = "A2"

        # Auto-size columns
        for column in worksheet.columns:

            max_length = max(
                len(str(cell.value))
                if cell.value is not None else 0
                for cell in column
            )

            worksheet.column_dimensions[
                column[0].column_letter
            ].width = max_length + 5

        # Currency formatting
        # G = Estimated monthly cost
        # H = Estimated 1 year reservation cost
        # I = Estimated upfront cost

        for row in range(2, len(df) + 2):

            worksheet[f"G{row}"].number_format = "$#,##0.00"
            worksheet[f"H{row}"].number_format = "$#,##0.00"
            worksheet[f"I{row}"].number_format = "$#,##0.00"

    print(f"Excel created successfully: {output_file}")

    # Upload Excel and generate User Delegation SAS
    sas_url = upload_blob_and_generate_user_delegation_sas(
        output_file=output_file,
        expiry_hours=1
    )

    return sas_url


if __name__ == "__main__":

    sas_url = create_cost_estimate_excel(
        json_file="s1.json",
        output_file="CostEstimate.xlsx"
    )

    print("\nFinal Excel download URL:")
    print(sas_url)