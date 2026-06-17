"""Semantic-ish code search over chunks.

The default retriever is BM25 (lexical) because it has zero external services,
runs offline, and is a genuinely strong baseline for code search where the query
shares vocabulary with the code ("login validation" -> `validate_login`). The
class is deliberately small so an embedding/vector-DB backend can be swapped in
behind the same `search()` interface — see docs/ARCHITECTURE.md.
"""

from __future__ import annotations

import re
from typing import List

from ..models import CodeChunk, RetrievedChunk

# Split on non-identifier chars, then also split snake_case and camelCase so a
# query for "login" matches a chunk containing `validate_login` / `validateLogin`.
_TOKEN_RE = re.compile(r"[A-Za-z0-9]+")
_CAMEL_RE = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")


def tokenize(text: str) -> List[str]:
    tokens: List[str] = []
    for raw in _TOKEN_RE.findall(text):
        parts = _CAMEL_RE.split(raw)
        for part in parts:
            for piece in part.split("_"):
                if piece:
                    tokens.append(piece.lower())
    return tokens


class CodeIndex:
    def __init__(self, chunks: List[CodeChunk]):
        from rank_bm25 import BM25Okapi

        self.chunks = chunks
        tokenized = [tokenize(c.text + " " + c.path + " " + c.name) for c in chunks]
        # BM25 needs at least one non-empty doc.
        self._empty = not any(tokenized)
        if not self._empty:
            self.bm25 = BM25Okapi(tokenized)

    def search(self, query: str, k: int = 6) -> List[RetrievedChunk]:
        if self._empty or not self.chunks:
            return []
        scores = self.bm25.get_scores(tokenize(query))
        ranked = sorted(
            zip(self.chunks, scores), key=lambda pair: pair[1], reverse=True
        )
        return [RetrievedChunk(chunk=c, score=float(s)) for c, s in ranked[:k]]
