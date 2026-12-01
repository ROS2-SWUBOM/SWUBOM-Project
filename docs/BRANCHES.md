# 브랜치 정리 (2026-11-28)

원격 브랜치 32개를 조사해 **최종 결과를 `release/final` 하나로 모으고 main 에 반영했다** (11/28).

## 0. 실행 결과 (11/28)

| 단계 | 결과 |
|---|---|
| 보존 태그 | 정리 대상 29개 브랜치의 마지막 커밋에 `archive/<브랜치명>` 태그를 만들어 push (29/29, 커밋 일치 확인) |
| main 반영 | `main` 을 `release/final`(`7483b35`)로 fast-forward — 강제 push 아님, 기존 main 이력 그대로 포함 |
| 원격 삭제 | main 에 완전히 포함되고 태그가 있는 29개만 삭제 |
| 남은 원격 브랜치 | `main`, `release/final`(발표 후 삭제 가능), 결정 대기 3개(`feature/pending-scts-hop-decay`, `feature/pending-crg-remap-fallback`, `feature/stage5-schema-draft`) |
| 이름 변경 (12/1) | 결정 대기 3개를 내용이 드러나는 `feature/` 이름으로 변경. 커밋은 그대로이고, 변경 전 상태는 `archive/<옛 이름>` 태그로 보존 (아래 표) |

**브랜치 이름 변경 (12/1)**

| 옛 이름 | 새 이름 | 커밋 | 보존 태그 |
|---|---|---|---|
| `feature/scts-v2.1-hop-decay` | `feature/pending-scts-hop-decay` | `c7e0a33` | `archive/feature/scts-v2.1-hop-decay` |
| `feature/week4-nav2-v2` | `feature/pending-crg-remap-fallback` | `14dba00` | `archive/feature/week4-nav2-v2` |
| `euna` | `feature/stage5-schema-draft` | `c124a8f` | `archive/euna` |

로컬에 옛 이름 브랜치가 있으면: `git fetch --prune` 후 `git branch -m <옛 이름> <새 이름>` → `git branch -u origin/<새 이름>`.

**복구 방법** — 지운 브랜치가 다시 필요하면 태그에서 그대로 되살린다:

```bash
git fetch origin --tags
git push origin refs/tags/archive/<브랜치명>:refs/heads/<브랜치명>
```

각자 로컬에서는 `git fetch --prune` 후 `git switch main && git pull` 로 맞추면 된다.

## 1. 현재 상태

- `main` (5/26) 은 초기 구조만 있다. 대시보드·CRG v3·8주차 결과가 없다. 이후 작업은 전부 기능 브랜치에 쌓였다.
- 대부분의 브랜치는 한 줄기로 이어져 있다. 최신 끝(head)은 세 갈래였다:
  - `feature/week8-dashboard-crg-v3` (세연: 대시보드·재검증·문서)
  - `feature/e2-e3-runtime-revalidation` (은아: CRG v3 최종 평가·E2/E3 재검증·외부 도구 검증 — `CRG-v3`, `feature/crg-v3-evaluation`, `week7-jaehee`, `feature/week7-minseo` 포함)
  - `feature/week7-minseo-final-upload` (민서: 8주차 실험·보고서)
- `origin` 과 `upstream` 리모트가 같은 저장소를 가리킨다(목록이 두 번 보이는 이유). 로컬 설정 문제라 저장소에는 영향 없음.

## 2. 통합 브랜치 `release/final`

`feature/week8-dashboard-crg-v3` 에 아래를 병합했다. **충돌 0건.**

| 병합 | 내용 |
|---|---|
| `feature/e2-e3-runtime-revalidation` | 은아 최종 (CRG v3 코드·평가·재검증·외부 도구 검증) |
| `feature/week7-minseo-final-upload` | 민서 최종 (E5·E7·LLM·진행 보고서) |
| `main` | PR #9~#11 병합 커밋 3개 (내용은 이미 포함) |

검증: Python 테스트 230개 통과(unit 172 · 그 외 58), 대시보드 빌드·스모크 테스트 통과, CRG v3 변환기 `--check` 통과.
병합 중 고친 것: 저장소를 다른 경로에 받으면 근거 파일의 절대경로가 화면에 남던 문제(`_strip_root`).

→ **이 브랜치 하나에 지금까지의 모든 최신 작업이 들어 있다.** 부스 노트북은 이 브랜치를 받으면 된다.

## 3. 어디에도 들어가지 않은 커밋 3개 (결정 필요)

다른 브랜치에 같은 변경이 없는 커밋이다. 자동으로 넣지 않았다.

| 브랜치 | 커밋 | 내용 | 판단 |
|---|---|---|---|
| `feature/pending-scts-hop-decay` (옛 `feature/scts-v2.1-hop-decay`) | `c7e0a33` (11/23) | SCTS v2.1 의존성 hop 감쇠 수정 (`models/impact.py`, 테스트 1개) | **민서 확인 필요.** SCTS v2.1 을 최종에 쓰면 넣어야 할 가능성이 큼. 넣으면 SCTS 값이 바뀔 수 있음 |
| `feature/pending-crg-remap-fallback` (옛 `feature/week4-nav2-v2`) | `14dba00` (10/27) | remap 된 인터페이스 키워드 fallback 억제 (`impact/vd_graph.py`) + week3 증거 재생성 | **은아 확인 필요.** CRG 경로 결과에 영향 가능 — 최종 평가(42/42 보존)는 이 수정 없이 수행됨. 넣지 않는 것을 권장 |
| `feature/stage5-schema-draft` (옛 `euna`) | `c124a8f` (7/2) | Stage 5 초기 스키마·입력 계약 | 같은 파일이 이후 크게 발전해 최종에 있음 → **대체됨**, 넣지 않음 |

## 4. 정리 계획 (11/28 실행 — 0장 참고)

1. 위 3번 결정 반영 → `release/final` → **main 으로 PR** (웹에서 생성: `https://github.com/ROS2-SWUBOM/SWUBOM-Project/compare/main...release/final`)
2. PR 병합 후, 병합된 브랜치는 지우기 전에 **태그로 보존**: `archive/<브랜치명>` (언제든 복구 가능)
3. 유지: `main`, `release/final`(발표 후 삭제 가능)
4. 정리 대상: 아래 표에서 "최종에 포함" 인 브랜치 — 태그 생성 후 원격 삭제

| 구분 | 브랜치 |
|---|---|
| 최종에 포함 (head) | `feature/week8-dashboard-crg-v3`, `feature/e2-e3-runtime-revalidation`, `feature/week7-minseo-final-upload` |
| 최종에 포함 (위 브랜치의 조상) | `CRG-v3`, `feature/crg-v3-evaluation`, `feature/external-tool-evaluation`, `week7-jaehee`, `feature/week7-minseo`, `feature/week8-seyeon-revalidation`, `feature/week6-seyeon-final`, `feature/week6-minseo-integration`, `feature/euna-scts`, `feature/crg_v2-week5`, `feature/week4-reconcile`, `feature/week3-baseline-approval`, `feature/week3-reconcile`, `feature/crg-semantics-week2`, `feature/week2-reconcile`, `feature/dashboard-v2`, `feature/dashboard`, `backend`, `0713_LimitAdjustment`, `feature/cpp-interface`, `cve-matching`, `wogml`, `banda59`, `fix/rosdep-resolver`, `sbom/setup`, `Stage2-v.1` |
| 결정 후 처리 | `feature/pending-scts-hop-decay`, `feature/pending-crg-remap-fallback`, `feature/stage5-schema-draft` (3번) |

브랜치별 상세(마지막 커밋, main 대비 앞/뒤, 포함 여부)는 `git for-each-ref` 로 다시 만들 수 있다:

```bash
for b in $(git branch -r | grep '^  origin/' | grep -v HEAD); do
  printf "%-45s %s %s\n" "$b" "$(git log -1 --format=%ad --date=short $b)" \
    "$(git merge-base --is-ancestor $b origin/release/final && echo 포함 || echo 미포함)"
done
```
