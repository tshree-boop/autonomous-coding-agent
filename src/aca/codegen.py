"""Code generation + safe application of edits to a working copy.

The model returns the *full new contents* of each file it wants to change. Full-
file edits are far more reliable to apply than fuzzy search/replace patches for a
prototype, at the cost of being best suited to small/medium files (a documented
trade-off — see docs/ARCHITECTURE.md). Edits are written to a working copy only;
the agent never touches a real branch directly.
"""

from __future__ import annotations

import os
from typing import List, Optional

from .llm import LLM, extract_json
from .models import FileEdit, Issue, Plan, TestResult

_SYSTEM = (
    "You are an expert engineer fixing an issue in a repository. "
    "You will be given the issue, the plan, and the current contents of the files "
    "in scope. Return ONLY JSON of the form:\n"
    '{"edits": [{"path": str, "action": "modify"|"create", "content": str}]}\n'
    "`content` is the COMPLETE new contents of the file (not a diff). "
    "Make the smallest change that fixes the issue and add/adjust tests so the "
    "issue is covered. Do not include explanations outside the JSON."
)


def read_scope(repo_path: str, paths: List[str]) -> str:
    out = []
    for rel in paths:
        abs_path = os.path.join(repo_path, rel)
        if os.path.isfile(abs_path):
            with open(abs_path, "r", encoding="utf-8") as fh:
                out.append(f"### {rel} (exists)\n```\n{fh.read()}\n```")
        else:
            out.append(f"### {rel} (does not exist yet — create it)")
    return "\n\n".join(out)


def generate_edits(
    llm: LLM,
    issue: Issue,
    plan: Plan,
    repo_path: str,
    last_result: Optional[TestResult] = None,
) -> List[FileEdit]:
    scope = read_scope(repo_path, plan.files_to_edit)
    feedback = ""
    if last_result is not None and not last_result.passed:
        feedback = (
            "\n\n## Previous attempt failed its tests. Output (tail):\n"
            f"```\n{last_result.tail()}\n```\n"
            "Diagnose the failure and revise your edits accordingly."
        )
    user = (
        f"## Issue\n{issue.as_prompt()}\n\n"
        f"## Plan\n{plan.approach}\nTest strategy: {plan.test_strategy}\n\n"
        f"## Files in scope\n{scope}{feedback}\n\n"
        "Return the JSON edits."
    )
    data, _ = llm.complete_json(_SYSTEM, user, max_tokens=8192)
    edits = []
    for raw in data.get("edits", []):
        edits.append(
            FileEdit(
                path=raw["path"],
                action=raw.get("action", "modify"),
                content=raw["content"],
            )
        )
    return edits


def apply_edits(repo_path: str, edits: List[FileEdit]) -> None:
    """Write edits into the working copy, creating parent directories as needed."""
    for edit in edits:
        abs_path = os.path.join(repo_path, edit.path)
        os.makedirs(os.path.dirname(abs_path) or ".", exist_ok=True)
        with open(abs_path, "w", encoding="utf-8") as fh:
            fh.write(edit.content)
