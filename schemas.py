"""Pydantic params models + SDL entity contracts for AppFolio Connector.

All params models are module-scope (V17 federal invariant, same rule as
Cin7 Core Connector / PagerDuty Connector / MuleSoft Connector's schemas.py).
"""
from __future__ import annotations

from pydantic import BaseModel, Field
from imperal_sdk import sdl


class NoParams(BaseModel):
    """Explicit empty params model -- V17 disallows untyped handlers."""
    pass


# ──────────────────────────────────────────────────────────────────────────
# Connection
# ──────────────────────────────────────────────────────────────────────────


class ConnectAppFolioParams(BaseModel):
    vhost: str = Field(
        ...,
        description="Your AppFolio database subdomain (the {vhost} in https://{vhost}.appfolio.com), e.g. 'acmeproperties'.",
    )
    reports_client_id: str = Field(
        "",
        description="Reports API Client ID from Account Settings > Manage API Settings > Reports API Credentials tab. Leave blank to skip Reports API access.",
    )
    reports_client_secret: str = Field(
        "",
        description="Reports API Client Secret from the same Reports API Credentials tab.",
    )
    database_developer_id: str = Field(
        "",
        description="Database API Developer ID, issued by AppFolio support on request. Leave blank to skip Database API access.",
    )
    database_client_id: str = Field(
        "",
        description="Database API Basic Auth Client ID from API Credentials > Basic Auth tab.",
    )
    database_client_secret: str = Field(
        "",
        description="Database API Basic Auth Client Secret from the same Basic Auth tab.",
    )
    label: str = Field("", description="Optional friendly name for this AppFolio connection.")


class ProviderConnection(sdl.Entity):
    id: str = ""
    title: str = ""
    connected: bool = False
    detail: str = ""
    vhost: str = ""
    has_reports_api: bool = False
    has_database_api: bool = False


class ConnectionList(sdl.Entity):
    id: str = ""
    title: str = ""
    connections: list[ProviderConnection] = Field(default_factory=list)


class DisconnectAppFolioParams(BaseModel):
    connection_id: str = Field("", description="Connection id to disconnect, from list_connections.")


class DeleteResult(sdl.Entity):
    title: str = ""
    deleted: bool = False
    id: str = ""


class ListConnectionsParams(NoParams):
    pass


# ──────────────────────────────────────────────────────────────────────────
# Reports API v2 (read-only)
# ──────────────────────────────────────────────────────────────────────────


class RunReportParams(BaseModel):
    connection_id: str = Field("", description="Which AppFolio connection to use. Omit if only one is connected.")
    report_name: str = Field(
        ...,
        description="Report resource name as used by AppFolio's Reports API, e.g. 'rent_roll', 'balance_sheet', 'work_order_detail', 'delinquency_as_of'. Use list_report_catalog to see well-known names, or use any report name your own AppFolio Report Builder exposes.",
    )
    filters: dict = Field(
        default_factory=dict,
        description="Report-specific filter fields as a JSON object, e.g. {\"from_date\": \"2026-01-01\", \"to_date\": \"2026-01-31\", \"property_groups\": [\"1\"]}. Leave empty for the report's default range/scope.",
    )
    paginate_token: str = Field(
        "",
        description="Pagination continuation token from a previous run_report call's next_page_token, to fetch the next page of the same report.",
    )


class ReportRow(sdl.Entity):
    id: str = ""
    title: str = ""
    fields: dict = Field(default_factory=dict)


class ReportResult(sdl.Entity):
    id: str = ""
    title: str = ""
    report_name: str = ""
    rows: list[ReportRow] = Field(default_factory=list)
    row_count: int = 0
    next_page_token: str = ""


class ListReportCatalogParams(BaseModel):
    category: str = Field(
        "",
        description="Filter to one category: financial, property_unit, leasing, tenant, owner, vendor, maintenance, association, rent_roll, registers, other. Leave blank for all categories.",
    )


class ReportCatalogEntry(sdl.Entity):
    id: str = ""
    title: str = ""
    report_name: str = ""
    display_name: str = ""
    category: str = ""
    description: str = ""


class ReportCatalogList(sdl.Entity):
    id: str = ""
    title: str = ""
    entries: list[ReportCatalogEntry] = Field(default_factory=list)


class ExplainReportFieldsParams(BaseModel):
    report_name: str = Field(..., description="Report resource name to explain, from list_report_catalog.")


class ReportExplanation(sdl.Entity):
    id: str = ""
    title: str = ""
    report_name: str = ""
    display_name: str = ""
    category: str = ""
    description: str = ""
    known: bool = False


# ──────────────────────────────────────────────────────────────────────────
# Database API v0 (read + write) -- generic resource CRUD, same pattern as
# Salesforce Connector's create_record/get_record/update_record/delete_record
# for arbitrary sObject types, since AppFolio's Database API spans many
# resource categories without one canonical public endpoint enumeration
# (CONNECTOR_DISCOVERY.md Critical #6/#7).
# ──────────────────────────────────────────────────────────────────────────


class ListRecordsParams(BaseModel):
    connection_id: str = Field("", description="Which AppFolio connection to use. Omit if only one is connected.")
    resource: str = Field(
        ...,
        description="Database API resource path, e.g. 'properties', 'units', 'leases', 'tenants', 'owners', 'work_orders', 'bills', 'vendors', 'charges', 'payments'. Use list_resource_catalog to see well-known resource names per category.",
    )
    filters: dict = Field(default_factory=dict, description="Query filters as a JSON object, e.g. {\"property_id\": \"123\", \"status\": \"open\"}.")
    page: int = Field(1, description="Page number, 1-based.")
    page_size: int = Field(50, description="Rows per page, max 200.")


class GetRecordParams(BaseModel):
    connection_id: str = Field("", description="Which AppFolio connection to use. Omit if only one is connected.")
    resource: str = Field(..., description="Database API resource path, e.g. 'properties', 'work_orders'.")
    record_id: str = Field(..., description="The record's id within that resource.")


class CreateRecordParams(BaseModel):
    connection_id: str = Field("", description="Which AppFolio connection to use. Omit if only one is connected.")
    resource: str = Field(..., description="Database API resource path to create a record in, e.g. 'work_orders', 'bills'.")
    payload: dict = Field(..., description="Field values for the new record, as a JSON object matching that resource's schema.")


class UpdateRecordParams(BaseModel):
    connection_id: str = Field("", description="Which AppFolio connection to use. Omit if only one is connected.")
    resource: str = Field(..., description="Database API resource path, e.g. 'work_orders'.")
    record_id: str = Field(..., description="The record's id to update.")
    payload: dict = Field(..., description="Field values to change, as a JSON object. Only given fields are sent.")


class DeleteRecordParams(BaseModel):
    connection_id: str = Field("", description="Which AppFolio connection to use. Omit if only one is connected.")
    resource: str = Field(..., description="Database API resource path, e.g. 'work_orders'.")
    record_id: str = Field(..., description="The record's id to delete.")


class BulkUpdateRecordsParams(BaseModel):
    connection_id: str = Field("", description="Which AppFolio connection to use. Omit if only one is connected.")
    resource: str = Field(..., description="Database API resource path, e.g. 'work_orders'.")
    record_ids: list[str] = Field(..., description="1-100 explicit record ids to update with the same field values.")
    payload: dict = Field(..., description="Field values to apply to every listed record.")


class GenericRecord(sdl.Entity):
    title: str = ""
    id: str = ""
    resource: str = ""
    fields: dict = Field(default_factory=dict)


class GenericRecordList(sdl.Entity):
    id: str = ""
    title: str = ""
    resource: str = ""
    items: list[GenericRecord] = Field(default_factory=list)
    row_count: int = 0


class ActionResultEntity(sdl.Entity):
    id: str = ""
    title: str = ""
    ok: bool = False
    detail: str = ""


class BulkActionResult(sdl.Entity):
    id: str = ""
    title: str = ""
    resource: str = ""
    updated_count: int = 0
    failed_ids: list[str] = Field(default_factory=list)


class ListResourceCatalogParams(BaseModel):
    category: str = Field(
        "",
        description="Filter to one category: properties, leasing, accounting, maintenance, people, community_associations, corporate_accounting, custom_fields, system. Leave blank for all categories.",
    )


class ResourceCatalogEntry(sdl.Entity):
    id: str = ""
    title: str = ""
    resource: str = ""
    category: str = ""
    supports_write: bool = False
    description: str = ""


class ResourceCatalogList(sdl.Entity):
    id: str = ""
    title: str = ""
    entries: list[ResourceCatalogEntry] = Field(default_factory=list)


# ──────────────────────────────────────────────────────────────────────────
# Value-add (Tier 3) reports -- built on top of the two APIs above
# ──────────────────────────────────────────────────────────────────────────


class AuditPortfolioHealthParams(BaseModel):
    connection_id: str = Field("", description="Which AppFolio connection to use. Omit if only one is connected.")
    stale_days: int = Field(30, description="A work order open and not completed/closed/cancelled since this many days ago is flagged as stale.")


class PortfolioAuditFinding(sdl.Entity):
    id: str = ""
    title: str = ""
    category: str = ""
    severity: str = ""
    reference_id: str = ""
    detail: str = ""


class PortfolioAuditReport(sdl.Entity):
    id: str = ""
    title: str = ""
    findings: list[PortfolioAuditFinding] = Field(default_factory=list)
    vacant_unit_count: int = 0
    overdue_work_order_count: int = 0
    expiring_lease_count: int = 0
    delinquent_tenant_count: int = 0


class GetLeaseExpirationReportParams(BaseModel):
    connection_id: str = Field("", description="Which AppFolio connection to use. Omit if only one is connected.")
    days_ahead: int = Field(60, description="Window size in days from today to flag leases expiring within.")


class LeaseExpirationRow(sdl.Entity):
    id: str = ""
    title: str = ""
    lease_id: str = ""
    property_name: str = ""
    unit_name: str = ""
    tenant_name: str = ""
    expiration_date: str = ""


class LeaseExpirationReport(sdl.Entity):
    id: str = ""
    title: str = ""
    days_ahead: int = 0
    rows: list[LeaseExpirationRow] = Field(default_factory=list)


class GetVacancySnapshotParams(BaseModel):
    connection_id: str = Field("", description="Which AppFolio connection to use. Omit if only one is connected.")
    property_id: str = Field("", description="Filter to one property id. Omit for the whole portfolio.")


class VacancySnapshot(sdl.Entity):
    id: str = ""
    title: str = ""
    total_units: int = 0
    vacant_units: int = 0
    vacancy_rate_pct: float = 0.0
