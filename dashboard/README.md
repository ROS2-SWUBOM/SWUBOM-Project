# SWUBOM 대시보드

파이프라인 산출물(SBOM · finding · Stage 5 CRG · SCTS)을 워크스페이스별로 보여주는 웹 대시보드.
React 19 + TypeScript + Vite, 백엔드 없이 **정적 JSON** 으로 동작한다 (부스 시연은 오프라인).

## 실행

Node.js 20 이상.

```bash
npm ci                      # 의존성 설치 (최초 1회, 인터넷 필요)
npm run dev                 # 개발 서버 http://localhost:5173
npm run build               # 타입 검사 + 프로덕션 빌드 → dist/
npm run preview             # dist/ 미리보기 http://localhost:4173 (오프라인 가능)
npm run test:smoke          # 빌드 후 스모크 테스트 (Playwright Chromium 필요: npx playwright install chromium)
npm run lint                # oxlint
```

시연용 스크립트 (저장소 루트에서): `bash demo/booth_setup.sh` (설치·빌드·스모크 1회) → `bash demo/start_dashboard.sh` (실행). 시연 흐름은 [`docs/DEMO_SCRIPT.md`](../docs/DEMO_SCRIPT.md).

### 시연용 주소 파라미터

| 주소 | 동작 |
|---|---|
| `/?reset` | 저장된 워크스페이스·언어·테마 선택을 지우고 기본값(Nav2 · 한국어 · 다크)으로 |
| `/?reset&ws=nav2-e3` | 초기화 후 "Nav2 · E3 변조 재검증" 워크스페이스로 |
| `?lang=ko\|en`, `?theme=dark\|light` | 언어·테마 지정 |

적용 후 주소창에서 파라미터는 지워진다 (`src/utils/demoParams.ts`).

## 화면

| 경로 | 화면 | 데이터 |
|---|---|---|
| `/` | 종합 현황 — 요약, 조치 카드, SCTS, KPI, 진단 추이 | `summary.json`, `impact.json` |
| `/sbom` | SBOM 탐색기 — 생태계·무결성 분포, NIS-SBOM 기본항목, 패키지 표 | `sbom.json`, `nis.json`, `sbom.cdx.json` |
| `/findings` | 진단 결과 — 심각도, 트리아지, CVE·구성 건전성 | `findings.json` |
| `/impact` | 영향 경로 분석 — 도달성 그래프, 경로, 증거 체인, (CRG v3) 엣지 근거·동작·재검증 지표 | `impact.json` |
| `/scts` | SCTS 평가 | `summary.json` |
| `/reports` | 리포트 미리보기·PDF·SBOM 내보내기 | `summary.json`, `reports.json` |
| `/assistant` | 어시스턴트 (예시 대본) / CRG v3 워크스페이스는 LLM 설명 카드 | `impact.json` |
| `/settings` | 워크스페이스 전환·테마 (그 외 컨트롤은 파이프라인 미연결) | `workspaces.json` |

## 데이터

```
public/data/
├── workspaces.json            # 워크스페이스 목록 (상단 선택기)
└── ws/<id>/
    ├── summary.json  findings.json  impact.json  sbom.json
    ├── nis.json  reports.json  sbom.cdx.json   # 있는 워크스페이스만
public/reports/<id>/*.pdf      # 미리 만든 PDF
public/media/                  # 주행 영상 (CRG v3 동작 패널)
```

모든 형식은 [`src/api/types.ts`](src/api/types.ts) 가 계약이다. 화면은 값을 다시 계산하지 않고 그대로 표시한다.

| 생성 | 명령 (저장소 루트) |
|---|---|
| 파이프라인 결과 → 워크스페이스 | `python3 scripts/export_dashboard.py --ws <id>` (해당 워크스페이스 행만 갱신) |
| CRG v3 재검증 → `nav2-e3` | `python3 scripts/export_crg_v3_dashboard.py [--scts-json <파일>] [--check]` |
| 민서 SCTS 회신 형식 | [`docs/week8_seyeon_prep/scts_input_template.json`](../docs/week8_seyeon_prep/scts_input_template.json) (`2factor` 또는 `v2.1`) |

### `impact.json` 의 `kind`

- `crg_v3` — CRG v3 출력 변환 (`nav2-e3`). 엣지마다 `verification`(CONFIRMED/POSSIBLE/UNRESOLVED) · `observation` · `evidence[]`.
- 없음(`demo`) — 손으로 만든 예시 그래프(PyYAML CVE-2020-14343). 화면에 "예시" 안내와 배지가 붙고, 위쪽 숫자는 실제 스캔 값만 쓴다.

### SCTS 가 없는 워크스페이스

`summary.trust.status = "pending"` 이면 모든 화면에서 "미산출"로 표시하고 자리 채움 숫자(0)를 쓰지 않는다.

## 표현 규칙

CRG v3 화면 문구는 은아 최종 보고서 기준을 따른다: 경로는 "구조적 도달 · POSSIBLE"(검증된 경로라고 쓰지 않음), Recall 60% 유지(알고리즘 향상 아님), CRG 는 E2/E3 를 구분하지 않음, consumer map 은 평가자 제공 입력. 결정 기록: [`docs/week8_seyeon_prep/DASHBOARD_CRG_V3_PLAN.md`](../docs/week8_seyeon_prep/DASHBOARD_CRG_V3_PLAN.md).

## 테스트

`tests/smoke.mjs` — 8개 라우트 렌더·콘솔 에러 0, 핵심 인터랙션, 반응형 넘침, CRG v3 워크스페이스(값·문구·엣지 근거·영상·SCTS 미산출), 시연 초기화 URL.
`tests/capture_ws.mjs <폴더> [ws,...]` — 워크스페이스 × 화면 스크린샷 (회귀 비교).
`tests/render_svg.mjs <svg> <png> [scale]` — 파이프라인 그림 렌더.
