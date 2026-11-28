"""파이프라인 다이어그램 원본 생성기 → image/pipeline.svg (편집 가능한 원본).

기존 image/pipeline.png 는 원본 파일 없이 PNG 만 있어서, 같은 배치를 SVG 로 다시 그렸다.
문구를 바꿀 때는 이 파일의 텍스트를 고친 뒤 다시 실행하고 PNG 를 렌더링한다:

    python3 image/src/build_pipeline_svg.py
    cd dashboard && node tests/render_svg.mjs ../image/pipeline.svg ../image/pipeline.png

생성된 pipeline.svg 는 로고까지 내장한 단일 파일이라 Inkscape·draw.io(가져오기)·브라우저에서 바로 열린다.
8주차 수정 내용 (docs/week8_seyeon_prep/PREP.md ② 표):
  Stage 4 무결성 검증 추가 · Stage 5 를 CRG v3(근거 기반 제어 도달성)로 · 두 입력 트랙 ·
  Evidence 계층(CONFIRMED/POSSIBLE/UNRESOLVED) · 평가 지표에 Recall·Decision Coverage · 출력에 대시보드
"""
from __future__ import annotations

import base64
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "pipeline.svg"
W, H = 1680, 1110
FONT = "Pretendard, 'Noto Sans CJK KR', 'Noto Sans KR', 'Malgun Gothic', 'Apple SD Gothic Neo', sans-serif"

C = {
    "panelL": "#e5e5e5", "panelR": "#afafaf", "box": "#ffffff", "boxStroke": "#9a9a9a",
    "ink": "#111111", "ink2": "#444444", "ink3": "#6b6b6b", "red": "#d6204e", "blue": "#1d5fd1",
    "mini": "#eef2f8", "miniStroke": "#b9c3d3", "dark": "#262626", "black": "#050505",
    "confirmed": "#0f8f6d", "possible": "#8a2be2", "unresolved": "#6b6b6b",
}

parts: list[str] = []


def img(name: str) -> str:
    return "data:image/png;base64," + base64.b64encode((HERE / name).read_bytes()).decode()


def rect(x, y, w, h, *, fill=C["box"], stroke=C["boxStroke"], sw=1.6, rx=14, dash=None, extra=""):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}{extra}/>')


def text(x, y, s, *, size=18, weight=400, fill=C["ink"], anchor="middle", family=None, extra=""):
    fam = f' font-family="{family}"' if family else ""
    parts.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}"{fam}{extra}>{s}</text>')


def lines(x, y, rows, *, size=16, gap=None, **kw):
    gap = gap or round(size * 1.45)
    for i, r in enumerate(rows):
        text(x, y + i * gap, r, size=size, **kw)


def arrow(x1, y1, x2, y2, *, dash=None, color="#555555"):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    parts.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="1.8"{d} marker-end="url(#arr)"/>')


def path(d, *, dash=None, arrowhead=True, color="#555555"):
    da = f' stroke-dasharray="{dash}"' if dash else ""
    m = ' marker-end="url(#arr)"' if arrowhead else ""
    parts.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="1.8"{da}{m}/>')


def mini(x, y, w, h, title, rows, *, tsize=17, rsize=12.5):
    rect(x, y, w, h, fill=C["mini"], stroke=C["miniStroke"], rx=8, sw=1.2)
    text(x + w / 2, y + 26, title, size=tsize, weight=700)
    lines(x + w / 2, y + 47, rows, size=rsize, fill=C["ink2"], gap=19)


def badge(x, y, label, color):
    w = 14 + len(label) * 9.2
    rect(x, y, w, 24, fill="#ffffff", stroke=color, rx=6, sw=1.6)
    text(x + w / 2, y + 17, label, size=12.5, weight=800, fill=color, family="'JetBrains Mono', 'DejaVu Sans Mono', monospace")
    return w


# ── 제목 ──
text(W / 2, 74, "ROS 2 공급망 보안을 위한 이종 의존성 기반 SBOM 통합 관리 플랫폼 파이프라인", size=40, weight=800)
text(W / 2, 110, "ROS2-aware SBOM Generation · Integrity &amp; CVE Correlation · Evidence-Aware Control Reachability (CRG v3)", size=19, fill=C["ink2"])

# ── 왼쪽 패널: SBOM 자동 생성 ──
rect(40, 140, 702, 950, fill=C["panelL"], stroke="#cfcfcf", rx=20)
text(391, 180, "SBOM 자동 생성 — Contribution ①②③", size=22, weight=800)

rect(245, 202, 300, 98, rx=12)
parts.append(f'<image href="{img("hawk.png")}" x="190" y="200" width="109" height="130"/>')
text(395, 240, "ROS2 워크스페이스", size=20, weight=700)
text(395, 272, "Nav2 Humble · PiCar-B", size=16, fill=C["ink2"])
arrow(395, 300, 395, 352)
text(418, 334, "ETL (Spark Streaming)", size=15, fill=C["ink3"], anchor="start")

rect(170, 355, 450, 130, rx=12)
text(395, 392, "Stage 1", size=22, weight=800)
text(395, 424, "이종 메타데이터 수집", size=18)
text(395, 458, "package.xml · rosdep · colcon · 설치 파일 해시", size=15.5, fill=C["ink2"])

path("M395,485 V495", arrowhead=False)
for cx in (215, 395, 575):
    path(f"M395,495 H{cx} V508")
mini(148, 510, 132, 76, "package.xml", ["build_depend", "exec_depend"])
mini(328, 510, 134, 76, "rosdep DB", ["base.yaml", "python.yaml"])
mini(508, 510, 134, 76, "colcon install/", ["설치 목록", "파일 해시 · baseline"], tsize=15.5)
path("M214,586 V600 H574 V586", arrowhead=False)
arrow(395, 600, 395, 640)

rect(170, 642, 450, 196, rx=12)
text(395, 678, "Stage 2", size=22, weight=800)
text(395, 708, "이종 의존성 해석", size=18)
text(395, 734, "Algorithm 1 · purl 생성", size=17, fill=C["ink2"])
text(395, 764, f'rosdep → {{ros <tspan fill="{C["ink"]}">|</tspan> apt <tspan fill="{C["ink"]}">|</tspan> pip}} 3단계 분류', size=19, weight=800, fill=C["red"])
rect(186, 780, 418, 46, fill="none", stroke="#9b9b9b", rx=8, dash="6 4", sw=1.3)
text(395, 800, "AI 보조 — Unknown 패키지 추론 분류 (Qwen)", size=14.5, weight=700, fill=C["ink2"])
text(395, 818, "rosdep DB 미등록 패키지 → LLM 추론 · 서버 없으면 미확인으로 유지", size=12.5, fill=C["ink3"])
arrow(395, 838, 395, 884)

rect(124, 886, 542, 172, fill=C["dark"], stroke=C["dark"], rx=86)
text(395, 924, "Stage 3 ★ 핵심 산출물", size=21, weight=800, fill="#ffffff")
text(395, 955, "ROS2-aware CycloneDX SBOM 생성", size=18, fill="#e6e6e6")
text(395, 981, "ros2_sbom.cdx.json · NIS-SBOM 기본항목", size=15.5, fill="#bdbdbd")
parts.append(f'<rect x="263" y="993" width="252" height="72" fill="#121c3a"/>')
parts.append(f'<image href="{img("cdx.png")}" x="263" y="993" width="252" height="72"/>')

# SBOM 출력 점선 (왼쪽 → 오른쪽)
path("M624,846 H728 V322 H770", dash="7 5")
text(710, 590, "SBOM 출력", size=17, fill=C["ink3"], extra=' transform="rotate(-90 710 590)"')

# ── 오른쪽 패널: SBOM 활용 ──
rect(772, 140, 868, 950, fill=C["panelR"], stroke="#9a9a9a", rx=20)
text(1206, 180, "SBOM 활용 — 위협 식별 Contribution ④⑤", size=22, weight=800)
text(1206, 206, "무결성·CVE 탐지 &amp; 근거 기반 제어 도달성 분석", size=17, weight=600, fill="#2d2d2d")

rect(815, 226, 392, 212, rx=12)
text(1011, 262, "Stage 3.5", size=22, weight=800)
text(1011, 291, "공급망 신뢰 점수", size=17.5)
text(1011, 322, "SCTS (Supply-Chain Trust Score)", size=17, fill=C["ink2"])
lines(1011, 356, ["Recall / Precision Evaluation", "SCTS — 이종 생태계 가중 탐지율", "Unknown 탐지 — 미확인 패키지 식별"], size=15, fill=C["ink2"], gap=24)
arrow(1207, 332, 1230, 332)

rect(1232, 226, 392, 212, rx=12)
text(1428, 262, "Stage 4", size=22, weight=800)
text(1428, 291, "무결성 검증 + SBOM 기반 CVE 매핑", size=17.5)
text(1428, 320, f'<tspan font-weight="700" fill="{C["red"]}">hash_mismatch · modified_known_package</tspan>', size=14.5)
text(1428, 345, "Grype · NVD API v2.0 · OSV API", size=14.5, fill=C["ink2"])
rect(1248, 362, 360, 62, fill="none", stroke="#9b9b9b", rx=8, dash="6 4", sw=1.3)
text(1428, 386, "CRG v3 입력 두 트랙", size=15, weight=700, fill=C["ink2"])
text(1428, 408, "변조 finding → 영향 파일 · 취약 패키지(CVE)", size=13.5, fill=C["ink3"])
path("M1428,438 V456 H1224 V470")

# Stage 5 — CRG v3
rect(842, 472, 764, 338, fill="#f7f7f7", stroke="#8c8c8c", rx=70, sw=1.8)
text(1224, 508, "Stage 5", size=22, weight=800)
text(1224, 538, "CRG v3 — 근거 기반 제어 도달성 분석", size=19, weight=700, fill=C["blue"])
mini(886, 556, 216, 86, "정적 분석", ["package.xml · launch · 파라미터", "설정 소비 매핑(consumer map)"], tsize=16)
mini(1116, 556, 216, 86, "동적 분석", ["런타임 ROS 그래프", "node · topic · process 바인딩"], tsize=16)
mini(1346, 556, 216, 86, "영향 추적", ["finding → 파일 → 노드", "→ 토픽 → critical interface"], tsize=16)
rect(886, 654, 676, 66, fill="#ffffff", stroke="#7a7a7a", rx=8, sw=1.3)
text(910, 680, "Evidence 계층", size=16, weight=800, anchor="start")
text(910, 704, "관계(엣지)마다 출처 · 관측 여부 · 검증 상태를 기록", size=13.5, fill=C["ink2"], anchor="start")
bx = 1214
for lab, col in (("CONFIRMED", C["confirmed"]), ("POSSIBLE", C["possible"]), ("UNRESOLVED", C["unresolved"])):
    bx += badge(bx, 675, lab, col) + 8
lines(1224, 746, [
    f'<tspan font-weight="700">CVE 트랙</tspan> 취약 패키지 → 노드 → 토픽 → /cmd_vel',
    f'<tspan font-weight="700">무결성 트랙</tspan> 변조 파일 → 소비 노드 → 토픽 → /cmd_vel',
], size=15, fill=C["ink2"], gap=24)
arrow(1394, 810, 1394, 836)

# 평가 지표
rect(787, 838, 382, 236, fill="#ffffff", stroke="#ffffff", rx=12)
parts.append(f'<path d="M787,850 a12,12 0 0 1 12,-12 h358 a12,12 0 0 1 12,12 v40 h-382 z" fill="{C["dark"]}"/>')
text(978, 872, "평가 지표 (Novel Metrics)", size=19, weight=800, fill="#ffffff")
mini(805, 902, 166, 76, "SCTS", ["Supply-Chain", "Trust Score"], tsize=17, rsize=12.5)
mini(985, 902, 166, 76, "NTR", ["노드 추적률"], tsize=17)
mini(805, 986, 166, 76, "DL", ["CVE 식별 지연"], tsize=17)
mini(985, 986, 166, 76, "Recall · DC", ["근거 판정 재현율", "Decision Coverage"], tsize=16, rsize=12)

# 출력
rect(1192, 838, 396, 168, fill=C["black"], stroke="#3b82f6", rx=12, sw=2.2)
text(1390, 872, "출력 (Output)", size=20, weight=800, fill="#ffffff")
text(1390, 902, "공급망 투명성 리포트 / 영향 경로 리포트", size=16, fill="#ffffff")
text(1390, 928, "ros2_sbom.cdx.json", size=16, fill="#60a5fa")
text(1390, 958, '<tspan font-weight="700">대시보드</tspan> — CRG 그래프 · 근거 체인', size=15, fill="#e5e7eb")
text(1390, 982, "LLM 설명 (근거 연결 · 모델 생성 문장 표시)", size=13.5, fill="#9ca3af")
parts.append(f'<image href="{img("ros.png")}" x="1480" y="1022" width="140" height="50"/>')

svg = (
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="{escape(FONT)}">'
    '<title>SWUBOM pipeline (week 8, CRG v3)</title>'
    '<defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">'
    '<path d="M0,0 L10,5 L0,10 z" fill="#555555"/></marker></defs>'
    f'<rect width="{W}" height="{H}" fill="#ffffff"/>'
    + "".join(parts) + "</svg>\n"
)
OUT.write_text(svg, encoding="utf-8")
print(f"wrote {OUT} ({len(svg) // 1024} KB)")
