import json
import os
import unittest
from unittest.mock import patch

from backend.command_center.modules.cloudflare_workers.client import CloudflareClient, CloudflareClientError


class FakeResponse:
    def __init__(self, body, status=200):
        self.body = json.dumps(body).encode()
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.body


class CloudflareClientTests(unittest.TestCase):
    def test_missing_credentials_do_not_make_network_requests(self):
        with patch.dict(os.environ, {}, clear=True):
            client = CloudflareClient(transport=lambda *_a, **_k: self.fail("network call without credentials"))
            self.assertFalse(client.configured)
            with self.assertRaises(CloudflareClientError) as raised:
                client.verify_token()
            self.assertEqual(raised.exception.code, "credentials_missing")

    def test_verify_uses_oauth_access_token_and_never_returns_it(self):
        seen = {}

        def transport(request, timeout):
            seen["url"] = request.full_url
            seen["auth"] = request.get_header("Authorization")
            seen["timeout"] = timeout
            return FakeResponse({"success": True, "result": {"status": "active"}})

        client = CloudflareClient(access_token="oauth-token", account_id="a" * 32, transport=transport)
        result = client.verify_token()
        self.assertEqual(seen["url"], "https://api.cloudflare.com/client/v4/user/tokens/verify")
        self.assertEqual(seen["auth"], "Bearer oauth-token")
        self.assertNotIn("oauth-token", json.dumps(result))
        self.assertEqual(result["token_status"], "active")

    def test_worker_listing_uses_validated_account_id_and_returns_names_only(self):
        seen = {}

        def transport(request, timeout):
            seen["url"] = request.full_url
            return FakeResponse({"success": True, "result": [{"id": "demo-worker", "etag": "hidden", "modified_on": "2026-01-01"}]})

        client = CloudflareClient(access_token="token", account_id="b" * 32, transport=transport)
        self.assertEqual(client.list_workers(), ["demo-worker"])
        self.assertIn("/accounts/" + "b" * 32 + "/workers/scripts", seen["url"])
        invalid = CloudflareClient(access_token="token", account_id="not-an-account-id", transport=transport)
        with self.assertRaises(CloudflareClientError):
            invalid.list_workers()

    def test_oauth_access_token_is_preferred_and_never_returned(self):
        seen = {}

        def transport(request, timeout):
            seen["auth"] = request.get_header("Authorization")
            return FakeResponse({"success": True, "result": {"status": "active"}})

        client = CloudflareClient(access_token="oauth-token", account_id="a" * 32, transport=transport)
        result = client.verify_token()
        self.assertEqual(seen["auth"], "Bearer oauth-token")
        self.assertNotIn("oauth-token", json.dumps(result))
        self.assertEqual(result["token_status"], "active")

    def test_api_failure_is_sanitized(self):
        def transport(_request, timeout):
            return FakeResponse({"success": False, "errors": [{"message": "sensitive provider detail"}]})

        client = CloudflareClient(access_token="token", account_id="c" * 32, transport=transport)
        with self.assertRaises(CloudflareClientError) as raised:
            client.verify_token()
        self.assertNotIn("sensitive provider detail", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
