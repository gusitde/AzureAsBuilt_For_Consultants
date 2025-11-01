"""Utility functions for generating Azure as-built documentation."""

from .report import (
    AzureClientBundle,
    ResourceCounts,
    ResourceSection,
    build_document_for_subscriptions,
    configure_logging,
    fetch_resource_collections,
    generate_document,
    load_azure_clients,
    process_resource_data,
    remove_empty_columns,
)

__all__ = [
    "AzureClientBundle",
    "ResourceCounts",
    "ResourceSection",
    "build_document_for_subscriptions",
    "configure_logging",
    "fetch_resource_collections",
    "generate_document",
    "load_azure_clients",
    "process_resource_data",
    "remove_empty_columns",
]
