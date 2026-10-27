#!/usr/bin/env python3
"""graph_final_v2 의 리매핑 표현을 대조 도구 입력 형식으로 맞춘다.

v2 는 인터페이스 엣지를  node ─publishes→ observed:topic:node:<pkg>:<node>:<선언 이름> ─topic_remapped_to→ topic:<실효 이름>
두 단계로 표현한다. 대조 도구(reconcile_runtime.py)는 선언 이름을 받아 effective_remappings.json 으로
노드·방향별 리매핑을 직접 적용하므로, 중간 노드를 그대로 넣으면 이름이 깨져 불일치가 된다.
→ node ─publishes→ topic:<선언 이름> 으로 펴고 topic_remapped_to 엣지는 뺀다 (리매핑은 대조 도구가 한 번만 적용).
원본 근거(evidence_source, inference_method, confidence)는 그대로 둔다.

    python3 normalize_graph_v2.py graph_v2.json graph_v2.norm.json
"""
import json, sys
g = json.load(open(sys.argv[1]))
out, n_flat, n_drop = [], 0, 0
for e in g.get("edges", []):
    if e.get("kind") == "topic_remapped_to":
        n_drop += 1; continue
    d = str(e.get("dst", ""))
    if d.startswith("observed:"):
        kind_part, _, rest = d[len("observed:"):].partition(":")       # topic / action / service
        declared = rest[rest.rfind(":") + 1:] if ":" in rest else rest
        e = {**e, "dst": f"{kind_part}:{declared}", "v2_original_dst": d}; n_flat += 1
    out.append(e)
g = {**g, "edges": out, "normalized_from_v2": {"flattened": n_flat, "dropped_topic_remapped_to": n_drop}}
json.dump(g, open(sys.argv[2], "w"), ensure_ascii=False)
print(f"평탄화 {n_flat} / topic_remapped_to 제거 {n_drop}")
