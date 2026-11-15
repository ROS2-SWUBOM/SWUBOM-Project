# E1~E5 원본 증거 아카이브 (세연)

6주차 세연 항목 **S1 "E1~E5 원본 증거 아카이브 공유 완료"** 의 산출물이다.

## 왜 여기에 두는가

5주차에는 아카이브를 `output/week5/evidence/`와 `output/week5/seyeon_handoff/`에 묶었다.
그런데 `output/`은 [.gitignore](../../../.gitignore) 18행에서 제외되는 경로이고 VMware 공유 폴더(`vmshare`)도
연결되지 않아, 결과적으로 팀 누구도 git으로 아카이브를 받을 수 없었다.

그래서 추적되는 경로인 이 디렉터리로 옮겼다. 총 2.0MB이므로 저장소에 부담이 없다.

## 내용

`evidence_archives/` 에 **유효 실행 15개**의 원본 tar.gz가 있다.

| 실험 | 아카이브 | 비고 |
| --- | --- | --- |
| E1 | `E1_run_01` ~ `E1_run_03` | 봉인 원본, 기준 주행 |
| E2 | `E2_run_01` ~ `E2_run_03` | 주석만 변경 |
| E3 | `E3_run_01` ~ `E3_run_03` | 선속도 상한 0.26 → 0.078 |
| E4 | `E4_run_01` ~ `E4_run_03` | 원본 복원 |
| E5 | `E5_run_02`, `E5_run_04`, `E5_run_05` | IMU 비제어 센서 변경 |

E5 `run_01`과 `run_03`은 5주차에 `INVALID`로 기록한 실행(`ros2 topic info` / `ros2 node info` 실패)이므로
표본에 넣지 않고 아카이브에서도 제외했다. 두 실행의 실패 기록은
[E5/run_01/failure.json](../E5/run_01/failure.json), [E5/run_03/failure.json](../E5/run_03/failure.json)에 남아 있다.

각 아카이브에는 해당 실행의 `record.json`, `raw/`, `integrity/`, `runtime/`이 들어 있다.
같은 내용이 `experiments/week5/E*/run_*/` 아래에 **파일 단위로도 이미 커밋돼 있다**.
따라서 아카이브의 역할은 내용 전달이 아니라 **5주차 수집 시점의 봉인 해시 기록**이다.

## 무결성 확인

```bash
cd experiments/week5/_integrated
sha256sum -c SHA256SUMS
```

2026-11-15 확인 결과 **15/15 OK**다. 해시는 5주차 수집 당시
각 `record.json`에 기록한 값과 동일하다.

## 원본 위치

- 수집 당시 경로: `output/week5/evidence/` (gitignore 대상)
- 재희·은아 전달용 묶음: `output/week5/seyeon_handoff/` (516개 파일, 21MB, gitignore 대상)

두 경로는 이 PC에 그대로 남겨 두었다. 공유 폴더가 연결되면 같은 해시로 대조한 뒤 옮기면 된다.
