# 민서 발표 초안 적용용 사실 확인표

검토일: 2026-11-01. 저장소의 확정 근거와 사용자가 제시한 발표 수치를 대조했다.
발표 슬라이드 초안 파일은 이 작업 폴더에 없어 전체 초안 리뷰는 아직 수행하지 않았다.

## 수치·용어

| 항목 | 발표에 쓸 값·표현 | 근거 |
| --- | --- | --- |
| v2 그래프 | 노드 249개, 엣지 1,075개, keyword 엣지 0개 | `14dba00`의 `graph_final_v2.json` |
| v2 도달 finding | 6건 = 시나리오 범위 내 5건 + RViz 범위 밖 1건 | `14dba00`의 `stage5_final_v2.json` |
| 최종 보고 경로 | 10개 = 범위 내 9개 + RViz 1개 | 같은 Stage 5의 best/alternative paths |
| 판정 가능한 인터페이스 관계 | n=5, CONFIRMED 5, RViz 1개는 분모 제외 | `week4_reconcile/nav2_v2_*.reclassified.json` |
| 시나리오 내 관측 일치율 | 1.00, 95% Wilson 구간 [0.566, 1.00] | 같은 재대조 JSON의 summary.계 |
| SCTS | 0.698 (원값 0.69814) | `week4_reconcile/scts_v1_v2.json` |
| D8 제거 31건 | 복귀 4 + 설정 의존 1 + 노드 없음 19 + critical 사용 없음 6 + 모델링 공백 1 | `week4_reconcile/d8_removed_audit.json` |
| bt_navigator | `modeling_gap — BT/action-chain 미모델링` | 같은 audit의 최종 class 및 config/week4_audit_decisions.json |
| bt_navigator Stage 5 상태 | 현 모델에서 `verified_not_reachable` 유지 | `14dba00` Stage 5; 실제 시스템 안전 보장을 뜻하지 않음 |

도달 finding은 취약점 확정 건수가 아니다. “정확도 100%” 대신
“해당 시나리오에서 판정 가능했던 5개 관계 모두 관측과 일치”라고 말한다.
idle/navigation은 같은 관계의 반복 관측이므로 n=10으로 합산하지 않는다.

## 버전과 데이터 범위

- v2 원본 해시: `graph_final_v2.json`
  `8c7edc76a5d98069a8e9265e616b8d03b40b8c0eac8153eba266ddaf75965878`;
  `stage5_final_v2.json`
  `9a565ad8271c546214db3e2c35e0eb0bcc9e3edbdeaf9e30a534675a95e2fcd3`.
- 이 원본은 `14dba00548111fa770c957863cb3e015a453f389`에서 읽어 검증했다.
  `fe73104`의 보고서는 그 결과를 반영하지만 수정 커밋 자체는 병합되지 않았다.
  현재 작업 폴더에 남아 있는 수정 전 v2 JSON을 발표 그림 입력으로 사용하지 않는다.
- v2 재대조의 런타임 SHA는 idle `16d9a55b…`, navigating `3fdde44c…`로,
  기존 Week 3 재대조의 캡처 계열을 사용한다. 공식 apt run09의 traffic 관측과 구분한다.
  공식 apt 실험에서 v2의 5개 관계를 새로 독립 검증했다고 표현하지 않는다.
- 한이음 문서에는 동결된 3주차 값, 발표의 “투고 이후 보완”에는 v2 값을 사용한다.
  최종 논문은 최초 투고본 그대로 제출됐다는 전제를 유지한다.

## 질문 대응 문구

**논문과 발표 숫자가 왜 다른가?**

“논문 제출 이후 이름 기반 추론과 런타임 노드 귀속·리매핑 처리를 보완했습니다.
논문 결과와 이후 보완 결과의 버전을 구분해 발표하며, 새로운 수치를 논문 원래 결과로 제시하지 않습니다.”

**finding이 5에서 6으로 늘었는데 SCTS는 왜 같은가?**

“velocity_smoother의 제어 인터페이스 경로가 복구되어 후보가 하나 늘었습니다.
현재 집계에서 최대 impact 0.2531과 behavior trust 0.625가 유지되어,
impact trust 0.7469 및 가중합 SCTS 0.69814도 같습니다.”

**bt_navigator는 안전하다는 뜻인가?**

“아닙니다. 현재 그래프가 BT/action 연쇄를 모델링하지 못하는 공백입니다.
현 모델 판정은 유지하면서 이 제한을 명시했습니다. 직접 경로를 복귀시키면 노드 소유 귀속 오류가 생깁니다.”

**D8 오제거 0건이면 누락이 없나?**

“이번 31건 분류에서 최종 오제거 의심 항목이 0건이라는 뜻입니다.
모델링 공백 1건과 설정 의존 1건이 별도로 남아 있어 완전성이나 실제 시스템의 무누락을 보장하지 않습니다.”

**실물 로봇에서도 검증했나?**

“TurtleBot3 + Nav2 Gazebo 시나리오와 공식 apt 배포본을 대조했습니다.
실물 로봇 실험은 수행하지 않았으며 한계·향후 과제로 명시합니다.”
