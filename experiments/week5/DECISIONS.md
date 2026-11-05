# 5주차 확정 사항 (민서, 2026-11-05) — 문서와 다르면 이 파일이 우선

- 작업 브랜치: feature/week4-reconcile 에 이어서 커밋 (새 브랜치 없음)
- CRG 기준 버전 ID: crg-v2 = graph_final_v2 8c7edc76… / stage5_final_v2 9a565ad8… (feature/week4-nav2-v2, 14dba00). 이후 수정은 crg-v3 등 새 ID + 변경 이력
- GT 라벨러: 세연 + 재희 독립 라벨, 은아 검토. 재희는 GT를 gt/ 에 커밋한 뒤에 CRG 결과 제출
- E3 변경값: 원래 max_velocity 선속도의 30% (실행 전 값 확정·커밋, 결과 본 뒤 조정 금지)
- E3 CHANGED 인정: n=3 → 3/3 같은 방향, n=5 → 4/5 이상
- 반복 수: E1~E5 각 n=3 (최종 발표용 n=5)
- 모의 finding(SIMULATED)은 실제 탐지 결과로 인정하지 않음. 파일명에 SIMULATED 표기, finding_origin 기록
- 대용량 증거(rosbag·영상)는 git 제외, D:\SWUBOM프로젝트\vmshare\week5_evidence\ 에 {실험ID}_{run}.tar.gz 로 보관하고 해시를 record.json 에 기록
- E1 원본 봉인 후 git tag week5-e1-sealed
