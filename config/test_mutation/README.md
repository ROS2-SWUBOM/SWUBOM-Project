# test_mutation — Stage 4 Mutation 테스트 스크립트

StaticEvidenceExtractor + BehaviorFindingGenerator의 탐지율 검증용 mutation 스크립트.

## 스크립트 목록

| 스크립트 | 역할 | 기대 finding |
|---|---|---|
| `inject_network_keyword.py` | Python 파일에 socket/base64 import 삽입 | `suspicious_network_behavior` |
| `inject_execute_process.py` | launch 파일에 ExecuteProcess 삽입 | `suspicious_launch_behavior` |
| `patch_binary_byte.py` | 실행파일 1바이트 패치 → hash_mismatch 유발 | `hash_mismatch` (Stage A) |
| `restore_originals.py` | 위 스크립트 적용 결과 전체 원복 | — |

## 사용법

```bash
# target path를 인자로 지정 (환경마다 경로 다를 수 있음)
python config/test_mutation/inject_network_keyword.py /path/to/node.py
python config/test_mutation/inject_execute_process.py /path/to/some.launch.py
python config/test_mutation/patch_binary_byte.py /path/to/binary

# 원복
python config/test_mutation/restore_originals.py
```

## 탐지 검증 흐름

```
mutate → python scripts/run_stage4.py → output/stage4_findings.json 에서 finding 확인
```

원복은 반드시 run_stage4.py 실행 후 수행할 것.
