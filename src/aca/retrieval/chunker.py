"""Turn a repository into a list of retrievable code chunks.

A real codebase never fits in a context window, so the first hard problem is
chunking it into *meaningful* units. For Python we parse the AST and emit one
chunk per top-level function/class (this is the role tree-sitter plays in a
multi-language version — see docs/ARCHITECTURE.md). For everything else we fall
back to fixed-size line windows so the agent can still find config, docs, etc.
"""

from __future__ import annotations

import ast
import os
from typing import List

from ..models import CodeChunk

# Directories that are never worth indexing.
_SKIP_DIRS = {
    ".git", "__pycache__", "node_modules", ".venv", "venv", ".mypy_cache",
    ".pytest_cache", "dist", "build", ".tox", ".idea", ".aca_backup",
}
# Extensions we treat as searchable text (non-Python ones get window chunking).
_TEXT_EXTS = {".py", ".md", ".txt", ".cfg", ".ini", ".toml", ".yaml", ".yml", ".json"}
_WINDOW = 60  # lines per fallback chunk
_MAX_FILE_BYTES = 1_000_000  # skip anything larger than ~1MB


def chunk_repo(repo_path: str) -> List[CodeChunk]:
    chunks: List[CodeChunk] = []
    for root, dirs, files in os.walk(repo_path):
        dirs[:] = [d for d in dirs if d not in _SKIP_DIRS]
        for name in files:
            ext = os.path.splitext(name)[1]
            if ext not in _TEXT_EXTS:
                continue
            abs_path = os.path.join(root, name)
            try:
                if os.path.getsize(abs_path) > _MAX_FILE_BYTES:
                    continue
                with open(abs_path, "r", encoding="utf-8") as fh:
                    source = fh.read()
            except (OSError, UnicodeDecodeError):
                continue
            rel = os.path.relpath(abs_path, repo_path)
            if ext == ".py":
                chunks.extend(_chunk_python(rel, source))
            else:
                chunks.extend(_chunk_windows(rel, source))
    return chunks


def _chunk_python(rel_path: str, source: str) -> List[CodeChunk]:
    """One chunk per top-level def/class; fall back to windows if it won't parse."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return _chunk_windows(rel_path, source)

    lines = source.splitlines()
    chunks: List[CodeChunk] = []
    covered_end = 0
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            start = node.lineno
            end = getattr(node, "end_lineno", start) or start
            text = "\n".join(lines[start - 1 : end])
            kind = "class" if isinstance(node, ast.ClassDef) else "function"
            chunks.append(
                CodeChunk(
                    path=rel_path,
                    name=node.name,
                    kind=kind,
                    start_line=start,
                    end_line=end,
                    text=text,
                )
            )
            covered_end = max(covered_end, end)

    # Capture module-level code (imports, constants) that isn't inside a def/class.
    if not chunks:
        chunks.extend(_chunk_windows(rel_path, source))
    elif covered_end < len(lines):
        return chunks  # trailing module code is usually low-signal; skip for brevity
    return chunks


def _chunk_windows(rel_path: str, source: str) -> List[CodeChunk]:
    lines = source.splitlines()
    chunks: List[CodeChunk] = []
    for i in range(0, max(len(lines), 1), _WINDOW):
        window = lines[i : i + _WINDOW]
        if not any(line.strip() for line in window):
            continue
        chunks.append(
            CodeChunk(
                path=rel_path,
                name=f"{os.path.basename(rel_path)}#{i // _WINDOW}",
                kind="block",
                start_line=i + 1,
                end_line=min(i + _WINDOW, len(lines)),
                text="\n".join(window),
            )
        )
    return chunks
