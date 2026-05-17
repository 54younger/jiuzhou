"""DeepSeek-V3 client via OpenAI-compatible API.

Set DEEPSEEK_API_KEY env var before use.
Uses prompt-based JSON output with automatic markdown fence stripping.
"""

from __future__ import annotations

import json
import os
import time
from typing import Any

try:
    from openai import OpenAI
    _OPENAI_AVAILABLE = True
except ImportError:
    _OPENAI_AVAILABLE = False


_BASE_URL = "https://api.deepseek.com"
_DEFAULT_MODEL = "deepseek-chat"


class DeepSeekClient:

    def __init__(
        self,
        api_key: str | None = None,
        model: str = _DEFAULT_MODEL,
        max_retries: int = 3,
    ) -> None:
        if not _OPENAI_AVAILABLE:
            raise ImportError("openai package required: pip install openai")
        key = api_key or os.getenv("DEEPSEEK_API_KEY", "PLACEHOLDER")
        self.model = model
        self.max_retries = max_retries
        self._client = OpenAI(api_key=key, base_url=_BASE_URL)

    def chat(
        self,
        messages: list[dict],
        temperature: float = 0.7,
        max_tokens: int = 2048,
        **kwargs: Any,
    ) -> str:
        last_exc: Exception | None = None
        for attempt in range(self.max_retries):
            try:
                resp = self._client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    **kwargs,
                )
                return resp.choices[0].message.content or ""
            except Exception as exc:
                last_exc = exc
                if attempt < self.max_retries - 1:
                    time.sleep(2 ** attempt)
        raise RuntimeError(f"DeepSeek API failed after {self.max_retries} attempts") from last_exc

    def chat_json(
        self,
        messages: list[dict],
        temperature: float = 0.3,
        max_tokens: int = 2048,
        **kwargs: Any,
    ) -> dict | list:
        """Call LLM and parse JSON response (strips markdown fences automatically)."""
        raw = self.chat(messages, temperature=temperature, max_tokens=max_tokens, **kwargs)
        return _strip_and_parse(raw)

    @staticmethod
    def build_message(role: str, content: str) -> dict:
        return {"role": role, "content": content}


def _strip_and_parse(text: str) -> dict | list:
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        inner = lines[1:-1] if lines[-1].strip() == "```" else lines[1:]
        text = "\n".join(inner).strip()
    return json.loads(text)
