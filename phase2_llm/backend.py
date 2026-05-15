"""LLM后端：Ollama（本地Qwen2.5-14B）和Mock（测试用）。"""
from __future__ import annotations

import json
import urllib.request
import urllib.error

from core.interfaces import LLMBackend


class OllamaBackend(LLMBackend):
    """通过 Ollama REST API 调用本地模型（默认 qwen2.5:14b）。"""

    def __init__(self, model: str = "qwen2.5:14b", base_url: str = "http://localhost:11434") -> None:
        self.model    = model
        self.base_url = base_url.rstrip("/")

    def complete(self, prompt: str, *, max_tokens: int = 512) -> str:
        payload = json.dumps({
            "model":  self.model,
            "prompt": prompt,
            "stream": False,
            "options": {"num_predict": max_tokens, "temperature": 0.1},
        }).encode()
        req = urllib.request.Request(
            f"{self.base_url}/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                return json.loads(resp.read()).get("response", "")
        except urllib.error.URLError as e:
            raise RuntimeError(f"Ollama不可达 ({self.base_url}): {e}") from e

    def is_available(self) -> bool:
        try:
            urllib.request.urlopen(f"{self.base_url}/api/tags", timeout=3)
            return True
        except Exception:
            return False


class MockLLMBackend(LLMBackend):
    """测试用mock，返回固定格式JSON三元组。"""

    def complete(self, prompt: str, *, max_tokens: int = 512) -> str:
        return json.dumps(
            [{"subject": "实体A", "relation": "父子", "object": "实体B", "confidence": 0.9}],
            ensure_ascii=False,
        )
