# Architecture & design notes

This document explains *why* each component is built the way it is, and is as
much a part of the project as the code.

## The loop

```
ingest → retrieve → plan → [ generate → apply → sandbox test → observe ]* → PR
```

The agent is a closed loop. The only ground-truth signal is the test suite: a
patch is "done" when the sandboxed tests pass, and every failure is fed back into
the next generation step. The loop is capped (`ACA_MAX_ITERATIONS`) so it fails
gracefully instead of burning tokens forever. The headline metric is
**iterations-to-convergence** (`AgentResult.iterations_to_convergence`).

## 1. Retrieval — solving context-window limits

A real repository is far larger than any context window, so we cannot dump it
into the prompt. Instead:

- **Chunking** (`retrieval/chunker.py`): Python files are parsed with the stdlib
  `ast` and split into one chunk per top-level function/class, so retrieval
  returns *semantically whole* units rather than arbitrary line ranges. Non-Python
  files fall back to fixed line windows. In a multi-language version this is
  exactly the job [tree-sitter](https://tree-sitter.github.io/) does — `ast`
  keeps the prototype dependency-free for the common (Python) case.
- **Search** (`retrieval/index.py`): the default retriever is **BM25** (lexical).
  It needs no external service, runs offline, and is a strong baseline for code
  search, where queries share vocabulary with identifiers. The tokenizer splits
  `snake_case` and `camelCase` so "login" matches `validate_login`. The
  `CodeIndex.search()` interface is deliberately narrow so an embedding /
  vector-DB backend (pgvector, Chroma) can be dropped in without touching the
  rest of the agent.

## 2. Sandbox — safely running untrusted code

The agent executes code the model wrote, so the sandbox is the security boundary
(`sandbox.py`):

- **Docker, `--network none`**: no network access for generated code.
- **`--memory` / `--cpus` / `--pids-limit`**: resource caps.
- **Wall-clock timeout** around `docker run`: kills runaway processes.
- **Copy, don't mount live**: the repo is bind-mounted read-only and copied to a
  writable path *inside* the container, so generated code cannot mutate the host.
- **Non-root user**: the sandbox image (`Dockerfile.sandbox`) drops to an
  unprivileged user, and pre-installs `pytest` so the container needs no network.

If Docker is unavailable, there is a subprocess fallback **with a loud warning**.
It exists for convenience on machines without Docker and is explicitly *not* a
security boundary — the runner used is recorded on every `TestResult`.

## 3. Planning & code generation

- **Planning** (`planner.py`) emits a structured, logged plan (summary, approach,
  files-to-edit, test strategy) rather than letting the model improvise silently.
  This bounds the set of files the code-gen step is allowed to touch.
- **Code generation** (`codegen.py`) returns the *full new contents* of each file.
  Full-file edits apply deterministically (no fuzzy patch matching), at the cost
  of being best for small/medium files. The model is given the current file
  contents plus, on a retry, the tail of the previous test failure.

## 4. PR creation

Once green, `github_pr.py` creates a branch, commits, pushes, and opens a PR
through the GitHub REST API with a generated summary and the convergence metric.
**The agent never merges** — a human reviews and merges. This is the responsible,
enterprise-acceptable pattern.

## Known limitations

Being honest about the edges is part of the exercise:

- **Dependency installation in the sandbox.** With `--network none`, a repo that
  needs third-party packages won't `pip install` at run time. The bundled demo is
  dependency-free. Real use would extend the sandbox image with the repo's deps,
  or do a network-enabled install step and then cut the network before running
  tests. Not yet implemented.
- **Full-file edits** scale poorly to very large files and can clobber concurrent
  edits. A search/replace or unified-diff applier would be the next iteration.
- **BM25 is lexical**, so it can miss code that is conceptually relevant but
  lexically dissimilar. The pluggable interface is there for an embedding backend.
- **Single-file/-function bugs** are the sweet spot. Multi-file, cross-cutting
  changes that require deep architectural understanding are out of reach.
- **No flaky-test handling** — a flaky suite is read as a real failure.

## Possible extensions

- Embedding-based retrieval + a dependency/call graph for ripple analysis.
- LangGraph for an explicit, resumable state machine; LangSmith/Langfuse tracing.
- A FastAPI service + GitHub webhook so issues are picked up automatically.
- A benchmark harness (e.g. a SWE-bench-lite subset) reporting solve rate and
  mean iterations-to-convergence.
