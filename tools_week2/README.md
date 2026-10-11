# 2주차 대조·analysis_mode 통합

민서 설치 묶음의 대조 도구와 테스트를 재희 CRG 최종 커밋 `3c7b34c` 위에 통합했다. 원본 VM 프로젝트는 읽기 전용 입력으로 사용하고, 실행 결과는 이 작업트리의 `evidence/week2_reconcile/`에 저장한다.

## 실행

실제 작업트리: `/home/swubom/week2_commit`, 브랜치: `feature/week2-reconcile`.

```bash
cd /home/swubom/week2_commit
set -o pipefail
bash tools_week2/week2_run.sh 2>&1 | tee /home/swubom/week2_log.txt
bash tools_week2/week2_finish.sh --push 2>&1 | tee /home/swubom/week2_finish_log.txt
```

첫 실행은 새 결과 경로를 요구한다. 재실행에는 `--output`으로 별도 작업트리 내의 새 경로를 지정한다. 기존 로그와 PiCar 인계 묶음은 별도로 보존한 뒤 새 전달 경로를 사용한다.

## 설치 묶음에 적용한 조정

- 제공된 tar.gz와 install_week2.sh의 base64 payload가 동일함을 확인했다.
- 원본 프로젝트에 설치하지 않고 새 작업트리에 파일을 추가했다.
- 가이드의 week2_finish.sh가 묶음에 없어 동일 역할의 finisher를 추가했다.
- PiCar 입력을 실제 원본 경로 `output/picar-b/`로 수정했다.
- 파이프라인에서 테스트·대조 실패를 전파하도록 종료 코드를 검사한다.
- ROS의 동명 scripts 패키지와 충돌하지 않도록 로컬 scripts 패키지를 명시했다.

## 대조 규칙

`scripts/reconcile_runtime.py`는 제공된 판정 규칙을 유지하고 패키지 범위 버그를 수정한 v1.2다. mapping → 시나리오 범위 → 기동 여부 → 방향별 endpoint 순으로 판정하고, strict에는 exact/remapping/namespace_allowed를, lenient에는 basename_fallback도 포함한다. 미관측은 UNKNOWN이며, mapping 미해결·범위 밖·미기동은 일치율 분모에서 제외한다.

패키지 단위 정적 엣지는 해당 패키지의 런타임 후보 노드에서 같은 방향 endpoint를 확인한다. 패키지 없는 정적 노드는 mapping의 전체 이름 또는 유일한 basename으로 매칭하고 name-only 근거를 기록한다. 리매핑은 노드와 방향별로 적용한다. RUNTIME_ONLY는 정적 인터페이스 그래프가 다룬 패키지와 그 밖의 패키지를 분리해 집계한다.

RUNTIME_ONLY의 패키지 범위에는 전체 CRG에 선언된 패키지를 사용한다. 기존 도구는 인터페이스 엣지가 있는 패키지만 사용해 Nav2 endpoint 85개를 범위 밖으로 분류했다. 수정 결과는 범위 내 111개·범위 밖 18개이며 확인 일치율은 그대로다.

## 테스트 범위

단위·대조·통합 테스트는 155개가 통과했다. 전체 pytest 범위에서는 기준 CRG 커밋부터 S8 관련 평가 3건이 실패한다(기준본 114 passed/3 failed, 통합본 168 passed/3 failed). S8 golden은 D8에서 제거한 공유 의존성 형제 전파를 여전히 도달로 기대한다. 기존 기대값은 이번 작업에서 변경하지 않았고, 실패 ID와 메시지가 기준본과 같은지 검사한다. 기록은 결과 폴더의 test_audit.json과 pytest XML에 남긴다.

제공된 PiCar 원자료 사본과 JUnit XML의 traceback은 끝 공백을 포함해 원본 바이트를 보존한다. 이 두 자료 경로는 whitespace 검사에서 제외하고 코드·문서와 나머지 생성 결과를 검사한다.

## analysis_mode 통합

Stage 5 CLI가 coverage와 입력 해시를 이용해 아래 네 라벨을 기록한다. 이전 라벨은 `analysis_mode_legacy`에, 판정 근거는 `analysis_mode_evidence`에 보존한다.

| 라벨 | 분류 |
| --- | --- |
| static_metadata_only | 메타데이터 기반 정적 분석 |
| static_source_enriched | 소스 인터페이스 근거를 포함한 정적 분석 |
| runtime_observed_only | 정적 인터페이스 근거 없이 런타임 관측 사용 |
| hybrid_static_runtime | 정적·런타임 인터페이스 근거와 입력 해시 연결 |

ImpactReport 모델은 기존 세 라벨과 새 네 라벨을 모두 읽고 직렬화한다. 기존 API의 라벨과 분석 점수 계산은 유지한다.

## 결과와 인계

- Nav2: 수정 전·후 × idle·navigating, JSON·Markdown 네 벌.
- PiCar: VM 원본 정적 인터페이스 그래프 × A·B, JSON·Markdown 두 벌.
- 원본 검사: Nav2 6개 입력 사본과 PiCar 런타임 A·B 사본의 바이트 단위 일치 확인.
- 재희 전달: `/home/swubom/handoff_to_jaehee_picar.tar.gz`, Stage 2·4·기존 Stage 5·런타임 A·B·설정·원본 node info·해시 목록 포함.
- 민서 전달: `/home/swubom/week2_log.txt`, `/home/swubom/week2_finish_log.txt`.
- SCTS 준비: `/home/swubom/crg_week2`에 재희 커밋의 detached 작업트리 준비. 재측정 담당은 재희.

## 측정 조건

Nav2 정적 그래프는 팀에서 복원한 15/40 빌드 조건이며, 런타임은 38/40 설치·extended20 부분 캡처다. 결과표는 교차 조건의 시나리오 내 관측 일치율이다. 수정 전·후 그래프의 endpoint 집합은 같으므로 대조 결과도 같고, D8 수정의 효과는 별도 도달 경로 분석에 나타난다. 사람의 매핑 승인과 기준선 서명은 대기 상태다.

현재 VM Nav2 Stage 2·4 해시는 재희 frozen 실험의 입력 해시와 다르므로 SCTS 재측정에서는 frozen 입력을 확인해야 한다. 팀 공지의 수정 전 SCTS는 0.602 / behavior_trust 0.320 / impact_trust 0.789이며 수정 후 칸은 재희 측정으로 채운다.
