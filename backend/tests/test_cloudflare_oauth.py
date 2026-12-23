import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.command_center.modules.cloudflare_workers import oauth


class FakeResponse:
    def __init__(self, body):
        self.body = json.dumps(body).encode()

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.body


class CloudflareOAuthTests(unittest.TestCase):
    def test_authorization_url_and_state_are_bounded(self):
        with patch.dict(os.environ, {
            "CLOUDFLARE_OAUTH_CLIENT_ID": "client-id",
            "CLOUDFLARE_OAUTH_CLIENT_SECRET": "client-secret",
        }, clear=True):
            state = oauth.create_state("http://127.0.0.1:5000/workers.html")
            url = oauth.authorization_url(
                state,
                "http://127.0.0.1:8765/oauth/cloudflare/callback",
            )
            self.assertIn("client_id=client-id", url)
            self.assertIn("response_type=code", url)
            self.assertIn("scope=workers-platform.read", url)
            self.assertIn(f"state={state}", url)
            entry = oauth.take_state(state)
            self.assertEqual(entry["return_url"], "http://127.0.0.1:5000/workers.html")
            self.assertIsNone(oauth.take_state(state))

    def test_exchange_code_stores_tokens_outside_the_repository(self):
        with tempfile.TemporaryDirectory() as directory:
            token_file = os.path.join(directory, "tokens.json")
            with patch.dict(os.environ, {
                "CLOUDFLARE_OAUTH_CLIENT_ID": "client-id",
                "CLOUDFLARE_OAUTH_CLIENT_SECRET": "client-secret",
                "CLOUDFLARE_OAUTH_TOKEN_FILE": token_file,
            }, clear=True):
                def transport(_request, timeout):
                    return FakeResponse({
                        "access_token": "oauth-access",
                        "refresh_token": "oauth-refresh",
                        "token_type": "Bearer",
                        "expires_in": 3600,
                    })

                tokens = oauth.exchange_code(
                    "auth-code",
                    "http://127.0.0.1:8765/oauth/cloudflare/callback",
                    transport=transport,
                )
                self.assertEqual(tokens["access_token"], "oauth-access")
                self.assertEqual(json.loads(Path(token_file).read_text(encoding="utf-8"))["access_token"], "oauth-access")
                self.assertEqual(os.stat(token_file).st_mode & 0o777, 0o600)


if __name__ == "__main__":
    unittest.main()
