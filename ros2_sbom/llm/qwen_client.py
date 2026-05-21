from __future__ import annotations

import json
import os
import urllib.request
from typing import Any


class QwenClient:
    allowed_classifications = {
        "unknown_unverified_package",
        "modified_unknown_package",
    }

    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        self.api_key = api_key or os.getenv("QWEN_API_KEY") or os.getenv("DASHSCOPE_API_KEY")
        self.model = model or os.getenv("QWEN_MODEL", "qwen-plus")
        self.endpoint = os.getenv(
            "QWEN_ENDPOINT",
            "https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions",
        )

    def classify_unknown_package(self, summary: dict[str, Any]) -> dict[str, Any] | None:
        if not self.api_key:
            return None

        payload = {
            "model": self.model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Classify only unknown ROS package metadata for SBOM triage. "
                        "Do not decide malware. Do not analyze Stage 3-5. "
                        "Return JSON only."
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
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=20) as res:
                body = json.loads(res.read().decode("utf-8"))
            content = body["choices"][0]["message"]["content"]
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