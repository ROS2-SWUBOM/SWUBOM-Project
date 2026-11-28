# Jaehee week 7 CRG work: verified outputs and limits

## 2026-11-21 update: actual E7/E13/E14 handoff analyzed

The E7 preflight and pending-language below record the earlier state. The new `seyeon_week7/README.md` contains the completed analysis using Se-yeon's 18-run handoff and the subsequently supplied project snapshot `SWUBOM-Project-feature-week6-seyeon-final (1)`, which contains the original week-7 Stage 2 files and finding-scoped dependency traversal fix. E7/E13A/E14 have 18/18 reachable findings; E13B1 has 6/6 graph-evidence-missing findings. The same-input package-dependency baseline associates all 24 findings with a control package. New E7 binding ablation and 12 exploratory GNN graphs are included there.

## Evidence and versions

- Week 6 project folder is a GitHub-style snapshot without `.git`; branch HEAD and remote recency cannot be proved from it.
- `week5_crg_v2_week5_handoff.tar.gz` contains 39 post-patch full-result files: 15 Stage 5 reports, 15 graphs, and 9 E5 input files. All 71 archive SHA-256 entries match.
- Archive analysis version is `crg-v2-week5` at commit `c5695cb`; the handoff packaging commit is `bc97bdc`. The separate v2.1 code ZIP matches the Week 6 folder's relevant implementation apart from final blank lines in two files.
- The Week 6 folder has the original 15 Stage 2 inputs; their hashes match the archived reports. E5 uses region-enriched Stage 4 input from the handoff, not the older partial validation file in the folder.

## Ground truth

`gt_raw_comparison.csv` compares Seyeon's 15 original run labels with Jaehee's independent scenario decisions. Scenario labels, manual structural reachability, and runtime effect labels match 15/15. Seyeon's source files say CRG was not seen before labeling. This is a source comparison, not independent remeasurement of the raw ROS data.

## Same-input package dependency comparison

`crg_baseline_same_raw_inputs.csv` shows that the per-run Stage 2 files contain zero dependency edges, so a dependency-only method must abstain on those inputs. No accuracy metric is valid from that comparison.

For a meaningful controlled comparison, `run_dependency_baseline.py` adds the frozen 2026-10-16 official Nav2 apt dependency snapshot to each run's Stage 2 metadata. The `nav2_bringup` apt version exactly matches the per-run package version. Each run's merged Stage 2 file, unchanged Stage 4 findings, and runtime graph are then shared by the package-only baseline and the CRG rerun. The script saves these inputs and outputs under `same_input_runs/`.

The package-only rule follows directed `exec` dependency edges from the finding package to a predeclared control package (`nav2_controller` or `nav2_velocity_smoother`). It is a **dependency association heuristic**, not a causal influence or actual control reachability claim. It associates all 18 findings across E2, E3, and E5 with a control package. CRG finds 12 critical-interface-reachable findings in E2/E3 and 6 verified-not-reachable findings in E5. All 18 CRG statuses and scores match the archived post-patch results. The October dependency snapshot is transferred to the November experiment; the matched apt version is recorded, but this is still a controlled retrospective evaluation rather than a new runtime capture.

See `crg_baseline_comparison.csv` for finding-level inputs, paths, hashes, outcomes, and scope flags. Repeated runs and findings are not independent scenarios; report the result as three controlled scenarios.

## Ablations

`crg_ablation_comparison.csv` checks the archived post-patch raw reports: removing consumer binding sends E2/E3 12/12 findings to `graph_evidence_missing`; removing the SDF region binding sends E5 6/6 there; removing scoped completeness sends E5 6/6 there. These are 24 finding-by-ablation rows.

`legacy_ablation_check.csv` independently reproduces all five old `crg-v2` raw reachable counts by censoring the frozen top-k paths. This is not a post-patch rerun. The old in-scope counts are carried from the handoff summary because its scope exclusion rule is not present as an executable record.

## E7 preflight

The sealed original `nav2_params.yaml` has DWB `FollowPath.max_vel_x=0.26` at line 146 and `FollowPath.max_speed_xy=0.26` at line 150. The official observed graph has `/controller_server` publishing `/cmd_vel_nav`; `/velocity_smoother` subscribes to `/cmd_vel_nav` and publishes `/cmd_vel`.

The current artifact consumer map binds the entire `nav2_params.yaml` basename only to `/velocity_smoother`. `e7_controller_consumer_map_preflight.json` is a **run-specific candidate**, not an approved change to the global map. With E3's Stage 4 input as a surrogate, the candidate makes the existing engine find `finding -> nav2_params.yaml -> /controller_server -> /cmd_vel_nav`. The engine's impact path stops at `/cmd_vel_nav`; the observed downstream `/velocity_smoother -> /cmd_vel` connection should be reported separately, not claimed as a CRG path. This surrogate is not an E7 result.

Adding the controller mapping globally would also attach E2/E3 file-level findings to the controller because the current map matches the basename and ignores the changed parameter key. For E7, use a per-run mapping justified by the actual diff and applied parameters, or extend the model to key-level binding and rerun old cases. E7 execution, independent runtime GT, and final E7 CRG result remain pending Seyeon's new run evidence.

## Integration and GNN preflight

`week7_jaehee_repo_overlay.zip` maps the full 72-file handoff under `experiments/week5/_handoff/jaehee/`, the path expected by the current GNN converter and Minseo references. It also includes the finding-level comparisons and a corrected copy of Euna's E5 provenance CSV pointing to that canonical location. In an isolated staging check, the existing converter generated 15 graphs, 1,035 nodes, 1,746 edges, and 18 targets (12 positive, 6 negative), and all 15 outputs were semantically equal to the Week 6 snapshot. This tests existing scenarios only; E7 conversion remains pending its graph and independent structural GT.


The provided Week 6 project folder has no `.git` directory and the downloaded project is read-only in this environment. The 39 archived results and Jaehee independent GT have not been committed to the team's remote branch here. Use the handoff archive and this artifact directory as reviewable inputs for integration into a writable Git checkout.
