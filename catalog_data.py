"""Static reference catalogs for AppFolio Connector.

WHY THIS EXISTS AS DATA, NOT ONE TOOL PER REPORT/RESOURCE.

AppFolio's Reports API v2 exposes 137 report resources and its Database
API v0 exposes 156 endpoints across 8 categories (CONNECTOR_DISCOVERY.md
Critical #5/#6). Writing one @chat.function per report/resource would be
both impossible to keep in sync (AppFolio does not publish a stable
public OpenAPI feed for either API -- CONNECTOR_DISCOVERY.md Critical
#3) and pointless, since `run_report`/`list_records`/`get_record`/
`create_record`/`update_record`/`delete_record` already accept ANY
report_name/resource string as a free-text parameter (the true universal
coverage mechanism, per CONNECTOR_DISCOVERY.md section 5, Tier 2 row 1).

This module is a CONVENIENCE lookup only -- confirmed report/resource
names discovered during Discovery (2026-08-22), grouped by category, so
`list_report_catalog`/`list_resource_catalog`/`explain_report_fields` can
give a helpful starting point without a live call. It is explicitly NOT
exhaustive and callers are never blocked from using an unlisted name.
"""
from __future__ import annotations

# Reports API v2 -- confirmed report resource names from AppFolio's own
# Reports API v2 reference (gist-mirrored Redoc render, read 2026-08-22).
# report_name is the exact {report_name}.json path segment.
REPORT_CATALOG: list[dict] = [
    {"report_name": "account_totals", "display_name": "Account Totals", "category": "financial",
     "description": "Portfolio-wide account balance totals."},
    {"report_name": "additional_fees", "display_name": "Additional Fees", "category": "financial",
     "description": "Additional fees charged across the portfolio."},
    {"report_name": "aged_payables_summary", "display_name": "Aged Payables Summary", "category": "financial",
     "description": "Outstanding payables grouped by age bucket."},
    {"report_name": "aged_receivable_detail", "display_name": "Aged Receivable Detail", "category": "financial",
     "description": "Outstanding receivables detail grouped by age bucket."},
    {"report_name": "balance_sheet", "display_name": "Balance Sheet", "category": "financial",
     "description": "Standard balance sheet."},
    {"report_name": "balance_sheet_comparative", "display_name": "Balance Sheet - Comparative", "category": "financial",
     "description": "Balance sheet compared across periods."},
    {"report_name": "balance_sheet_property_comparison", "display_name": "Balance Sheet - Property Comparison", "category": "financial",
     "description": "Balance sheet compared across properties."},
    {"report_name": "bank_account_association", "display_name": "Bank Account Association", "category": "financial",
     "description": "Which bank accounts are associated with which properties/funds."},
    {"report_name": "bill_detail", "display_name": "Bill Detail", "category": "financial",
     "description": "Detailed bill line items."},
    {"report_name": "annual_budget_comparative", "display_name": "Annual Budget - Comparative", "category": "financial",
     "description": "Annual budget compared to prior years."},
    {"report_name": "annual_budget_forecast", "display_name": "Annual Budget - Forecast", "category": "financial",
     "description": "Annual budget forecast."},
    {"report_name": "appfolio_stack_usage", "display_name": "AppFolio Stack Usage", "category": "other",
     "description": "Usage of AppFolio Stack marketplace apps on this account (NOT the Stack partner program itself)."},
    {"report_name": "purchase_order", "display_name": "Purchase Order", "category": "financial",
     "description": "Purchase order detail."},
    {"report_name": "rent_roll", "display_name": "Rent Roll", "category": "rent_roll",
     "description": "Current occupancy/rent status per unit -- the most commonly used property-management report."},
    {"report_name": "delinquency_as_of", "display_name": "Delinquency (As Of)", "category": "tenant",
     "description": "Tenant delinquency as of a given date."},
    {"report_name": "homeowner_delinquency", "display_name": "Homeowner Delinquency", "category": "association",
     "description": "HOA homeowner delinquency."},
    {"report_name": "homeowner_delinquency_as_of", "display_name": "Homeowner Delinquency (As Of)", "category": "association",
     "description": "HOA homeowner delinquency as of a given date."},
    {"report_name": "board_of_directors", "display_name": "Board of Directors", "category": "association",
     "description": "HOA board of directors roster."},
    {"report_name": "dues_roll", "display_name": "Dues Roll", "category": "association",
     "description": "HOA dues roll."},
    {"report_name": "dues_roll_itemized", "display_name": "Dues Roll (Itemized)", "category": "association",
     "description": "HOA dues roll, itemized by charge."},
    {"report_name": "eligible_debt_summary", "display_name": "Eligible Debt Summary", "category": "association",
     "description": "HOA eligible debt summary."},
    {"report_name": "fund_balance_sheet", "display_name": "Fund Balance Sheet", "category": "association",
     "description": "HOA fund-level balance sheet."},
    {"report_name": "fund_balance_sheet_active_funds", "display_name": "Fund Balance Sheet - Active Funds", "category": "association",
     "description": "HOA fund-level balance sheet, active funds only."},
    {"report_name": "fund_income_statement", "display_name": "Fund Income Statement", "category": "association",
     "description": "HOA fund-level income statement."},
    {"report_name": "amenities_by_property", "display_name": "Amenities By Property", "category": "property_unit",
     "description": "Amenities configured per property."},
    {"report_name": "work_order_report", "display_name": "Work Order Report", "category": "maintenance",
     "description": "Maintenance work order status and detail."},
]

REPORT_CATEGORIES = sorted({r["category"] for r in REPORT_CATALOG})


def find_report(report_name: str) -> dict | None:
    for r in REPORT_CATALOG:
        if r["report_name"] == report_name:
            return r
    return None


# Database API v0 -- commonly used resource nouns per category. Confirmed
# category names/endpoint counts from CONNECTOR_DISCOVERY.md Critical #6;
# exact resource path names beyond these are not publicly enumerable, so
# `list_records`/`get_record`/`create_record`/`update_record`/
# `delete_record` accept ANY resource string -- this list is a starting
# point, not a whitelist.
RESOURCE_CATALOG: list[dict] = [
    {"resource": "properties", "category": "properties", "supports_write": True,
     "description": "Property records -- the top-level real-estate asset."},
    {"resource": "units", "category": "properties", "supports_write": True,
     "description": "Individual rentable units within a property."},
    {"resource": "leases", "category": "leasing", "supports_write": True,
     "description": "Lease agreements between a property/unit and a tenant."},
    {"resource": "lease_charges", "category": "leasing", "supports_write": True,
     "description": "Recurring/one-off charges attached to a lease."},
    {"resource": "tenants", "category": "people", "supports_write": True,
     "description": "Tenant/resident contact records."},
    {"resource": "owners", "category": "people", "supports_write": True,
     "description": "Property owner contact records."},
    {"resource": "vendors", "category": "people", "supports_write": True,
     "description": "Vendor/contractor contact records."},
    {"resource": "work_orders", "category": "maintenance", "supports_write": True,
     "description": "Maintenance work orders -- create, dispatch, update, close."},
    {"resource": "bills", "category": "accounting", "supports_write": True,
     "description": "Vendor bills payable."},
    {"resource": "payments", "category": "accounting", "supports_write": True,
     "description": "Payments received or made."},
    {"resource": "gl_entries", "category": "accounting", "supports_write": True,
     "description": "General ledger entries."},
    {"resource": "assessments", "category": "community_associations", "supports_write": True,
     "description": "HOA assessment charges."},
    {"resource": "violations", "category": "community_associations", "supports_write": True,
     "description": "HOA violation records."},
    {"resource": "custom_fields", "category": "custom_fields", "supports_write": True,
     "description": "Account-defined custom field values."},
]

RESOURCE_CATEGORIES = sorted({r["category"] for r in RESOURCE_CATALOG})


def find_resource(resource: str) -> dict | None:
    for r in RESOURCE_CATALOG:
        if r["resource"] == resource:
            return r
    return None
