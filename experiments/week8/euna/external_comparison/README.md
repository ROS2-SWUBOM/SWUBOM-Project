# SWUBOM External Tool Evaluation

## Overview

APT, dpkg 및 ROS2 공식 CLI를 활용한
SWUBOM 구성 요소별 보완적 검증 자료이다.

기존 CRG v3 모델 코드를 변경하지 않고 수행하였다.

## Key Results

| Evaluation | Result |
|---|---:|
| APT metadata agreement | 56/57 (98.25%) |
| APT scope-aligned agreement | 56/56 (100%) |
| dpkg controlled conditions | 4/4 |
| SWUBOM controlled conditions | 4/4 |
| CLI-to-collector relations | 6/6 |
| CRG runtime edges | 7/7 |
| Runtime evidence validation | 7/7 |

These results are not independent detection accuracy benchmarks.

## Documents

- [Final report](docs/external_comparison_report.md)
- [Evaluation limitations](docs/evaluation_limitations.md)
- [Integrated metrics](results/external_comparison_metrics.json)
- [Integrated summary](results/external_comparison_summary.csv)

## Directory Structure

- docs/: 보고서 및 연구 한계
- scripts/: 실험 및 평가 스크립트
- results/apt_dpkg/: APT 의존성 비교
- results/dpkg_integrity/: dpkg 무결성 비교
- results/ros2_cli/: ROS2 CLI 및 CRG 비교

## Verification

프로젝트 루트에서 다음 명령어를 실행한다.

    sha256sum -c experiments/week8/euna/external_comparison/docs/external_comparison_sha256.txt

원본 결과와 통합 결과를 확인할 수 있다.

## Reproduction Notes

- ROS2 Humble 및 관련 데모 패키지가 필요하다.
- APT 캐시와 설치 패키지 버전에 따라 결과가 달라질 수 있다.
- dpkg 통제 실험은 격리된 복사본을 사용한다.
- 기존 결과 디렉터리를 덮어쓰지 않도록 주의한다.
- R1은 수동 수집 절차로 수행되었다.
- R2 및 R3의 실행 스크립트가 제공된다.
- 통합 스크립트는 최초 평가 당시 Git 상태를 검사한다.
- 커밋 이후에는 통합 스크립트를 그대로 재실행하기보다
  보존된 결과와 SHA256 manifest를 우선 검증한다.

## Scope

본 평가는 기존 도구 대비 탐지 성능 우위를
입증하기 위한 벤치마크가 아니다.

자세한 주장 범위 및 한계는 docs/ 문서를 참고한다.
