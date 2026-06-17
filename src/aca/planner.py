"""Planning step: turn an issue + retrieved code into an explicit, revisable plan.

Making the plan a structured artifact (rather than letting the model improvise
inside one giant prompt) is what lets us log it, show it to a human, and keep
the code-generation prompt focused on a known set of files.
"""

from __future__ import annotations

from typing import List

from .llm import LLM
from .models import Issue, Plan, RetrievedChunk

_SYSTEM = (
    "You are a senior software engineer triaging a bug/feature request. "
    "You are given an issue and the most relevant code retrieved from the repo. "
    "Produce a concise, concrete plan to fix it. Respond ONLY with JSON of the form:\n"
    '{"summary": str, "approach": str, "files_to_edit": [str], "test_strategy": str}\n'
    "`files_to_edit` must be repo-relative paths that already exist or should be "
    "created (e.g. a new test file). Keep it to the minimal set of files."
)


def make_plan(llm: LLM, issue: Issue, retrieved: List[RetrievedChunk]) -> Plan:
    context = "\n\n".join(
        f"### {rc.chunk.location} ({rc.chunk.kind} {rc.chunk.name})\n```\n{rc.chunk.text}\n```"
        for rc in retrieved
    )
    user = (
        f"## Issue\n{issue.as_prompt()}\n\n"
        f"## Retrieved code\n{context or '(no code retrieved)'}\n\n"
        "Return the JSON plan."
    )
    data, raw = llm.complete_json(_SYSTEM, user)
    return Plan(
        summary=data.get("summary", ""),
        approach=data.get("approach", ""),
        files_to_edit=list(data.get("files_to_edit", [])),
        test_strategy=data.get("test_strategy", ""),
        raw=raw,
    )
