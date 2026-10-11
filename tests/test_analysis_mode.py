"""analysis_mode.py 테스트. python3 -m unittest discover -s tests -v"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import analysis_mode as A  # noqa: E402

SEYEON = Path(__file__).resolve().parent / "data" / "seyeon_notion"


def report(mode, rt, src=0, inf=0, exp=0, linked=True):
    prov = {"stage2_sha256": "a" * 64, "runtime_graph_sha256": "b" * 64} if linked else {}
    return {"analysis_mode": mode, "input_provenance": prov, "coverage": {
        "runtime_nodes_observed": rt, "source_call_interface_edges": src,
        "inferred_interface_edges": inf, "explicit_interface_edges": exp,
        "type_inferred_interface_edges": 0}}


class Classify(unittest.TestCase):
    def test_nav2_static_graph_passed_as_runtime_is_not_hybrid(self):
        # 은아꺼 돌려본 결과: hybrid 로 찍혔지만 runtime_nodes_observed = 0, source_call 80
        r = A.classify(report("hybrid", 0, src=80, inf=18), {"source": "static_source_call+cpp"})
        self.assertEqual(r["recommended_analysis_mode"], "static_source_enriched")
        self.assertFalse(r["consistent"])

    def test_runtime_only_when_no_static_interface_evidence(self):
        r = A.classify(report("hybrid", 1, exp=1))
        self.assertEqual(r["recommended_analysis_mode"], "runtime_observed_only")

    def test_true_hybrid(self):
        r = A.classify(report("hybrid", 1, src=5, exp=1))
        self.assertEqual(r["recommended_analysis_mode"], "hybrid_static_runtime")
        self.assertTrue(r["consistent"])

    def test_hybrid_requires_provenance(self):
        r = A.classify(report("hybrid", 1, src=5, linked=False))
        self.assertEqual(r["recommended_analysis_mode"], "runtime_observed_only")

    def test_hash_mismatch_breaks_link(self):
        r = A.classify(report("hybrid", 1, src=5), {"source": "runtime_ros_graph"}, "c" * 64)
        self.assertEqual(r["recommended_analysis_mode"], "runtime_observed_only")

    def test_metadata_only(self):
        self.assertEqual(A.classify(report("static", 0))["recommended_analysis_mode"], "static_metadata_only")

    @unittest.skipUnless((SEYEON / "stage5_impact_idle.json").exists(), "세연 원자료 없음")
    def test_seyeon_scenario_a(self):
        rep = json.loads((SEYEON / "stage5_impact_idle.json").read_text())
        rg_path = SEYEON / "picar_runtime_graph_idle.json"
        r = A.classify(rep, json.loads(rg_path.read_text()), A.sha256_of(rg_path))
        self.assertTrue(r["provenance_linked"])   # 노션 사본 해시 = 보고서 기록 해시
        self.assertEqual(r["recommended_analysis_mode"], "runtime_observed_only")


if __name__ == "__main__":
    unittest.main()
