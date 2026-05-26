from __future__ import annotations

import json
import os
import urllib.request
from typing import Any

_LOCAL_ENDPOINT = "http://localhost:11434/v1/chat/completions"
_CLOUD_ENDPOINT = "https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions"


class QwenClient:
    allowed_classifications = {
        "unknown_unverified_package",
        "modified_unknown_package",
    }

    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        self.api_key = api_key or os.getenv("QWEN_API_KEY") or os.getenv("DASHSCOPE_API_KEY")
        self.local = not bool(self.api_key)

        if self.local:
            self.model = model or os.getenv("QWEN_MODEL", "qwen3.5:4b")
            self.endpoint = os.getenv("QWEN_ENDPOINT", _LOCAL_ENDPOINT)
        else:
            self.model = model or os.getenv("QWEN_MODEL", "qwen-plus")
            self.endpoint = os.getenv("QWEN_ENDPOINT", _CLOUD_ENDPOINT)

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def classify_unknown_package(self, summary: dict[str, Any]) -> dict[str, Any] | None:
        payload = {
            "model": self.model,
            "temperature": 0,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Classify only unknown ROS package metadata for SBOM triage. "
                        "Do not decide malware. Do not analyze Stage 3-5. "
                        "You MUST respond with valid JSON only. No explanation, no markdown."
                    ),
                },
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "allowed_classifications": sorted(self.allowed_classifications),
                            "summary": summary,
                            "schema": {
                                "classification": "string",
                                "confidence": "float",
                                "reason": "string",
                            },
                        },
                        ensure_ascii=False,
                    ),
                },
            ],
        }

        req = urllib.request.Request(
            self.endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers=self._headers(),
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=120) as res:
                body = json.loads(res.read().decode("utf-8"))
            content = body["choices"][0]["message"]["content"]
            # Qwen3 thinking mode wraps output in <think>...</think> before JSON
            if "<think>" in content:
                content = content.split("</think>")[-1].strip()
            result = json.loads(content)
        except Exception:
            return None

        if result.get("classification") not in self.allowed_classifications:
            return None

        return {
            "classification": result["classification"],
            "confidence": max(0.0, min(1.0, float(result.get("confidence", 0.0)))),
            "reason": str(result.get("reason", "")),
        }

    def is_available(self) -> bool:
        """로컬 Ollama 또는 클라우드 API 연결 가능 여부 확인."""
        if self.local:
            try:
                health_url = "http://localhost:11434/api/tags"
                with urllib.request.urlopen(health_url, timeout=3):
                    return True
            except Exception:
                return False
        return bool(self.api_key)
