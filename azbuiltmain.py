"""CLI entry point for generating Azure as-built reports for multiple subscriptions."""

from __future__ import annotations

import os
from typing import List

from azure_asbuilt import build_document_for_subscriptions, configure_logging

SUBSCRIPTION_IDS_ENV = "AZURE_SUBSCRIPTION_IDS"
OUTPUT_PATH_ENV = "ASBUILT_OUTPUT_PATH"
LOG_PATH_ENV = "ASBUILT_LOG_PATH"


def parse_subscription_ids(raw_ids: str) -> List[str]:
    """Split and sanitise the comma separated subscription identifiers."""

    return [subscription_id.strip() for subscription_id in raw_ids.split(",") if subscription_id.strip()]


def main() -> None:
    """Generate an as-built document for the subscriptions specified via environment variables."""

    log_path = os.getenv(LOG_PATH_ENV, "asbuiltlogs.txt")
    configure_logging(log_path)

    raw_subscription_ids = os.getenv(SUBSCRIPTION_IDS_ENV)
    if not raw_subscription_ids:
        raise ValueError(
            "No Azure subscription IDs were provided. Set the AZURE_SUBSCRIPTION_IDS environment variable to a "
            "comma-separated list of subscription IDs.",
        )

    subscription_ids = parse_subscription_ids(raw_subscription_ids)
    if not subscription_ids:
        raise ValueError(
            "No valid Azure subscription IDs were found after parsing the AZURE_SUBSCRIPTION_IDS environment variable.",
        )

    output_path = os.getenv(OUTPUT_PATH_ENV, "asbuilt.docx")
    build_document_for_subscriptions(subscription_ids, output_path)


if __name__ == "__main__":
    main()
