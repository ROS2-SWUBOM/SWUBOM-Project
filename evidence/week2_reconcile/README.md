# 2주차 대조·analysis_mode 통합 결과 · 2026-10-11

작업 브랜치는 `feature/week2-reconcile`, 기준 커밋은 재희 CRG 수정본 `3c7b34c`다. VM의 기존 캡처와 PiCar 원본으로 오프라인 대조를 수행했다. 기존 프로젝트 코드·output·Nav2 원자료 865개 파일의 해시를 확인했다.

## 대조 결과

| 대상 | 정적 인터페이스 관계 | 판정 가능 | 확인(strict/lenient) | 일치율(strict/lenient) | mapping 미해결 | 미관측 | RUNTIME_ONLY | 정적 범위 밖 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Nav2 prefix · idle | 10 | 4 | 2/2 | 50%/50% | 6 | 2 | 111 | 18 |
| Nav2 prefix · navigating | 10 | 4 | 2/2 | 50%/50% | 6 | 2 | 111 | 18 |
| Nav2 postfix · idle | 10 | 4 | 2/2 | 50%/50% | 6 | 2 | 111 | 18 |
| Nav2 postfix · navigating | 10 | 4 | 2/2 | 50%/50% | 6 | 2 | 111 | 18 |
| PiCar A · idle | 4 | 3 | 3/3 | 100%/100% | 0 | 0 | 0 | 0 |
| PiCar B · cmd_vel_estop | 4 | 3 | 3/3 | 100%/100% | 0 | 0 | 0 | 0 |

Nav2의 frozen CRG에는 대조 대상 keyword 인터페이스 관계 10개가 있다. controller_server의 `/cmd_vel`은 `/cmd_vel_nav` 리매핑으로, velocity_smoother의 `/cmd_vel`은 exact로 확인됐다. 여섯 관계는 mapping 미해결, 두 관계는 부분 캡처 미관측이다. 이 표의 측정 범위는 CRG의 10개 관계이며, 별도 전체 정적 인터페이스 98개 artifact의 대조와 구분한다.

수정 전·후 전체 CRG 엣지는 각각 1,047개이며 `(src, dst, kind)` 집합 차이는 0개다. 두 그래프의 관계별 판정도 행 순서를 제외하면 같다. D8 변경의 효과는 도달 경로 탐색에 나타나므로 endpoint 대조표가 같은 것은 예상 결과다.

PiCar는 VM `output/picar-b/static_interface_graph.json`의 소스 추출 관계 네 개를 기준으로 했다. bridge의 두 구독과 상태 발행, 총 세 관계가 A/B에서 모두 확인됐고 localizer의 한 관계는 시나리오 범위 밖이다. Stage 2·4만 사용했던 1주차의 정적 인터페이스 0개 기준과는 입력이 다르다.

측정 조건은 Nav2 정적 15/40 복원 조건, 런타임 38/40 설치·extended20 부분 캡처다. 부분 캡처의 미관측은 UNKNOWN으로 기록했다. 사람의 매핑 승인은 대기 상태다.

## 도구 수정

- 설치 묶음에 없는 week2_finish.sh를 보완하고 별도 작업트리에서 실행.
- PiCar 입력 경로를 실제 `output/picar-b/`로 연결.
- 수정 전·후 결과 비교에서 JSON 행 순서를 정규화.
- RUNTIME_ONLY 분류에 전체 CRG의 40개 패키지 사용. 기존의 잘못된 범위 밖 Nav2 endpoint 85개를 범위 내로 이동(26/103 → 111/18).
- Stage 5 CLI에 analysis_mode 네 분류 통합. 이전 라벨은 `analysis_mode_legacy`, 근거는 `analysis_mode_evidence`에 기록.
- ImpactReport 모델의 새 라벨 읽기·직렬화 호환과 기존 라벨 호환 검사.

## 검증

단위·대조·통합 테스트 155개 통과. 전체 범위에서는 기준본 114 passed/3 failed, 통합본 168 passed/3 failed로 실패 ID·메시지가 동일하다. 세 실패는 S8 golden이 D8로 차단된 공유 의존성 형제 전파를 도달로 기대하는 데서 발생한다. 이번 통합에서는 golden을 수정하지 않았으며 test_audit.json과 pytest XML에 별도로 기록했다.

## 인계

- 민서: `/home/swubom/week2_log.txt`, `/home/swubom/week2_finish_log.txt`.
- 재희: `/home/swubom/handoff_to_jaehee_picar.tar.gz`(검증된 원본 28개 + SHA256SUMS.txt).
- PiCar 묶음 SHA-256: `d0e0c15dab5e4601c20ab53b6fda51957510ad7beffbc3e017fa3331999aa88c`.
- 재희 SCTS 작업트리: `/home/swubom/crg_week2`.

PiCar 묶음에는 1주차 Stage 4 세 finding, Stage 2·기존 Stage 5·런타임 A/B·node mapping·설정·원본 node info가 포함된다. 원본과 압축 내부 파일의 해시를 대조했다. 수정 후 SCTS는 재희 재측정 단계로 남겨두었다. 현재 VM Nav2 Stage 2·4 해시가 frozen 입력과 달라 원래 입력을 확인한 뒤 계산해야 한다.

예비 실행에서 발생한 순서 비교 오류와 수정 전 패키지 분류 결과는 `/home/swubom/week2_log_attempt01.txt`, `/home/swubom/week2_log_attempt02.txt` 및 대응 결과 폴더에 보존했다. 최종 대조표는 이 폴더의 JSON·Markdown과 week2_log.txt다.
