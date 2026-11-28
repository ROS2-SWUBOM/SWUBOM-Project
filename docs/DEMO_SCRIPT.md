# 시연 대본 · 체크리스트 (12/4 최종 발표)

대시보드 시연을 한 사람이 그대로 따라 할 수 있게 정리했다. 숫자와 문장은 모두 저장소 안 출처가 있는 값이며, 은아 최종 보고서의 표현 규칙을 따른다.

---

## 0. 준비

### 12/2 (화) 리허설 전
- [ ] 시연용 브랜치(최종 통합 브랜치)를 받는다
- [ ] `bash demo/booth_setup.sh` — 의존성 설치 → 빌드 → 스모크 테스트 (인터넷 필요, 1회)
- [ ] PiCar 파트(민서): `~/picar_ros2_ws` 가 빌드된 노트북에서 `demo/baseline.sh` 까지 실행해 둔다
- [ ] 영상 재생 확인: Chrome 또는 Edge 에서 "영향 경로 분석 → 실제 로봇 동작 → 주행 영상" 펼쳐 재생 (H.264)

### 12/3 (수) 부스 설치
- [ ] 같은 노트북에서 `bash demo/booth_setup.sh` 다시 실행해 "스모크 테스트 전체 통과" 확인
- [ ] 와이파이를 끈 상태에서 `bash demo/start_dashboard.sh` → 아래 시작 주소가 열리는지 확인
- [ ] 브라우저 확대 100%, 전체 화면(F11), 알림 끄기

### 시연 직전 (매 회)
1. `bash demo/start_dashboard.sh` (이미 떠 있으면 생략)
2. 시작 주소 열기: **`http://localhost:4173/?reset&ws=nav2-e3`**
   → 이전 관람객이 바꾼 워크스페이스·언어·테마가 지워지고 "Nav2 · E3 변조 재검증"·한국어·다크로 시작한다
3. PiCar 라이브를 할 차례면 PiCar 워크스페이스를 `demo/restore.sh` → `demo/baseline.sh` 로 정상 상태로 되돌려 둔다

---

## 1. 5분 흐름

| # | 화면 (클릭) | 보여줄 것 | 말할 것 |
|---|---|---|---|
| 1 | **종합 현황** | 요약 배너, 조치 카드 2개, SCTS "미산출" | "Nav2 설정 파일 하나를 바꿨을 때 SWUBOM 이 찾은 결과입니다. 패키지 이름과 버전은 그대로인데, 무결성 검증에서 finding 2건이 나왔습니다." |
| 2 | **SBOM 탐색기** | `nav2_bringup` 행 무결성 **Tampered** | "SBOM 은 이름·버전만 보면 정상이지만, 설치 파일 해시가 baseline 과 달라 변조로 표시됩니다." |
| 3 | **진단 결과** → 구성 건전성 탭 | `hash mismatch`(HIGH), `modified known package`(CRITICAL) | "Stage 4 의 행동 기반 진단입니다." |
| 4 | **영향 경로 분석** | 한계 배너 → 그래프 → 경로 칩 | "Stage 5 CRG v3 가 이 변조 파일에서 핵심 제어 인터페이스 `/cmd_vel` 까지의 경로를 찾았습니다. 경로 6개 모두 **구조적으로 도달 가능**하고, 근거 수준은 **POSSIBLE** 입니다." |
| 5 | 그래프의 **보라색 `?` 엣지 클릭** (`nav2_params.yaml → /velocity_smoother`) | 엣지 근거 서랍: POSSIBLE · STATIC_ONLY · consumer map · UNVERIFIED | "왜 확정이 아닌지 근거를 바로 볼 수 있습니다. 이 관계는 평가자가 제공한 소비 매핑에서 온 것이고, 노드가 이 파일을 직접 읽었다는 관측 근거는 없습니다. 그래서 CRG 는 이 엣지를 CONFIRMED 가 아니라 POSSIBLE 로 남깁니다." |
| 6 | 서랍 닫고 **증거 체인** 버튼 | 엣지별 근거(type · artifact · locator · 검증) | "다른 엣지는 런타임 그래프에서 실제로 관측된 근거(VERIFIED)입니다. 관계마다 출처와 위치가 남아 있어 감사가 가능합니다." |
| 7 | 아래로 → **실제 로봇 동작** + **주행 영상** 펼쳐 재생 | E2 p95 0.260 / E3 0.078, 영상 좌 E1 · 우 E3 | "같은 변조를 Gazebo 에서 실제로 돌린 측정입니다. E3 는 /cmd_vel p95 가 70% 낮아졌습니다. 이건 CRG 출력이 아니라 주행 측정이고, CRG 는 E2·E3 를 둘 다 구조적으로 도달 가능하다고만 판정합니다." |
| 8 | **재검증 지표** | R0~R4, 평가 A·B·C | "기존 평가 Recall 60% 는 그대로입니다. 런타임 그래프와 consumer map 을 모두 보완하면 100% 로 판정이 복원되지만, 알고리즘 성능 향상이 아니라 입력 근거 보완의 결과입니다." |
| 9 | **어시스턴트** | LLM 설명 카드 | "재희 파트의 LLM 설명입니다. 모델이 생성한 문장이라고 표시하고, 근거 연결은 후처리로 검증합니다. 6개 run 중 5개가 검증을 통과했습니다." |
| 10 | (PiCar 라이브 — 민서) | 아래 2장 | |

3분 버전: 1 → 4 → 5 → 7 → 8.

---

## 2. PiCar 라이브 (민서, 약 2분)

이 VM 에서 11/28 에 끝까지 실행해 확인했다 (진단 1 → 3건, SCTS 0.71 → 0.47).

```bash
bash demo/tamper.sh     # picar_b_bridge 파일 내용만 변경 (이름·버전 그대로)
bash demo/analyze.sh    # 분석 → 대시보드 picar 워크스페이스 갱신 (수 초)
```
1. 대시보드 상단 워크스페이스 선택 → **PiCar-B Attack Demo** → 새로고침
2. 종합 현황: 진단 3건(Critical 1), SCTS 하락, 조치 카드 `picar_b_bridge … · modified known package / hash mismatch`
3. 끝나면 `bash demo/restore.sh` (재빌드) → 다음 회차 전에 `bash demo/baseline.sh`

- PiCar 의 영향 경로 화면은 **예시 그래프**("예시" 표시)다. PiCar 분석 결과는 CRG v2 형식이라 근거 상태가 없다. → PiCar 에서는 영향 경로 화면으로 가지 말고, CRG v3 는 1장 4~6번으로 보여준다.
- `analyze.sh` 는 다른 워크스페이스 목록을 바꾸지 않는다 (11/28 수정).

---

## 3. 말하지 않을 것 (표현 규칙)

| 하지 말 것 | 대신 |
|---|---|
| "검증된 경로", "공격이 성공한다" | "구조적으로 도달 가능한 경로, 근거 수준 POSSIBLE" |
| "Recall 이 60% → 100% 로 향상됐다" | "기존 60% 는 유지, 입력 근거를 보완하면 판정이 복원된다" |
| "CRG 가 E2 와 E3 를 구분했다" | "동작 차이는 Gazebo 측정, CRG 는 둘 다 구조적 도달 가능" |
| "consumer map 을 자동으로 찾는다" | "consumer map 은 평가자가 제공한 입력" |
| "SCTS 가 낮다/높다" (이 워크스페이스) | "SCTS 는 아직 산출 전" (민서 회신 후 반영) |
| PyYAML 그래프·어시스턴트 대본을 실측처럼 설명 | 기본 Nav2 워크스페이스의 그 화면은 "예시"라고 먼저 말한다 |

---

## 4. 예상 질문

| 질문 | 답 (출처) |
|---|---|
| 왜 전부 POSSIBLE 인가? | 설정 파일 → 노드 관계가 평가자 제공 consumer map 에서 왔고, 파일 직접 읽기 관측 근거가 없기 때문. process binding 을 넣으면 일부 package-node 관계는 CONFIRMED 로 올라간다 (은아 보고서 §8, §11.1) |
| hash_mismatch 는 HIGH 인데 왜 위험 등급 critical? | 심각도는 Stage 4 finding 값, 위험 등급은 Stage 5 가 도달 대상(critical interface)까지 반영한 값. 카드에 둘 다 표시 |
| 100% 면 다 맞힌 것 아닌가? | 재검증은 양성 GT 만 포함하고, finding·run 이 독립 변조 유형이 아니다 (은아 보고서 §14-6, 7) |
| 다른 SBOM 도구는? | 같은 워크스페이스에서 Syft·Trivy 는 ROS 패키지로 식별 0/40. Syft 는 빌드 산출물에서 5개를 pip 패키지로만 잡음 (`experiments/tool_comparison/`) |
| 기존 결과가 바뀌지 않았나? | 기존 42 finding 의 상태·점수·경로 42/42 보존 (`experiments/week8/euna/docs/crg_v3_final_evaluation_report.md` §7) |
| 근거는 믿을 수 있나? | evidence locator·원본 해시 6324/6324, 그래프-경로 일관성 312/312 (은아 보고서 §11) |
| LLM 이 틀리면? | 모델 문장은 라벨로 구분하고 근거 연결을 후처리 검증. 6개 중 1개 run 은 검증 실패로 기록 |

---

## 5. 장애 대응

| 증상 | 조치 |
|---|---|
| 화면이 다른 워크스페이스·영어·라이트로 열림 | 시작 주소 `/?reset&ws=nav2-e3` 다시 열기 |
| PDF 생성 시 "미리 만든 PDF를 제공했습니다" | 정상 (실시간 API 없이 미리 만든 PDF 제공) |
| 영상이 재생되지 않음 | Chrome/Edge 로 열기. 안 되면 `dashboard/public/media/E1_vs_E3_side_by_side.mp4` 를 파일로 직접 재생 |
| `start_dashboard.sh` 가 포트 사용 중 | `PORT=4180 bash demo/start_dashboard.sh` |
| PiCar 분석 실패 | 1장 흐름만으로 진행 (CRG v3 는 1장에 모두 있음) |
