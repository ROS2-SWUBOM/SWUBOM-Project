# LLM 최소 연결 테스트 — 세연 PC 실행 결과 (2026-11-15)

6주차 체크리스트 5번의 열려 있던 부분, **"CRG·SCTS 결과 JSON → LLM 설명 기능의 간단한 연결 테스트"** 를
세연 PC에서 실행했다. 민서 PC는 메모리 부족(필요 5.3GiB / 가용 4.3GiB)으로 HTTP 500 실패 상태였다.

## 1. 결론

| 구분 | 결과 |
| --- | --- |
| **연결 테스트** | **PASS** (93.5초) |
| **출력 스키마 검증** | **FAIL** — `limitations`, `unknowns` 자료형 오류 |
| 사용 모델 | `qwen3:8b` (기준 모델 `qwen3.5:4b` 아님) |

파이프라인은 끝까지 동작한다. 요청 → 응답 → JSON 파싱 → 민서 검증기까지 모두 돌았고,
검증기가 자료형 오류를 정확히 잡아냈다. 즉 **검증기는 제대로 작동한다.**

기록: [llm_connection_test.json](llm_connection_test.json), 모델 응답 원문: [model_output_raw.json](model_output_raw.json)

## 2. 세연 PC는 Qwen 실행이 가능하다

| 항목 | 민서 PC | 세연 PC |
| --- | --- | --- |
| 필요 메모리 | 5.3 GiB | — |
| 가용 메모리 | 4.3 GiB → **부족** | **약 10.7 GiB → 충분** |
| 전체 메모리 | — | 12.6 GiB (13,228,540 kB) |
| Swap | — | 2.0 GiB |
| Ollama | 설치 | **0.24.0 실행 중** |
| GPU | — | 없음 (CPU 4코어 추론) |
| 받아둔 모델 | — | `qwen3:8b` (5.2 GB, Q4_K_M) |

**기준 모델 `qwen3.5:4b`는 이 PC에 아직 없다.** 받으려면 `ollama pull qwen3.5:4b`가 필요하다.
8B가 이미 돌아갔으므로 4B는 메모리상 여유 있게 가능하다.

## 3. 민서가 고쳐야 할 것 3가지

실행하면서 `llm_explainer.py`의 문제 3개를 확인했다. 민서 코드는 수정하지 않았다.

### ① thinking 모델에 `think: false`가 필요하다

첫 시도는 `JSONDecodeError: Expecting value: line 1 column 1 (char 0)`으로 실패했다.
원인은 qwen3 계열이 thinking 모델이어서 `num_predict`를 thinking에 다 쓰고
`content`가 빈 문자열로 돌아온 것이다. 요청 본문에 `"think": false`를 넣으면 정상 JSON이 온다.

```python
payload = {
    "model": MODEL,
    "stream": False,
    "format": "json",
    "think": False,          # ← 추가
    "options": {...},
}
```

기준 모델 `qwen3.5:4b`도 thinking 계열이면 같은 문제가 난다. 민서 PC에서 났던 HTTP 500과는
별개의 문제이므로, 메모리를 확보해도 이 수정 없이는 실패한다.

### ② `num_ctx: 1024`가 너무 작다

현재 옵션은 `num_ctx: 1024`인데 실행별 프롬프트 크기는 다음과 같다.

| 프롬프트 | 크기 |
| --- | ---: |
| `E1_run_01_prompt.txt` (최소) | 6,183 bytes |
| `E5_run_02_prompt.txt` | 11,187 bytes |
| `E3_run_01_prompt.txt` | 39,305 bytes |
| `E4_run_0*_prompt.txt` (최대) | 39 KB 이상 |

6 KB도 대략 1,800 토큰이라 1024를 넘는다. **15개 프롬프트 전부 잘린다.**
이번 테스트는 `num_ctx: 4096`으로 올려 통과했고, 39 KB 프롬프트에는 그래도 부족하다.

프롬프트가 큰 이유는 `control_impact`에 CRG `graph.json` 전체를 덤프하기 때문이다.
노드·엣지 전체를 넣는 대신 **`best_path`와 요약 수치만** 넣으면 프롬프트가 크게 줄어든다.

### ③ `limitations`·`unknowns`가 리스트로 오지 않는다

명세는 6개 출력 필드를 요구하고, 모델은 6개를 모두 반환했다. 다만 자료형이 둘 틀렸다.

| 필드 | 명세 | 모델 응답 | 판정 |
| --- | --- | --- | :-: |
| `summary` | str | str | OK |
| `supply_chain_explanation` | str | str | OK |
| `control_impact_explanation` | str | str | OK |
| `evidence_used` | list | list | OK |
| `limitations` | **list** | str | **MISMATCH** |
| `unknowns` | **list** | str | **MISMATCH** |

시스템 프롬프트에 "`limitations`와 `unknowns`는 **문자열 배열**로 반환하라"를 명시하거나,
후처리에서 문자열을 1개 원소 리스트로 감싸면 된다. 전자를 권한다. 검증기를 느슨하게 하면
스키마 검증의 의미가 없어진다.

## 4. 응답 내용에서 확인한 것

[model_output_raw.json](model_output_raw.json)의 내용을 읽었다.

- 입력에 없는 CVE·패키지·경로를 만들어내지 않았다.
- `evidence_used`는 명세 예시의 세 항목을 그대로 돌려줬다.
- GNN을 `experimental_poc`로 서술하고 예측 결과처럼 쓰지 않았다. guardrail 준수.
- 다만 `unknowns`에 "추가적인 정보나 확인되지 않은 사항은 없습니다"라고 단정했다.
  명세 guardrail의 "UNKNOWN 또는 미확인 값을 안전 또는 위험으로 임의 변환하지 않는다"에
  비춰 보면 **불확실성을 없다고 단정한 것**이므로 프롬프트 보강이 필요하다.

## 5. 이 테스트의 범위

- **파이프라인 연결과 출력 스키마 확인이다.** 응답 내용의 사실성 검증이 아니다.
- 입력은 `LLM_IO_SPEC.json`의 예시 fixture다. **E1~E5 실행별 프롬프트 15개 추론은 하지 않았다.**
- 기준 모델이 아닌 `qwen3:8b`로 실행했으므로 `qwen3.5:4b`의 응답 품질은 보장하지 않는다.
  자료형 오류(③)는 모델 특성일 수 있어 기준 모델에서 재확인이 필요하다.
- 체크리스트 5번을 완전히 닫으려면 **기준 모델로 15개 프롬프트 추론 + 응답 근거 일치 검증**이 남는다.

## 6. 재현

```bash
# 이 PC에 받아둔 모델로
python3 tools_week6/run_llm_connection_test.py \
    --model qwen3:8b --num-ctx 4096 --num-predict 800 --no-think

# 기준 모델을 받은 뒤
ollama pull qwen3.5:4b
python3 tools_week6/run_llm_connection_test.py \
    --model qwen3.5:4b --num-ctx 4096 --num-predict 800 --no-think
```

실행기는 [tools_week6/run_llm_connection_test.py](../../../../tools_week6/run_llm_connection_test.py)다.
민서의 `llm_explainer.py`를 수정하지 않고 불러와 `MODEL`과 `OUTPUT_DIR`만 바꾼다.
`load_spec` / `validate_input` / `make_prompt` / `validate_output`은 **민서 코드를 그대로 쓴다.**
