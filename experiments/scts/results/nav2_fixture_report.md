# Security Analysis Report

**Generated**: 2026-08-31T17:07:18.728627  
**Target**: unknown vunknown (ros)

---

## SCTS (Supply Chain Transparency Score)

| Item | Score | Assessment |
|------|-------|---|
| Final SCTS | 0.73 | Warning |
| Behavior Trust (Stage 4) | 0.32 | Threat Severity |
| Impact Trust (Stage 5) | 1.00 | Robot Control Impact |

---

## Finding Summary

**Total 4 findings detected**

- Critical: 0
- High: 1
- Medium: 3
- Low: 0

### Critical Interface Reachability

- Critical interface reachable: 0
- Verified not reachable: 0
- Evidence missing: 4

---

## Detailed Findings


### High (1)

#### plugin_library_mismatch

**Package**: dwb_plugins  
**Confidence**: 85.0%  
**Impact Status**: package_not_in_graph  
**Risk Band**: none

**Affected Files**:
  - /home/swubom/ros2_ws/src/navigation2/nav2_dwb_controller/dwb_plugins/plugins.xml


### Medium (3)

#### unverified_known_package

**Package**: nav2_core  
**Confidence**: 75.0%  
**Impact Status**: package_not_in_graph  
**Risk Band**: none

#### unverified_known_package

**Package**: nav2_dwb_controller  
**Confidence**: 75.0%  
**Impact Status**: package_not_in_graph  
**Risk Band**: none

#### unverified_known_package

**Package**: navigation2  
**Confidence**: 75.0%  
**Impact Status**: package_not_in_graph  
**Risk Band**: none


---

## Recommendations

1. 분석 범위 내에서 critical interface에 도달하는 위협이 없습니다. 정기적인 보안 스캔을 계속 실시하세요.

2. Stage 5 분석 범위: 정적 분석 기반 경로 탐색. Runtime 환경에서의 실제 거동은 별도 검증 필요합니다.


---

## Analysis Limitations

- 인터페이스 연결 100%이 이름 기반 추론(keyword)입니다. 명시적 runtime graph 수집으로 신뢰도를 높이세요.
- 정적 분석 모드: publisher/subscriber 정보는 launch 파일 + 소스 코드 분석 기반입니다. Runtime 모드 재분석 권장.


---

## Analysis Metadata

| Item | Value |
|------|-------|
| Packages Analyzed | 44 |
| Explicit Interface Edges | 0 |
| Inferred Interface Edges | 97 |

