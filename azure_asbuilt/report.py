"""Core utilities for building Azure as-built documentation."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, MutableMapping, Sequence, Tuple

from azure.identity import DefaultAzureCredential
from azure.mgmt.network import NetworkManagementClient
from azure.mgmt.resource import ResourceManagementClient
from docx import Document
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

# Mapping of resource types to Azure service names and descriptions
RESOURCE_TYPE_DETAILS: Dict[str, Tuple[str, str]] = {
    "Microsoft.CognitiveServices/accounts": (
        "Azure Cognitive Services",
        "Provides AI and machine learning services.",
    ),
    "Microsoft.Compute/virtualMachines": (
        "Azure Virtual Machines",
        "Scalable computing resources for running applications.",
    ),
    "Microsoft.Network/virtualNetworks": (
        "Azure Virtual Networks",
        "Enables secure connections between Azure services.",
    ),
    "Microsoft.Storage/storageAccounts": (
        "Azure Storage Accounts",
        "Scalable cloud storage solutions.",
    ),
    "Microsoft.Web/sites": (
        "Azure App Service",
        "Platform for building and hosting web apps.",
    ),
    "Microsoft.Sql/servers": (
        "Azure SQL Database",
        "Managed database service for SQL Server.",
    ),
    "Microsoft.KeyVault/vaults": (
        "Azure Key Vault",
        "Securely stores and manages access to secrets.",
    ),
    "Microsoft.ContainerRegistry/registries": (
        "Azure Container Registry",
        "Stores and manages container images.",
    ),
    "Microsoft.Kubernetes/connectedClusters": (
        "Azure Arc-enabled Kubernetes",
        "Manages Kubernetes clusters across environments.",
    ),
    "Microsoft.Network/publicIPAddresses": (
        "Azure Public IP Addresses",
        "Provides static and dynamic public IP addresses.",
    ),
    "Microsoft.Network/networkSecurityGroups": (
        "Azure Network Security Groups",
        "Controls inbound and outbound traffic to resources.",
    ),
    "Microsoft.Network/loadBalancers": (
        "Azure Load Balancers",
        "Distributes traffic among multiple servers.",
    ),
    "Microsoft.Network/applicationGateways": (
        "Azure Application Gateways",
        "Manages application delivery and load balancing.",
    ),
    "Microsoft.Network/dnszones": (
        "Azure DNS Zones",
        "Hosts DNS domains and manages DNS records.",
    ),
    "Microsoft.Network/expressRouteCircuits": (
        "Azure ExpressRoute Circuits",
        "Private connections between on-premises networks and Azure.",
    ),
    "Microsoft.Network/virtualNetworkGateways": (
        "Azure Virtual Network Gateways",
        "Connects on-premises networks to Azure VNets.",
    ),
    "Microsoft.Network/routeTables": (
        "Azure Route Tables",
        "Defines routes for network traffic.",
    ),
    "Microsoft.ContainerInstance/containerGroups": (
        "Azure Container Instances",
        "Runs containers without managing servers.",
    ),
    "Microsoft.ContainerService/managedClusters": (
        "Azure Kubernetes Service (AKS)",
        "Managed Kubernetes service for containerized applications.",
    ),
    "Microsoft.DocumentDB/databaseAccounts": (
        "Azure Cosmos DB",
        "Globally distributed multi-model database service.",
    ),
    "Microsoft.EventHub/namespaces": (
        "Azure Event Hubs",
        "Big data streaming platform and event ingestion service.",
    ),
    "Microsoft.Insights/components": (
        "Azure Application Insights",
        "Monitors and diagnoses application performance issues.",
    ),
    "Microsoft.Logic/workflows": (
        "Azure Logic Apps",
        "Automates workflows and integrates apps and data.",
    ),
    "Microsoft.MachineLearningServices/workspaces": (
        "Azure Machine Learning",
        "Platform for building and deploying machine learning models.",
    ),
    "Microsoft.ManagedIdentity/userAssignedIdentities": (
        "Azure Managed Identities",
        "Provides identity management for Azure resources.",
    ),
    "Microsoft.OperationalInsights/workspaces": (
        "Azure Log Analytics",
        "Collects and analyzes log data.",
    ),
    "Microsoft.Relay/namespaces": (
        "Azure Relay",
        "Enables hybrid applications by bridging on-premises and cloud environments.",
    ),
    "Microsoft.Search/searchServices": (
        "Azure Cognitive Search",
        "Search-as-a-service for building search experiences.",
    ),
    "Microsoft.ServiceBus/namespaces": (
        "Azure Service Bus",
        "Fully managed enterprise message broker.",
    ),
    "Microsoft.SignalRService/signalr": (
        "Azure SignalR Service",
        "Real-time messaging service for web applications.",
    ),
    "Microsoft.Sql/servers/databases": (
        "Azure SQL Databases",
        "Managed relational database service.",
    ),
    "Microsoft.StreamAnalytics/streamingjobs": (
        "Azure Stream Analytics",
        "Real-time data processing service.",
    ),
    "Microsoft.Synapse/workspaces": (
        "Azure Synapse Analytics",
        "Analytics service that brings together big data and data warehousing.",
    ),
    "Microsoft.Web/serverfarms": (
        "Azure App Service Plans",
        "Plans for hosting web apps, mobile apps, and API apps.",
    ),
}

# Define specific headers for each Azure service type
SERVICE_HEADERS: Dict[str, List[str]] = {
    "Azure Virtual Machines": ["Name", "Resource Group", "Location", "Size", "OS Type", "Tags"],
    "Azure Virtual Networks": ["Name", "Resource Group", "Location", "Address Space", "Tags"],
    "Azure Storage Accounts": ["Name", "Resource Group", "Location", "SKU", "Access Tier", "Tags"],
    "Azure App Service": ["Name", "Resource Group", "Location", "App Service Plan", "State", "Tags"],
    "Azure SQL Database": ["Name", "Resource Group", "Location", "Database Edition", "Service Objective", "Tags"],
}


@dataclass(frozen=True)
class AzureClientBundle:
    """Container for Azure SDK clients that belong to a subscription."""

    subscription_id: str
    resource_client: ResourceManagementClient
    network_client: NetworkManagementClient


@dataclass
class ResourceSection:
    """Represents a single section of the generated document."""

    title: str
    description: str
    content: List[MutableMapping[str, str]]


@dataclass
class ResourceCounts:
    """Tracks summary information about discovered Azure resources."""

    subscription_total: int
    resource_groups: set[str] = field(default_factory=set)
    virtual_machines: int = 0
    disks: int = 0
    storage_accounts: int = 0
    vnets: int = 0

    def as_dict(self) -> Dict[str, int]:
        """Return the counts as a serialisable dictionary."""

        return {
            "subscriptions": self.subscription_total,
            "resource_groups": len(self.resource_groups),
            "virtual_machines": self.virtual_machines,
            "disks": self.disks,
            "storage_accounts": self.storage_accounts,
            "vnets": self.vnets,
        }


def configure_logging(log_path: str = "asbuiltlogs.txt", level: int = logging.INFO) -> None:
    """Configure root logging handlers in an idempotent manner."""

    logger = logging.getLogger()
    if logger.handlers:
        return

    Path(log_path).parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(levelname)s - %(message)s",
        handlers=[
            logging.FileHandler(log_path, mode="w"),
            logging.StreamHandler(),
        ],
    )


def load_azure_clients(subscription_ids: Sequence[str]) -> List[AzureClientBundle]:
    """Instantiate Azure SDK clients for the provided subscriptions."""

    credential = DefaultAzureCredential()
    bundles: List[AzureClientBundle] = []
    for subscription_id in subscription_ids:
        subscription_id = subscription_id.strip()
        if not subscription_id:
            continue
        logging.debug("Creating clients for subscription %s", subscription_id)
        bundles.append(
            AzureClientBundle(
                subscription_id=subscription_id,
                resource_client=ResourceManagementClient(credential, subscription_id),
                network_client=NetworkManagementClient(credential, subscription_id),
            )
        )
    if not bundles:
        raise ValueError("At least one valid subscription ID must be provided.")
    return bundles


def fetch_resource_collections(bundles: Iterable[AzureClientBundle]) -> Dict[str, List[MutableMapping[str, str]]]:
    """Fetch Azure resources across subscriptions grouped by type."""

    all_resources: Dict[str, List[MutableMapping[str, str]]] = {}
    for bundle in bundles:
        try:
            logging.info("Fetching resources for subscription %s", bundle.subscription_id)
            for resource in bundle.resource_client.resources.list():
                resource_type = resource.type
                all_resources.setdefault(resource_type, []).append(resource.as_dict())
        except Exception as exc:  # pylint: disable=broad-except
            logging.error(
                "Error fetching data for subscription %s: %s",
                bundle.subscription_id,
                exc,
            )
    return all_resources


def process_resource_data(
    resources: Mapping[str, Sequence[MutableMapping[str, str]]],
    subscription_total: int,
) -> Tuple[List[ResourceSection], ResourceCounts]:
    """Process resource data to extract structured document sections and counts."""

    sections: List[ResourceSection] = []
    counts = ResourceCounts(subscription_total=subscription_total)

    for resource_type, resource_list in resources.items():
        service_name, service_description = RESOURCE_TYPE_DETAILS.get(
            resource_type, (resource_type, "Description not available."),
        )
        section_content: List[MutableMapping[str, str]] = []
        for resource in resource_list:
            counts.resource_groups.add(resource.get("resourceGroup", "N/A"))
            if resource_type == "Microsoft.Compute/virtualMachines":
                counts.virtual_machines += 1
            elif resource_type == "Microsoft.Compute/disks":
                counts.disks += 1
            elif resource_type == "Microsoft.Storage/storageAccounts":
                counts.storage_accounts += 1
            elif resource_type == "Microsoft.Network/virtualNetworks":
                counts.vnets += 1

            resource_details: MutableMapping[str, str] = {
                "Name": resource.get("name", "N/A"),
                "Resource Group": resource.get("resourceGroup", "N/A"),
                "Location": resource.get("location", "N/A"),
                "Kind": resource.get("kind", "N/A"),
                "SKU": resource.get("sku", {}).get("name", "N/A"),
                "Tags": resource.get("tags", "N/A"),
                "ID": resource.get("id", "N/A"),
            }

            if resource_type == "Microsoft.Network/virtualNetworks":
                prefixes = resource.get("addressSpace", {}).get("addressPrefixes", [])
                resource_details["Address Space"] = ", ".join(prefixes)

            section_content.append(resource_details)

        sections.append(
            ResourceSection(
                title=f"Service: {service_name}",
                description=service_description,
                content=section_content,
            )
        )

    logging.info("Processed resource data: %s", counts.as_dict())
    return sections, counts


def remove_empty_columns(headers: Sequence[str], content: Sequence[MutableMapping[str, str]]) -> Tuple[List[str], List[MutableMapping[str, str]]]:
    """Remove table columns that do not contain any data."""

    non_empty_headers = [
        header for header in headers if any(item.get(header, "N/A") != "N/A" for item in content)
    ]
    filtered_content: List[MutableMapping[str, str]] = [
        {key: value for key, value in item.items() if key in non_empty_headers}
        for item in content
    ]
    return non_empty_headers, filtered_content


def add_custom_styles(doc: Document) -> None:
    """Configure base styles for the generated document."""

    style = doc.styles["Normal"]
    font = style.font
    font.name = "Aptos"
    font.size = Pt(12)
    font.color.rgb = RGBColor(0, 0, 0)


def set_table_borders(table) -> None:  # type: ignore[no-untyped-def]
    """Set borders for all cells in a table and add outside borders."""

    tbl = table._tbl  # pylint: disable=protected-access
    tbl_borders = OxmlElement("w:tblBorders")
    for border_name in ("top", "left", "bottom", "right", "insideH", "insideV"):
        border = OxmlElement(f"w:{border_name}")
        border.set(qn("w:val"), "single")
        border.set(qn("w:sz"), "6")
        border.set(qn("w:space"), "0")
        border.set(qn("w:color"), "auto")
        tbl_borders.append(border)
    tbl.tblPr.append(tbl_borders)


def format_table_header(table, headers: Sequence[str]) -> None:  # type: ignore[no-untyped-def]
    """Format table header with bold letters, white font colour, and a light blue background."""

    hdr_cells = table.rows[0].cells
    for idx, header in enumerate(headers):
        hdr_cells[idx].text = header
        cell_para = hdr_cells[idx].paragraphs[0]
        cell_run = cell_para.runs[0]
        cell_run.bold = True
        cell_run.font.color.rgb = RGBColor(255, 255, 255)
        cell_run.font.size = Pt(12)

        cell_tc_pr = hdr_cells[idx]._element.get_or_add_tcPr()  # pylint: disable=protected-access
        cell_shading = OxmlElement("w:shd")
        cell_shading.set(qn("w:fill"), "87CEEB")
        cell_tc_pr.append(cell_shading)


def generate_document(
    sections: Sequence[ResourceSection],
    counts: ResourceCounts,
    filename: str = "asbuilt.docx",
) -> str:
    """Generate a Word document with the given sections and counts."""

    doc = Document()
    add_custom_styles(doc)

    title_page = doc.add_paragraph()
    title_page.add_run("As-Built Document").bold = True
    title_page.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER
    doc.add_paragraph("\n\n\n\n\n")

    doc.add_heading("Summary", level=1)
    doc.add_paragraph(
        "This As-Built Document provides a comprehensive overview of the current state of Azure "
        "resources within the specified subscription IDs. It includes detailed information about "
        "various services, such as Virtual Machines, Storage Accounts, Virtual Networks, and more. "
        "Each section contains a description of the service, a table of key resource attributes, and "
        "unique resource IDs."
    )

    summary_counts = counts.as_dict()
    doc.add_heading("Total Counts", level=1)
    doc.add_paragraph(f"Subscriptions: {summary_counts['subscriptions']}")
    doc.add_paragraph(f"Resource Groups: {summary_counts['resource_groups']}")
    doc.add_paragraph(f"Virtual Machines: {summary_counts['virtual_machines']}")
    doc.add_paragraph(f"Disks: {summary_counts['disks']}")
    doc.add_paragraph(f"Storage Accounts: {summary_counts['storage_accounts']}")
    doc.add_paragraph(f"Virtual Networks: {summary_counts['vnets']}")

    doc.add_heading("Table of Contents", level=1)
    toc = doc.add_paragraph()
    toc_run = toc.add_run()
    for index, section in enumerate(sections):
        toc_run.add_text(f"{index + 1}. {section.title} ................... ")
        toc_run.add_text(f"Page {index + 6}")
        toc_run.add_break()

    doc.add_page_break()

    for section in sections:
        doc.add_heading(section.title, level=1)
        doc.add_paragraph(section.description)

        service_name = section.title.replace("Service: ", "")
        headers = SERVICE_HEADERS.get(
            service_name,
            ["Name", "Resource Group", "Location", "Kind", "SKU", "Tags"],
        )

        if service_name == "Azure Virtual Networks":
            headers = ["Name", "Resource Group", "Location", "Address Space", "Tags"]

        headers, content = remove_empty_columns(headers, section.content)

        table = doc.add_table(rows=1, cols=len(headers))
        format_table_header(table, headers)

        for item in content:
            row_cells = table.add_row().cells
            for idx, header in enumerate(headers):
                row_cells[idx].text = str(item.get(header, "N/A"))

        set_table_borders(table)

        for item in section.content:
            resource_id = item.get("ID", "N/A")
            logging.debug("Resource ID: %s", resource_id)
            id_paragraph = doc.add_paragraph()
            id_run = id_paragraph.add_run(f"ID: {resource_id}")
            id_run.bold = True

        doc.add_paragraph("\n")

    doc.save(filename)
    logging.info("Document saved as %s", filename)
    return filename


def build_document_for_subscriptions(
    subscription_ids: Sequence[str],
    output_path: str = "asbuilt.docx",
) -> str:
    """High-level helper that builds the as-built document for the given subscriptions."""

    cleaned_ids = [subscription_id.strip() for subscription_id in subscription_ids if subscription_id.strip()]
    bundles = load_azure_clients(cleaned_ids)
    resources = fetch_resource_collections(bundles)
    sections, counts = process_resource_data(resources, subscription_total=len(cleaned_ids))
    return generate_document(sections, counts, filename=output_path)
