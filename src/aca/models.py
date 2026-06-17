"""Typed data structures passed between the agent's components.

Keeping these as small, explicit dataclasses (rather than loose dicts) is what
makes the control flow in `loop.py` readable and the whole pipeline testable.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class Issue:
    """A unit of work the agent reasons about, parsed from a GitHub issue."""

    title: str
    body: str
    number: Optional[int] = None
    repo: Optional[str] = None  # "owner/name"
    labels: List[str] = field(default_factory=list)

    def as_prompt(self) -> str:
        labels = f"\nLabels: {', '.join(self.labels)}" if self.labels else ""
        return f"# {self.title}{labels}\n\n{self.body}".strip()


@dataclass
class CodeChunk:
    """A semantically-meaningful slice of source (a function, class, or block)."""

    path: str
    name: str
    kind: str  # "function" | "class" | "block" | "module"
    start_line: int
    end_line: int
    text: str

    @property
    def location(self) -> str:
        return f"{self.path}:{self.start_line}-{self.end_line}"


@dataclass
class RetrievedChunk:
    chunk: CodeChunk
    score: float


@dataclass
class Plan:
    summary: str
    approach: str
    files_to_edit: List[str]
    test_strategy: str
    raw: str = ""


@dataclass
class FileEdit:
    path: str  # relative to the repo root
    action: str  # "modify" | "create"
    content: str  # the full new contents of the file


@dataclass
class TestResult:
    passed: bool
    exit_code: int
    stdout: str
    stderr: str
    duration_s: float
    runner: str  # "docker" | "subprocess"

    def tail(self, n: int = 4000) -> str:
        """The most relevant slice of output to feed back to the model."""
        combined = (self.stdout + "\n" + self.stderr).strip()
        return combined[-n:]


@dataclass
class IterationRecord:
    iteration: int
    edits: List[FileEdit]
    result: TestResult


@dataclass
class AgentResult:
    success: bool
    plan: Plan
    iterations: List[IterationRecord] = field(default_factory=list)
    branch: Optional[str] = None
    pr_url: Optional[str] = None

    @property
    def iterations_to_convergence(self) -> Optional[int]:
        """The headline metric: how many edit/test cycles to reach green."""
        return len(self.iterations) if self.success else None
