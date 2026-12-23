"""Read-only Cloudflare Workers status using an OAuth access token."""

import os

from .client import CloudflareClient, CloudflareClientError
from .oauth import load_tokens


def _client():
    return CloudflareClient(access_token=load_tokens().get("access_token"))


def _base():
    oauth_client_configured = bool(
        os.getenv("CLOUDFLARE_OAUTH_CLIENT_ID") and os.getenv("CLOUDFLARE_OAUTH_CLIENT_SECRET")
    )
    oauth_authorized = bool(load_tokens().get("access_token"))
    return {
        "module": "cloudflare_workers",
        "credentials_configured": oauth_client_configured,
        "account_id_configured": bool(os.getenv("CLOUDFLARE_ACCOUNT_ID")),
        "oauth_client_configured": oauth_client_configured,
        "oauth_authorized": oauth_authorized,
        "login_available": oauth_client_configured and not oauth_authorized,
        "workers": [],
        "worker_count": 0,
    }


def status(_payload: dict) -> dict:
    client = _client()
    if not client.configured:
        result = _base()
        result.update({"state": "not_connected", "state_label": "Not connected"})
        return result
    try:
        verification = client.verify_token()
        if not verification.get("authorized"):
            result = _base()
            result.update({"state": "authorization_failed", "state_label": "Authorization failed"})
            return result
        workers = client.list_workers()
    except CloudflareClientError as error:
        result = _base()
        result.update({
            "state": "error",
            "state_label": "Cloudflare unavailable",
            "error": {"code": error.code, "message": error.message},
        })
        return result
    result = _base()
    result.update({
        "state": "ready",
        "state_label": "Connected",
        "workers": workers,
        "worker_count": len(workers),
        "token_status": verification.get("token_status"),
    })
    return result
