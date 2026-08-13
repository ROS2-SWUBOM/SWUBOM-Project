"""rosdep이 해석하지 못한 의존성 키의 생태계를 분류한다.

resolver/unknown_classifier.py 와는 대상이 다르다.
  unknown_classifier            : packages[].ecosystem == "unknown" 인 패키지의
                                  위험도(modified_unknown_package 등)를 판정
  unknown_dependency_classifier : resolved[key]["unknown"] 에 떨어진 rosdep 키가
                                  pip / apt / ros 중 무엇인지 판정

rosdep 키 이름은 명명 규칙이 강해서 상당수가 규칙만으로 해석된다.
LLM은 규칙이 확신하지 못한 키에만 사용한다.

Stage: 2 (Algorithm 1 보조)
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Iterable


ECOSYSTEMS = ("pip", "apt", "ros", "unknown")


@dataclass
class DependencyClassification:
    key: str
    ecosystem: str
    normalized_name: str
    confidence: float
    method: str
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# =========================================================
# 규칙 기반 1차 분류
# =========================================================

def classify_by_rule(key: str) -> DependencyClassification | None:
    """rosdep 키 명명 규칙으로 판정. 확신할 수 없으면 None."""
    k = key.strip()

    # python-<name>-pip / python3-<name>-pip -> 명시적 pip 규칙
    m = re.fullmatch(r"python3?-(.+)-pip", k)
    if m:
        return DependencyClassification(
            key=k, ecosystem="pip", normalized_name=m.group(1),
            confidence=0.95, method="rule",
            reason="rosdep pip 키 규칙(python[3]-<name>-pip)",
        )

    # python3-<name> -> apt 우선이나 pip 이름이 그대로 쓰이기도 한다
    m = re.fullmatch(r"python3?-(.+)", k)
    if m:
        name = m.group(1)
        # 이름 안에 pip 배포명이 그대로 들어간 경우 (예: opencv-contrib-python)
        if name.endswith("-python") or name.endswith("_python"):
            return DependencyClassification(
                key=k, ecosystem="pip", normalized_name=name,
                confidence=0.80, method="rule",
                reason="PyPI 배포명이 키에 그대로 포함됨",
            )
        return DependencyClassification(
            key=k, ecosystem="apt", normalized_name=k,
            confidence=0.60, method="rule",
            reason="python3- 접두사는 통상 데비안 패키지명",
        )

    # lib*-dev, *-dev -> apt
    if re.fullmatch(r"lib.+", k) or k.endswith("-dev"):
        return DependencyClassification(
            key=k, ecosystem="apt", normalized_name=k,
            confidence=0.85, method="rule",
            reason="lib 접두사/-dev 접미사는 데비안 개발 패키지",
        )

    # ros-<distro>-<pkg> -> apt (ROS 데비안 배포)
    if re.fullmatch(r"ros-[a-z]+-.+", k):
        return DependencyClassification(
            key=k, ecosystem="apt", normalized_name=k,
            confidence=0.90, method="rule",
            reason="ROS 데비안 배포 패키지명",
        )

    # snake_case 이고 하이픈 없음 -> ROS 패키지일 가능성
    if re.fullmatch(r"[a-z][a-z0-9_]*", k) and "_" in k:
        return DependencyClassification(
            key=k, ecosystem="ros", normalized_name=k,
            confidence=0.55, method="rule",
            reason="ROS 패키지 명명 규칙(snake_case)",
        )

    return None


# =========================================================
# LLM 2차 분류
# =========================================================

LLM_SYSTEM_PROMPT = (
    "You classify ROS 2 rosdep dependency keys that failed to resolve. "
    "Decide whether the key refers to a PyPI package (pip), a Debian/Ubuntu "
    "apt package (apt), or a ROS 2 package distributed via source or a ROS "
    "repository (ros). Use 'unknown' only when genuinely undecidable. "
    "Also give the normalized upstream package name: for pip give the PyPI "
    "distribution name, for apt the Debian package name, for ros the package name. "
    "Return JSON only with keys: ecosystem, normalized_name, confidence, reason. "
    f"Allowed ecosystem values: {list(ECOSYSTEMS)}"
)


def build_llm_prompt(key: str, required_by: list[str]) -> str:
    payload = {
        "rosdep_key": key,
        "required_by_packages": required_by,
        "note": "This key was not found in rosdep base.yaml, python.yaml, or rosdistro.",
    }
    return f"System: {LLM_SYSTEM_PROMPT}\n\nUser: {json.dumps(payload, ensure_ascii=False)}"


def classify_by_llm(key: str, required_by: list[str], client: Any) -> DependencyClassification:
    """client는 prompt(str) -> dict 를 만족하는 호출 가능 객체."""
    try:
        result = client(build_llm_prompt(key, required_by))
    except Exception as exc:
        return DependencyClassification(
            key=key, ecosystem="unknown", normalized_name=key,
            confidence=0.0, method="llm_error", reason=str(exc)[:200],
        )

    if not isinstance(result, dict):
        return DependencyClassification(
            key=key, ecosystem="unknown", normalized_name=key,
            confidence=0.0, method="llm_error", reason="non-dict response",
        )

    eco = str(result.get("ecosystem", "unknown"))
    if eco not in ECOSYSTEMS:
        eco = "unknown"

    try:
        conf = max(0.0, min(1.0, float(result.get("confidence", 0.0))))
    except (TypeError, ValueError):
        conf = 0.0

    return DependencyClassification(
        key=key, ecosystem=eco,
        normalized_name=str(result.get("normalized_name") or key),
        confidence=conf, method="llm",
        reason=str(result.get("reason", ""))[:300],
    )


# =========================================================
# 통합
# =========================================================

RULE_CONFIDENCE_THRESHOLD = 0.75


def classify_dependency(
    key: str,
    required_by: list[str] | None = None,
    client: Any | None = None,
    threshold: float = RULE_CONFIDENCE_THRESHOLD,
) -> DependencyClassification:
    """규칙으로 확신하면 그대로, 아니면 LLM에 위임한다."""
    rule = classify_by_rule(key)

    if rule is not None and rule.confidence >= threshold:
        return rule

    if client is None:
        if rule is not None:
            rule.method = "rule_low_confidence"
            return rule
        return DependencyClassification(
            key=key, ecosystem="unknown", normalized_name=key,
            confidence=0.0, method="unresolved",
            reason="규칙 미적용, LLM 미사용",
        )

    llm = classify_by_llm(key, required_by or [], client)
    if rule is not None:
        llm.reason = f"[rule: {rule.ecosystem}@{rule.confidence:.2f}] {llm.reason}"
    return llm


# =========================================================
# stage2 입출력
# =========================================================

def extract_unknown_dependencies(stage2_path: str | Path) -> list[dict[str, Any]]:
    """stage2_metadata.json 에서 미해석 rosdep 키를 뽑는다."""
    data = json.loads(Path(stage2_path).read_text(encoding="utf-8"))

    items: dict[str, dict[str, Any]] = {}
    for pkg in data.get("packages", []):
        resolved = pkg.get("resolved") or {}
        if not isinstance(resolved, dict):
            continue
        for key, entry in resolved.items():
            if not isinstance(entry, dict):
                continue
            for value in (entry.get("unknown") or []):
                name = str(value)
                item = items.setdefault(name, {"key": name, "required_by": []})
                if pkg.get("name") not in item["required_by"]:
                    item["required_by"].append(pkg.get("name"))

    return sorted(items.values(), key=lambda x: x["key"])


def classify_all(
    unknowns: Iterable[dict[str, Any]],
    client: Any | None = None,
) -> list[dict[str, Any]]:
    results = []
    for item in unknowns:
        c = classify_dependency(item["key"], item.get("required_by"), client)
        out = c.to_dict()
        out["required_by"] = item.get("required_by", [])
        results.append(out)
    return results
