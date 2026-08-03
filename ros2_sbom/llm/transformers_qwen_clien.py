"""Optional local Qwen backend for GPU notebooks and workstations."""

from __future__ import annotations

import json
import os
import re
from typing import Any

ALLOWED = {"unknown_unverified_package", "modified_unknown_package"}
SYSTEM_PROMPT = """Classify unknown ROS/ROS 2 package metadata for SBOM triage.
Return one JSON object only with keys classification, confidence, and reason.
classification must be unknown_unverified_package or modified_unknown_package.
Use modified_unknown_package only when concrete integrity/modification evidence is
present. Suspicious APIs or runtime surface alone do not prove modification.
Do not judge malice and do not invent evidence.
"""


class TransformersQwenClient:
    """Lazy-loading Hugging Face Qwen client with the QwenClient interface."""

    def __init__(self, model: str | None = None) -> None:
        self.model = model or os.getenv(
            "QWEN_TRANSFORMERS_MODEL", "Qwen/Qwen2.5-7B-Instruct"
        )
        self._tokenizer: Any | None = None
        self._model: Any | None = None

    @property
    def classification_method(self) -> str:
        return "qwen_transformers"

    def is_available(self) -> bool:
        try:
            import torch
            import transformers  # noqa: F401

            return torch.cuda.is_available() or _env_bool("QWEN_ALLOW_CPU")
        except ImportError:
            return False

    def classify_unknown_package(self, summary: dict[str, Any]) -> dict[str, Any] | None:
        try:
            import torch
            from transformers import AutoModelForCausalLM, AutoTokenizer

            if self._tokenizer is None or self._model is None:
                self._tokenizer = AutoTokenizer.from_pretrained(self.model)
                self._model = AutoModelForCausalLM.from_pretrained(
                    self.model, torch_dtype="auto", device_map="auto"
                )

            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps(summary, ensure_ascii=False)},
            ]
            prompt = self._tokenizer.apply_chat_template(
                messages, tokenize=False, add_generation_prompt=True
            )
            inputs = self._tokenizer([prompt], return_tensors="pt")
            device = next(self._model.parameters()).device
            inputs = {key: value.to(device) for key, value in inputs.items()}

            with torch.inference_mode():
                generated = self._model.generate(
                    **inputs,
                    max_new_tokens=int(os.getenv("QWEN_MAX_NEW_TOKENS", "256")),
                    do_sample=False,
                )
            output_ids = generated[0][inputs["input_ids"].shape[1] :]
            reply = self._tokenizer.decode(output_ids, skip_special_tokens=True)
            return parse_classification(reply)
        except Exception as exc:
            print(f"[TransformersQwenClient] inference failed: {exc}")
            return None


def parse_classification(reply: str | dict[str, Any]) -> dict[str, Any] | None:
    if isinstance(reply, dict):
        parsed = reply
    else:
        text = str(reply).strip()
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE)
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}", text, flags=re.DOTALL)
            if not match:
                return None
            try:
                parsed = json.loads(match.group(0))
            except json.JSONDecodeError:
                return None

    classification = str(parsed.get("classification", ""))
    if classification not in ALLOWED:
        classification = "unknown_unverified_package"
    try:
        confidence = float(parsed.get("confidence", 0.0))
    except (TypeError, ValueError):
        confidence = 0.0
    return {
        "classification": classification,
        "confidence": max(0.0, min(1.0, confidence)),
        "reason": str(parsed.get("reason", "")),
    }


def _env_bool(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in {"1", "true", "yes", "on"}
