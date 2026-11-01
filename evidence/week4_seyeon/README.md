# 세연 Week 4 작업 인계 — 2026-11-01

작업 브랜치: `feature/week4-reconcile`, 검토 입력 커밋: `fe73104`.

| 담당 작업 | 상태 | 산출물 |
| --- | --- | --- |
| 동결 기준선 무결성·범위·예외 확인 | 완료 | [verification.json](verification.json) |
| 세연 행 + 최종 승인 행 | 사용자 요청에 따라 대리 기록 완료 | [기준선 승인표](../week3/baseline_design.md), [승인 기록](approval_record.json) |
| 봉인 공식 apt 런타임 수치 정리 | 완료 | [발표용 수치·문구](runtime_slides.md) |
| v2 수치·용어 사실 확인 | 제공된 수치 및 저장소 근거 대조 완료 | [발표 사실 확인표](presentation_fact_check.md) |
| 민서 슬라이드 파일 전체 리뷰 | 초안 파일 미제공으로 대기 | 사실 확인표를 초안에 적용 |
| Gazebo 화면 캡처 | 보완 완료: 실제 화면 2장 + 약 35초 영상 | [시연 결과·촬영 절차](gazebo_demo.md) |

## 승인 대상

기준선 ID `nav2-humble-apt-20261016-core-v1`의 원본 스냅샷은
`acd130ade9760da986d05d186a1a8d849dc54810`이다. 그 커밋의 manifest 58개 항목이
모두 일치하며, 현재 보존된 run09 캡처 227개 파일도 봉인 검증을 통과했다.
현재 브랜치의 Week 4 설정을 동결 설정으로 오인하지 않도록 승인 대상을 커밋에 고정했다.

재희의 기존 승인과 이번 사용자의 세연 역할 수행·서명 요청을 함께 기록했다.
대리 기입을 사람의 직접 검토나 암호학적 서명으로 표현하지 않는다.
기존 `week3_baseline_audit/baseline_status.json` 등은 당시 기록을 보존하며,
현재 승인 상태는 이 디렉터리의 `approval_record.json`을 따른다.

## 재검증

저장소 루트에서 실행한다. 시뮬레이터를 띄우거나 데이터를 재수집하지 않는다.
이번 작업에서 아래 검증 스크립트가 통과했고, 공식 캡처 증거 테스트는 **4 passed**였다.
Gazebo 보완 후에는 시연 무결성·변조 거부 테스트 2개를 더해 **6 passed**를 확인했다.

```bash
python3 -B scripts/verify_seyeon_week4.py
python3 -B -m pytest -q -p no:cacheprovider tests/unit/test_official_nav2_evidence.py tests/unit/test_gazebo_demo_evidence.py
```

검증 JSON을 다시 저장할 때는 봉인 디렉터리 밖을 사용한다.

```bash
python3 -B scripts/verify_seyeon_week4.py --output output/seyeon_week4_recheck.json
```

v2 근거는 `14dba00548111fa770c957863cb3e015a453f389`의 Git 객체를 직접 읽는다.
이 커밋은 재대조 브랜치에 병합되지 않았으며, 현재 작업 폴더의
`evidence/week3/graph_final_v2.json` / `stage5_final_v2.json`은 그 수정 전 파일이다.
보고서 검토에는 위 커밋의 확정 해시를 사용했다. v2 개발·재생성 전에는 별도 통합이 필요하다.

## 민서에게 전달할 내용

1. 공식 apt 런타임 슬라이드는 `runtime_slides.md`의 표와 문구를 사용한다.
2. v2는 finding 6(범위 내 5 + RViz 1), 경로 10(범위 내 9 + RViz 1),
   SCTS 0.698, 관측 일치율 1.00 [0.566, 1.00], n=5로 표기한다.
3. `bt_navigator`의 `modeling_gap`을 안전성 검증이나 오제거 0건의 일반적 보장으로 해석하지 않는다.
4. 실제 발표 초안 파일이 들어오면 사실 확인표를 적용한다. 현재는 초안 전체를 리뷰한 상태가 아니다.
5. Gazebo 실제 주행 화면 2장과 약 35초 영상을 확보했다. `gazebo_demo.md`의 캡션을 사용하고,
   이번 시연의 실시간 카운터와 기존 봉인 수치는 구분한다.

한이음 제출에는 동결된 3주차 값만 사용하고 v2 결과는 발표의 “투고 이후 보완”에 사용한다.
