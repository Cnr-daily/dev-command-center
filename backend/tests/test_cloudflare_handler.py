import json
import os
import unittest
from unittest.mock import patch

from backend.command_center.modules.cloudflare_workers.handler import status


class CloudflareHandlerTests(unittest.TestCase):
    def test_missing_credentials_is_not_connected_without_network_call(self):
        client = type("Client", (), {"configured": False})()
        with patch.dict(os.environ, {}, clear=True), patch(
            "backend.command_center.modules.cloudflare_workers.handler.load_tokens",
            return_value={},
        ), patch(
            "backend.command_center.modules.cloudflare_workers.handler.CloudflareClient",
            return_value=client,
        ) as client_factory:
            result = status({})
        self.assertEqual(result["state"], "not_connected")
        self.assertFalse(result["credentials_configured"])
        self.assertFalse(result["account_id_configured"])
        client_factory.assert_called_once_with(access_token=None)

    def test_oauth_token_is_used_and_not_returned(self):
        client = type("Client", (), {
            "configured": True,
            "verify_token": lambda self: {"authorized": True, "token_status": "active"},
            "list_workers": lambda self: ["oauth-worker"],
        })()
        with patch.dict(os.environ, {
            "CLOUDFLARE_ACCOUNT_ID": "c" * 32,
            "CLOUDFLARE_OAUTH_CLIENT_ID": "client",
            "CLOUDFLARE_OAUTH_CLIENT_SECRET": "secret",
        }, clear=True), patch(
            "backend.command_center.modules.cloudflare_workers.handler.load_tokens",
            return_value={"access_token": "oauth-token"},
        ), patch(
            "backend.command_center.modules.cloudflare_workers.handler.CloudflareClient",
            return_value=client,
        ):
            result = status({})
        self.assertEqual(result["state"], "ready")
        self.assertEqual(result["workers"], ["oauth-worker"])
        self.assertTrue(result["oauth_authorized"])
        self.assertNotIn("oauth-token", json.dumps(result))


    def test_verified_account_lists_worker_names_only(self):
        client = type("Client", (), {
            "configured": True,
            "verify_token": lambda self: {"authorized": True, "token_status": "active"},
            "list_workers": lambda self: ["api-worker", "demo-worker"],
        })()
        with patch.dict(os.environ, {
            "CLOUDFLARE_ACCOUNT_ID": "a" * 32,
        }, clear=True), patch(
            "backend.command_center.modules.cloudflare_workers.handler.CloudflareClient",
            return_value=client,
        ):
            result = status({})
        self.assertEqual(result["state"], "ready")
        self.assertEqual(result["workers"], ["api-worker", "demo-worker"])
        self.assertEqual(result["worker_count"], 2)
        self.assertNotIn("secret", json.dumps(result))

    def test_authorization_failure_is_reported_without_workers(self):
        client = type("Client", (), {
            "configured": True,
            "verify_token": lambda self: {"authorized": False, "token_status": "disabled"},
            "list_workers": lambda self: (_ for _ in ()).throw(AssertionError("must not list workers")),
        })()
        with patch.dict(os.environ, {
            "CLOUDFLARE_ACCOUNT_ID": "b" * 32,
        }, clear=True), patch(
            "backend.command_center.modules.cloudflare_workers.handler.CloudflareClient",
            return_value=client,
        ):
            result = status({})
        self.assertEqual(result["state"], "authorization_failed")
        self.assertEqual(result["workers"], [])


if __name__ == "__main__":
    unittest.main()
