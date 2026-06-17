"""The closed act -> observe -> correct loop.

This is the heart of the agent: generate edits, run the tests in the sandbox,
read the result, and feed failures back into the next attempt — capped at N
iterations so it fails gracefully instead of looping forever.
"""

from __future__ import annotations

from typing import Callable, Optional

from .codegen import apply_edits, generate_edits
from .config import Config
from .llm import LLM
from .models import AgentResult, IterationRecord, Issue, Plan, TestResult
from .sandbox import run_tests

# A logger is injected so the CLI can render progress and tests can stay quiet.
Logger = Callable[[str], None]


def correction_loop(
    llm: LLM,
    issue: Issue,
    plan: Plan,
    repo_path: str,
    config: Config,
    test_cmd: str,
    force_runner: str = "auto",
    log: Optional[Logger] = None,
) -> AgentResult:
    log = log or (lambda _msg: None)
    result = AgentResult(success=False, plan=plan)
    last: Optional[TestResult] = None

    for i in range(1, config.max_iterations + 1):
        log(f"Iteration {i}/{config.max_iterations}: generating edits…")
        edits = generate_edits(llm, issue, plan, repo_path, last_result=last)
        if not edits:
            log("Model produced no edits; stopping.")
            break
        apply_edits(repo_path, edits)
        log(f"  applied {len(edits)} edit(s): " + ", ".join(e.path for e in edits))

        log("  running tests in sandbox…")
        test_result = run_tests(repo_path, config, test_cmd, force_runner)
        result.iterations.append(
            IterationRecord(iteration=i, edits=edits, result=test_result)
        )
        log(
            f"  tests {'PASSED' if test_result.passed else 'FAILED'} "
            f"(exit={test_result.exit_code}, runner={test_result.runner}, "
            f"{test_result.duration_s:.1f}s)"
        )
        last = test_result
        if test_result.passed:
            result.success = True
            break

    return result
