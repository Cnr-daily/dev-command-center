"""Read-only GitHub repository metadata for public repositories."""

import os
import re

from .client import GitHubClient, GitHubClientError


_REPOSITORY_REF = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


def status(payload: dict) -> dict:
    reference = payload.get("repository") or payload.get("repo") or ""
    if not isinstance(reference, str) or not _REPOSITORY_REF.fullmatch(reference):
        return {
            "module": "github",
            "state": "invalid_request",
            "state_label": "Invalid repository",
            "message": "Use owner/repository, for example octocat/Hello-World.",
        }
    owner, repo = reference.split("/", 1)
    client = GitHubClient(owner, repo, token=os.getenv("GITHUB_TOKEN") or None)
    try:
        repository = client.get_repository()
    except GitHubClientError as error:
        return {
            "module": "github",
            "state": "error",
            "state_label": "GitHub unavailable",
            "error": {"code": error.code, "message": error.message},
        }
    return {
        "module": "github",
        "state": "ready",
        "state_label": "Repository loaded",
        "repository": repository,
    }
