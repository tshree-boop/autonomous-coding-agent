"""Top-level orchestrator: wires ingestion -> retrieval -> plan -> loop -> PR."""

from __future__ import annotations

from typing import Callable, Optional

from .config import Config
from .github_pr import open_pull_request
from .llm import LLM
from .models import AgentResult, Issue
from .planner import make_plan
from .retrieval import CodeIndex, chunk_repo
from .sandbox import DEFAULT_TEST_CMD

Logger = Callable[[str], None]


def solve_issue(
    issue: Issue,
    repo_path: str,
    config: Config,
    test_cmd: str = DEFAULT_TEST_CMD,
    open_pr: bool = False,
    base_branch: str = "main",
    force_runner: str = "auto",
    log: Optional[Logger] = None,
) -> AgentResult:
    log = log or print
    config.require_api_key()
    llm = LLM(config)

    log("Indexing repository…")
    chunks = chunk_repo(repo_path)
    index = CodeIndex(chunks)
    log(f"  {len(chunks)} code chunks indexed.")

    log("Retrieving relevant code…")
    query = f"{issue.title}\n{issue.body}"
    retrieved = index.search(query, k=6)
    for rc in retrieved:
        log(f"  {rc.score:6.2f}  {rc.chunk.location} ({rc.chunk.name})")

    log("Planning…")
    plan = make_plan(llm, issue, retrieved)
    log(f"  summary: {plan.summary}")
    log(f"  files:   {', '.join(plan.files_to_edit)}")

    # Import here to avoid a circular import at module load.
    from .loop import correction_loop

    result = correction_loop(
        llm, issue, plan, repo_path, config, test_cmd, force_runner, log
    )

    if result.success and open_pr:
        log("Opening pull request…")
        url = open_pull_request(repo_path, issue, result, config, base_branch)
        log(f"  PR: {url}")

    return result
