#!/usr/bin/env python3
"""Week 6 세연 역할 S4 보조 — E5 `scoped_complete` 범위 주장의 원본 증거 검증.

문제 상황

커밋된 5주차 검증 결과에서 E5의 `impact_status`가 run마다 다르다.

  E5 run_02 : graph_evidence_missing   (partial 그래프만 입력)
  E5 run_04 : verified_not_reachable   (scoped_complete 그래프 입력)
  E5 run_05 : verified_not_reachable   (scoped_complete 그래프 입력)

재희의 6주차 보고와 은아의 `e5_scts_provenance_check.csv`는 run_02도
`verified_not_reachable` / `scoped_complete`로 기록한다. 그 근거 파일
(`experiments/week6/week5_crg_v2_week5/...`)은 이 저장소에 없다.

이 스크립트는 **결과 파일을 고치지 않고**, run_02의 `scoped_complete` 주장이
세연이 실행 당시 저장한 원본 ROS 그래프 증거로 뒷받침되는지만 독립 확인한다.

검증하는 주장 세 가지 (`tools_week5/prepare_crg_v2_week5_inputs.py`가 요구하는 것과 동일)

  A1  /turtlebot3_imu 가 /imu 를 발행한다
  A2  /imu 의 구독자 수가 0이다
  A3  /turtlebot3_diff_drive 가 /cmd_vel 을 구독한다

증거 출처
  run_02 : runtime/imu_topic_info.txt, turtlebot3_imu_node_info.txt,
           turtlebot3_diff_drive_node_info.txt   (실행 당시 ros2 CLI 원문)
  run_04 / run_05 : runtime/imu_graph.json       (구조화된 그래프 기록)

사용
  python3 tools_week6/verify_e5_scope_assertions.py \
      --week5-root experiments/week5 \
      --out-dir experiments/week6/seyeon/crg_crosscheck
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone, timedelta
from pathlib import Path

KST = timezone(timedelta(hours=9))

E5_VALID_RUNS = ["run_02", "run_04", "run_05"]


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_node_info(text: str) -> dict[str, list[str]]:
    """`ros2 node info` 원문에서 섹션별 인터페이스 목록을 뽑는다."""
    sections: dict[str, list[str]] = {}
    current: str | None = None
    for raw_line in text.splitlines():
        if not raw_line.strip():
            continue
        stripped = raw_line.strip()
        if stripped.endswith(":") and not raw_line.startswith("    "):
            current = stripped[:-1].strip()
            sections.setdefault(current, [])
            continue
        if current is not None and raw_line.startswith("    "):
            name = stripped.split(":")[0].strip()
            if name:
                sections[current].append(name)
    return sections


def check_run(week5_root: Path, run: str) -> dict[str, object]:
    runtime_dir = week5_root / "E5" / run / "runtime"
    evidence: dict[str, str] = {}
    assertions: dict[str, dict[str, object]] = {}

    imu_graph_path = runtime_dir / "imu_graph.json"
    topic_info_path = runtime_dir / "imu_topic_info.txt"
    imu_node_path = runtime_dir / "turtlebot3_imu_node_info.txt"
    drive_node_path = runtime_dir / "turtlebot3_diff_drive_node_info.txt"

    if imu_graph_path.exists():
        source = "runtime/imu_graph.json"
        evidence[source] = sha256_of(imu_graph_path)
        graph = json.loads(imu_graph_path.read_text(encoding="utf-8"))
        publishers = [item[0] for item in (graph.get("imu_publishers") or []) if item]
        drive_subscribers = [
            item[0] for item in (graph.get("diff_drive_subscribers") or []) if item
        ]
        imu_subscribers = graph.get("imu_subscriber_endpoints") or []
        assertions["A1_imu_publishes_imu"] = {
            "holds": "/imu" in publishers,
            "observed": publishers,
            "source": source,
        }
        assertions["A2_imu_subscriber_count_zero"] = {
            "holds": len(imu_subscribers) == 0,
            "observed": len(imu_subscribers),
            "source": source,
        }
        assertions["A3_diff_drive_subscribes_cmd_vel"] = {
            "holds": "/cmd_vel" in drive_subscribers,
            "observed": drive_subscribers,
            "source": source,
        }
    else:
        # run_02: 구조화된 그래프가 없으므로 ros2 CLI 원문으로 확인한다.
        if imu_node_path.exists():
            evidence["runtime/turtlebot3_imu_node_info.txt"] = sha256_of(imu_node_path)
            sections = parse_node_info(imu_node_path.read_text(encoding="utf-8"))
            published = sections.get("Publishers", [])
            assertions["A1_imu_publishes_imu"] = {
                "holds": "/imu" in published,
                "observed": published,
                "source": "runtime/turtlebot3_imu_node_info.txt",
            }
        if topic_info_path.exists():
            evidence["runtime/imu_topic_info.txt"] = sha256_of(topic_info_path)
            text = topic_info_path.read_text(encoding="utf-8")
            match = re.search(r"Subscription count:\s*(\d+)", text)
            count = int(match.group(1)) if match else None
            publisher_match = re.search(r"Publisher count:\s*(\d+)", text)
            assertions["A2_imu_subscriber_count_zero"] = {
                "holds": count == 0,
                "observed": count,
                "publisher_count": (
                    int(publisher_match.group(1)) if publisher_match else None
                ),
                "source": "runtime/imu_topic_info.txt",
            }
        if drive_node_path.exists():
            evidence["runtime/turtlebot3_diff_drive_node_info.txt"] = sha256_of(drive_node_path)
            sections = parse_node_info(drive_node_path.read_text(encoding="utf-8"))
            subscribed = sections.get("Subscribers", [])
            assertions["A3_diff_drive_subscribes_cmd_vel"] = {
                "holds": "/cmd_vel" in subscribed,
                "observed": subscribed,
                "source": "runtime/turtlebot3_diff_drive_node_info.txt",
            }

    expected = {
        "A1_imu_publishes_imu",
        "A2_imu_subscriber_count_zero",
        "A3_diff_drive_subscribes_cmd_vel",
    }
    missing = sorted(expected - set(assertions))
    all_hold = bool(assertions) and not missing and all(
        bool(value["holds"]) for value in assertions.values()
    )

    return {
        "run": run,
        "evidence_sha256": evidence,
        "assertions": assertions,
        "missing_assertions": missing,
        "scoped_complete_supported_by_original_evidence": all_hold,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--week5-root", default="experiments/week5", type=Path)
    parser.add_argument("--out-dir", default="experiments/week6/seyeon/crg_crosscheck", type=Path)
    parser.add_argument(
        "--committed-crg-root",
        default="experiments/week5/validation/euna",
        type=Path,
    )
    args = parser.parse_args()

    out_dir: Path = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    results = [check_run(args.week5_root, run) for run in E5_VALID_RUNS]

    # 커밋된 Stage 5 결과의 현재 판정을 함께 적어 둔다.
    for result in results:
        path = args.committed_crg_root / "E5" / result["run"] / "stage5_result.json"
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            statuses = [
                item["impact_status"]
                for items in (data.get("packages") or {}).values()
                for item in items
            ]
            result["committed_impact_statuses"] = statuses
            result["committed_result_path"] = str(path)
        else:
            result["committed_impact_statuses"] = []
            result["committed_result_path"] = ""

    report = {
        "generated_at": datetime.now(KST).isoformat(),
        "role": "세연",
        "week6_item": "S4 보조 — E5 scoped_complete 범위 주장의 원본 증거 검증",
        "scope_assertions": {
            "A1": "/turtlebot3_imu 가 /imu 를 발행",
            "A2": "/imu 구독자 수 0",
            "A3": "/turtlebot3_diff_drive 가 /cmd_vel 을 구독",
        },
        "what_this_does_not_do": [
            "은아·재희의 Stage 5 결과 파일을 수정하지 않는다",
            "impact_status를 재판정하지 않는다",
            "세 주장은 지정된 관측 범위에 대한 것이며 시스템 전체 그래프의 완전성 증명이 아니다",
        ],
        "runs": results,
    }
    report_path = out_dir / "e5_scope_assertion_verification.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    print(f"검증 결과: {report_path}")
    print()
    header = f"{'run':<9} {'A1':<5} {'A2':<5} {'A3':<5} {'범위주장 뒷받침':<16} 커밋된 판정"
    print(header)
    print("-" * (len(header) + 20))
    for result in results:
        assertions = result["assertions"]

        def mark(key: str) -> str:
            value = assertions.get(key)
            if value is None:
                return "-"
            return "OK" if value["holds"] else "FAIL"

        statuses = result["committed_impact_statuses"]
        unique = sorted(set(statuses)) or ["(없음)"]
        print(
            f"{result['run']:<9} "
            f"{mark('A1_imu_publishes_imu'):<5} "
            f"{mark('A2_imu_subscriber_count_zero'):<5} "
            f"{mark('A3_diff_drive_subscribes_cmd_vel'):<5} "
            f"{('yes' if result['scoped_complete_supported_by_original_evidence'] else 'no'):<16} "
            f"{','.join(unique)}"
        )
    print()
    for result in results:
        sources = sorted(result["evidence_sha256"])
        print(f"{result['run']} 증거: {', '.join(sources)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
