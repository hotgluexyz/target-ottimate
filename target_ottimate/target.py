"""Ottimate target class."""

from __future__ import annotations

from hotglue_singer_sdk import typing as th
from hotglue_singer_sdk.target_sdk.target import TargetHotglue

from target_ottimate.auth import OttimateAuthenticator
from target_ottimate.sinks import (
    DimensionsSink,
    InvoiceExportsSink,
    PaymentExportsSink,
    VendorsSink,
)


class TargetOttimate(TargetHotglue):
    """Target for Ottimate."""

    name = "target-ottimate"
    SINK_TYPES = [DimensionsSink, VendorsSink, InvoiceExportsSink, PaymentExportsSink]

    config_jsonschema = th.PropertiesList(
        th.Property("client_id", th.StringType, required=True, description="OAuth client ID"),
        th.Property(
            "client_secret", th.StringType, required=True, description="OAuth client secret"
        ),
        th.Property(
            "api_key", th.StringType, required=True, description="Ottimate account API key"
        ),
        th.Property(
            "api_url",
            th.StringType,
            default="https://api.ottimate.com/v1",
            description="API base URL. Sandbox: https://sandbox-api.ottimate.com/v1",
        ),
        th.Property(
            "ottimate_company_id",
            th.IntegerType,
            description=(
                "Company to write dimensions and vendors to when a record has no "
                "ottimate_company_id. Optional when the credentials see one company."
            ),
        ),
    ).to_dict()

    @classmethod
    def access_token_support(
        cls, connector: TargetOttimate | None = None
    ) -> tuple[type[OttimateAuthenticator], str]:
        """Return the authenticator class and the token endpoint for the configured API URL."""
        api_url = "https://api.ottimate.com/v1"
        if connector is not None:
            api_url = connector.config.get("api_url", api_url)
        return OttimateAuthenticator, f"{api_url.rstrip('/')}/oauth/token"


if __name__ == "__main__":
    TargetOttimate.cli()
