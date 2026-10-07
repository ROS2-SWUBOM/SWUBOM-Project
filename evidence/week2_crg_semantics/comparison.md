# CRG 의미론 수정 전후 비교

## 실행 기준

- 기준 커밋: `b7c7788a787210fb2fd9a1c9276c1580b96d304c`
- Stage 2 SHA-256: `4bd5bd552c5a6649ceac819fa6a60bb39db8a505632f35915e75f0069635ccd6`
- Stage 4 SHA-256: `f5d4317eb7aa66e90fbecf854e1415f6183e3e145ea5720ad03aba5a9589069a`
- 수정 전 critical config SHA-256: `da73a5af7e78ec8d5eb312a97aa66d81004bc6e0c2f3d2c49e052a5e426df039`
- 수정 후 critical config SHA-256: `e42f99ef373adb59cd7d12cb27df10d5ed54df78a2386b8f903ef001a1b484ca`

## 결과

| 항목 | 수정 전 | 수정 후 |
| --- | ---: | ---: |
| 노드 수 | 229 | 229 |
| 엣지 수 | 1047 | 1047 |
| 전체 finding | 40 | 40 |
| critical interface 도달 finding | 40 | 9 |
| 보고된 경로 | 120 | 10 |
| `package_depends_on` 포함 경로 | 111 | 0 |
| 금지된 `node_subscribes_topic` 포함 경로 | 0 | 0 |

## 의미론 변경

### D8 — 의존성 방향

- `package_depends_on`: 그래프 증거로 유지하지만 영향 경로 탐색에서는 제외
- `dependency_used_by`: 의존성에서 소비자 방향의 영향 경로로 유지
- 공통 의존성을 통한 형제 패키지 전파를 차단

### D2 — 인터페이스 방향

- `node_subscribes_topic`: 관측 증거로 유지하지만 영향 경로 탐색에서는 제외
- `topic_subscribed_by_node`: topic에서 subscriber 노드로 전달되는 방향을 추가
- `actuator_nodes`: 사람이 승인한 하드웨어 출력 종단
- `/picar_b_bridge`를 actuator 종단으로 등록

## 검증

- 전체 단위 테스트: `100 passed`
- D8 공통 의존성 회귀 테스트 통과
- 일반 subscriber 비도달 테스트 통과
- 승인 actuator 종단 도달 테스트 통과
- publisher → topic → subscriber 영향 방향 테스트 통과

## 산출물 해시

### 수정 전

- `graph_prefix.json`: `4c3baaf07d4363ab49d0254bd90353772bb6b9a3ef0472da1b361d20878949e0`
- `stage5_prefix.json`: `0e3db31402601888a08082ac6ca5e09592e7d5234529adc286ff6a48d606b988`

### 수정 후

- `graph_postfix.json`: `db2f4509d15b3ba0d54519d91f49eb14c8abdeaf77eef01eed728e063ad957cd`
- `stage5_postfix.json`: `1a4f8af9a417c51692e3285a4537b44e9d2b4dc3b3042bcf174d5f3837725821`

## 남은 검증

실제 PiCar 3건 회귀 검증에는 다음 원본 artifact가 추가로 필요하다.

- PiCar `stage4_findings.json`
- `picar_runtime_graph_idle.json`
- `picar_runtime_graph_cmd_vel_estop.json`
- 기존 PiCar Stage 5 결과 또는 `scts_scores.json`

현재 저장소의 대시보드 finding은 표시용 데이터이므로 Stage 4 원본으로 사용하지 않았다.
