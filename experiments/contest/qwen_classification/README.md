# 재현 절차

| | |
| --- | --- |
| 측정 대상 | `ros2_sbom/resolver/unknown_dependency_classifier.py::classify_dependency` — **무수정** |
| 변경한 것 | 주입하는 `client` 만 교체 (`None` ↔ `OllamaJsonClient`) |
| 실행 위치 | 프로젝트 루트 `~/ros2_sbom_project` |
| 결과 | [`runs/FINAL_TABLES_rule_vs_v3.md`](runs/FINAL_TABLES_rule_vs_v3.md) (2열) · [`runs/FINAL_TABLES.md`](runs/FINAL_TABLES.md) (4열) · 한계 [`LIMITATIONS.md`](LIMITATIONS.md) |

> **이 모듈은 파이프라인에 연결돼 있지 않다.** `origin` 원격 23개 브랜치 전수에서 `import` 하는 코드가 0건이다 (`inputs/code_provenance.json`). 이 실험은 **플랫폼 동작이 아니라 모듈 단독 실행**을 측정한 것이다.

| arm | `client` | 동작 |
| --- | --- | --- |
| 규칙만 | `None` | 규칙만. 신뢰도 < 0.75 는 `rule_low_confidence` 로 남긴다 |
| 규칙+Qwen | `OllamaJsonClient` | 신뢰도 < 0.75 일 때만 Qwen 에 위임 |

---

## 0. 환경

| 항목 | 값 |
| --- | --- |
| 장비 | Ubuntu 22.04 VM · CPU 4코어 · 12.6 GiB · GPU 없음 |
| 필수 | **Ollama 0.30.0 이상** — 시스템 0.24.0 은 `412 requires a newer version` 로 거절 |
| 파이썬 | `PyYAML` (필수) · `Pillow` (캡처 렌더링만) |
| 모델 | `qwen3.5:4b` — `d8b0f5e9760c`, 3.3 GB, qwen35, 4.2B, Q4_K_M |

시스템 설치본을 건드리지 않고 홈에 따로 띄운다.

```bash
mkdir -p ~/opt && cd ~/opt
curl -fsSL -O https://github.com/ollama/ollama/releases/download/v0.40.16/ollama-linux-amd64.tar.zst
mkdir -p ollama-0.40.16 && tar --zstd -xf ollama-linux-amd64.tar.zst -C ollama-0.40.16
mkdir -p ~/opt/ollama-models

OLLAMA_HOST=127.0.0.1:11435 OLLAMA_MODELS=$HOME/opt/ollama-models \
    ~/opt/ollama-0.40.16/bin/ollama serve &
OLLAMA_HOST=127.0.0.1:11435 ~/opt/ollama-0.40.16/bin/ollama pull qwen3.5:4b
```

`qwen3.5` 는 thinking 기본 ON → 끄지 않으면 `num_predict` 를 thinking 에 소모해 JSON 이 빈다. 실행기가 요청마다 `"think": false` 를 보낸다.

---

## 1. 입력 — 미해석 rosdep 키 수집

`package.xml` 을 전부 읽어 rosdep 스냅샷(`data/base.yaml`, `data/python.yaml`, `data/rosdistro_humble.json`)으로 해석되지 않는 키만 뽑는다. **`condition` 속성을 환경 변수로 평가**해 거짓인 키는 제외하고 `skipped_unmet_conditions` 에 기록한다.

```bash
IN=experiments/contest/qwen_classification/inputs
ROOTS="--root $HOME/ws --root $HOME/ros2_ws --root $HOME/picar_ros2_ws --root /opt/ros/humble"

python3 tools_contest/collect_unresolved_keys.py $ROOTS \
    --out $IN/unresolved_keys.json                                  # 주 집합
python3 tools_contest/collect_unresolved_keys.py $ROOTS \
    --include-unmet-conditions \
    --out $IN/unresolved_keys_with_unmet_conditions.json            # 참고 집합
```

| 환경 | 결과 |
| --- | --- |
| `ROS_VERSION=2`, `ROS_DISTRO=humble`, `GZ_VERSION` 미설정 | `package.xml` 531개 → **주 집합 22건**, 조건 거짓 제외 8건 |

## 2. 정답 — 외부 근거로 대조 (LLM 미사용)

판정 순서. 어느 근거로 판정했는지 키마다 기록한다.

| 순서 | 근거 | 판정 |
| --: | --- | --- |
| 1 | 로컬 워크스페이스에 같은 이름의 소스 `package.xml` | `ros` |
| 2 | upstream `rosdep/base.yaml`·`python.yaml`·`osrf-rosdep/gz` | yaml 이 지정한 생태계 |
| 3 | `rosdistro` humble/jazzy/rolling/noetic `distribution.yaml` | `ros` |
| 4 | `python3-` 를 뗀 이름이 PyPI 에 존재 | `pip` |
| 5 | 어디에도 없음 | `unknown` |

사슬로 판정되지 않는 키는 사람이 확인해 `inputs/ground_truth_overrides.json` 에 적는다. **`--root` 목록을 1단계와 같게 맞춘다** (다르면 1번 판정이 달라진다).

```bash
for PAIR in "unresolved_keys:ground_truth" \
            "unresolved_keys_with_unmet_conditions:ground_truth_with_unmet_conditions"; do
    python3 tools_contest/verify_ground_truth.py $ROOTS \
        --input     $IN/${PAIR%%:*}.json \
        --overrides $IN/ground_truth_overrides.json \
        --out       $IN/${PAIR##*:}.json
done
```

## 3. 분류 실행 — 두 arm × 두 프롬프트

| `--prompt-version` | 출처 |
| --- | --- |
| `v1` | 저장소 원본 `unknown_dependency_classifier.LLM_SYSTEM_PROMPT` |
| `v2` | `PROMPT_V2_SYSTEM` — v1 의 note 문장만 교정 |
| `v3` | `PROMPT_V3_SYSTEM` = v2 + **rosdep 명명 관행 주입**. 평가 대상 키·정답 이름은 넣지 않았다 |

평가 대상 키에 맞춘 힌트(특정 접두사·프로젝트명)는 넣지 않았다.

```bash
D=20261117                 # 새로 돌릴 때는 $(date +%Y%m%d)
R=experiments/contest/qwen_classification/runs
for V in v1 v2 v3; do
    RUN=$R/${D}_qwen35_4b_prompt$V && mkdir -p "$RUN/logs"
    python3 -u tools_contest/run_qwen_classification.py \
        --input $IN/unresolved_keys.json --truth $IN/ground_truth.json \
        --model qwen3.5:4b --host http://127.0.0.1:11435 \
        --prompt-version $V --outdir "$RUN" 2>&1 | tee "$RUN/logs/run_classification.log"
done
```

소요: arm 당 7~11분 (호출당 중위 13.7초).

| 산출물 | 내용 |
| --- | --- |
| `run_meta.json` | 모델·런타임·디코딩·장비·커밋 |
| `arm_rule_only.json` / `arm_rule_plus_qwen.json` | arm 별 결과와 채점 |
| `model_io.json` | **호출별 프롬프트 원문 + 응답 원문** |
| `flips.json` | 두 arm 의 판정이 달라진 키 |
| `reproducibility_check.json` | v1 2회 실행 대조 기록 |

## 4. `unknown` 보존 확인

```bash
RUN=$R/${D}_qwen35_4b_promptv1
python3 -u tools_contest/run_fallback_tests.py \
    --model qwen3.5:4b --host http://127.0.0.1:11435 \
    --outdir "$RUN/fallback" 2>&1 | tee "$RUN/logs/run_fallback.log"
```

| 시험 | 방식 |
| --- | --- |
| 결정적 고장 주입 8종 | 스텁 주입 — 모델 없이도 돌고 매번 같은 결과 |
| 환각 탐침 4종 | PyPI·apt·rosdistro·로컬 어디에도 없는 가상 키를 실제 모델에 질의. 정답은 `unknown` |

산출물: `fallback/fallback_tests.json`

## 5. 표·캡처 생성

```bash
for V in v1 v2; do
    RUN=$R/${D}_qwen35_4b_prompt$V
    python3 tools_contest/make_report.py --run "$RUN"
    python3 tools_contest/render_terminal_png.py \
        --log "$RUN/logs/run_classification.log" \
        --out "$RUN/captures/01_classification_$V.png" \
        --title "규칙만 vs 규칙+Qwen (프롬프트 $V) — qwen3.5:4b"
done

# 집합별 최종 비교표 — 재추론 없이 채점만 다시 한다
python3 tools_contest/make_final_tables.py \
    --v1 $R/${D}_qwen35_4b_promptv1 --v2 $R/${D}_qwen35_4b_promptv2 \
    --v3 $R/${D}_qwen35_4b_promptv3 \
    --truth-primary $IN/ground_truth.json \
    --truth-full    $IN/ground_truth_with_unmet_conditions.json \
    --out-md $R/FINAL_TABLES.md --out-txt $R/summary_table.txt

python3 tools_contest/render_terminal_png.py --log $R/summary_table.txt \
    --out $R/${D}_qwen35_4b_promptv1/captures/00_summary.png \
    --title "규칙만 vs 규칙+Qwen — 키 집합별" --font-size 15

# 발표용 2열 표 (규칙만 vs v3). --arms 로 보일 arm 을 고른다
python3 tools_contest/make_final_tables.py \
    --v1 $R/${D}_qwen35_4b_promptv1 --v2 $R/${D}_qwen35_4b_promptv2 \
    --v3 $R/${D}_qwen35_4b_promptv3 \
    --truth-primary $IN/ground_truth.json \
    --truth-full    $IN/ground_truth_with_unmet_conditions.json \
    --arms "규칙만,규칙+Qwen v3" \
    --out-md $R/FINAL_TABLES_rule_vs_v3.md --out-txt $R/summary_table_rule_vs_v3.txt
```

```bash
# 중복 보정 — 近중복 키를 계열 1건으로 재집계 (재추론 없음)
python3 tools_contest/make_family_dedup.py \
    --input $IN/unresolved_keys.json \
    --v1 $R/${D}_qwen35_4b_promptv1 --v2 $R/${D}_qwen35_4b_promptv2 \
    --v3 $R/${D}_qwen35_4b_promptv3 \
    --out $R/dedup_by_family.json
```

| 캡처 | 내용 |
| --- | --- |
| `promptv1/captures/00_summary.png` | 집합별 비교표 (영상·신청서용) |
| `promptv*/captures/01_classification_*.png` | 실행 전체 출력 |
| `promptv1/captures/02_fallback_tests.png` | 안전장치 8종 + 환각 탐침 |

캡처는 **같은 폴더 `logs/*.log` 를 그대로 렌더링한 그림**이다. 사람이 찍은 화면 사진이 아니고, 원본 로그가 함께 있어 대조 가능하다.

---

## 폴더·도구

```
experiments/contest/qwen_classification/
├─ SUMMARY.md  README.md  LIMITATIONS.md  ANALYSIS.md  TEAM_NOTE.md
├─ inputs/
│  ├─ unresolved_keys.json                        입력 — 주 집합 22건
│  ├─ unresolved_keys_with_unmet_conditions.json  조건 거짓 포함 30건
│  ├─ ground_truth.json / ..._with_unmet_conditions.json   정답 + 키별 근거
│  ├─ ground_truth_overrides.json                 사람이 직접 확인한 항목
│  ├─ regrade_validity_check.json                 재채점 타당성 기록
│  ├─ code_provenance.json                        어느 브랜치·커밋의 코드인지
│  └─ _upstream_cache/                            정답 대조용 upstream 스냅샷 (약 2 MB)
└─ runs/
   ├─ FINAL_TABLES.md  summary_table.txt
   ├─ dedup_by_family.json                중복 보정 (계열 8종) 재집계
   ├─ 20261117_qwen35_4b_promptv1/        원본 프롬프트 (fallback·captures 포함)
   ├─ 20261117_qwen35_4b_promptv1_rerun/  재현성 대조용
   ├─ 20261117_qwen35_4b_promptv2/        수정 프롬프트 (v2)
   ├─ 20261118_qwen35_4b_promptv3/        v3 — 명명 관행 주입, 주 집합 22건
   ├─ 20261118_qwen35_4b_promptv3_full30/ v3 — 30건 (표 생성 기준)
   └─ 20261118_qwen35_4b_promptv1_live22/ v1 주 집합 22건 직접 실행
```

- `runs/*/COMPARISON.md` 의 수치는 **그 실행이 로드한 정답 파일 기준**이다. 집합별 최종 수치는 `runs/FINAL_TABLES.md` 를 본다.
- `_upstream_cache/` 를 지우면 `verify_ground_truth.py` 가 upstream 최신본을 다시 받으므로 정답이 바뀔 수 있다.

| 도구 (`tools_contest/`) | 역할 | LLM |
| --- | --- | :-: |
| `collect_unresolved_keys.py` | 입력 수집 (`condition` 평가) | 아니오 |
| `verify_ground_truth.py` | 정답 대조 | 아니오 |
| `run_qwen_classification.py` | 두 arm 실행 | 예 |
| `run_fallback_tests.py` | 안전장치·환각 탐침 | 일부 |
| `make_report.py` | 실행별 표 | 아니오 |
| `make_final_tables.py` | 집합별 재채점·최종 표 | 아니오 |
| `make_summary_table.py` | 단일 집합 요약표 | 아니오 |
| `make_family_dedup.py` | 중복 보정 재집계 | 아니오 |
| `render_terminal_png.py` | 로그 → PNG | 아니오 |
