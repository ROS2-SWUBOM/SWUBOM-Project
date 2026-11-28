SWUBOM E2/E3 R4 B3 LLM 재검증

입력

feature/e2-e3-runtime-revalidation의 ZIP 주석에서 스냅샷 커밋 2f8de0c9d4b06f7e6ded7c019d478c85fae64ca7을 확인했다. 원본 경로는 experiments/week8/euna/e2_e3_revalidation/results/model_comparison_v2/R4/{E2,E3}/run_{01,02,03}/B3/이다. execution.json에 기록된 Stage 5 분석 모델 커밋은 4974eae02fcc3262eac1390f836a533f440aefa1이다.

6개 Run의 stage5.json과 graph.json SHA-256이 execution.json과 일치한다. Best Path와 Alternative Paths의 엣지 및 Evidence도 대응하는 그래프 엣지와 156/156 일치한다. Stage 5 분석 모드는 6개 모두 runtime_observed_only이고 캡처 범위는 partial이다.

prepared 입력에는 Finding, Best Path, Alternative Paths 및 해당 엣지 Evidence를 그대로 넣었다. 기존 prepared의 JSON 키 구조와 그래프 선별 방식을 사용했다. 모델 컨텍스트에 맞추기 위해 JSON을 공백 없이 직렬화했고, SCTS 항목의 중복 Stage 5 사본은 제거했다. 별도 SCTS 점수 및 GNN 예측 자료는 제공되지 않아 입력에 null로 표시했다.

설정

settings.json은 이전 locator v3 실행에 사용한 설정 파일의 사본이다. 모델은 qwen3.5:4b이고 temperature=0, seed=42, num_ctx=16384, num_predict=1536, format=json, think=false, stream=false를 사용했다. system_prompt.txt는 설정에서 추출한 기존 시스템 프롬프트다. Ollama 버전, 모델 다이제스트, 입력 및 출력 해시, 토큰 수와 실행 시간은 raw/*.execution.json에 기록했다.

재현 순서

Python 3.10 이상에서 압축을 풀고 해당 폴더를 연다. 원래 받은 브랜치 ZIP 또는 이 재현 ZIP을 첫 번째 명령의 인수로 사용할 수 있다. Ollama 서버와 qwen3.5:4b가 이미 설치되어 있어야 한다.

  python -B prepare_r4_inputs.py "<R4 원본 또는 이 재현 ZIP의 절대 경로>"
  python -B run_llm.py
  python -B link_r4_results.py

run_llm.py는 실행 기록과 해시가 일치하는 완료된 Run을 건너뛴다. 모델 생성 자체를 다시 실행하려면 새 복사본에서 raw 폴더를 이름 변경한 후 실행한다. 특정 Run만 확인하려면 python -B run_llm.py E3run02를 실행한다.

검증 결과 읽는 법

raw/는 Ollama가 반환한 response 텍스트를 원본 그대로 담는다. linked/는 이전 locator v3의 link_evidence 함수를 그대로 사용한 출력이다. 연결 함수는 Run ID와 Finding별 대안 경로 ID·인덱스·노드 목록을 확인한 후 prepared 입력을 가리키는 근거를 붙인다. summary, path_description 및 limitations는 모델 문장을 유지한다.

validation_summary.csv에는 Run별 원본 및 후처리 출력의 JSON 경로 해석·값 일치 수와 대안 경로 대조 수를 담았다. validation_totals.json에 합계가 있다. 이 검증은 입력 대비 구조화 근거의 정합성을 다룬다. 부분 캡처에서 관측되지 않은 관계와 자연어 설명의 전체 사실성은 이 지표만으로 판단할 수 없다.

실행 결과

6개 Run 모두 Ollama 응답 생성과 JSON 파싱을 완료했다. 기존 후처리를 통과한 Run은 5개다.

- 원본이 실제 인용한 항목 중 JSON 경로와 값이 맞은 항목은 최상위 28/32, 대안 경로 16/26이다. 원본이 올바르게 인용한 필수 최상위 항목은 18/42다.
- 후처리를 통과한 5개 Run에서는 필수 최상위 근거 35/35, 대안 경로 근거 20/20이 일치했다. 전체 여섯 Run에서 기대한 항목은 각각 42개와 24개다.
- E2run01의 원본은 일부 JSON 경로에서 nav2_bringup 키를 빠뜨렸다. 대안 경로 ID·인덱스·노드 목록이 맞아 기존 후처리로 올바른 경로를 연결했다.
- E2run03의 원본은 Finding별 Best Path를 대안 목록에 추가해 총 6개 항목을 반환했다. 실제 대안은 총 4개이며, 대안 0번의 노드 목록부터 일치하지 않아 기존 후처리가 거부했다. raw/E2run03.result.json에 원본을 남겼고 이 Run의 linked 출력은 없다. link_r4_results.py의 종료 코드 1은 검증 실패가 기록됐음을 나타낸다.

previous_E3run02/에는 이전 locator v3 실험 때 빠졌던 E3run02 원본 출력, 민서 초기 실행의 E3run02 원본 출력, 당시 prepared 입력을 담았다. 최신 R4 E3run02의 원본 출력은 raw/에서 확인할 수 있다.

SHA256SUMS.txt는 이 ZIP에 포함한 파일의 SHA-256 목록이다. input_manifest.json에는 출처와 prepared 해시가 있다.
