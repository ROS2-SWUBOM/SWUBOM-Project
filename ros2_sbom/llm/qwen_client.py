from __future__ import annotations
import json
import os
import urllib.request
import urllib.error


class QwenClient:
    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        timeout: float | None = None,
    ):
        self.local = os.getenv("USE_OLLAMA", "false").lower() == "true"
        self.timeout = timeout or float(os.getenv("QWEN_TIMEOUT_SECONDS", "120"))

        if self.local:
            base = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
            self.endpoint = base.rstrip("/") + "/api/generate"
            self.model = model or os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
            self.api_key = None
        else:
            self.api_key = (
                api_key
                or os.getenv("QWEN_API_KEY")
                or os.getenv("DASHSCOPE_API_KEY")
            )
            self.model = model or os.getenv("QWEN_MODEL", "qwen-plus")
            self.endpoint = os.getenv(
                "QWEN_ENDPOINT",
                "https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions",
            )

    @property
    def classification_method(self) -> str:
        return "qwen_ollama" if self.local else "qwen_api"

    def is_available(self) -> bool:
        if not self.local:
            return self.api_key is not None
        try:
            tags_url = self.endpoint.replace("/api/generate", "/api/tags")
            req = urllib.request.Request(tags_url, method="GET")
            with urllib.request.urlopen(req, timeout=3):
                return True
        except Exception:
            return False

    def classify_unknown_package(self, summary: dict) -> dict | None:
        if self.local:
            return self._call_ollama(summary)
        return self._call_qwen_api(summary)

    def _call_ollama(self, summary: dict) -> dict | None:
        ALLOWED = {"unknown_unverified_package", "modified_unknown_package"}
        system_prompt = (
            "Classify unknown ROS package metadata for SBOM triage. "
            "Do not judge malice. "
            "Classification rule: use integrity_status as the sole signal. "
            "If integrity_status is 'mismatched', classify as 'modified_unknown_package'. "
            "If integrity_status is 'no_baseline' or absent, classify as 'unknown_unverified_package'. "
            "Do NOT infer modification from version number, file counts, library counts, "
            "or source location such as GitHub; these are not evidence of modification. "
            "Return JSON only with keys: classification, confidence, reason. "
            f"Allowed classifications: {sorted(ALLOWED)}"
        )
        prompt = f"System: {system_prompt}\n\nUser: {json.dumps(summary, ensure_ascii=False)}"
        payload = json.dumps({
            "model": self.model,
            "format": "json",
            "think": False,
            "options": {"temperature": 0},
            "prompt": prompt,
            "stream": False,
        }).encode("utf-8")

        req = urllib.request.Request(
            self.endpoint,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                reply = data.get("response", "")
                parsed = json.loads(reply.strip())
                if parsed.get("classification") not in ALLOWED:
                    parsed["classification"] = "unknown_unverified_package"
                return parsed
        except Exception as e:
            print(f"[QwenClient] Ollama call failed: {e}")
            return None

    def _call_qwen_api(self, summary: dict) -> dict | None:
        ALLOWED = {"unknown_unverified_package", "modified_unknown_package"}
        if not self.api_key:
            print("[QwenClient] No API key set. Set QWEN_API_KEY or DASHSCOPE_API_KEY.")
            return None

        system_prompt = (
            "Classify unknown ROS package metadata for SBOM triage. "
            "Do not judge malice. "
            "Classification rule: use integrity_status as the sole signal. "
            "If integrity_status is 'mismatched', classify as 'modified_unknown_package'. "
            "If integrity_status is 'no_baseline' or absent, classify as 'unknown_unverified_package'. "
            "Do NOT infer modification from version number, file counts, library counts, "
            "or source location such as GitHub; these are not evidence of modification. "
            "Return JSON only with keys: classification, confidence, reason. "
            f"Allowed classifications: {sorted(ALLOWED)}"
        )
        payload = json.dumps({
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": json.dumps(summary, ensure_ascii=False)},
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0,
        }).encode("utf-8")

        req = urllib.request.Request(
            self.endpoint,
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                reply = data["choices"][0]["message"]["content"]
                parsed = json.loads(reply.strip())
                if parsed.get("classification") not in ALLOWED:
                    parsed["classification"] = "unknown_unverified_package"
                return parsed
        except Exception as e:
            print(f"[QwenClient] Qwen API call failed: {e}")
            return None
