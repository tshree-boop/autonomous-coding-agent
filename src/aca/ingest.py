"""Issue ingestion — from the GitHub API or a plain string."""

from __future__ import annotations

from typing import Optional

from .config import Config
from .models import Issue


def issue_from_text(title: str, body: str = "") -> Issue:
    return Issue(title=title, body=body)


def issue_from_github(url_or_ref: str, config: Config) -> Issue:
    """Fetch an issue given either a full URL or 'owner/repo#number'.

    Uses the REST API directly so the dependency surface stays tiny.
    """
    import requests

    owner, repo, number = _parse_ref(url_or_ref)
    headers = {"Accept": "application/vnd.github+json"}
    if config.github_token:
        headers["Authorization"] = f"Bearer {config.github_token}"
    resp = requests.get(
        f"https://api.github.com/repos/{owner}/{repo}/issues/{number}",
        headers=headers,
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()
    return Issue(
        title=data["title"],
        body=data.get("body") or "",
        number=number,
        repo=f"{owner}/{repo}",
        labels=[lbl["name"] for lbl in data.get("labels", [])],
    )


def _parse_ref(ref: str) -> tuple[str, str, int]:
    ref = ref.strip()
    if ref.startswith("http"):
        # https://github.com/owner/repo/issues/123
        parts = ref.rstrip("/").split("/")
        return parts[-4], parts[-3], int(parts[-1])
    # owner/repo#123
    repo_part, number = ref.split("#")
    owner, repo = repo_part.split("/")
    return owner, repo, int(number)
