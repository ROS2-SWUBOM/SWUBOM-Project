# Week 5 재희 최종 문서 묶음

이 폴더는 VM에서 생성한 `handoff/week5_crg_v2_week5` 실행 결과와 함께 전달하는 문서 묶음임.

## 파일 사용

- `input_verification.json`: 기존 원본 입력 및 SHA-256 검증 결과로 그대로 유지함.
- `jaehee_independent_gt.json`: CRG 결과와 독립된 기존 GT 원본으로 그대로 유지함.
- `integration_table.csv`: 전체 유효 run 보완 결과로 갱신했음.
- `jaehee_results_summary.json`: 전체 재실행·Ablation·자동 검증 결과를 기록했음.
- `crg_baseline_ablation.json`: 보완 전 `crg-v2`와 보완 후 `crg-v2-week5`를 분리해 기록했음.
- `week5_jaehee_report.md`: 전체 유효 run 및 보완 Ablation 완료 상태로 갱신했음.

## 전달 시 주의

- 11월 7일의 `crg-v2.1-week5.zip`은 대표 run만 포함한 중간 산출물이므로 최종 실행 결과로 보내지 않음.
- VM의 `output/crg_v2_week5`와 `output/crg_v2_week5/ablation_summary.json`을 최종 원시 결과로 사용함.
- 이 폴더를 VM의 `handoff/week5_crg_v2_week5/06_documents/`에 복사한 후 `SHA256SUMS`를 생성하고 전체 패키지를 압축함.
- 은아 독립 평가 전에는 GT를 수정하지 않음.
- 민서 통합 시 `crg-v2`는 보완 전 Baseline, `crg-v2-week5`는 보완 후 결과로 구분함.
