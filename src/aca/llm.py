"""A thin wrapper over the Anthropic Messages API.

Everything the agent asks the model to do goes through here, which keeps the
prompt-engineering and JSON-parsing concerns out of the orchestration code.
"""

from __future__ import annotations

import json
import re
from typing import Any, Tuple

from .config import Config


class LLM:
    def __init__(self, config: Config):
        config.require_api_key()
        # Imported lazily so the unit-test suite runs without the SDK installed.
        from anthropic import Anthropic

        self.client = Anthropic(api_key=config.anthropic_api_key)
        self.model = config.model

    def complete(self, system: str, user: str, max_tokens: int = 4096) -> str:
        resp = self.client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        return "".join(block.text for block in resp.content if block.type == "text")

    def complete_json(
        self, system: str, user: str, max_tokens: int = 4096
    ) -> Tuple[Any, str]:
        """Return (parsed_json, raw_text). Raises if no JSON object is found."""
        text = self.complete(system, user, max_tokens)
        return extract_json(text), text


def extract_json(text: str) -> Any:
    """Pull the first JSON object/array out of a model response.

    Handles ```json fenced blocks and bare objects, which is more robust than
    json.loads over the whole string when the model adds a sentence of preamble.
    """
    fenced = re.search(r"```(?:json)?\s*(\{.*?\}|\[.*?\])\s*```", text, re.DOTALL)
    if fenced:
        return json.loads(fenced.group(1))

    # Fall back to the first balanced { ... } or [ ... ] span.
    for opener, closer in (("{", "}"), ("[", "]")):
        start = text.find(opener)
        if start == -1:
            continue
        depth = 0
        for i in range(start, len(text)):
            if text[i] == opener:
                depth += 1
            elif text[i] == closer:
                depth -= 1
                if depth == 0:
                    return json.loads(text[start : i + 1])
    raise ValueError(f"No JSON object found in model response:\n{text[:500]}")
