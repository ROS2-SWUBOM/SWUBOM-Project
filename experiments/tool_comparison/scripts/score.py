"""SWUBOM 이 찾은 ROS 2 패키지(정답 집합 40개)를 Syft·Trivy 가 얼마나 찾는지.

두 가지로 센다:
  name_match      같은 이름의 컴포넌트가 있음 (소문자, '-'/'_' 통일 — 생태계 무관)
  ros_identified  그중 ROS 패키지로 식별됨 (purl 이 pkg:ros… 이거나 ROS 계열 생태계)
대시보드의 "ROS 2 패키지 인식률"은 ros_identified 기준이다.
"""
import argparse, json
from pathlib import Path


def norm(s: str) -> str:
    return s.lower().replace("-", "_")


def comps(cdx: Path) -> dict[str, set[str]]:
    """이름 → 그 이름으로 나온 purl 생태계 집합 (pkg:pypi/... → pypi)"""
    out: dict[str, set[str]] = {}
    for c in json.loads(cdx.read_text()).get("components", []):
        if c.get("name"):
            eco = (c.get("purl") or "pkg:none/").split(":", 1)[1].split("/", 1)[0]
            out.setdefault(norm(c["name"]), set()).add(eco)
    return out


ap = argparse.ArgumentParser()
ap.add_argument("--swubom", type=Path, required=True)
ap.add_argument("--syft", type=Path, required=True)
ap.add_argument("--trivy", type=Path, required=True)
ap.add_argument("--out", type=Path, required=True)
a = ap.parse_args()

ros = sorted({norm(p["name"]) for p in json.loads(a.swubom.read_text()) if p.get("ecosystem") == "ros"})
res = {"ros_packages_swubom": len(ros), "tools": {}}
for tool, path in (("syft", a.syft), ("trivy", a.trivy)):
    found = comps(path)
    hit = [n for n in ros if n in found]
    ros_id = [n for n in hit if any(e.startswith("ros") for e in found[n])]
    pct = lambda k: round(100 * k / len(ros), 1) if ros else None
    res["tools"][tool] = {"components_total": len(found),
                          "name_match": len(hit), "name_match_pct": pct(len(hit)),
                          "name_match_ecosystems": {n: sorted(found[n]) for n in hit},
                          "ros_identified": len(ros_id), "ros_identified_pct": pct(len(ros_id))}
a.out.write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n")
print(json.dumps(res, ensure_ascii=False))
