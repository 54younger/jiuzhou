"""LLM后端：Ollama（本地Qwen2.5-14B）和Mock（测试用）。"""
from __future__ import annotations
import json, subprocess, urllib.request, urllib.error
from gragh_preparation.duild_graph.core.interfaces import LLMBackend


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

    def check_gpu(self) -> dict:
        """
        检查模型推理是否在使用 GPU。
        返回 dict，含 gpu_name / vram_total_mb / vram_used_ollama_mb / on_gpu。
        """
        info: dict = {
            "gpu_name":           None,
            "vram_total_mb":      None,
            "vram_used_ollama_mb": 0,
            "on_gpu":             False,
            "note":               "",
        }

        # 1. nvidia-smi 查 GPU 显存
        try:
            out = subprocess.check_output(
                ["nvidia-smi",
                 "--query-gpu=name,memory.total,memory.used",
                 "--format=csv,noheader,nounits"],
                stderr=subprocess.DEVNULL, text=True, timeout=5,
            ).strip().splitlines()[0]
            parts = [p.strip() for p in out.split(",")]
            info["gpu_name"]      = parts[0]
            info["vram_total_mb"] = int(parts[1])
        except Exception:
            info["note"] += "nvidia-smi 不可用; "

        # 2. Ollama /api/ps 查 size_vram
        try:
            with urllib.request.urlopen(f"{self.base_url}/api/ps", timeout=5) as resp:
                ps = json.loads(resp.read())
            models  = ps.get("models", [])
            matched = next((m for m in models if self.model in m.get("name", "")), None)
            if matched is None:
                info["note"] += "模型未加载（尚未收到推理请求）; "
            else:
                vram = matched.get("size_vram", 0)
                info["vram_used_ollama_mb"] = vram // (1024 * 1024)
                info["on_gpu"] = vram > 0
                if info["gpu_name"] and not info["on_gpu"]:
                    info["note"] += (
                        "GPU 存在但模型跑在 CPU 上。"
                        "检查 CUDA 库是否可见：ls /usr/lib/wsl/lib/libcuda*"
                    )
        except Exception:
            info["note"] += "api/ps 查询失败; "

        return info

    def print_gpu_status(self) -> None:
        info = self.check_gpu()
        gpu  = info["gpu_name"] or "未检测到"
        vram = f"{info['vram_total_mb']} MB" if info["vram_total_mb"] else "未知"

        if info["on_gpu"]:
            print(f"✅ GPU 推理  [{gpu}]  显存总量: {vram}"
                  f"  Ollama 占用: {info['vram_used_ollama_mb']} MB")
        elif "未加载" in info["note"]:
            print(f"ℹ️  模型未加载，GPU 状态待定  [{gpu}]  显存总量: {vram}")
            print(f"   推理开始后可再次调用 backend.print_gpu_status() 确认")
        else:
            print(f"⚠️  CPU 推理  [{gpu}]  显存总量: {vram}  Ollama VRAM占用: 0 MB")
            if info["note"]:
                print(f"   原因/建议: {info['note']}")


class MockLLMBackend(LLMBackend):
    """测试用mock，返回固定格式JSON三元组。"""

    def complete(self, prompt: str, *, max_tokens: int = 512) -> str:
        return json.dumps(
            [{"subject": "实体A", "relation": "父子", "object": "实体B", "confidence": 0.9}],
            ensure_ascii=False,
        )
