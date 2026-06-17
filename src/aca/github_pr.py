"""Open a pull request once the tests are green.

Commits the agent's changes onto a new branch via git, pushes, and opens the PR
through the GitHub REST API. A human reviews and merges — the agent never merges
itself, which is the responsible, enterprise-acceptable pattern.
"""

from __future__ import annotations

import subprocess
from typing import Optional

from .config import Config
from .models import AgentResult, Issue


def _git(repo_path: str, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", repo_path, *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def open_pull_request(
    repo_path: str,
    issue: Issue,
    result: AgentResult,
    config: Config,
    base_branch: str = "main",
) -> Optional[str]:
    if not config.github_token:
        raise RuntimeError("GITHUB_TOKEN is required to open a pull request.")
    import requests

    slug = _slugify(issue.title)
    branch = f"aca/{slug}-{issue.number or 'fix'}"
    result.branch = branch

    _git(repo_path, "checkout", "-B", branch)
    _git(repo_path, "add", "-A")
    _git(repo_path, "commit", "-m", _commit_message(issue))
    _git(repo_path, "push", "-u", "origin", branch, "--force")

    owner_repo = issue.repo or _infer_owner_repo(repo_path)
    resp = requests.post(
        f"https://api.github.com/repos/{owner_repo}/pulls",
        headers={
            "Authorization": f"Bearer {config.github_token}",
            "Accept": "application/vnd.github+json",
        },
        json={
            "title": f"Fix: {issue.title}",
            "head": branch,
            "base": base_branch,
            "body": render_pr_body(issue, result),
        },
        timeout=30,
    )
    resp.raise_for_status()
    url = resp.json()["html_url"]
    result.pr_url = url
    return url


def render_pr_body(issue: Issue, result: AgentResult) -> str:
    ref = f"Closes #{issue.number}\n\n" if issue.number else ""
    iters = result.iterations_to_convergence
    return (
        f"{ref}"
        f"## Summary\n{result.plan.summary}\n\n"
        f"## Approach\n{result.plan.approach}\n\n"
        f"## Files changed\n"
        + "\n".join(f"- `{p}`" for p in result.plan.files_to_edit)
        + f"\n\n## Verification\nTest suite passes after **{iters}** "
        f"edit/test iteration(s).\n\n"
        "---\n_Opened by an autonomous agent. Human review required before merge._"
    )


def _commit_message(issue: Issue) -> str:
    return f"Fix: {issue.title}\n\nAutonomously generated patch. Human review required."


def _slugify(text: str) -> str:
    keep = "".join(c if c.isalnum() else "-" for c in text.lower())
    return "-".join(filter(None, keep.split("-")))[:40]


def _infer_owner_repo(repo_path: str) -> str:
    url = _git(repo_path, "remote", "get-url", "origin")
    # git@github.com:owner/repo.git  or  https://github.com/owner/repo.git
    url = url.removesuffix(".git")
    if url.startswith("git@"):
        return url.split(":", 1)[1]
    return "/".join(url.split("/")[-2:])
