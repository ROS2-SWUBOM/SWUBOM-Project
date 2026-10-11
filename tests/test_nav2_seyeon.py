"""세연 Nav2 20개 노드 실캡처(extended_run03)로 대조 스크립트의 Nav2 동작을 고정한다.

정적 그래프는 실제 Nav2 정적 추출 결과의 노드 이름 패턴(controller_server, costmap, 플러그인 의사 노드,
pkg: 키워드 엣지)을 본뜬 소형 그래프다. 런타임·매핑·remapping·metadata 는 세연 원자료 그대로다.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import reconcile_runtime as R  # noqa: E402

D = Path(__file__).resolve().parent / "data" / "seyeon_nav2"


def e(src, kind, dst, method="source_call"):
    return {"src": src, "dst": dst, "kind": kind, "evidence_source": "static_source_call", "inference_method": method}


STATIC = {"edges": [
    e("node:nav2_controller:controller_server", "node_publishes_topic", "topic:/cmd_vel"),
    e("pkg:nav2_velocity_smoother", "node_publishes_topic", "topic:/cmd_vel", "keyword"),
    e("node:nav2_costmap_2d:costmap", "node_publishes_topic", "topic:/costmap"),
    e("node:nav2_mppi_controller:/nav2_mppi_controller", "node_publishes_topic", "topic:/cmd_vel", "keyword"),
    e("node:nav2_amcl:amcl", "node_publishes_topic", "topic:/amcl_pose"),
    e("node:nav2_amcl:amcl", "node_publishes_topic", "topic:/not_a_real_topic"),
    e("node:nav2_route:route_server", "node_publishes_topic", "topic:/route"),
]}


@unittest.skipUnless((D / "nav2_navigating_runtime_graph.json").exists(), "세연 Nav2 원자료 없음")
class Nav2Navigating(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as t:
            sp = Path(t) / "static.json"
            sp.write_text(json.dumps(STATIC))
            cls.rep = R.run(sp, D / "nav2_navigating_runtime_graph.json", D / "node_package_map.json",
                            D / "nav2_navigating_metadata.yaml", remappings_path=D / "effective_remappings.json")
            cls.no_remap = R.run(sp, D / "nav2_navigating_runtime_graph.json", D / "node_package_map.json",
                                 D / "nav2_navigating_metadata.yaml")
        cls.by = {x["static_edge"]: x for x in cls.rep["edges"]}

    def get(self, prefix):
        return next(v for k, v in self.by.items() if k.startswith(prefix))

    def test_controller_cmd_vel_confirmed_only_with_scoped_remap(self):
        r = self.get("node:nav2_controller:controller_server")
        self.assertEqual((r["label"], r["match_method"], r["runtime_interface"]),
                         (R.CONFIRMED, "remapping", "/cmd_vel_nav"))
        r0 = next(x for x in self.no_remap["edges"] if x["static_edge"].startswith("node:nav2_controller"))
        self.assertEqual(r0["reason"], R.R_NOT_OBSERVED)   # remapping 없으면 놓친다

    def test_package_level_keyword_edge(self):
        r = self.get("pkg:nav2_velocity_smoother")
        self.assertEqual((r["label"], r["canonical_node"]), (R.CONFIRMED, "/velocity_smoother"))
        self.assertIn("package-level", r["note"])

    def test_costmap_static_name_does_not_match_runtime_names(self):
        self.assertEqual(self.get("node:nav2_costmap_2d:costmap")["reason"], R.R_MAPPING)

    def test_plugin_pseudo_node_is_unresolved(self):
        # 플러그인은 controller_server 안에서 돌기 때문에 런타임 노드가 없다 (D9 패턴)
        self.assertEqual(self.get("node:nav2_mppi_controller")["reason"], R.R_MAPPING)

    def test_amcl(self):
        self.assertEqual(self.by["node:nav2_amcl:amcl -[node_publishes_topic]-> topic:/amcl_pose"]["label"], R.CONFIRMED)
        self.assertEqual(self.by["node:nav2_amcl:amcl -[node_publishes_topic]-> topic:/not_a_real_topic"]["reason"],
                         R.R_NOT_OBSERVED)

    def test_package_not_installed(self):
        self.assertEqual(self.get("node:nav2_route")["reason"], R.R_MAPPING)

    def test_summary_numbers(self):
        t = self.rep["summary"]["계"]
        self.assertEqual(t["static_edges"], 7)
        self.assertEqual(t["decidable"], 4)          # 7 − mapping 3
        self.assertEqual(t["confirmed_strict"], 3)

    def test_runtime_only_split_and_infra(self):
        ro = self.rep["runtime_only"]
        outside = self.rep["runtime_only_outside_static_packages"]
        self.assertTrue(all(x["mapped_package"].startswith("nav2") for x in ro))
        self.assertTrue(any(x["runtime_node"] == "/turtlebot3_diff_drive" for x in outside))
        self.assertFalse(any(x["runtime_interface"] in ("/bond", "/clock") for x in ro + outside))
        self.assertFalse(any(x["runtime_interface"].endswith("/transition_event") for x in ro + outside))
        self.assertGreater(self.rep["runtime_only_infra_skipped"], 0)

    def test_coverage_and_window(self):
        c = self.rep["coverage"]
        self.assertEqual(c["expected_nodes"], 26)
        self.assertEqual(c["node_activation_coverage"], 1.0)
        self.assertAlmostEqual(c["observation_window_seconds"], 120.04, places=1)
        self.assertEqual(c["assessment"], "partial")


if __name__ == "__main__":
    unittest.main()
