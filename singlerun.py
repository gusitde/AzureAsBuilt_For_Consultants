"""Helper script for generating an as-built report for a single subscription."""

from __future__ import annotations

import argparse

from azure_asbuilt import build_document_for_subscriptions, configure_logging


def main() -> None:
    """Generate an as-built document for a single subscription specified on the command line."""

    parser = argparse.ArgumentParser(description="Generate an Azure as-built report for one subscription.")
    parser.add_argument(
        "subscription_id",
        help="The Azure subscription identifier to document.",
    )
    parser.add_argument(
        "--output",
        default="asbuilt.docx",
        help="Path to the output Word document (default: %(default)s).",
    )
    parser.add_argument(
        "--log",
        default="asbuiltlogs.txt",
        help="Path to the log file (default: %(default)s).",
    )
    args = parser.parse_args()

    configure_logging(args.log)
    build_document_for_subscriptions([args.subscription_id], args.output)


if __name__ == "__main__":
    main()
