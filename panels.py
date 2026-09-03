"""Panel UI -- connections list/connect form + a live vacancy snapshot.

SIDEBAR CONTENT -- NO CARDS ANYWHERE, per ~/UI_INTERFACE_STANDARD.md's
"left sidebar, no decorated cards" rule (same convention as Cin7 Core
Connector's / MuleSoft Connector's / Shopify Connector's panels.py).

Every section (connections, connect form, snapshot) is a plain ui.Stack,
content stacked vertically and left-aligned, sections separated by
ui.Divider() -- no Card border/background/shadow anywhere in this slot.
Disconnect lives only in the "App settings" screen (panels_settings.py).
The one secondary "App settings" button is always the LAST element at the
bottom of the sidebar.

FORM CONTRACT (per Vlad's UI_INTERFACE_STANDARD.md instruction, 2026-08-21):
every input carries its own visible label (a ui.Text caption above it,
never a bare placeholder standing in for a label), and the placeholder text
itself is contextually specific to what belongs in that field -- never a
generic restatement of the label. The form container is forced to the
sidebar's full width (align="stretch" on every wrapping Stack) and its own
content stretches to fill it in turn.

WHY TWO CREDENTIAL GROUPS IN ONE FORM, NOT A TOKEN LIKE n8n/Make.com/Slack.

AppFolio splits its public surface into two independent APIs with two
independent credential pairs (see app.py's module docstring for the full
reasoning): Reports API v2 (Client ID/Secret) and Database API v0
(Developer ID + Client ID/Secret). Either group alone is enough to
connect -- the form accepts both, and connect_appfolio checks whichever
pair is actually filled in.
"""
from __future__ import annotations

from imperal_sdk import ui

import appfolio_client as ac
import catalog_data as cat
from app import ext
import handlers as h


def _settings_button() -> ui.UINode:
    """The one required secondary entry point into the settings screen --
    always the last element at the bottom of the sidebar."""
    return ui.Button(
        "App settings", variant="secondary", size="sm", full_width=True,
        icon="settings", on_click=ui.Call("__panel__appfolio_settings"),
    )


def _connection_row(c: dict) -> ui.UINode:
    label = c.get("label") or c.get("vhost", "")
    apis = []
    if c.get("reports_client_id") and c.get("reports_client_secret"):
        apis.append("Reports API")
    if c.get("database_client_id") and c.get("database_client_secret") and c.get("database_developer_id"):
        apis.append("Database API")
    detail = f"{c.get('vhost', '')} · {' + '.join(apis) if apis else 'no API enabled'}"
    return ui.Stack(direction="v", gap=1, children=[
        ui.Text(label, variant="body"),
        ui.Text(detail, variant="caption"),
    ])


def _connections_section(connections: list[dict]) -> ui.UINode:
    if not connections:
        return ui.Text("No AppFolio accounts connected yet.", variant="caption")
    children: list[ui.UINode] = []
    for i, c in enumerate(connections):
        if i > 0:
            children.append(ui.Divider())
        children.append(_connection_row(c))
    return ui.Stack(direction="v", gap=2, children=children)


def _snapshot_section(snapshot: dict | None) -> ui.UINode:
    if snapshot is None:
        return ui.Text("Connect the Reports API to see a live vacancy snapshot here.", variant="caption")
    total = snapshot.get("total_units", 0)
    vacant = snapshot.get("vacant_units", 0)
    rate = snapshot.get("vacancy_rate_pct", 0.0)
    return ui.Stack(direction="v", gap=1, children=[
        ui.Text(f"{vacant} / {total} units vacant", variant="body"),
        ui.Text(f"Vacancy rate: {rate}%", variant="caption"),
    ])


def _connect_section() -> ui.UINode:
    """Plain content, no Card wrapper. Stretched full-width per
    UI_INTERFACE_STANDARD.md (2026-08-21). No intro heading/description
    text here -- the setup walkthrough lives ONLY in appfolio_connect_help's
    modal (button below opens it); repeating it here would duplicate that
    instruction."""
    return ui.Stack(direction="v", gap=3, align="stretch", children=[
        ui.Button("How do I set this up?", variant="ghost", size="sm",
                  icon="HelpCircle",
                  on_click=ui.Call("__panel__appfolio_connect_help")),
        ui.Button("Sign in with AppFolio (SSO / OAuth)", variant="primary", size="sm", full_width=True, icon="login"),
        ui.Divider(),
        ui.Text("Or connect via Database / Reports API Key", variant="caption"),
        ui.Form(
            action="connect_appfolio",
            submit_label="Verify and connect",
            children=[
                ui.Stack(direction="v", gap=1, align="stretch", children=[
                    ui.Text("Database subdomain (vhost)", variant="caption"),
                    ui.Input(param_name="vhost",
                             placeholder="e.g. acmeproperties (from https://acmeproperties.appfolio.com)"),
                ]),
                ui.Divider(),
                ui.Text("Reports API (optional)", variant="subtitle"),
                ui.Stack(direction="v", gap=1, align="stretch", children=[
                    ui.Text("Reports API Client ID", variant="caption"),
                    ui.Input(param_name="reports_client_id",
                             placeholder="From Account Settings > Manage API Settings > Reports API Credentials"),
                ]),
                ui.Stack(direction="v", gap=1, align="stretch", children=[
                    ui.Text("Reports API Client Secret", variant="caption"),
                    ui.Password(param_name="reports_client_secret",
                                placeholder="Client Secret from the same Reports API Credentials tab"),
                ]),
                ui.Divider(),
                ui.Text("Database API (optional)", variant="subtitle"),
                ui.Stack(direction="v", gap=1, align="stretch", children=[
                    ui.Text("Database API Developer ID", variant="caption"),
                    ui.Input(param_name="database_developer_id",
                             placeholder="Issued by AppFolio support on request"),
                ]),
                ui.Stack(direction="v", gap=1, align="stretch", children=[
                    ui.Text("Database API Client ID", variant="caption"),
                    ui.Input(param_name="database_client_id",
                             placeholder="From API Credentials > Basic Auth tab"),
                ]),
                ui.Stack(direction="v", gap=1, align="stretch", children=[
                    ui.Text("Database API Client Secret", variant="caption"),
                    ui.Password(param_name="database_client_secret",
                                placeholder="Client Secret from the same Basic Auth tab"),
                ]),
                ui.Divider(),
                ui.Stack(direction="v", gap=1, align="stretch", children=[
                    ui.Text("Label (optional)", variant="caption"),
                    ui.Input(param_name="label", placeholder="e.g. Acme Properties - Main Portfolio"),
                ]),
            ],
        ),
    ])


@ext.panel("appfolio_connect", slot="left", title="AppFolio", icon="🏢",
           default_width=320, min_width=260, max_width=420)
async def appfolio_connect_panel(ctx, **kwargs) -> object:
    connections = await h._load_connections(ctx)
    connected = bool(connections)

    header = ui.Header(text="AppFolio", level=2,
                        subtitle="Manage your AppFolio property-management reports and records from Imperal")

    if not connected:
        return ui.Stack(direction="v", gap=4, align="stretch", children=[
            header,
            _connect_section(),
            ui.Divider(),
            _settings_button(),
        ])

    snapshot: dict | None = None
    first = connections[0]
    if first.get("reports_client_id") and first.get("reports_client_secret"):
        try:
            body = await ac.run_report(ctx, first["vhost"], first["reports_client_id"], first["reports_client_secret"], "rent_roll", filters={})
            rows = body.get("results", []) if isinstance(body, dict) else []
            rows = rows if isinstance(rows, list) else []
            total = len(rows)
            vacant = 0
            for r in rows:
                if not isinstance(r, dict):
                    continue
                status = str(r.get("UnitStatus") or r.get("Status") or r.get("Occupancy") or "").lower()
                if "vacant" in status:
                    vacant += 1
            rate = round((vacant / total) * 100, 1) if total else 0.0
            snapshot = {"total_units": total, "vacant_units": vacant, "vacancy_rate_pct": rate}
        except ac.ClientFail:
            snapshot = None

    return ui.Stack(direction="v", gap=4, align="stretch", children=[
        header,
        ui.Text("Connected accounts", variant="subtitle"),
        _connections_section(connections),
        ui.Divider(),
        _connect_section(),
        ui.Divider(),
        ui.Text(f"Vacancy snapshot -- {first.get('label') or first.get('vhost', '')}", variant="subtitle"),
        _snapshot_section(snapshot),
        ui.Divider(),
        ui.Button("View portfolio health", variant="primary", size="sm", full_width=True,
                  icon="Building2", on_click=ui.Call("__panel__appfolio_center")),
        ui.Divider(),
        _settings_button(),
    ])


@ext.panel("appfolio_connect_help", slot="center",
           title="How to connect AppFolio", center_overlay=True)
async def appfolio_connect_help(ctx, **kwargs) -> object:
    content = ui.Stack(direction="v", gap=3, children=[
        ui.Text("1. Find your database subdomain (vhost): the {vhost} in https://{vhost}.appfolio.com."),
        ui.Text("2. For Reports API access: in AppFolio, open Account Settings > Manage API Settings > Reports API Credentials tab, and generate a Client ID + Client Secret."),
        ui.Text("3. For Database API access (read+write): contact AppFolio support to request a Developer ID, then generate a Basic Auth Client ID + Client Secret under API Credentials > Basic Auth."),
        ui.Text("4. Paste whichever pair(s) you have into the form -- you only need one to connect, both if you want full read+write access."),
        ui.Text("5. AppFolio checks each pair you provide immediately on connect."),
        ui.Divider(),
        ui.Alert(
            title="AppFolio, not AppFolio Stack",
            message=(
                "This connects AppFolio's own Reports API v2 / Database "
                "API v0 for your property-management account. \"AppFolio "
                "Stack\" is a separate partner-marketplace product and is "
                "not what this connector uses."
            ),
            type="warning",
        ),
        ui.Divider(),
        ui.Link(
            label="Open AppFolio's Developer Portal",
            href="https://www.appfolio.com/developer",
        ),
    ])
    return ui.Dialog(
        title="How to connect AppFolio",
        content=content,
        confirm_label="",
        cancel_label="Close",
    )


@ext.panel("appfolio_center", slot="center", title="AppFolio", icon="🏢", center_overlay=True)
async def appfolio_center_panel(ctx, **kwargs) -> object:
    """Base center panel -- per UI_INTERFACE_STANDARD.md (2026-08-20).
    This app has no list/detail content of its own to show in the center
    by default (everything lives in the sidebar). MUST carry
    center_overlay=True: per docs.imperal.io/en/concepts/panels, a plain
    slot="center" panel is registered but the Panel app never fetches it
    at session-init without that flag. Text is the shared canonical
    wording -- must stay identical across every app in this situation."""
    connections = await h._load_connections(ctx)
    if not connections:
        return ui.Empty(message="Connect an AppFolio account from the sidebar to see it here.", icon="🏢")

    from schemas import AuditPortfolioHealthParams
    conn_id = connections[0].get("id", "")
    result = await h.audit_portfolio_health(ctx, AuditPortfolioHealthParams(connection_id=conn_id))
    body: list[ui.UINode] = [ui.Text("Portfolio health", variant="subtitle")]
    if result.success and result.data:
        r = result.data
        body.append(ui.Stats(children=[
            ui.Stat(label="Vacant units", value=str(r.vacant_unit_count)),
            ui.Stat(label="Overdue work orders", value=str(r.overdue_work_order_count)),
            ui.Stat(label="Expiring leases", value=str(r.expiring_lease_count)),
            ui.Stat(label="Delinquent tenants", value=str(r.delinquent_tenant_count)),
        ]))
        for f in r.findings[:15]:
            color = {"high": "red", "medium": "yellow"}.get(f.severity, "gray")
            body.append(ui.Stack(direction="h", gap=2, align="center", children=[
                ui.Badge(label=(f.severity or "info").upper(), color=color),
                ui.Text(f.category, variant="body"),
                ui.Text(f.detail, variant="caption"),
            ]))
    else:
        body.append(ui.Text("Could not load the portfolio health audit.", variant="caption"))

    return ui.Stack(direction="v", gap=3, align="stretch", children=body)