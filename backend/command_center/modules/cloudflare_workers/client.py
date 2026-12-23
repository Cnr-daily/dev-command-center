import json
import os
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


_ACCOUNT_ID = re.compile(r"^[0-9a-fA-F]{32}$")
_API_ROOT = "https://api.cloudflare.com/client/v4"


class CloudflareClientError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 502):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


class CloudflareClient:
    def __init__(
        self,
        account_id=None,
        transport=None,
        access_token=None,
    ):
        self.access_token = access_token
        self.account_id = account_id if account_id is not None else os.getenv("CLOUDFLARE_ACCOUNT_ID", "")
        self.transport = transport or urlopen

    @property
    def configured(self) -> bool:
        return bool(self.access_token and _ACCOUNT_ID.fullmatch(self.account_id))

    def verify_token(self) -> dict:
        payload = self._get("/user/tokens/verify")
        result = payload.get("result") or {}
        status = result.get("status") if isinstance(result, dict) else None
        if not isinstance(status, str):
            raise CloudflareClientError("invalid_response", "Cloudflare returned an unexpected token status.")
        return {"authorized": status.lower() == "active", "token_status": status.lower()}

    def list_workers(self) -> list[str]:
        if not _ACCOUNT_ID.fullmatch(self.account_id):
            raise CloudflareClientError("account_id_missing", "A valid Cloudflare account ID is required.", 400)
        payload = self._get(f"/accounts/{self.account_id}/workers/scripts")
        result = payload.get("result")
        if not isinstance(result, list):
            raise CloudflareClientError("invalid_response", "Cloudflare returned an unexpected Worker list.")
        names = [item.get("id") for item in result if isinstance(item, dict) and isinstance(item.get("id"), str)]
        return sorted(set(names))

    def _get(self, path: str) -> dict:
        token = self.access_token
        if not token:
            raise CloudflareClientError("credentials_missing", "Cloudflare OAuth credentials are not configured.", 400)
        request = Request(
            _API_ROOT + path,
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
            method="GET",
        )
        try:
            with self.transport(request, timeout=6) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except HTTPError as error:
            raise CloudflareClientError("authorization_failed", "Cloudflare rejected the configured token.", 403) from error
        except (URLError, TimeoutError, OSError):
            raise CloudflareClientError("upstream_unavailable", "Cloudflare could not be reached.", 502) from None
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise CloudflareClientError("invalid_response", "Cloudflare returned an invalid response.", 502) from None
        if not isinstance(payload, dict) or payload.get("success") is not True:
            raise CloudflareClientError("provider_error", "Cloudflare did not accept the request.", 502)
        return payload
