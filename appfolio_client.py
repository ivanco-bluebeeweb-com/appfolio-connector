"""AppFolio HTTP client -- two independent Basic Auth pairs against the same
{vhost}.appfolio.com host, one per API surface (Reports v2 read-only,
Database v0 read+write). See app.py module docstring and
CONNECTOR_DISCOVERY.md Critical #2/#6 for the full architectural reasoning.

WHY TWO SEPARATE _headers HELPERS, NOT ONE.

Reports API v2 uses plain HTTP Basic Auth (Client ID as username, Client
Secret as password) -- confirmed 2026-08-22 from AppFolio's own gist-hosted
Reports API v2 reference. Database API v0 additionally requires a
Developer ID header on top of its own separate Basic Auth pair (confirmed
via community reverse-engineering -- AppFolio does not publish a canonical
public reference for this API, CONNECTOR_DISCOVERY.md Critical #6). Mixing
the two pairs up would silently fail against the wrong API, so each helper
only ever touches its own pair.

WHY NO ASSUMED FIXED RATE LIMIT NUMBER.

Unlike Cin7 Core (documented, fixed 60/min), AppFolio's own rate limit
value is NOT publicly documented (CONNECTOR_DISCOVERY.md Critical #7) --
only that both APIs "recommend regulating/staggering requests to avoid 429".
This client backs off on 429 with a fixed short sleep and one retry,
without asserting what the actual ceiling is in any user-facing message.
"""
from __future__ import annotations

import asyncio

REPORTS_MISSING = "APPFOLIO_REPORTS_MISSING"
DATABASE_MISSING = "APPFOLIO_DATABASE_MISSING"
ACCOUNT_MISSING = "APPFOLIO_ACCOUNT_MISSING"
CREDENTIALS_REJECTED = "APPFOLIO_CREDENTIALS_REJECTED"
NOT_FOUND = "APPFOLIO_NOT_FOUND"
VALIDATION_FAILED = "APPFOLIO_VALIDATION_FAILED"
RESPONSE_UNEXPECTED = "APPFOLIO_RESPONSE_UNEXPECTED"
UNREACHABLE = "APPFOLIO_UNREACHABLE"
RATE_LIMITED = "APPFOLIO_RATE_LIMITED"
BACKEND_5XX = "APPFOLIO_BACKEND_5XX"
BACKEND_TIMEOUT = "APPFOLIO_BACKEND_TIMEOUT"

_MESSAGES = {
    REPORTS_MISSING: "This connection has no Reports API credentials saved. Reconnect with a Reports API Client ID/Secret to use report tools.",
    DATABASE_MISSING: "This connection has no Database API credentials saved. Reconnect with a Database API Developer ID/Client ID/Secret to use record read/write tools.",
    ACCOUNT_MISSING: "No AppFolio account is connected yet.",
    CREDENTIALS_REJECTED: "AppFolio rejected these credentials. Check the Client ID/Secret pair (and Developer ID, for the Database API) on the API setup page and reconnect.",
    NOT_FOUND: "AppFolio has no such report or record, or this resource name does not exist.",
    VALIDATION_FAILED: "AppFolio rejected the request -- the posted data failed validation.",
    RESPONSE_UNEXPECTED: "AppFolio returned a response the connector could not safely interpret.",
    UNREACHABLE: "Could not reach AppFolio.",
    RATE_LIMITED: "AppFolio asked us to slow down (rate limited). Try again shortly.",
    BACKEND_5XX: "AppFolio returned a server error while processing the request; try again shortly.",
    BACKEND_TIMEOUT: "AppFolio took too long to respond; try again shortly.",
}
_RETRYABLE = {RATE_LIMITED, BACKEND_5XX, BACKEND_TIMEOUT}


def fail(code: str, detail: str = "") -> dict:
    message = _MESSAGES.get(code, code)
    if detail:
        message = f"{message} ({detail})"
    return {"ok": False, "error_code": code, "error": message, "retryable": code in _RETRYABLE}


def message_for(code: str) -> str:
    return _MESSAGES.get(code, code)


class ClientFail(Exception):
    def __init__(self, payload: dict):
        super().__init__(payload.get("error", "AppFolio request failed"))
        self.payload = payload


def reports_base(vhost: str) -> str:
    return f"https://{vhost}.appfolio.com/api/v2/reports"


def database_base(vhost: str) -> str:
    return f"https://{vhost}.appfolio.com/api/v0"


def _basic_headers(client_id: str, client_secret: str, developer_id: str = "") -> dict:
    import base64
    token = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
    headers = {
        "Authorization": f"Basic {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    if developer_id:
        headers["AppFolio-Developer-Id"] = developer_id
    return headers


def _check_status(resp, action: str):
    if resp.status_code in (200, 201, 202, 204):
        if resp.status_code == 204:
            return {}
        return resp.body if isinstance(resp.body, (dict, list)) else {}
    if resp.status_code in (401, 403):
        raise ClientFail(fail(CREDENTIALS_REJECTED, action))
    if resp.status_code == 404:
        raise ClientFail(fail(NOT_FOUND, action))
    if resp.status_code in (400, 422):
        detail = ""
        if isinstance(resp.body, dict):
            detail = str(resp.body.get("message") or resp.body.get("error") or resp.body.get("errors") or "")
        raise ClientFail(fail(VALIDATION_FAILED, detail or action))
    if resp.status_code == 429:
        raise ClientFail(fail(RATE_LIMITED, action))
    if resp.status_code >= 500:
        raise ClientFail(fail(BACKEND_5XX, action))
    raise ClientFail(fail(RESPONSE_UNEXPECTED, f"{action}: HTTP {resp.status_code}"))


async def _request(ctx, method: str, url: str, headers: dict, *,
                    params: dict | None = None, json: dict | None = None,
                    action: str = "", _retried: bool = False):
    fn = getattr(ctx.http, method)
    kwargs: dict = {"headers": headers}
    if params is not None:
        kwargs["params"] = {k: v for k, v in params.items() if v is not None}
    if json is not None:
        kwargs["json"] = json
    resp = await fn(url, **kwargs)
    if resp.status_code == 429 and not _retried:
        await asyncio.sleep(2.0)
        return await _request(ctx, method, url, headers, params=params, json=json,
                               action=action, _retried=True)
    return _check_status(resp, action or url)


# ──────────────────────────────────────────────────────────────────────────
# Reports API v2
# ──────────────────────────────────────────────────────────────────────────


async def check_reports_connection(ctx, vhost: str, client_id: str, client_secret: str) -> dict:
    """Cheap probe: run a tiny, near-universal report (account_totals) with
    a minimal filter set, same pattern as Cin7 Core's GET /me probe."""
    headers = _basic_headers(client_id, client_secret)
    url = f"{reports_base(vhost)}/account_totals.json"
    try:
        resp = await ctx.http.post(url, headers=headers, json={})
        _check_status(resp, "verify Reports API connection")
    except ClientFail as e:
        return e.payload
    return {"ok": True}


async def run_report(ctx, vhost: str, client_id: str, client_secret: str, report_name: str, *,
                      filters: dict | None = None) -> dict:
    headers = _basic_headers(client_id, client_secret)
    url = f"{reports_base(vhost)}/{report_name}.json"
    return await _request(ctx, "post", url, headers, json=filters or {}, action=f"run report {report_name}")


# ──────────────────────────────────────────────────────────────────────────
# Database API v0
# ──────────────────────────────────────────────────────────────────────────


async def check_database_connection(ctx, vhost: str, developer_id: str, client_id: str, client_secret: str) -> dict:
    headers = _basic_headers(client_id, client_secret, developer_id)
    url = f"{database_base(vhost)}/properties"
    try:
        resp = await ctx.http.get(url, headers=headers, params={"page": 1, "page_size": 1})
        _check_status(resp, "verify Database API connection")
    except ClientFail as e:
        return e.payload
    return {"ok": True}


async def db_get(ctx, vhost: str, developer_id: str, client_id: str, client_secret: str,
                  path: str, *, params: dict | None = None, action: str = ""):
    headers = _basic_headers(client_id, client_secret, developer_id)
    url = f"{database_base(vhost)}/{path.lstrip('/')}"
    return await _request(ctx, "get", url, headers, params=params, action=action)


async def db_post(ctx, vhost: str, developer_id: str, client_id: str, client_secret: str,
                   path: str, *, json: dict | None = None, action: str = ""):
    headers = _basic_headers(client_id, client_secret, developer_id)
    url = f"{database_base(vhost)}/{path.lstrip('/')}"
    return await _request(ctx, "post", url, headers, json=json, action=action)


async def db_patch(ctx, vhost: str, developer_id: str, client_id: str, client_secret: str,
                    path: str, *, json: dict | None = None, action: str = ""):
    headers = _basic_headers(client_id, client_secret, developer_id)
    url = f"{database_base(vhost)}/{path.lstrip('/')}"
    return await _request(ctx, "patch", url, headers, json=json, action=action)


async def db_delete(ctx, vhost: str, developer_id: str, client_id: str, client_secret: str,
                     path: str, *, action: str = ""):
    headers = _basic_headers(client_id, client_secret, developer_id)
    url = f"{database_base(vhost)}/{path.lstrip('/')}"
    return await _request(ctx, "delete", url, headers, action=action)


# ──────────────────────────────────────────────────────────────────────────
# Date-window helpers for the value-add (Tier 3) reports -- AppFolio report
# rows return plain YYYY-MM-DD strings, so ISO-format comparison is enough.
# ──────────────────────────────────────────────────────────────────────────


def days_from_now(days: int) -> str:
    import datetime
    return (datetime.date.today() + datetime.timedelta(days=days)).isoformat()


def days_ago(days: int) -> str:
    import datetime
    return (datetime.date.today() - datetime.timedelta(days=days)).isoformat()
