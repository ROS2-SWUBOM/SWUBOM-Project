# Security Analysis Report

**Generated**: 2026-08-31T17:07:13.605350  
**Target**: unknown vunknown (ros)

---

## SCTS (Supply Chain Transparency Score)

| Item | Score | Assessment |
|------|-------|---|
| Final SCTS | 0.60 | Warning |
| Behavior Trust (Stage 4) | 0.32 | Threat Severity |
| Impact Trust (Stage 5) | 0.79 | Robot Control Impact |

---

## Finding Summary

**Total 4 findings detected**

- Critical: 0
- High: 1
- Medium: 3
- Low: 0

### Critical Interface Reachability

- Critical interface reachable: 1
- Verified not reachable: 0
- Evidence missing: 0

---

## Detailed Findings


### High (1)

#### plugin_library_mismatch

**Package**: dwb_plugins  
**Confidence**: 85.0%  
**Impact Status**: critical_interface_reachable  
**Risk Band**: medium

**Affected Files**:
  - /home/swubom/ros2_ws/src/navigation2/nav2_dwb_controller/dwb_plugins/plugins.xml


### Medium (3)

#### unverified_known_package

**Package**: nav2_core  
**Confidence**: 75.0%  
**Impact Status**: critical_interface_reachable  
**Risk Band**: low

#### unverified_known_package

**Package**: nav2_dwb_controller  
**Confidence**: 75.0%  
**Impact Status**: critical_interface_reachable  
**Risk Band**: low

#### unverified_known_package

**Package**: navigation2  
**Confidence**: 75.0%  
**Impact Status**: critical_interface_reachable  
**Risk Band**: low


---

## Recommendations

1. HIGH: 1개의 높은 위협이 탐지되었습니다. 영향 경로를 검토하고 dependency 업데이트를 고려하세요.

2. Stage 5 분석 범위: 정적 분석 기반 경로 탐색. Runtime 환경에서의 실제 거동은 별도 검증 필요합니다.


---

## Analysis Limitations

- 인터페이스 연결 100%이 이름 기반 추론(keyword)입니다. 명시적 runtime graph 수집으로 신뢰도를 높이세요.
- 3개 finding은 패키지 수준으로만 연결되어 구체적인 파일/함수 매핑이 없습니다.


---

## Analysis Metadata

| Item | Value |
|------|-------|
| Packages Analyzed | 40 |
| Explicit Interface Edges | 0 |
| Inferred Interface Edges | 18 |

