#!/usr/bin/env python3
"""Render a reproducible E1-E5 comparison figure from verified run records."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
source = ROOT / "experiments/week5/_integrated/seyeon_e1_e5_summary.json"
target = ROOT / "experiments/week5/_integrated/seyeon_e1_e5_comparison.png"


def main():
    data = json.loads(source.read_text())
    rows = data["rows"]
    experiments = ["E1", "E2", "E3", "E4", "E5"]
    assert len(rows) == 15
    colors = ["#64748b", "#64748b", "#d97706", "#64748b", "#2563eb"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.7), layout="constrained")
    metrics = [("cmd_vel_positive_linear_p95", "Positive /cmd_vel p95 (m/s)", 0.29),
               ("goal_time_s", "First goal completion (s)", 60)]
    for axis, (key, title, ceiling) in zip(axes, metrics):
        for index, experiment in enumerate(experiments):
            values = [row[key] for row in rows if row["experiment_id"] == experiment]
            assert len(values) == 3 and all(value is not None for value in values)
            axis.bar(index, sum(values) / 3, color=colors[index], width=0.62, alpha=0.85)
            axis.scatter([index - 0.12, index, index + 0.12], values,
                         s=18, color="#111827", zorder=3)
        axis.set_xticks(range(5), experiments)
        axis.set_ylim(0, ceiling)
        axis.set_title(title)
        axis.grid(axis="y", alpha=0.22)
        axis.set_axisbelow(True)
    fig.suptitle("Week 5 Nav2 controlled runs (3 valid runs per condition)", fontsize=13)
    fig.supxlabel("E3: 30% velocity limit; E5: IMU-only change. Invalid attempts excluded.",
                  fontsize=8, color="#475569")
    fig.savefig(target, dpi=160, bbox_inches="tight")
    plt.close(fig)
    print(target)


if __name__ == "__main__":
    main()
