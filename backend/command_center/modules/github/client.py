"""Read-only GitHub repository metadata using the fixed API host."""

import json
import os
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


_OWNER = re.compile(r"^[A-Za-z0-9_.-]+$")
_REPO = re.compile(r"^[A-Za-z0-9_.-]+$")
_API_ROOT = "https://api.github.com"


class GitHubClientError(Exception):
    def __init__(self, code, message, status_code=502):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


class GitHubClient:
    def __init__(self, owner, repo, token=None, transport=None):
        self.owner = owner
        self.repo = repo
        self.token = token if token is not None else os.getenv("GITHUB_TOKEN", "")
        self.transport = transport or urlopen

    @property
    def repository(self):
        return f"{self.owner}/{self.repo}"

    def get_repository(self):
        payload = self._get(f"/repos/{self.repository}")
        result = payload.get("result") if isinstance(payload, dict) and "result" in payload else payload
        if not isinstance(result, dict):
            raise GitHubClientError("invalid_response", "GitHub returned an unexpected repository object.")
        return {
            "full_name": result.get("full_name") or self.repository,
            "html_url": result.get("html_url"),
            "description": result.get("description"),
            "default_branch": result.get("default_branch"),
            "private": bool(result.get("private")),
            "archived": bool(result.get("archived")),
            "language": result.get("language"),
            "stars": result.get("stargazers_count"),
            "forks": result.get("forks_count"),
            "open_issues": result.get("open_issues_count"),
            "updated_at": result.get("updated_at"),
            "pushed_at": result.get("pushed_at"),
            "homepage": result.get("homepage"),
            "has_pages": bool(result.get("has_pages")),
        }

    def _get(self, path):
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        request = Request(_API_ROOT + path, headers=headers, method="GET")
        try:
            with self.transport(request, timeout=6) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except HTTPError as error:
            if error.code == 404:
                raise GitHubClientError("repository_not_found", "GitHub repository was not found.", 404) from error
            raise GitHubClientError("github_unavailable", "GitHub rejected the request.", 502) from error
        except (URLError, TimeoutError, OSError):
            raise GitHubClientError("upstream_unavailable", "GitHub could not be reached.", 502) from None
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise GitHubClientError("invalid_response", "GitHub returned an invalid response.", 502) from None
        if not isinstance(payload, dict) or "full_name" not in payload:
            if "message" in payload:
                raise GitHubClientError("github_error", "GitHub did not return a repository.", 502)
            raise GitHubClientError("invalid_response", "GitHub returned an invalid repository response.", 502)
        return payload
