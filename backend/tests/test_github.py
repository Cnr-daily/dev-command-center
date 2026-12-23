import json
import unittest
from unittest.mock import patch

from backend.command_center.modules.github.client import GitHubClient, GitHubClientError
from backend.command_center.modules.github.handler import status


class FakeResponse:
    def __init__(self, body):
        self.body = json.dumps(body).encode()

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.body


class GitHubTests(unittest.TestCase):
    def test_repository_lookup_is_sanitized(self):
        seen = {}

        def transport(request, timeout):
            seen["url"] = request.full_url
            seen["auth"] = request.get_header("Authorization")
            return FakeResponse({
                "full_name": "octocat/Hello-World",
                "html_url": "https://github.com/octocat/Hello-World",
                "description": "Example",
                "default_branch": "main",
                "private": False,
                "archived": False,
                "language": "Python",
                "stargazers_count": 3,
                "forks_count": 4,
                "open_issues_count": 5,
                "updated_at": "2026-01-01T00:00:00Z",
                "pushed_at": "2026-01-02T00:00:00Z",
                "homepage": "https://example.com",
                "has_pages": True,
                "hidden_secret": "do not expose",
            })

        client = GitHubClient("octocat", "Hello-World", token="secret", transport=transport)
        result = client.get_repository()
        self.assertEqual(seen["url"], "https://api.github.com/repos/octocat/Hello-World")
        self.assertEqual(seen["auth"], "Bearer secret")
        self.assertEqual(result["full_name"], "octocat/Hello-World")
        self.assertEqual(result["stars"], 3)
        self.assertNotIn("hidden_secret", json.dumps(result))

    def test_invalid_repository_reference_never_calls_github(self):
        result = status({"repository": "bad repo"})
        self.assertEqual(result["state"], "invalid_request")
        self.assertIn("owner/repository", result["message"])

    def test_missing_repository_is_sanitized(self):
        def transport(_request, timeout):
            return FakeResponse({"message": "Not Found"})

        client = GitHubClient("octocat", "missing", transport=transport)
        with self.assertRaises(GitHubClientError) as raised:
            client.get_repository()
        self.assertEqual(raised.exception.code, "github_error")


if __name__ == "__main__":
    unittest.main()
