# 기존 SBOM 도구 비교 — ROS 2 패키지 인식

대시보드 SCTS 화면 "기존 SBOM 도구와 비교"의 출처다. (이전 측정의 원본 파일이 저장소에 없어 2026-11-28 에 같은 도구 버전으로 다시 실행했다.)

## 방법

| 항목 | 값 |
|---|---|
| 입력 | Nav2 Humble 워크스페이스 `~/ros2_ws` 전체 (`src/`, `build/`, `install/`) — 두 도구에 같은 경로 |
| 도구 | Syft 1.42.4 (`syft dir:<ws> -o cyclonedx-json`), Trivy 0.69.3 (`trivy fs --format cyclonedx`) |
| 정답 집합 | SWUBOM 이 같은 워크스페이스에서 찾은 ROS 패키지 40개 (`dashboard/public/data/ws/nav2/sbom.json`, ecosystem=ros) |
| 지표 | `ros_identified`: ROS 패키지로 식별(purl 생태계가 ROS 계열) · `name_match`: 생태계와 무관하게 같은 이름의 컴포넌트가 있음 |

재현: `bash experiments/tool_comparison/scripts/run_comparison.sh [워크스페이스]`

## 결과 (`results/summary.json`)

| 도구 | 컴포넌트 수 | ROS 패키지로 식별 | 같은 이름만 일치 |
|---|---:|---:|---:|
| Syft 1.42.4 | 24 | **0/40 (0%)** | 5/40 (12.5%) — 모두 `pkg:pypi` |
| Trivy 0.69.3 | 0 | **0/40 (0%)** | 0/40 |
| SWUBOM | 40 | 40/40 | 40/40 |

- Syft 가 이름으로 찾은 5개(`dwb_msgs`, `nav2_common`, `nav2_msgs`, `nav2_simple_commander`, `nav_2d_msgs`)는 colcon 빌드가 만든 `egg-info` 를 읽은 것이고, **pip(PyPI) 패키지로 분류**됐다. `src/` 만 넣으면 0개(GitHub Actions 4개만 검출)다.
- 나머지 Syft 컴포넌트는 `.github/workflows` 의 GitHub Actions 와 파일 항목이다.

## 한계

- 정답 집합이 SWUBOM 자신의 결과다. 다른 도구의 "인식 실패"를 보여주는 비교이지, SWUBOM 의 정확도 검증이 아니다 (정확도는 `experiments/week8/euna/external_comparison/` 의 APT·dpkg·ROS CLI 비교 참고).
- 이름 정규화(소문자, `-`/`_`)만 했다. 버전·purl 일치는 보지 않았다.
- 워크스페이스 1개(Nav2) 결과다.
