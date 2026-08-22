"""Extension declaration, secrets, lifecycle hooks.

WHY BYOK (bring-your-own-key), same reasoning as Cin7 Core Connector /
Shopify Connector / MuleSoft Connector. The user's AppFolio account is
THEIR OWN property-management account -- Imperal cannot and should not
broker access to someone else's AppFolio organization centrally.

WHY TWO SEPARATE CREDENTIAL PAIRS, NOT ONE.

AppFolio splits its public surface into two independent APIs with two
independent credential pairs, confirmed 2026-08-22 (CONNECTOR_DISCOVERY.md
Critical #2):
  - Reports API v2 -- read-only, 137 built-in reports. Auth: a Client
    ID/Secret pair from Account Settings > Manage API Settings > Reports
    API Credentials tab, generated self-serve by any account admin.
  - Database API v0 -- read+write across Properties/Leasing/Accounting/
    Maintenance/People/Community Associations. Auth: a Developer ID
    (issued by AppFolio support on request, NOT self-serve) plus its own
    separate Basic Auth Client ID/Secret pair.
A user may have only one of the two enabled (e.g. Reports API is easy
self-serve, Database API requires contacting AppFolio support first), so
both credential groups are OPTIONAL independently -- `connect_appfolio`
accepts either or both, and every handler checks which pair it actually
needs before calling out.

WHY NO OAUTH.

Neither AppFolio API offers an OAuth authorization-code flow -- both are
static Basic Auth credential pairs issued inside the account's own UI
(CONNECTOR_DISCOVERY.md Critical #2), the same "paste your own
ready-made credentials" shape as Cin7 Core Connector's Account ID +
Application Key, just doubled because AppFolio splits read vs write
across two APIs instead of one.

WHY write_mode="both", SAME REASONING AS EVERY OTHER BYOK CONNECTOR IN
THE PORTFOLIO (Cin7 Core/Shopify/MuleSoft/n8n/Make.com/Power Automate).

Declaring write_mode="user" would mean only the platform's generic
Secrets screen could write these -- leaving a first-time user with no
in-app screen explaining what a vhost/Client ID/Developer ID even are or
where to find them. "both" keeps the generic Secrets screen as a
fallback while letting `connect_appfolio` be the friendly guided path.

WHY SCOPE IS PER-ACCOUNT, NOT APP-LEVEL, SAME AS EVERY OTHER BYOK
CONNECTOR IN THE PORTFOLIO.

Different Imperal users must never see each other's AppFolio
connections. Secrets are stored per-account, and a user may connect
MULTIPLE AppFolio accounts (e.g. a consultant/bookkeeper managing several
property-management clients' portfolios) -- `appfolio_connections` holds
a JSON array, matching the multi-connection shape of every other BYOK
connector in the portfolio.

NAME TRAP GUARDED EXPLICITLY (see CONNECTOR_DISCOVERY.md Critical #3):
"AppFolio Stack" is a SEPARATE partner-marketplace product (JWS-signed
webhooks for listed marketplace partners) -- not the same thing as the
Reports API v2 / Database API v0 this connector uses. Every user-facing
string here refers only to "AppFolio" (the Property Manager product's
own Reports/Database APIs), never implying Stack partner integration.
"""
from __future__ import annotations

from imperal_sdk import ChatExtension, Extension

ext = Extension(
    "appfolio-connector",
    version="0.1.0",
    display_name="AppFolio",
    description=(
        "Connect your own AppFolio Property Manager account via its "
        "Reports API (Client ID/Secret) and/or Database API (Developer "
        "ID + Client ID/Secret) credentials. Run any of AppFolio's 137 "
        "built-in reports (financial, property & unit, leasing, tenant, "
        "owner, vendor, maintenance, association, rent roll, registers), "
        "and read/write Properties, Units, Leases, Tenants, Owners, Work "
        "Orders, Vendors, Bills, Charges, Payments, and Community "
        "Associations records -- plus value-add portfolio health, lease "
        "expiration, and vacancy reports."
    ),
    icon="icon.svg",
    capabilities=[
        "appfolio:read",
        "appfolio:write",
    ],
    actions_explicit=True,
    system=False,
)

chat = ChatExtension(
    ext,
    tool_name="appfolio",
    description=(
        "AppFolio Connector -- connect your own AppFolio Property Manager "
        "account via Reports API and/or Database API credentials, then "
        "run built-in reports (rent roll, balance sheet, work orders, "
        "delinquency, and 130+ more) and read/write property, lease, "
        "tenant, owner, maintenance, and accounting records, plus "
        "value-add portfolio health/vacancy/lease-expiration reports."
    ),
)

ext.secret(
    "appfolio_connections",
    (
        "Your connected AppFolio accounts -- stored as a JSON array, one "
        "entry per account, each with its vhost and whichever of the "
        "Reports API (Client ID/Secret) and Database API (Developer ID + "
        "Client ID/Secret) credential pairs you provided. Managed through "
        "connect_appfolio / disconnect_appfolio -- you should not need to "
        "edit this directly."
    ),
    required=True,
    write_mode="both",
    max_bytes=65536,
    rotation_hint_days=180,
)(lambda: None)


@ext.health_check
async def health_check(ctx) -> dict:
    """Fast configuration health; no third-party call -- just confirms at
    least one account connection is stored, same shape as Cin7 Core's/
    Shopify's health_check."""
    import json as _json
    raw = await ctx.secrets.get("appfolio_connections")
    try:
        count = len(_json.loads(raw)) if raw else 0
    except Exception:
        count = 0
    return {
        "healthy": True,
        "detail": (
            f"{count} AppFolio account(s) connected." if count
            else "Not connected yet -- run connect_appfolio."
        ),
    }
