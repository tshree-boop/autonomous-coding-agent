# aca — Autonomous Coding Agent

A miniature, end-to-end autonomous software-development agent. Give it a GitHub
issue and a repository; it retrieves the relevant code, plans a fix, edits the
files, runs the test suite **inside a sandbox**, reads the results, and loops on
failures until the tests pass — then opens a pull request for a human to review.

It is a small, honest version of the loop behind products like Cursor's agent,
GitHub Copilot Workspace, and Devin. The interesting parts are not "call an LLM"
but the three genuinely hard problems around it:

1. **Context-window management** — a real repo never fits in context, so the
   agent has a code-aware retrieval layer (AST chunking + BM25 search).
2. **Safe execution of untrusted code** — the agent runs model-generated tests,
   so they run in a network-isolated, resource-capped Docker sandbox.
3. **Closed-loop self-correction** — generate → run tests → read failures →
   revise, capped at *N* iterations, with passing tests as the ground-truth signal.

```
 issue ──▶ retrieval ──▶ plan ──▶ ┌─────────── correction loop ───────────┐ ──▶ PR
 (GitHub    (AST chunks   (LLM)    │ generate edits ▶ sandboxed pytest ▶    │   (GitHub
  or text)   + BM25)               │   ▲                       │           │    API)
                                   │   └──── read failure ◀────┘           │
                                   └────────── until green / max N ────────┘
```

## Quickstart

```bash
git clone https://github.com/<you>/autonomous-coding-agent
cd autonomous-coding-agent
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
pip install -e .                      # installs the `aca` package and CLI

cp .env.example .env                  # add your ANTHROPIC_API_KEY
```

### Run the unit tests (no API key needed)

```bash
python -m pytest -q
```

These cover the retrieval, chunking, and edit-application logic and run fully
offline — the same suite GitHub Actions runs on every push (`.github/workflows/ci.yml`).

### Run the agent on the bundled demo

`examples/string_repo` contains a function with a real bug (`to_int("$1,234")`
raises instead of returning `1234`) and a failing test. Point the agent at it:

```bash
# Docker recommended; falls back to a subprocess (with a warning) if absent.
python -m aca.cli run \
  --repo examples/string_repo \
  --issue "to_int should parse currency-formatted strings like \$1,234"
```

The agent will index the repo, retrieve `to_int`, plan a fix, edit
`string_utils.py`, run `pytest` in the sandbox, and report
*iterations-to-convergence*.

### Fix a real GitHub issue and open a PR

```bash
git clone https://github.com/you/your-repo /tmp/your-repo
GITHUB_TOKEN=ghp_... python -m aca.cli run \
  --repo /tmp/your-repo \
  --issue-url https://github.com/you/your-repo/issues/12 \
  --open-pr
```

## Architecture

| Component | File | Role |
|---|---|---|
| Issue ingestion | `src/aca/ingest.py` | Parse a GitHub issue (API) or inline text into a `Issue`. |
| Retrieval | `src/aca/retrieval/` | AST-based chunking (`chunker.py`) + BM25 search (`index.py`). |
| Planning | `src/aca/planner.py` | LLM produces an explicit, structured plan. |
| Code generation | `src/aca/codegen.py` | LLM returns full-file edits; applied to a working copy only. |
| Sandbox | `src/aca/sandbox.py` | Network-isolated, resource-capped Docker test runner. |
| Correction loop | `src/aca/loop.py` | act → observe → correct, capped at N iterations. |
| PR creation | `src/aca/github_pr.py` | Branch + commit + PR via the GitHub REST API. |
| Orchestrator | `src/aca/agent.py` | Wires it all together. |

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the design decisions,
trade-offs, and known limitations.

## Configuration

All configuration is via environment variables (or a `.env`); see
[`.env.example`](.env.example). Key ones: `ANTHROPIC_API_KEY`, `ACA_MODEL`,
`ACA_MAX_ITERATIONS`, and the `ACA_SANDBOX_*` knobs.

## Scope & honesty

This is a working prototype aimed at small/medium repositories, not a production
system. What it does well and where it falls short is documented candidly in
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md#known-limitations) — the honest
write-up is part of the project.

## License

MIT — see [LICENSE](LICENSE).
