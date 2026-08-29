"""Chat functions for AppFolio Connector: connection management, generic
Reports API v2 report runner, generic Database API v0 record CRUD, and
value-add reports (Tier 3). Built on appfolio_client.py / schemas.py /
catalog_data.py, following the same shape as Cin7 Core Connector's /
Salesforce Connector's handlers.py (Salesforce precedent chosen for the
generic-resource CRUD pattern, since AppFolio's Database API v0 spans many
resource categories without one canonical public list of field schemas
per type -- CONNECTOR_DISCOVERY.md Critical #6/#7).
"""
from __future__ import annotations

import json
import uuid
from decimal import Decimal, InvalidOperation

import appfolio_client as ac
import catalog_data as cat
from app import ext, chat
from imperal_sdk import ActionResult
from schemas import (
    NoParams,
    ConnectAppFolioParams, ProviderConnection, ConnectionList,
    DisconnectAppFolioParams, DeleteResult, ListConnectionsParams,
    RunReportParams, ReportRow, ReportResult,
    ListReportCatalogParams, ReportCatalogEntry, ReportCatalogList,
    ExplainReportFieldsParams, ReportExplanation,
    ListRecordsParams, GetRecordParams, CreateRecordParams, UpdateRecordParams,
    DeleteRecordParams, BulkUpdateRecordsParams,
    GenericRecord, GenericRecordList, BulkActionResult,
    ListResourceCatalogParams, ResourceCatalogEntry, ResourceCatalogList,
    AuditPortfolioHealthParams, PortfolioAuditFinding, PortfolioAuditReport,
    GetLeaseExpirationReportParams, LeaseExpirationRow, LeaseExpirationReport,
    GetVacancySnapshotParams, VacancySnapshot,
)

CONN_SECRET = "appfolio_connections"


# ──────────────────────────────────────────────────────────────────────────
# Connection storage helpers
# ──────────────────────────────────────────────────────────────────────────


async def _load_connections(ctx) -> list[dict]:
    raw = await ctx.secrets.get(CONN_SECRET)
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        return []
    return data if isinstance(data, list) else []


async def _save_connections(ctx, connections: list[dict]) -> None:
    await ctx.secrets.set(CONN_SECRET, json.dumps(connections))


async def _resolve_connection(ctx, connection_id: str = "") -> dict | None:
    connections = await _load_connections(ctx)
    if not connections:
        return None
    if connection_id:
        for c in connections:
            if c.get("id") == connection_id:
                return c
        return None
    return connections[0]


def _connection_to_entity(record: dict) -> ProviderConnection:
    return ProviderConnection(
        id=record.get("id", ""),
        title=record.get("label") or record.get("vhost", ""),
        connected=True,
        detail=record.get("vhost", ""),
        vhost=record.get("vhost", ""),
        has_reports_api=bool(record.get("reports_client_id") and record.get("reports_client_secret")),
        has_database_api=bool(record.get("database_client_id") and record.get("database_client_secret") and record.get("database_developer_id")),
    )


# ──────────────────────────────────────────────────────────────────────────
# Connection management
# ──────────────────────────────────────────────────────────────────────────


@chat.function(
    "connect_appfolio",
    "Connect an AppFolio account by saving its Reports API and/or Database API credentials, after checking whichever pair is provided actually works.",
    action_type="write",
    chain_callable=True,
    data_model=ProviderConnection,
    event="appfolio-connector.connect_appfolio",
    effects=["appfolio.provider.connected"],
)
async def connect_appfolio(ctx, params: ConnectAppFolioParams) -> ActionResult:
    """Connect an AppFolio account by saving its Reports API and/or Database API credentials."""
    if not params.vhost:
        return ActionResult.error("AppFolio vhost (database subdomain) is required.", code="APPFOLIO_MISSING_FIELDS")
    has_reports = bool(params.reports_client_id and params.reports_client_secret)
    has_database = bool(params.database_client_id and params.database_client_secret and params.database_developer_id)
    if not has_reports and not has_database:
        return ActionResult.error(
            "Provide at least one full credential pair: Reports API (Client ID + Secret) or Database API (Developer ID + Client ID + Secret).",
            code="APPFOLIO_MISSING_FIELDS",
        )
    if has_reports:
        check = await ac.check_reports_connection(ctx, params.vhost, params.reports_client_id, params.reports_client_secret)
        if not check.get("ok"):
            return ActionResult.error(check.get("error", "Could not verify Reports API credentials."), code=check.get("error_code", ac.CREDENTIALS_REJECTED))
    if has_database:
        check = await ac.check_database_connection(ctx, params.vhost, params.database_developer_id, params.database_client_id, params.database_client_secret)
        if not check.get("ok"):
            return ActionResult.error(check.get("error", "Could not verify Database API credentials."), code=check.get("error_code", ac.CREDENTIALS_REJECTED))
    connections = await _load_connections(ctx)
    conn_id = str(uuid.uuid4())
    record = {
        "id": conn_id,
        "vhost": params.vhost,
        "reports_client_id": params.reports_client_id,
        "reports_client_secret": params.reports_client_secret,
        "database_developer_id": params.database_developer_id,
        "database_client_id": params.database_client_id,
        "database_client_secret": params.database_client_secret,
        "label": params.label,
    }
    connections.append(record)
    await _save_connections(ctx, connections)
    return ActionResult.success(_connection_to_entity(record), f"Connected AppFolio account '{params.vhost}'.")


@chat.function(
    "disconnect_appfolio",
    "Disconnect an AppFolio account: deletes the saved credentials. Nothing in AppFolio itself is changed.",
    action_type="write",
    chain_callable=True,
    data_model=DeleteResult,
    event="appfolio-connector.disconnect_appfolio",
    effects=["appfolio.provider.disconnected"],
)
async def disconnect_appfolio(ctx, params: DisconnectAppFolioParams) -> ActionResult:
    """Disconnect an AppFolio account: deletes the saved credentials."""
    connections = await _load_connections(ctx)
    remaining = [c for c in connections if c.get("id") != params.connection_id] if params.connection_id else []
    if params.connection_id and len(remaining) == len(connections):
        return ActionResult.error("No such connection.", code="APPFOLIO_CONNECTION_NOT_FOUND")
    if not params.connection_id:
        remaining = []
    await _save_connections(ctx, remaining)
    return ActionResult.success(DeleteResult(deleted=True, id=params.connection_id), "AppFolio account disconnected.")


@chat.function(
    "list_connections",
    "List the connected AppFolio accounts.",
    action_type="read",
    chain_callable=True,
    data_model=ConnectionList,
)
async def list_connections(ctx, params: ListConnectionsParams) -> ActionResult:
    """List the connected AppFolio accounts."""
    connections = await _load_connections(ctx)
    items = [_connection_to_entity(c) for c in connections]
    return ActionResult.success(ConnectionList(connections=items), f"{len(items)} AppFolio account(s) connected.")


async def _reports_or_error(ctx, connection_id: str = ""):
    conn = await _resolve_connection(ctx, connection_id)
    if conn is None:
        return None, ActionResult.error("No AppFolio account is connected.", code=ac.ACCOUNT_MISSING)
    if not (conn.get("reports_client_id") and conn.get("reports_client_secret")):
        return None, ActionResult.error(ac.message_for(ac.REPORTS_MISSING), code=ac.REPORTS_MISSING)
    return conn, None


async def _database_or_error(ctx, connection_id: str = ""):
    conn = await _resolve_connection(ctx, connection_id)
    if conn is None:
        return None, ActionResult.error("No AppFolio account is connected.", code=ac.ACCOUNT_MISSING)
    if not (conn.get("database_client_id") and conn.get("database_client_secret") and conn.get("database_developer_id")):
        return None, ActionResult.error(ac.message_for(ac.DATABASE_MISSING), code=ac.DATABASE_MISSING)
    return conn, None


# ──────────────────────────────────────────────────────────────────────────
# Reports API v2 (read-only) -- universal report runner
# ──────────────────────────────────────────────────────────────────────────


@chat.function(
    "run_report",
    "Run any AppFolio Reports API v2 report by name (e.g. rent_roll, balance_sheet, delinquency_as_of, work_order_detail) with optional filters. Works for any of AppFolio's 130+ built-in reports, not just the ones in list_report_catalog.",
    action_type="read",
    chain_callable=True,
    data_model=ReportResult,
)
async def run_report(ctx, params: RunReportParams) -> ActionResult:
    """Run any AppFolio Reports API v2 report by name with optional filters."""
    conn, err = await _reports_or_error(ctx, params.connection_id)
    if err:
        return err
    filters = dict(params.filters or {})
    if params.paginate_token:
        filters["paginate_token"] = params.paginate_token
    try:
        body = await ac.run_report(ctx, conn["vhost"], conn["reports_client_id"], conn["reports_client_secret"],
                                    params.report_name, filters=filters)
    except ac.ClientFail as e:
        return ActionResult.error(e.payload.get("error"), code=e.payload.get("error_code"))
    rows_raw = body.get("results") if isinstance(body, dict) else body
    rows_raw = rows_raw if isinstance(rows_raw, list) else []
    rows = [ReportRow(fields=r if isinstance(r, dict) else {}) for r in rows_raw]
    next_token = body.get("meta", {}).get("paginate_token", "") if isinstance(body, dict) else ""
    return ActionResult.success(
        ReportResult(report_name=params.report_name, rows=rows, row_count=len(rows), next_page_token=next_token or ""),
        f"{len(rows)} row(s) from '{params.report_name}'.",
    )


@chat.function(
    "list_report_catalog",
    "List known AppFolio Reports API v2 report names as a starting point, optionally filtered by category. This is a convenience list, not exhaustive -- run_report accepts any report name.",
    action_type="read",
    chain_callable=True,
    data_model=ReportCatalogList,
)
async def list_report_catalog(ctx, params: ListReportCatalogParams) -> ActionResult:
    """List known AppFolio Reports API v2 report names, optionally filtered by category."""
    rows = cat.REPORT_CATALOG
    if params.category:
        rows = [r for r in rows if r.get("category") == params.category]
    items = [ReportCatalogEntry(**r) for r in rows]
    return ActionResult.success(ReportCatalogList(entries=items), f"{len(items)} known report(s).")


@chat.function(
    "explain_report_fields",
    "Look up what a known AppFolio report name covers before running it (category and description). Convenience only -- for reports not in the catalog, run run_report directly.",
    action_type="read",
    chain_callable=True,
    data_model=ReportExplanation,
)
async def explain_report_fields(ctx, params: ExplainReportFieldsParams) -> ActionResult:
    """Look up what a known AppFolio report name covers before running it."""
    row = cat.find_report(params.report_name)
    if row is None:
        return ActionResult.success(
            ReportExplanation(report_name=params.report_name, display_name="", category="", description="Not in the known catalog -- run_report still accepts this name directly.", known=False),
            f"'{params.report_name}' is not in the known catalog, but run_report will still accept it.",
        )
    return ActionResult.success(
        ReportExplanation(report_name=row["report_name"], display_name=row["display_name"], category=row["category"], description=row["description"], known=True),
        f"'{params.report_name}': {row['description']}",
    )


# ──────────────────────────────────────────────────────────────────────────
# Database API v0 -- generic resource CRUD (any resource, any category)
# ──────────────────────────────────────────────────────────────────────────


def _record_to_entity(resource: str, row: dict) -> GenericRecord:
    rid = str(row.get("id", row.get("Id", "")))
    return GenericRecord(id=rid, resource=resource, fields=row if isinstance(row, dict) else {})


@chat.function(
    "list_records",
    "List records of any AppFolio Database API v0 resource (e.g. properties, units, leases, tenants, owners, vendors, work_orders, bills, charges, payments), with optional filters and pagination. Works for any resource name, not just the ones in list_resource_catalog.",
    action_type="read",
    chain_callable=True,
    data_model=GenericRecordList,
)
async def list_records(ctx, params: ListRecordsParams) -> ActionResult:
    """List records of any AppFolio Database API v0 resource."""
    conn, err = await _database_or_error(ctx, params.connection_id)
    if err:
        return err
    query = dict(params.filters or {})
    query["page"] = params.page
    query["page_size"] = min(params.page_size, 200)
    try:
        body = await ac.db_get(ctx, conn["vhost"], conn["database_developer_id"], conn["database_client_id"], conn["database_client_secret"],
                                params.resource, params=query, action=f"list {params.resource}")
    except ac.ClientFail as e:
        return ActionResult.error(e.payload.get("error"), code=e.payload.get("error_code"))
    rows = body.get("results", body) if isinstance(body, dict) else body
    rows = rows if isinstance(rows, list) else []
    items = [_record_to_entity(params.resource, r) for r in rows]
    return ActionResult.success(
        GenericRecordList(resource=params.resource, items=items, row_count=len(items)),
        f"{len(items)} {params.resource} record(s).",
    )


@chat.function(
    "get_record",
    "Read one record of any AppFolio Database API v0 resource by id.",
    action_type="read",
    chain_callable=True,
    data_model=GenericRecord,
)
async def get_record(ctx, params: GetRecordParams) -> ActionResult:
    """Read one record of any AppFolio Database API v0 resource by id."""
    conn, err = await _database_or_error(ctx, params.connection_id)
    if err:
        return err
    try:
        body = await ac.db_get(ctx, conn["vhost"], conn["database_developer_id"], conn["database_client_id"], conn["database_client_secret"],
                                f"{params.resource}/{params.record_id}", action=f"get {params.resource}/{params.record_id}")
    except ac.ClientFail as e:
        return ActionResult.error(e.payload.get("error"), code=e.payload.get("error_code"))
    row = body if isinstance(body, dict) else {}
    return ActionResult.success(_record_to_entity(params.resource, row), f"{params.resource} record {params.record_id}.")


@chat.function(
    "create_record",
    "Create a new record of any AppFolio Database API v0 resource (e.g. a property, unit, lease, tenant, owner, vendor, work_order, bill, charge, payment) with the given field values.",
    action_type="write",
    chain_callable=True,
    data_model=GenericRecord,
    event="appfolio-connector.create_record",
    effects=["appfolio.record.created"],
)
async def create_record(ctx, params: CreateRecordParams) -> ActionResult:
    """Create a new record of any AppFolio Database API v0 resource."""
    conn, err = await _database_or_error(ctx, params.connection_id)
    if err:
        return err
    if not params.payload:
        return ActionResult.error("At least one field value is required to create a record.", code="APPFOLIO_MISSING_FIELDS")
    try:
        body = await ac.db_post(ctx, conn["vhost"], conn["database_developer_id"], conn["database_client_id"], conn["database_client_secret"],
                                 params.resource, json=params.payload, action=f"create {params.resource}")
    except ac.ClientFail as e:
        return ActionResult.error(e.payload.get("error"), code=e.payload.get("error_code"))
    row = body if isinstance(body, dict) else {}
    entity = _record_to_entity(params.resource, row)
    return ActionResult.success(entity, f"Created {params.resource} record {entity.id or ''}.".strip())


@chat.function(
    "update_record",
    "Update selected field values of an existing record of any AppFolio Database API v0 resource. Only the given fields change.",
    action_type="write",
    chain_callable=True,
    data_model=GenericRecord,
    event="appfolio-connector.update_record",
    effects=["appfolio.record.updated"],
)
async def update_record(ctx, params: UpdateRecordParams) -> ActionResult:
    """Update selected field values of an existing AppFolio Database API v0 record."""
    conn, err = await _database_or_error(ctx, params.connection_id)
    if err:
        return err
    if not params.payload:
        return ActionResult.error("At least one field value is required to update a record.", code="APPFOLIO_MISSING_FIELDS")
    try:
        body = await ac.db_patch(ctx, conn["vhost"], conn["database_developer_id"], conn["database_client_id"], conn["database_client_secret"],
                                  f"{params.resource}/{params.record_id}", json=params.payload, action=f"update {params.resource}/{params.record_id}")
    except ac.ClientFail as e:
        return ActionResult.error(e.payload.get("error"), code=e.payload.get("error_code"))
    row = body if isinstance(body, dict) else {"id": params.record_id, **params.payload}
    return ActionResult.success(_record_to_entity(params.resource, row), f"Updated {params.resource} record {params.record_id}.")


@chat.function(
    "bulk_update_records",
    "Update the same field values on several explicit records of one AppFolio Database API v0 resource in a single call. Continues past per-item failures and reports a mixed result.",
    action_type="write",
    chain_callable=True,
    data_model=BulkActionResult,
    event="appfolio-connector.bulk_update_records",
    effects=["appfolio.record.updated"],
)
async def bulk_update_records(ctx, params: BulkUpdateRecordsParams) -> ActionResult:
    """Update the same field values on several explicit records of one resource."""
    conn, err = await _database_or_error(ctx, params.connection_id)
    if err:
        return err
    if not params.record_ids:
        return ActionResult.error("At least one record id is required.", code="APPFOLIO_MISSING_FIELDS")
    if not params.payload:
        return ActionResult.error("At least one field value is required to update records.", code="APPFOLIO_MISSING_FIELDS")
    succeeded = 0
    failed = 0
    errors: list[str] = []
    for rid in params.record_ids:
        try:
            await ac.db_patch(ctx, conn["vhost"], conn["database_developer_id"], conn["database_client_id"], conn["database_client_secret"],
                               f"{params.resource}/{rid}", json=params.payload, action=f"bulk update {params.resource}/{rid}")
            succeeded += 1
        except ac.ClientFail as e:
            failed += 1
            errors.append(f"{rid}: {e.payload.get('error', 'failed')}")
    return ActionResult.success(
        BulkActionResult(succeeded=succeeded, failed=failed, errors=errors),
        f"{succeeded} updated, {failed} failed.",
    )


@chat.function(
    "delete_record",
    "Permanently delete one record of any AppFolio Database API v0 resource by id. Cannot be undone.",
    action_type="write",
    chain_callable=True,
    data_model=DeleteResult,
    event="appfolio-connector.delete_record",
    effects=["appfolio.record.deleted"],
)
async def delete_record(ctx, params: DeleteRecordParams) -> ActionResult:
    """Permanently delete one record of any AppFolio Database API v0 resource by id."""
    conn, err = await _database_or_error(ctx, params.connection_id)
    if err:
        return err
    try:
        await ac.db_delete(ctx, conn["vhost"], conn["database_developer_id"], conn["database_client_id"], conn["database_client_secret"],
                            f"{params.resource}/{params.record_id}", action=f"delete {params.resource}/{params.record_id}")
    except ac.ClientFail as e:
        return ActionResult.error(e.payload.get("error"), code=e.payload.get("error_code"))
    return ActionResult.success(DeleteResult(deleted=True, id=params.record_id), f"Deleted {params.resource} record {params.record_id}.")


# ──────────────────────────────────────────────────────────────────────────
# Resource catalog (convenience only -- not exhaustive, see catalog_data.py)
# ──────────────────────────────────────────────────────────────────────────


@chat.function(
    "list_resource_catalog",
    "List known AppFolio Database API v0 resource names as a starting point, optionally filtered by category (properties, leasing, people, maintenance, accounting). This is a convenience list, not exhaustive -- list_records/get_record/create_record/update_record/delete_record accept any resource name.",
    action_type="read",
    chain_callable=True,
    data_model=ResourceCatalogList,
)
async def list_resource_catalog(ctx, params: ListResourceCatalogParams) -> ActionResult:
    """List known AppFolio Database API v0 resource names, optionally filtered by category."""
    rows = cat.RESOURCE_CATALOG
    if params.category:
        rows = [r for r in rows if r.get("category") == params.category]
    items = [ResourceCatalogEntry(**r) for r in rows]
    return ActionResult.success(ResourceCatalogList(entries=items), f"{len(items)} known resource(s).")


# ──────────────────────────────────────────────────────────────────────────
# Value-add reports (Tier 3) -- built on the generic primitives above
# ──────────────────────────────────────────────────────────────────────────


@chat.function(
    "get_vacancy_snapshot",
    "Value-add report: one-glance vacancy snapshot across the portfolio (or one property) -- total units, vacant units, and vacancy rate, derived from AppFolio's own rent_roll report.",
    action_type="read",
    chain_callable=True,
    data_model=VacancySnapshot,
)
async def get_vacancy_snapshot(ctx, params: GetVacancySnapshotParams) -> ActionResult:
    """One-glance vacancy snapshot across the portfolio or one property."""
    conn, err = await _reports_or_error(ctx, params.connection_id)
    if err:
        return err
    filters: dict = {}
    if params.property_id:
        filters["property_groups"] = [params.property_id]
    try:
        body = await ac.run_report(ctx, conn["vhost"], conn["reports_client_id"], conn["reports_client_secret"], "rent_roll", filters=filters)
    except ac.ClientFail as e:
        return ActionResult.error(e.payload.get("error"), code=e.payload.get("error_code"))
    rows = body.get("results", []) if isinstance(body, dict) else []
    rows = rows if isinstance(rows, list) else []
    total = len(rows)
    vacant = 0
    for r in rows:
        if not isinstance(r, dict):
            continue
        status = str(r.get("UnitStatus") or r.get("Status") or r.get("occupancy_status") or r.get("Occupancy") or "").lower()
        if "vacant" in status:
            vacant += 1
    rate = round((vacant / total) * 100, 1) if total else 0.0
    title = f"Vacancy snapshot for property {params.property_id}" if params.property_id else "Portfolio vacancy snapshot"
    return ActionResult.success(
        VacancySnapshot(title=title, total_units=total, vacant_units=vacant, vacancy_rate_pct=rate),
        f"{vacant}/{total} units vacant ({rate}%).",
    )


@chat.function(
    "get_lease_expiration_report",
    "Value-add report: flag every active lease whose end date falls within a given window from today (default 60 days), derived from AppFolio's own rent_roll report.",
    action_type="read",
    chain_callable=True,
    data_model=LeaseExpirationReport,
)
async def get_lease_expiration_report(ctx, params: GetLeaseExpirationReportParams) -> ActionResult:
    """Flag every active lease whose end date falls within a given window from today."""
    conn, err = await _reports_or_error(ctx, params.connection_id)
    if err:
        return err
    try:
        body = await ac.run_report(ctx, conn["vhost"], conn["reports_client_id"], conn["reports_client_secret"], "rent_roll", filters={})
    except ac.ClientFail as e:
        return ActionResult.error(e.payload.get("error"), code=e.payload.get("error_code"))
    rows_raw = body.get("results", []) if isinstance(body, dict) else []
    rows_raw = rows_raw if isinstance(rows_raw, list) else []
    cutoff = ac.days_from_now(params.days_ahead)
    today = ac.days_ago(0)
    rows: list[LeaseExpirationRow] = []
    for r in rows_raw:
        if not isinstance(r, dict):
            continue
        end_date = str(r.get("LeaseToDate") or r.get("LeaseEndDate") or r.get("EndDate") or "")
        if not end_date:
            continue
        if today <= end_date <= cutoff:
            rows.append(LeaseExpirationRow(
                lease_id=str(r.get("LeaseID") or r.get("LeaseId") or ""),
                property_name=str(r.get("Property") or r.get("PropertyName") or ""),
                unit_name=str(r.get("Unit") or r.get("UnitName") or ""),
                tenant_name=str(r.get("Tenant") or r.get("TenantName") or ""),
                expiration_date=end_date,
            ))
    return ActionResult.success(
        LeaseExpirationReport(title=f"Leases expiring within {params.days_ahead} days", days_ahead=params.days_ahead, rows=rows),
        f"{len(rows)} lease(s) expiring within {params.days_ahead} days.",
    )


@chat.function(
    "audit_portfolio_health",
    "Build one aggregated health report across the connected AppFolio portfolio: vacant units, overdue/stale work orders, expiring leases (60 days), and delinquent tenants. Combines Reports API v2 data -- fastest way to see what needs attention.",
    action_type="read",
    chain_callable=True,
    data_model=PortfolioAuditReport,
)
async def audit_portfolio_health(ctx, params: AuditPortfolioHealthParams) -> ActionResult:
    """Build one aggregated health report across the connected AppFolio portfolio."""
    conn, err = await _reports_or_error(ctx, params.connection_id)
    if err:
        return err
    findings: list[PortfolioAuditFinding] = []
    vacant_count = 0
    overdue_wo_count = 0
    expiring_lease_count = 0
    delinquent_count = 0

    try:
        rent_roll = await ac.run_report(ctx, conn["vhost"], conn["reports_client_id"], conn["reports_client_secret"], "rent_roll", filters={})
    except ac.ClientFail as e:
        return ActionResult.error(e.payload.get("error"), code=e.payload.get("error_code"))
    rr_rows = rent_roll.get("results", []) if isinstance(rent_roll, dict) else []
    rr_rows = rr_rows if isinstance(rr_rows, list) else []
    cutoff = ac.days_from_now(60)
    today = ac.days_ago(0)
    for r in rr_rows:
        if not isinstance(r, dict):
            continue
        status = str(r.get("UnitStatus") or r.get("Status") or r.get("Occupancy") or "").lower()
        if "vacant" in status:
            vacant_count += 1
            findings.append(PortfolioAuditFinding(
                category="vacancy", severity="info",
                reference_id=str(r.get("Unit") or r.get("UnitName") or ""),
                detail=f"Unit {r.get('Unit') or r.get('UnitName') or ''} at {r.get('Property') or r.get('PropertyName') or ''} is vacant.",
            ))
        end_date = str(r.get("LeaseToDate") or r.get("LeaseEndDate") or r.get("EndDate") or "")
        if end_date and today <= end_date <= cutoff:
            expiring_lease_count += 1
            findings.append(PortfolioAuditFinding(
                category="lease_expiration", severity="medium",
                reference_id=str(r.get("LeaseID") or r.get("LeaseId") or ""),
                detail=f"Lease for {r.get('Tenant') or r.get('TenantName') or ''} at {r.get('Property') or r.get('PropertyName') or ''} expires {end_date}.",
            ))

    try:
        wo = await ac.run_report(ctx, conn["vhost"], conn["reports_client_id"], conn["reports_client_secret"], "work_order_report", filters={})
        wo_rows = wo.get("results", []) if isinstance(wo, dict) else []
        wo_rows = wo_rows if isinstance(wo_rows, list) else []
        stale_cutoff = ac.days_ago(params.stale_days)
        for r in wo_rows:
            if not isinstance(r, dict):
                continue
            status = str(r.get("Status") or r.get("WorkOrderStatus") or "").lower()
            if status in ("completed", "closed", "cancelled", "canceled"):
                continue
            opened = str(r.get("DateCreated") or r.get("OpenDate") or r.get("CreatedDate") or "")
            if opened and opened <= stale_cutoff:
                overdue_wo_count += 1
                findings.append(PortfolioAuditFinding(
                    category="maintenance", severity="high",
                    reference_id=str(r.get("WorkOrderID") or r.get("WorkOrderId") or ""),
                    detail=f"Work order at {r.get('Property') or r.get('PropertyName') or ''} open since {opened} (status: {status or 'open'}).",
                ))
    except ac.ClientFail:
        pass

    try:
        delinq = await ac.run_report(ctx, conn["vhost"], conn["reports_client_id"], conn["reports_client_secret"], "delinquency_as_of", filters={})
        dq_rows = delinq.get("results", []) if isinstance(delinq, dict) else []
        dq_rows = dq_rows if isinstance(dq_rows, list) else []
        for r in dq_rows:
            if not isinstance(r, dict):
                continue
            balance = r.get("Balance") or r.get("AmountDue") or 0
            try:
                balance_value = Decimal(str(balance).replace(",", "").strip())
            except (InvalidOperation, TypeError, ValueError):
                balance_value = Decimal("0")
            if balance_value > Decimal("0"):
                delinquent_count += 1
                findings.append(PortfolioAuditFinding(
                    category="delinquency", severity="high",
                    reference_id=str(r.get("Tenant") or r.get("TenantName") or ""),
                    detail=f"{r.get('Tenant') or r.get('TenantName') or ''} owes {balance_value} at {r.get('Property') or r.get('PropertyName') or ''}.",
                ))
    except ac.ClientFail:
        pass

    return ActionResult.success(
        PortfolioAuditReport(
            title="AppFolio portfolio health audit",
            findings=findings,
            vacant_unit_count=vacant_count,
            overdue_work_order_count=overdue_wo_count,
            expiring_lease_count=expiring_lease_count,
            delinquent_tenant_count=delinquent_count,
        ),
        f"{len(findings)} finding(s): {vacant_count} vacant unit(s), {overdue_wo_count} stale work order(s), {expiring_lease_count} lease(s) expiring soon, {delinquent_count} delinquent tenant(s).",
    )
