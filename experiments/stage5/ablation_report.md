# Stage 5 — impact_score Ablation 리포트

> `ablation_impact_score.py` 자동 생성. reachable finding 랭킹이 점수 공식의 임의 선택(감쇠형태/criticality/keyword)에 얼마나 민감한지 측정.
- 대상 reachable finding: 8개

## 변형별 랭킹(내림차순) & baseline 대비 Kendall tau

| 변형 | Kendall τ vs baseline | Top-3 (id:score) |
|---|---|---|
| baseline | 1.0 (기준) | s5_multi:0.216, s4_remap:0.2, s1_direct:0.1134 |
| no_decay | 0.857 | s4_remap:0.8, s5_multi:0.648, s1_direct:0.4536 |
| gentle_decay | 0.857 | s4_remap:0.266667, s5_multi:0.2592, s1_direct:0.1512 |
| no_criticality | 0.857 | s5_multi:0.216, s4_remap:0.2, s1_direct:0.1134 |
| exclude_keyword | 1.0 | s5_multi:0.216, s4_remap:0.2, s1_direct:0.1134 |

## 해석
- τ=1.0 이면 그 변형이 랭킹을 안 바꿈(그 요소는 순위에 영향 적음).
- τ<1.0 이면 그 임의 선택이 순위를 바꿈 = 결과가 그 가정에 의존적 → 정당화(또는 고정) 필요.
- `exclude_keyword` 로 순위/집합이 크게 바뀌면, 현재 점수의 상당분이 약한 keyword 추론에 기대고 있다는 뜻(문서 #12 공백과 직결).

> 결론: 절대 점수의 정답은 없으나, 이 표로 **어떤 임의 가정이 랭킹을 좌우하는지**를 명시할 수 있다. 향후 real Ground Truth 랭킹이 생기면 τ 가 가장 높은(=안정적) 공식을 택한다.
