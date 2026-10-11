"""reconcile_runtime.py 단위 테스트 — 표준 라이브러리 unittest 만 사용.

    python3 -m unittest discover -s tests -v
    (pytest 가 있으면 pytest tests/ 로도 돈다)
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import reconcile_runtime as R  # noqa: E402


def stage5_edge(src, kind, dst, method="source_call", source="static_source_call"):
    return {"src": src, "dst": dst, "kind": kind, "confidence": 0.8,
            "evidence_source": source, "inference_method": method}


# 세연 시나리오 B 런타임 그래프 (노션 원자료 그대로)
PICAR_RUNTIME = {
    "nodes": [{
        "package": "picar_b_bridge", "node": "/picar_b_bridge",
        "subscribers": ["/cmd_vel", "/picar/estop"], "publishers": ["/picar/status"],
        "services": [], "service_clients": [], "action_servers": [], "action_clients": [],
    }],
    "remappings": [], "source": "runtime_ros_graph",
    "capture": {"coverage": "partial", "launch_profile": "picar_bridge_cmd_vel_estop", "missing_components": []},
}
PICAR_MAPPING = {"/picar_b_bridge": "picar_b_bridge", "/nav2_amc1_localizer": "nav2_amc1"}


class NameRules(unittest.TestCase):
    def test_norm(self):
        self.assertEqual(R.norm_name("cmd_vel"), "/cmd_vel")
        self.assertEqual(R.norm_name("//a//b/"), "/a/b")
        self.assertEqual(R.basename("/robot1/cmd_vel"), "cmd_vel")

    def test_parse_static_node_id(self):
        self.assertEqual(R.parse_static_node_id("node:nav2_controller:controller_server"),
                         ("nav2_controller", "/controller_server"))
        self.assertEqual(R.parse_static_node_id("node:/picar_b_bridge"), (None, "/picar_b_bridge"))
        self.assertIsNone(R.parse_static_node_id("pkg:nav2_controller"))

    def test_resolve_node_package_and_basename(self):
        m = {"/controller_server": "nav2_controller"}
        self.assertEqual(R.resolve_node("nav2_controller", "/controller_server", m), ("/controller_server", None))

    def test_resolve_node_wrong_package_is_unresolved(self):
        m = {"/controller_server": "other_pkg"}
        self.assertEqual(R.resolve_node("nav2_controller", "/controller_server", m)[0], None)

    def test_resolve_node_ambiguous(self):
        m = {"/r1/controller_server": "nav2_controller", "/r2/controller_server": "nav2_controller"}
        canon, note = R.resolve_node("nav2_controller", "/controller_server", m)
        self.assertIsNone(canon)
        self.assertIn("ambiguous", note)

    def test_resolve_node_namespaced_static_requires_full_match(self):
        m = {"/r1/controller_server": "nav2_controller", "/r2/controller_server": "nav2_controller"}
        self.assertEqual(R.resolve_node("nav2_controller", "/r2/controller_server", m)[0], "/r2/controller_server")


class InterfaceMatching(unittest.TestCase):
    def test_priority_exact_first(self):
        self.assertEqual(R.match_interface("/cmd_vel", ["/cmd_vel", "/r1/cmd_vel"], {}, {}), ("exact", "/cmd_vel"))

    def test_remapping(self):
        self.assertEqual(R.match_interface("/cmd_vel", ["/cmd_vel_nav"], R.build_remap(["/cmd_vel:=/cmd_vel_nav"]), {}),
                         ("remapping", "/cmd_vel_nav"))

    def test_namespace_allowed(self):
        self.assertEqual(R.match_interface("/cmd_vel", ["/robot1/cmd_vel"], {}, {"/": "/robot1"}),
                         ("namespace_allowed", "/robot1/cmd_vel"))

    def test_basename_fallback_single(self):
        self.assertEqual(R.match_interface("/cmd_vel", ["/robot1/cmd_vel"], {}, {}),
                         ("basename_fallback", "/robot1/cmd_vel"))

    def test_basename_fallback_multi_robot_is_not_matched(self):
        # /robot1/cmd_vel 과 /robot2/cmd_vel 을 하나로 묶으면 안 된다 (정의서 3절)
        self.assertIsNone(R.match_interface("/cmd_vel", ["/robot1/cmd_vel", "/robot2/cmd_vel"], {}, {}))

    def test_build_remap_formats(self):
        self.assertEqual(R.build_remap([{"from": "a", "to": "b"}, ["c", "d"], "e:=f"]),
                         {(None, None, "/a"): "/b", (None, None, "/c"): "/d", (None, None, "/e"): "/f"})

    def test_node_direction_scoped_remap_nav2(self):
        # 세연 effective_remappings.json 그대로: 같은 /cmd_vel 이 노드·방향마다 다르게 바뀐다
        remap = R.build_remap({"entries": [
            {"node": "/controller_server", "direction": "publish", "declared": "/cmd_vel", "effective": "/cmd_vel_nav"},
            {"node": "/velocity_smoother", "direction": "subscribe", "declared": "/cmd_vel", "effective": "/cmd_vel_nav"},
            {"node": "/velocity_smoother", "direction": "publish", "declared": "/cmd_vel_smoothed", "effective": "/cmd_vel"},
        ], "global_remapping_is_invalid": True})
        self.assertEqual(R.match_interface("/cmd_vel", ["/cmd_vel_nav"], remap, {}, "/controller_server", "publishers"),
                         ("remapping", "/cmd_vel_nav"))
        # 다른 노드에는 적용되지 않는다
        self.assertIsNone(R.match_interface("/cmd_vel", ["/cmd_vel_nav"], remap, {}, "/behavior_server", "publishers"))
        # 같은 노드라도 방향이 다르면 다른 규칙
        self.assertEqual(R.match_interface("/cmd_vel_smoothed", ["/cmd_vel"], remap, {}, "/velocity_smoother", "publishers"),
                         ("remapping", "/cmd_vel"))
        self.assertIsNone(R.match_interface("/cmd_vel_smoothed", ["/cmd_vel"], remap, {}, "/velocity_smoother", "subscribers"))


class LabelOrder(unittest.TestCase):
    """판정 순서 ①mapping ②범위 ③기동 ④endpoint 가 지켜지는지."""

    def setUp(self):
        self.rt = R.runtime_index({"nodes": [{"node": "/a", "publishers": ["/cmd_vel"], "subscribers": ["/scan"]}]})
        self.mapping = {"/a": "pkg_a", "/b": "pkg_b", "/c": "pkg_c"}
        self.sc = R.Scenario(name="t", expected_nodes=["/a", "/b"])

    def lab(self, pkg, node, kind, iface):
        e = R.StaticEdge("x", pkg, node, kind, iface, "source_call")
        return R.label_edge(e, self.rt, self.sc, self.mapping, {})

    def test_confirmed(self):
        r = self.lab("pkg_a", "/a", "node_publishes_topic", "/cmd_vel")
        self.assertEqual((r.label, r.match_method), (R.CONFIRMED, "exact"))

    def test_mapping_unresolved_first(self):
        r = self.lab("pkg_zzz", "/zzz", "node_publishes_topic", "/cmd_vel")
        self.assertEqual((r.label, r.reason), (R.UNKNOWN, R.R_MAPPING))

    def test_scope_before_started(self):
        # /c 는 mapping 에 있지만 시나리오가 띄우지 않는 노드이고 실제로도 안 떴다 → 범위 밖
        r = self.lab("pkg_c", "/c", "node_publishes_topic", "/x")
        self.assertEqual(r.reason, R.R_SCOPE)

    def test_not_started(self):
        r = self.lab("pkg_b", "/b", "node_publishes_topic", "/x")
        self.assertEqual(r.reason, R.R_NOT_STARTED)

    def test_not_observed(self):
        r = self.lab("pkg_a", "/a", "node_publishes_topic", "/odom")
        self.assertEqual(r.reason, R.R_NOT_OBSERVED)

    def test_direction_matters(self):
        # 정적은 /scan 을 '발행'한다고 했는데 런타임은 '구독' → 확인 아님, note 남김
        r = self.lab("pkg_a", "/a", "node_publishes_topic", "/scan")
        self.assertEqual(r.reason, R.R_NOT_OBSERVED)
        self.assertIn("subscribers", r.note)


class Summary(unittest.TestCase):
    def test_denominator_excludes_experiment_failures(self):
        mk = lambda label, reason=None, method=None, grade="source_call": R.EdgeResult(
            "e", "p", "/n", "node_publishes_topic", "/t", grade, label, reason, None, method)
        rs = [
            mk(R.CONFIRMED, method="exact"),
            mk(R.CONFIRMED, method="basename_fallback"),
            mk(R.UNKNOWN, R.R_NOT_OBSERVED),
            mk(R.UNKNOWN, R.R_NOT_STARTED),
            mk(R.UNKNOWN, R.R_SCOPE),
            mk(R.UNKNOWN, R.R_MAPPING),
        ]
        s = R.summarize(rs)["source_call"]
        self.assertEqual(s["static_edges"], 6)
        self.assertEqual(s["in_scope"], 5)          # 6 − scope 1
        self.assertEqual(s["decidable"], 3)         # 5 − not_started 1 − mapping 1
        self.assertEqual(s["confirmed_strict"], 1)
        self.assertEqual(s["confirmed_lenient"], 2)
        self.assertAlmostEqual(s["confirmation_rate_strict"], 0.3333)
        self.assertAlmostEqual(s["confirmation_rate_lenient"], 0.6667)

    def test_empty_denominator_is_none_not_zero(self):
        self.assertIsNone(R.rate(0, 0))

    def test_analysis_mode(self):
        self.assertEqual(R.classify_analysis_mode(0, 98, True, True), "static_source_enriched")
        self.assertEqual(R.classify_analysis_mode(0, 0, False, False), "static_metadata_only")
        self.assertEqual(R.classify_analysis_mode(1, 0, False, True), "runtime_observed_only")
        self.assertEqual(R.classify_analysis_mode(1, 5, True, True), "hybrid_static_runtime")
        # ③ 해시·워크스페이스 연결이 없으면 hybrid 금지
        self.assertEqual(R.classify_analysis_mode(1, 5, True, False), "runtime_observed_only")


class EndToEnd(unittest.TestCase):
    def write(self, d, name, obj):
        p = Path(d) / name
        p.write_text(obj if isinstance(obj, str) else json.dumps(obj), encoding="utf-8")
        return p

    def test_picar_scenario_b(self):
        static = {"edges": [
            # 정적이 bridge 의 /cmd_vel 구독을 소스에서 잡았다고 가정
            stage5_edge("node:picar_b_bridge:picar_b_bridge", "node_subscribes_topic", "topic:/cmd_vel"),
            # 키워드 추론 엣지 — 런타임엔 없는 발행
            stage5_edge("node:picar_b_bridge:picar_b_bridge", "node_publishes_topic", "topic:/cmd_vel", method="keyword"),
            # Nav2 노드 — mapping 은 있으나 이 시나리오 범위 밖
            stage5_edge("node:nav2_amc1:nav2_amc1_localizer", "node_publishes_topic", "topic:/amcl_pose"),
            # 런타임 출처 엣지는 정적 대조 대상에서 빠져야 함
            stage5_edge("node:/picar_b_bridge", "node_subscribes_topic", "topic:/cmd_vel", method="explicit", source="runtime_ros_graph"),
            # 인터페이스가 아닌 엣지
            {"src": "pkg:a", "dst": "dep:b", "kind": "package_depends_on", "inference_method": "explicit"},
        ]}
        scen = ("scenario: picar_bridge_cmd_vel_estop\n"
                "observation_window_seconds: 59\n"
                "expected_nodes: [/picar_b_bridge]\n"
                "expected_interfaces: [/cmd_vel, /picar/estop, /picar/status]\n"
                "planned_scenarios: 2\nexecuted_scenarios: 2\n")
        with tempfile.TemporaryDirectory() as d:
            rep = R.run(self.write(d, "s.json", static), self.write(d, "r.json", PICAR_RUNTIME),
                        self.write(d, "m.json", PICAR_MAPPING), self.write(d, "sc.yaml", scen))
        self.assertEqual(rep["static_input"]["interface_edges"], 3)
        self.assertEqual(rep["static_input"]["excluded_runtime_edges"], 1)
        t = rep["summary"]["계"]
        self.assertEqual(t["confirmed_strict"], 1)
        self.assertEqual(t["unknown_reasons"], {R.R_NOT_OBSERVED: 1, R.R_SCOPE: 1})
        self.assertEqual(t["decidable"], 2)
        self.assertEqual(rep["summary"]["source_call"]["confirmation_rate_strict"], 1.0)
        self.assertEqual(rep["summary"]["keyword"]["confirmation_rate_strict"], 0.0)
        ro = {(x["kind"], x["runtime_interface"]) for x in rep["runtime_only"]}
        self.assertEqual(ro, {("node_subscribes_topic", "/picar/estop"), ("node_publishes_topic", "/picar/status")})
        self.assertEqual(rep["coverage"]["node_activation_coverage"], 1.0)
        self.assertEqual(rep["coverage"]["interface_activation_coverage"], 1.0)
        self.assertEqual(rep["coverage"]["assessment"], "partial")
        md = R.to_markdown(rep)
        self.assertIn("시나리오 내 관측 일치율", md)
        self.assertNotIn("정확도 |", md)

    def test_interface_graph_format_and_infra_filter(self):
        static = {"source": "static_source_call", "nodes": [
            {"package": "picar_b_bridge", "node": "picar_b_bridge", "subscribers": ["/cmd_vel"], "publishers": []}]}
        rt = json.loads(json.dumps(PICAR_RUNTIME))
        rt["nodes"][0]["publishers"] += ["/rosout", "/parameter_events"]
        rt["nodes"][0]["services"] = ["/picar_b_bridge/get_parameters"]
        with tempfile.TemporaryDirectory() as d:
            rep = R.run(self.write(d, "s.json", static), self.write(d, "r.json", rt),
                        self.write(d, "m.json", PICAR_MAPPING), None)
        self.assertEqual(rep["static_input"]["format"], "interface_graph")
        self.assertEqual(rep["summary"]["static_source_call"]["confirmed_strict"], 1)
        self.assertEqual(rep["runtime_only_infra_skipped"], 3)
        self.assertEqual(rep["runtime_only_outside_static_packages"], [])
        self.assertEqual(len(rep["runtime_only"]), 2)
        self.assertTrue(rep["notes"])  # expected_nodes 미선언 경고

    def test_mini_yaml_block_list(self):
        d = R._mini_yaml("scenario: x\nexpected_nodes:\n  - /a\n  - /b\nobservation_window_seconds: 32\n")
        self.assertEqual(d["expected_nodes"], ["/a", "/b"])
        self.assertEqual(d["observation_window_seconds"], 32)

    def test_crg_package_without_interface_edges_is_inside_static_scope(self):
        static = {"nodes": [{"id": "pkg:picar_b_bridge", "kind": "package"}], "edges": []}
        with tempfile.TemporaryDirectory() as d:
            rep = R.run(self.write(d, "s.json", static), self.write(d, "r.json", PICAR_RUNTIME),
                        self.write(d, "m.json", PICAR_MAPPING), None)
        self.assertEqual(len(rep["runtime_only"]), 3)
        self.assertEqual(rep["runtime_only_outside_static_packages"], [])
        self.assertEqual(rep["static_input"]["declared_packages"], ["picar_b_bridge"])


if __name__ == "__main__":
    unittest.main()
