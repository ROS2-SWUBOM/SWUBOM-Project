#!/usr/bin/env python3
"""
PDF 보고서 생성 CLI

기능:
  1. Part A: 표준 CycloneDX SBOM (JSON)
  2. Part B: Security Analysis Report (Markdown/JSON)
  
출력:
  - report_sbom.json (Part A만, 다른 도구에도 호환)
  - security_report.md (Part B, 사람이 읽을 형식)
  - security_report.json (Part B, 기계 읽기)
"""

import argparse
import json
import sys
from pathlib import Path
from datetime import datetime

# 같은 디렉토리의 모듈 import
sys.path.insert(0, str(Path(__file__).parent.parent))

from ros2_sbom.report.scts_calculator import SCTSCalculator
from ros2_sbom.report.security_report_generator import SecurityReportGenerator


def load_json(path: str) -> dict:
    """JSON 파일 로드"""
    with open(path) as f:
        return json.load(f)


def main():
    parser = argparse.ArgumentParser(
        description="Stage 4/5 결과를 최종 보고서로 변환 (Part A/B 분리)"
    )
    parser.add_argument("--stage2", required=True,
                       help="stage2_metadata.json 경로")
    parser.add_argument("--findings", required=True,
                       help="stage4_findings.json 경로")
    parser.add_argument("--impact", required=True,
                       help="stage5_impact.json 경로")
    parser.add_argument("--output-dir", default="./output",
                       help="출력 디렉토리 (기본: ./output)")
    parser.add_argument("--no-pdf", action="store_true",
                       help="PDF 생성 스킵 (Markdown/JSON만)")
    
    args = parser.parse_args()
    
    # 입력 로드
    print("[1/5] 입력 파일 로드 중...")
    try:
        stage2 = load_json(args.stage2)
        stage4_raw = load_json(args.findings)
        impact = load_json(args.impact)
    except FileNotFoundError as e:
        print(f"❌ 파일을 찾을 수 없습니다: {e}")
        return 1
    
    # stage4_findings 추출 (구조: {"findings": [...]} 또는 바로 [...])
    if isinstance(stage4_raw, dict) and "findings" in stage4_raw:
        findings = stage4_raw["findings"]
    else:
        findings = stage4_raw if isinstance(stage4_raw, list) else []
    
    # 출력 디렉토리 생성
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Part A: SBOM (이미 stage2에 있음, 분리만 수행)
    print("[2/5] Part A (표준 SBOM) 생성 중...")
    sbom_path = output_dir / "report_sbom.json"
    with open(sbom_path, "w") as f:
        json.dump(stage2, f, indent=2, ensure_ascii=False)
    print(f"  ✓ {sbom_path}")
    
    # Part B: Security Analysis Report
    print("[3/5] Part B (보안 분석 보고서) 생성 중...")
    
    # SCTS 계산
    calculator = SCTSCalculator(behavior_weight=0.4, impact_weight=0.6)
    scts_result = calculator.run(
        stage4_findings=findings,
        stage5_impact=impact
    )
    
    # 보고서 생성
    generator = SecurityReportGenerator(stage2, findings, impact, scts_result.to_dict())
    report = generator.generate()
    
    # Markdown 저장
    markdown_path = output_dir / "security_report.md"
    markdown_content = generator.to_markdown(report)
    with open(markdown_path, "w", encoding="utf-8") as f:
        f.write(markdown_content)
    print(f"  ✓ {markdown_path}")
    
    # JSON 저장
    json_path = output_dir / "security_report.json"
    with open(json_path, "w") as f:
        json.dump(report.to_dict(), f, indent=2, ensure_ascii=False)
    print(f"  ✓ {json_path}")
    
    # SCTS 점수 저장
    scts_path = output_dir / "scts_scores.json"
    with open(scts_path, "w") as f:
        json.dump(scts_result.to_dict(), f, indent=2, ensure_ascii=False)
    print(f"  ✓ {scts_path}")
    
    # 요약
    print("[4/5] 완료")
    print()
    print("=== 최종 보고서 생성 완료 ===")
    print()
    print(f"📄 Part A (표준 SBOM)")
    print(f"   {sbom_path}")
    print()
    print(f"📋 Part B (보안 분석 보고서)")
    print(f"   Markdown: {markdown_path}")
    print(f"   JSON:     {json_path}")
    print(f"   SCTS:     {scts_path}")
    print()
    print("=== SCTS 점수 ===")
    
    # 포맷팅 에러 방지를 위해 변수에 먼저 저장
    final_scts_str = f"{scts_result.final_scts:.2f}" if scts_result.final_scts is not None else 'N/A'
    behavior_trust_str = f"{scts_result.behavior_trust:.2f}" if scts_result.behavior_trust is not None else 'N/A'
    impact_trust_str = f"{scts_result.impact_trust:.2f}" if scts_result.impact_trust is not None else 'N/A'
    
    print(f"최종 SCTS:      {final_scts_str}")
    print(f"Behavior Trust: {behavior_trust_str}")
    print(f"Impact Trust:   {impact_trust_str}")
    print(f"상태:           {scts_result.analysis_status}")
    print()
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
