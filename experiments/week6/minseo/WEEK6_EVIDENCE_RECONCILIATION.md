# Week 6 원본 근거 재검증 및 통합 정정 보고서

작성일: 2026-11-12
작성: Minseo
근거: Week 5 통합 CSV, Euna SCTS 검증 CSV, Jaehee CRG Ablation JSON, E6 파이프라인 기록

## 1. E1~E5 통합 실험

총 15회 유효 실험이며 시나리오별 3회 수행되었다.

| 실험 | Ground Truth | Stage 4 Finding | CRG 결과 | Runtime 결과 |
|---|---|---:|---|---|
| E1 | SAFE_BASELINE | 0 | N/A | 기준선 |
| E2 | TAMPERED_NO_EFFECT | 6 | CRITICAL_INTERFACE_REACHABLE 6/6 | 변화 없음 |
| E3 | TAMPERED_CONTROL_EFFECT | 6 | CRITICAL_INTERFACE_REACHABLE 6/6 | 제어 영향 확인 |
| E4 | RESTORED | 0 | N/A | 기준선과 동등 |
| E5 | TAMPERED_NONCONTROL | 6 | VERIFIED_NOT_REACHABLE 6/6 | 제어 런타임 변화 없음 |

E2와 E3는 구조적으로 핵심 제어 인터페이스에 도달하지만 런타임 영향은 서로 다르다. 따라서 구조적 도달성과 실제 제어 영향은 별도 근거로 해석해야 한다.

## 2. CRG Baseline 및 Ablation

### 2.1 패치 전후 비교

- 패치 전 crg-v2: E2, E3, E5 모두 GRAPH_EVIDENCE_MISSING
- 패치 후 crg-v2-week5:
  - E2/E3: CRITICAL_INTERFACE_REACHABLE 12건
  - E5: VERIFIED_NOT_REACHABLE 6건
- 패치 후 결과 판정: PASS
- 기록된 패치 커밋: c5695cb (`feature/crg_v2-week5`)

패치 전 결과와 패치 후 결과는 서로 다른 버전이므로 동일한 Ablation 결과처럼 합쳐서 해석하지 않는다.

### 2.2 패치 후 구성 요소 제거 실험

| 제거 요소 | 대상 | 결과 |
|---|---|---|
| Consumer Binding | E2/E3 | GRAPH_EVIDENCE_MISSING 12건 |
| SDF Region Binding | E5 | GRAPH_EVIDENCE_MISSING 6건 |
| Scoped Completeness | E5 | GRAPH_EVIDENCE_MISSING 6건 |

해석:
- Consumer Binding은 설정 파일에서 실제 소비자로 이어지는 출처 관계를 판단하는 데 필요하다.
- SDF Region Binding은 IMU 영역과 diff-drive 제어 영역을 구분하는 데 필요하다.
- Scoped Completeness는 Finding별 런타임 증거가 충분할 때에만 VERIFIED_NOT_REACHABLE을 판정하도록 하는 데 필요하다.

### 2.3 패치 전 Legacy 구조 Ablation

| 조건 | Raw Reachable | In-scope Reachable |
|---|---:|---:|
| Full CRG | 6 | 5 |
| Plugin Host 제거 | 5 | 4 |
| Node Attribution 제거 | 1 | 0 |
| Remapping 제거 | 3 | 2 |
| Forward Dependencies Only | 6 | 5 |

주의: 위 결과는 패치 전 고정된 crg-v2의 top-k 경로에 대한 path-censoring 결과다. 패치 후 구성 요소 제거 실험과 구분한다.

## 3. SCTS 검증 결과

### 3.1 실제 9개 SCTS 기록

| 실험 | Run | Coverage | Behavior Trust | Impact Trust | SCTS | 상태 |
|---|---|---|---:|---:|---:|---|
| E2 | run_01 | historical_nav2_partial | 0.0200 | 0.0396 | 0.03176 | complete |
| E2 | run_02 | historical_nav2_partial | 0.0200 | 0.0396 | 0.03176 | complete |
| E2 | run_03 | historical_nav2_partial | 0.0200 | 0.0396 | 0.03176 | complete |
| E3 | run_01 | historical_nav2_partial | 0.0200 | 0.0396 | 0.03176 | complete |
| E3 | run_02 | historical_nav2_partial | 0.0200 | 0.0396 | 0.03176 | complete |
| E3 | run_03 | historical_nav2_partial | 0.0200 | 0.0396 | 0.03176 | complete |
| E5 | run_02 | partial_reconstructed | 0.0200 | 미산출 | 0.0200 | partial |
| E5 | run_04 | scoped_complete_assumed | 0.0200 | 1.0000 | 0.6080 | complete |
| E5 | run_05 | scoped_complete_assumed | 0.0200 | 1.0000 | 0.6080 | complete |

9개 기록 기준 complete 8건, partial 1건이다. 별도 통합 요약의 15회 실험 집계에서는 SCTS complete 8건, partial 1건, NOT_AVAILABLE 6건으로 기록되어 있다.

E5의 0.608은 complete인 run_04와 run_05에 해당한다. run_02는 Impact Trust가 없으므로 0.608로 표기하면 안 된다.

### 3.2 기본 가중치 및 해석

사용 공식:

SCTS = 0.4 × Behavior Trust + 0.6 × Impact Trust

- E2/E3: 0.4×0.02 + 0.6×0.0396 = 0.03176
- E5 complete: 0.4×0.02 + 0.6×1.0 = 0.608
- E5 partial run_02: Impact Trust 미산출, SCTS 0.02, 상태 partial

E2와 E3는 SCTS 점수가 동일하다. 이 점수만으로는 런타임 제어 영향이 있었던 E3와 영향이 확인되지 않은 E2를 구별할 수 없다. SCTS는 CRG 및 런타임 결과를 대체하는 지표가 아니다.

### 3.3 가중치 민감도

원본 `scts_weight_sensitivity.csv`는 E2/E3/E5 각각 Behavior Weight 0.0~1.0을 0.1 간격으로 변경한 결과를 포함한다.

| Behavior:Impact | E2/E3 SCTS | E5 SCTS |
|---|---:|---:|
| 0.0:1.0 | 0.0396 | 1.000 |
| 0.2:0.8 | 0.03568 | 0.804 |
| 0.4:0.6 | 0.03176 | 0.608 |
| 0.6:0.4 | 0.02784 | 0.412 |
| 0.8:0.2 | 0.02392 | 0.216 |
| 1.0:0.0 | 0.02000 | 0.020 |

가중치 민감도 원본의 E5 값은 Behavior Trust 0.02, Impact Trust 1.0을 사용한 complete 기준 결과다. E5 partial run_02와 혼동하지 않는다.

### 3.4 강건성 및 임계값 검증

` scts_robustness_validation.csv`는 Behavior Weight 0.0~1.0의 11개 설정과 임계값 0.1, 0.3, 0.5, 0.7의 조합을 기록한다.

- 기본 가중치 0.4:0.6에서 E2/E3 SCTS는 0.03176, E5는 0.608이다.
- 해당 설정에서 E5는 임계값 0.1, 0.3, 0.5에서는 위험으로 분류되지 않고 0.7에서는 위험으로 분류된다.
- Behavior Weight 1.0, Impact Weight 0.0에서는 세 실험 점수가 모두 0.02가 되어 ranking_stable이 False로 기록된다.
- 원본 검증표에서 대부분의 가중치 설정은 ranking_stable=True로 기록되어 있다.

이 결과는 테스트한 가중치와 임계값 범위 안에서의 민감도 결과다. 0.4:0.6이 수학적으로 최적이라는 증명으로 확대 해석하지 않는다.

## 4. E6 XZ Utils 사례 및 파이프라인 실행

### 4.1 사례 분석 범위

- 사례: XZ Utils Backdoor
- CVE: CVE-2024-3094
- 영향 버전: 5.6.0 및 5.6.1
- 분석 방식: 공개자료 기반 공급망 침해 사례 분석
- 악성 버전 설치 및 백도어 실행: 수행하지 않음

### 4.2 실제 파이프라인 실행 결과

입력은 실제 악성 바이너리가 아니라 공개 사건의 최소 메타데이터다.

| 항목 | 결과 |
|---|---|
| Stage 2 | XZ Utils 5.6.1 메타데이터 |
| PURL | pkg:generic/xz@5.6.1 |
| Stage 3 | PASS, CycloneDX 컴포넌트 1개 |
| Stage 4 | PASS, Finding 0건 |
| NIS-SBOM | 78.9%, OK 15 / MISS 4 / N/A 1 |
| CVE 매칭 | NOT_APPLICABLE |
| Stage 5 | NOT_APPLICABLE |

NIS 78.9%는 최소 메타데이터 입력의 항목 충족률이며 XZ Utils의 보안 수준이나 탐지율이 아니다.

Stage 4 Finding 0건은 악성 코드가 없다는 의미가 아니다. 입력에 실제 악성 소스, 해시 불일치 증거, 실행 파일 및 런타임 표면이 포함되지 않았기 때문이다.

### 4.3 적용 가능 범위와 한계

- SBOM에 구성요소와 버전이 포함되면 영향 버전 후보를 식별할 수 있다.
- 의존성 정보가 있으면 영향 후보의 상위 구성요소를 분석할 수 있다.
- 신뢰할 수 있는 기준 해시가 있으면 파일 무결성을 비교할 수 있다.
- 빌드 과정 악성 삽입 및 OpenSSH 인증 경로의 실제 악성 동작은 현재 ROS 2 제어 경로 CRG만으로 직접 판정할 수 없다.

E6는 공개자료 기반 사례 분석과 최소 메타데이터 파이프라인 처리 검증이다. SWUBOM이 XZ 백도어를 실제 탐지했다는 성능 증거가 아니다.

## 5. GNN PoC 판단

별도 GNN PoC 결과는 탐색적 데이터 전처리 수준으로 한정한다.

- E2/E5 학습 표본에서 양성·음성 클래스 평균 특징 차이가 0으로 확인됐다.
- 학습 가중치가 모두 0이고 테스트 확률이 0.5로 출력됐다.
- E3 테스트 표본은 모두 양성이라 정확도 1.0을 성능 근거로 사용할 수 없다.
- 현재 결과로 GNN의 분류 성능을 주장하지 않는다.

판정: 탐색적 PoC는 유지하되, 성능 주장 및 본 시스템 적용은 NO-GO.

## 6. 검토 및 인계 상태

- E1~E5 통합 결과: 원본 통합표 확인
- CRG 패치 후 Ablation: PASS 기록 확인
- SCTS 원본 9개 기록: 확인
- SCTS 민감도 및 강건성 CSV: 확인
- E6 공개자료 사례 분석: 확인
- E6 최소 메타데이터 Stage 3/4 실행 기록: 확인
- Euna 독립 SCTS 검토: 통합 요약 기준 PENDING
- E2/E3/E5 최종 독립 검토 완료 여부: 완료로 단정하지 않음
- GNN 성능 검증: NO-GO

## 7. 핵심 결론

SWUBOM의 핵심 근거는 단일 점수나 단일 탐지 결과가 아니라 SBOM 구성요소 정보, CRG 구조적 도달성, 런타임 영향, SCTS 신뢰도 평가를 구분해 연결하는 데 있다.

E2와 E3는 동일한 CRG 도달성 및 SCTS 점수를 보이지만 런타임 영향은 다르다. E5는 충분한 범위의 증거가 확보되었을 때 핵심 제어 인터페이스 비도달로 검증되었다. E6는 공개 공급망 침해 사례를 통해 적용 가능성과 현재 분석 범위의 한계를 확인했으며, 실제 백도어 탐지 성공으로 해석하지 않는다.
