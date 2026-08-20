# SWUBOM 대시보드 리디자인 계획 v2 — "Hero + Drill-down"

> 작성일: 2026-08-19 · 대상: `dashboard/` (React 19 + Vite, `src/pages/*`, `src/styles/swubom.css`)
> 피드백 출처: 디자인 리뷰 3건 + 계정 UI 제거 요청
> **상태: 2026-08-19 구현 완료** (P0~P5, DEV_LOG 2026-08-19 참조). Drawer는 body 포털로 구현, Impact 경로 선택은 칩 + Drawer.

## 0. 피드백 → 진단 → 원칙

| 피드백 | 현재 상태 진단 (코드 기준) | 설계 원칙 |
|---|---|---|
| 페이지마다 정보가 너무 많다 (흐름은 OK) | Overview 9블록 + Telemetry·Ticker 2중 스트립. SCTS 페이지는 점수·미터·눈금·주석·가중치 표를 카드 2개에 전부 노출. Findings 카드에 배지 3~4개+메타 4개. SBOM은 테이블 + NIS 20항목 표 동시 노출 | **1 페이지 = 1 질문 = 1 주인공 그래픽.** 화면 첫 폴드에 블록 3개 이하, 표는 기본 1개 이하 |
| 핵심은 그래픽으로, 나머지는 클릭 시 | 보조 정보가 전부 인라인. 기존 `Slideover`(패키지 상세)만 드릴다운 존재 | **3층 정보 구조**: L0 한눈(히어로) → L1 클릭(Drawer) → L2 전용 페이지 |
| SCTS가 뭐가 다른지 어필, 기존과 비교 막대 등 | SCTS 페이지에 "자체 지표" 메시지·비교 그래픽 없음. 근거 데이터는 `SWUBOM_차별성_근거.md` §0.1·§1.2에 실측값 존재 | **SCTS 페이지를 "비교 페이지"로 재정의.** 히어로 = 점수, 2번째 = 기존 도구 vs SWUBOM 막대 비교 + 역량 매트릭스 |
| 로그인/계정 기능 제거 | `Sidebar.tsx` side-user(seyeon·Administrator), `Topbar.tsx` SY 아바타, CSS `.side-user`/`.avatar` | 삭제. 사이드바 하단은 SCTS 점수 + 스캔 메타만 |
| 부각될 부분 돋보이게, 그래프 크게 | Gauge 126px, Donut 210px, LineChart 200px, 그래프 viewBox 880×470 (span-8) | 히어로 그래픽 2배 스케일, 히어로 숫자 72~88px |

---

## 1. 전역 시각 시스템 변경 (swubom.css)

기존 미션컨트롤 스킨(쿨톤·플랫·2px 헤어라인·HUD 브래킷·모노 계기 숫자)은 유지. 아래만 추가/변경.

### 1.1 타이포 스케일 (강조 위계 강화)

| 역할 | 현재 | 변경 | 비고 |
|---|---|---|---|
| 히어로 숫자 (`.hero-num`) | — | **84px** mono 800, `letter-spacing:-.05em` | 페이지당 1개 |
| 히어로 보조 숫자 (`.hero-sub b`) | — | 32px mono 800 | 히어로 내 2~3개 |
| KPI 숫자 (`.kpi-val`) | 42px | **34px** | 히어로 아래로 내려가며 보조 역할 |
| 카드 제목 h2 | 14.5px | 15px | 유지 수준 |
| 페이지 h1 | 24px | 26px | |
| 힌트/마이크로라벨 | 10~11px | 11.5px, 카드당 1개 이하 | 남발 금지 |

### 1.2 레이아웃 토큰
- `.hero` : `grid-column: span 12; min-height: 380px; padding: 28px 32px; display:grid; grid-template-columns: 7fr 5fr; gap: 32px` (모바일 1열)
- `.hero` 는 `card`와 같은 보더·브래킷이되 **배경을 `--surface-2`로 한 단계 올려** 주인공임을 표시 (섀도 없음)
- 차트 기본 크기: Gauge 126→**220**, Donut 210→**260**, LineChart 높이 200→**280** (선 두께 2→2.5, 마지막 점 강조), Impact 그래프 viewBox 880×470→**1200×560** + span-12
- 드릴다운 affordance: 클릭 가능한 블록에 `.tap` (hover 시 보더 `--accent`, 우상단 `▸ 자세히` 11.5px). `cursor:pointer`

### 1.3 신규 공용 컴포넌트 (`src/components/`)

| 컴포넌트 | 역할 | 비고 |
|---|---|---|
| `Drawer.tsx` | 우측 슬라이드 패널 (범용). `title`, `children`, `onClose`, Esc/백드롭 닫기, focus trap | 기존 `Slideover.tsx`를 범용화하고 Slideover는 Drawer 위에 얹는 래퍼로 축소 |
| `Disclosure.tsx` | 인라인 접기/펼치기 ("계산 근거 보기 ▾") | `<details>` 기반, 애니메이션 180ms, reduced-motion 존중 |
| `HeroStat.tsx` | 히어로 숫자 + 라벨 + 델타 | `.hero-num` 래핑 |
| `charts/CompareBars.tsx` | 그룹 가로 막대 (기존 도구 vs SWUBOM) | SCTS 비교용. 값 0~100%, 도구별 색: 타 도구 `--ink-3`(회색), SWUBOM `--accent` |
| `charts/CapabilityMatrix.tsx` | ✓/✗ 매트릭스 | 행=역량, 열=Syft/Trivy/Grype/SWUBOM |
| `charts/StackedBar.tsx` | 단일 수평 스택바 (생태계·무결성) | 기존 `.eco-bar` 확장, 높이 56px, 내부 카운트 라벨 |

---

## 2. 계정 UI 제거 (P0, 즉시)

| 파일 | 작업 |
|---|---|
| `src/components/layout/Sidebar.tsx` | `side-user` div 삭제, `IconChevronDown` import 정리. `side-foot`에 SCTS 점수 유지 + 아래에 `SCAN #52 · 2026-07-11` 한 줄 추가 |
| `src/components/layout/Topbar.tsx` | `<button className="avatar">SY</button>` 삭제 |
| `src/styles/swubom.css` | `.side-user*` 5개 규칙 삭제. `.avatar` 는 Assistant의 `bot-ava`와 무관하므로 삭제 가능(grep 확인 완료) |
| 메모리 `feedback_swubom_design.md` | "하단에 SCTS 점수 + 계정(seyeon·Administrator)" 문구 수정 |
| `tests/smoke.mjs` | 아바타 참조 없음 — 변경 불필요 |

---

## 3. 페이지별 설계

범례: **[HERO]** 주인공 그래픽 · **[L1]** 클릭 시 Drawer · **[MOVE→X]** 다른 페이지로 이동 · **[DEL]** 삭제

### 3.1 Overview (OV·01) — 질문: "지금 뭘 해야 하나, 얼마나 안전한가"

```
┌──────────────────────────────────────────────────────────────┐
│ OV·01  공급망 개요                     [7d|30d|90d]           │
├─────────────────────────────────┬────────────────────────────┤
│ [HERO-L] ACTION REQUIRED        │ [HERO-R] SCTS              │
│  ▌PyYAML 5.3.1→5.4   0.71→0.79  │    ◠ Gauge 220px            │
│  ▌Reachable CVE 재검증 …        │    0.71  (84px)  ▲0.06      │
│  ▌Unsigned 14개 서명 …          │    Behavior ■■■░░ 0.28       │
│  각 행: 제목 + 효과 숫자 + [조치]│    Impact   ■■■■■ 1.00       │
│  클릭 → [L1] 상세(CVE·경로·파일)│    SWUBOM 자체 지표 ▸ SCTS  │
├───────┬───────┬───────┬─────────┴────────────────────────────┤
│ 패키지│구성요소│ 진단  │ Critical 12                          │  KPI 4 (34px, 델타 1줄)
├───────┴───────┴───────┴──────────────────────────────────────┤
│ Findings over time (span-12, 높이 280, 2시리즈)               │
└──────────────────────────────────────────────────────────────┘
```

| 요소 | 처리 |
|---|---|
| Action Center 3행 | **[HERO-L]** — 행당 제목 + 효과(`SCTS 0.71→0.79` 32px 모노) + 버튼만. 설명문(`ac*D`)은 **[L1]** Drawer로 |
| Trust strip(게이지 126 + 미터 + 격리 문구 + 수식) | **[HERO-R]** 게이지 220 + 숫자 84px + Behavior/Impact 2바. 수식·격리 문구 → **[L1]** "SCTS 계산 보기" Drawer (또는 SCTS 페이지 링크) |
| KPI 4 | 유지, 히어로 아래로. 스파크라인 유지, 서브텍스트 1줄 |
| `Ticker` | **[DEL]** — `Telemetry` 스트립과 중복. 내용은 이미 Topbar 알림 벨(`buildTicks`)에 있음 |
| 심각도 도넛 + Top affected | **[MOVE→Findings]** 히어로로 |
| 생태계 바 + 런타임 표면 | **[MOVE→SBOM]** 히어로로 |
| 도달성 3카드 | **[MOVE→Impact]** 히어로 상단 지표로 |
| Findings over time | 유지, span-12로 확장, 높이 280 |

결과: 블록 9 → **3** (히어로·KPI·트렌드).

### 3.2 SCTS 평가 (SC·05) — 질문: "SCTS는 뭐고, 왜 우리만 있나" ★ 피드백 최우선

```
┌──────────────────────────────────────────────────────────────┐
│ SC·05  SCTS 평가   [SWUBOM ORIGINAL 배지]                     │
├──────────────────────────────────┬───────────────────────────┤
│ [HERO-L]  0.71  (84px)  ◠Gauge   │ [HERO-R] 한 문장 정의      │
│   Behavior 0.28 ×0.4             │ "SWUBOM이 자체 설계한 ROS 2│
│   Impact   1.00 ×0.6             │  특화 신뢰 점수. 기존 SBOM │
│   (2개 큰 가로바, 32px 숫자)      │  도구(Syft·Trivy·Grype)엔 │
│   ▾ 계산 근거 보기 (Disclosure)   │  대응 지표가 없음"          │
│     → 가중치 표 7행 펼침          │  + 3개 차별 포인트 불릿     │
├──────────────────────────────────┴───────────────────────────┤
│ [비교] 기존 도구 vs SWUBOM — 같은 축 실측 (CompareBars)       │
│  Nav2 패키지 식별       Syft ▏0/40   SWUBOM ████████ 40/40    │
│  생태계 식별 정확도     Syft ▏0%     SWUBOM ████████ 100%     │
│  NTIA supplier 필드     Syft ▏0%     SWUBOM ████████ 100%     │
│  의존성 관계 기록       Syft ▏0      SWUBOM ████████ 100%     │
│  rosdep 해석            Syft  —      SWUBOM ████████ 648/648  │
│  각주: SWUBOM 약점(version 37.5%·timestamp 누락) ▸ 보기        │
├───────────────────────────────┬──────────────────────────────┤
│ [매트릭스] 역량 ✓/✗           │ [추세] SCTS·Behavior·Impact   │
│  행: 컴포넌트식별/CVE매칭/     │  LineChart 높이 240           │
│  실행표면/도달성/행동증거/     │                               │
│  신뢰점수  × Syft/Trivy/Grype/│                               │
│  SWUBOM                       │                               │
└───────────────────────────────┴──────────────────────────────┘
```

| 요소 | 처리 |
|---|---|
| 현재 Behavior/Impact 카드 2개(각각 점수·미터·눈금·주석·표) | 병합 → **[HERO-L]** 2개 큰 바 + 숫자. 가중치 표 7행은 `Disclosure` 뒤로. 눈금행(`scale-row`)·주석 → 툴팁 |
| "자체 지표" 메시지 | **신규 [HERO-R]** — 한 문장 + 3불릿(① 실행표면 증거 ② 도달성 검증 기반 Impact ③ 행동 일치 기반 Behavior). 페이지 헤드에 `SWUBOM ORIGINAL` 배지(플랫, 액센트 보더) |
| 비교 막대 | **신규** `CompareBars` span-12. 데이터: 신규 `public/data/compare.json` (출처 `SWUBOM_차별성_근거.md` §0.1·§1.2, 실험 `experiments/tool_comparison/`). 타 도구 회색, SWUBOM 블루. 클릭 → **[L1]** 근거 문장·원본 파일명 |
| 역량 매트릭스 | **신규** `CapabilityMatrix` span-6 |
| 추세 | 유지, span-6으로 축소(높이 240) |
| 정직성 | SWUBOM 약점(NTIA version 37.5%, timestamp 누락)은 각주로 표기 — 논문 근거문서 방침과 일치 |
| ⚠ 확인 | 근거문서 §2는 SCTS를 6개 서브스코어(provenance 0.25…)로 기술, 대시보드는 논문의 2축(Behavior 0.4/Impact 0.6). **대시보드는 2축 유지**하되 Disclosure 안에 "서브스코어 ↔ 2축 매핑" 주석 1줄 추가 여부 팀 확인 필요 |

`compare.json` 스키마(초안):
```json
{
  "source": "experiments/tool_comparison · 2026-07-30",
  "metrics": [
    { "key": "ident", "label": {"ko":"Nav2 패키지 식별","en":"Nav2 packages identified"}, "unit": "count", "max": 40,
      "tools": { "syft": 0, "trivy": 0, "swubom": 40 } },
    { "key": "ecoAcc", "label": {"ko":"생태계 식별 정확도","en":"Ecosystem accuracy"}, "unit": "%",
      "tools": { "syft": 0, "swubom": 100 } },
    { "key": "supplier", "label": {"ko":"NTIA supplier 필드","en":"NTIA supplier"}, "unit": "%", "tools": { "syft": 0, "swubom": 100 } },
    { "key": "deps", "label": {"ko":"의존성 관계 기록","en":"Dependency relations"}, "unit": "%", "tools": { "syft": 0, "swubom": 100 } },
    { "key": "rosdep", "label": {"ko":"rosdep 해석 완전성","en":"rosdep resolution"}, "unit": "%", "tools": { "syft": null, "swubom": 100 } }
  ],
  "capabilities": [
    { "key": "comp", "label": {"ko":"ROS 컴포넌트 식별","en":"ROS component identification"}, "syft": false, "trivy": false, "grype": false, "swubom": true },
    { "key": "cve", "label": {"ko":"CVE 매칭","en":"CVE matching"}, "syft": false, "trivy": true, "grype": true, "swubom": true },
    { "key": "surface", "label": {"ko":"실행 표면(launch·plugin·.so)","en":"Runtime surface"}, "syft": false, "trivy": false, "grype": false, "swubom": true },
    { "key": "reach", "label": {"ko":"도달성 검증","en":"Reachability verification"}, "syft": false, "trivy": false, "grype": false, "swubom": true },
    { "key": "behavior", "label": {"ko":"행동 기반 증거","en":"Behavior evidence"}, "syft": false, "trivy": false, "grype": false, "swubom": true },
    { "key": "score", "label": {"ko":"신뢰 점수(SCTS)","en":"Trust score (SCTS)"}, "syft": false, "trivy": false, "grype": false, "swubom": true }
  ],
  "weaknesses": [ {"ko":"NTIA version 필드 37.5% (Syft 100%)","en":"NTIA version field 37.5%"}, {"ko":"문서 timestamp 누락","en":"Missing document timestamp"} ]
}
```

### 3.3 Findings (FD·03) — 질문: "얼마나 심각한 게 몇 개고, 뭐부터 보나"

```
┌──────────────────────────────────────────────────────────────┐
│ [HERO-L] 심각도 가로 막대 4개 (두 톤: CVE | Behavior)          │ [HERO-R] 트리아지 도넛 260
│   CRITICAL ████████████ 12                                   │   Reachable 3 / Not reachable 9 / Needs ev 5
│   HIGH     ███████ 7 …                                       │   + Top affected 5행 (MOVE from OV)
├──────────────────────────────────────────────────────────────┤
│ [탭] CVE 18 | Behavior 11        [필터: 심각도 칩]             │
│ ▌CRIT  CVE  PyYAML unsafe load   nav2_bt_navigator  Reachable │ ← 1행 리스트 (stripe·배지1·제목·pkg·상태)
│ ▌HIGH  BEH  undeclared /cmd_vel publisher …                   │   클릭 → [L1] Drawer: 설명·CVSS·fix·파일·신뢰도
└──────────────────────────────────────────────────────────────┘
```

| 요소 | 처리 |
|---|---|
| `FindingCard`(설명문·메타 4개·CVSS·신뢰도 바) | 1행 `FindingRow`로 축소, 상세는 **[L1]** Drawer |
| 우측 요약 카드(심각도 바 + 트리아지) | **[HERO]**로 승격·확대 |
| "우선순위" 안내 카드(그라디언트) | **[DEL]** → 히어로 도넛 아래 링크 1줄 "영향 그래프에서 보기 →" |
| `hybrid-hint` 문장 | 탭 옆 툴팁(i) 로 |

### 3.4 SBOM (SB·02) — 질문: "무엇으로 구성돼 있고 신뢰할 수 있나"

```
┌──────────────────────────────────────────────────────────────┐
│ [HERO] 구성 스택바 56px  ROS 100 | apt 129 | pip 8 | unk 3    │
│        무결성 스택바 56px Verified 120 | Unsigned 14 | None 8  │
│        런타임 표면 5숫자(32px): exe 13 · .so 2678 · launch 26 · plugin 18 · msg 27   (MOVE from OV)
│        NIS-SBOM 적합성 타일: 20/20 충족 ▸ 클릭 → [L1] 20항목 표 │
├──────────────────────────────────────────────────────────────┤
│ 칩(생태계 4 + 라이선스 ▾더보기)  검색  142/142  페이지          │
│ 테이블 (유지, 기본 25행)  행 클릭 → Slideover(기존)             │
└──────────────────────────────────────────────────────────────┘
```

| 요소 | 처리 |
|---|---|
| `NisCompliance` 20행 표 | 한 타일(큰 숫자 `20/20` + 상태 배지 3개)로 축소, 표는 **[L1]** |
| 라이선스 칩 4 + 카피레프트 | "라이선스 ▾" 드롭다운 하나로 접기 |
| 테이블 | 유지 (L2 상세가 본래 역할) |

### 3.5 Impact (IM·04) — 질문: "취약점이 제어 인터페이스까지 닿나"

```
┌──────────────────────────────────────────────────────────────┐
│ [상단 지표 한 줄] 도달 3 · 미도달 9 · 증거부족 5  | 노드 128 · 엣지 212 · 커버리지 97.7%   (MOVE from OV)
├──────────────────────────────────────────────────────────────┤
│ [HERO] 그래프 span-12, viewBox 1200×560, 노드 칩 34px 높이      │
│        상단 경로 칩 행: [P-1 Reachable .92] [P-2 …] [P-3 …]      │
│        칩 클릭 → 경로 하이라이트 · "증거 체인 ▸" → [L1] 4단계  │
└──────────────────────────────────────────────────────────────┘
```

| 요소 | 처리 |
|---|---|
| `stat-strip` 4셀 | 한 줄 인라인 지표로 축소 + 도달성 3수치 합류 |
| 우측 경로 카드(span-4) + 단계 상세 | 경로는 그래프 상단 칩, 단계 상세는 **[L1]** |
| 그래프 | span-8→**span-12**, 높이 확대 |

### 3.6 Reports (RP·06) / Settings (ST·08) / Assistant — 경미

- Reports: 옵션 폼(span-4) → 상단 한 줄 셀렉트 3개 + "포함 항목 ▾", 보고서 미리보기 span-12로 확대
- Settings: 변경 없음 (계정 관련 항목 없음)
- Assistant: 변경 없음

---

## 4. 정보 밀도 규칙 (구현 체크리스트)

1. 페이지 첫 폴드(1280×800 기준)에 보이는 블록 ≤ 3
2. 페이지당 `.hero` 1개, `.hero-num` 1개
3. 카드 1개당 숫자 그룹 ≤ 2, 마이크로라벨 ≤ 1
4. 기본 노출 표 ≤ 1 (나머지는 Drawer/Disclosure)
5. 설명 문장(`*Note`, `*Hint`, `hybridHint`)은 툴팁 또는 Drawer — 본문 노출 금지
6. 클릭 가능한 블록은 반드시 `.tap` 시각 표시 + 키보드 Enter 동작 + `aria-expanded`
7. 한 페이지에 Telemetry 류 스트립 1개 (Ticker 삭제)

---

## 5. 구현 단계

| 단계 | 범위 | 파일 | 산출 |
|---|---|---|---|
| **P0** 계정 제거 | §2 | Sidebar, Topbar, swubom.css, 메모리 | 커밋 1 |
| **P1** 기반 | Drawer·Disclosure·HeroStat·CompareBars·CapabilityMatrix·StackedBar, `.hero` 토큰, 차트 크기 prop | `src/components/*`, `swubom.css` | 커밋 2 |
| **P2** SCTS 페이지 ★ | §3.2 + `compare.json` + `types.ts`/`client.ts`/`dict.ts` 키 추가(`scOrig*`, `cmp*`) | `pages/Scts.tsx`, `public/data/compare.json`, `scripts/`(export 어댑터에 compare 생성 추가) | 커밋 3 |
| **P3** Overview 다이어트 | §3.1 | `pages/Overview.tsx` | 커밋 4 |
| **P4** Findings·SBOM·Impact | §3.3~3.5 | 각 페이지 + `NisCompliance` 타일화 | 커밋 5~7 |
| **P5** Reports 정리·스모크 테스트·스크린샷 | §3.6, `tests/smoke.mjs` 셀렉터 갱신 | | 커밋 8 |

검증: `npm run build` + `npm run test:smoke` + 다크/라이트 스크린샷 8페이지(Playwright 이미 devDependency).

---

## 6. 이 계획에서 결정이 필요한 항목

1. 비교 대상 도구 표기: Syft·Trivy·Grype 실명 표기 vs "범용 SBOM 도구 A/B/C" — **실명 추천**(근거문서가 이미 실명·버전 명시)
2. SCTS 2축(대시보드·논문) vs 6서브스코어(근거문서 §2) — 대시보드는 2축 유지 추천, 근거문서 §2 문구 갱신 여부는 별도
3. Overview 트렌드 차트 유지 여부 — 유지 추천 (시간축 그래픽이 페이지에 하나는 있어야 "변화"가 읽힘)
