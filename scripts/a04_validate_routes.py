"""Independent A04 validation of the D05 main benchmark."""
from __future__ import annotations

import argparse
import csv
import datetime
import hashlib
import heapq
import json
import math
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.a02_baseline import RoadGraph
from src.data_adapter import D03Dataset

GRAPH_SHA = "7a160ba119536bc9095976a6ed552ffb5618f334f2ea13b207da593267bda1b0"
MODEL_SHA = "ce8e59b8e19fe5ec309006a05da8778ebc975073a8c896c031244084c60b5db2"
A03_COMMIT = "ccd23734237a325377b392d6faaa83b24751c070"
EXPECTED_RUNS = 1350
CONFIGS = {
    "Dijkstra": ("dijkstra", 1.0),
    "A*": ("astar", 1.0),
    "WA*-1.5": ("weighted_astar", 1.5),
    "WA*-2.0": ("weighted_astar", 2.0),
    "A*-ML": ("astar_ml", 1.0),
}
ABS_TOL = 1e-6
REL_TOL = 1e-8


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def close(a, b) -> bool:
    return math.isclose(float(a), float(b), rel_tol=REL_TOL, abs_tol=ABS_TOL)


def number(value, field):
    if value in (None, ""):
        return None
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"Non-finite value in {field}: {value!r}")
    return result


def jsonl_records(path: Path) -> list[dict]:
    records = []
    with path.open("r", encoding="utf-8-sig") as stream:
        for line_number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path.name}:{line_number}: {exc}") from exc
            if not isinstance(value, dict):
                raise ValueError(f"{path.name}:{line_number}: expected JSON object")
            records.append(value)
    return records


def canonical_event_hash(case_id, scenario, slow, closed):
    payload = {
        "case_id": str(case_id),
        "scenario": str(scenario),
        "slow_directed_edges": sorted(slow),
        "closed_directed_edges": sorted(closed),
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def edge_index_for(graph: RoadGraph):
    return {
        (edge.source, edge.target, edge.directed_edge_id): edge
        for outgoing in graph.adjacency.values()
        for edge in outgoing
    }


def recompute_route(graph, edge_index, start, goal, path, edge_ids, slow, closed):
    if not isinstance(path, list) or not isinstance(edge_ids, list):
        raise ValueError("Route path and directed_edge_ids must be arrays")
    if not path or path[0] != start or path[-1] != goal:
        raise ValueError("Route does not connect the frozen start and goal")
    if len(edge_ids) != len(path) - 1:
        raise ValueError("Directed edge count does not equal node count minus one")

    distance_km = 0.0
    eta_s = 0.0
    for index, edge_id in enumerate(edge_ids):
        source, target = str(path[index]), str(path[index + 1])
        edge = edge_index.get((source, target, str(edge_id)))
        if edge is None:
            raise ValueError(f"Unknown/reversed directed edge {source}->{target}: {edge_id}")
        if edge_id in closed:
            raise ValueError(f"Route uses closed directed edge {edge_id}")
        speed = 12.0 if edge_id in slow else 40.0
        distance_km += float(edge.distance_km)
        eta_s += float(edge.distance_km) / speed * 3600.0
    return {"distance_km": distance_km, "eta_s": eta_s, "cost": eta_s}


def independent_dijkstra(graph, start, goal, slow, closed):
    """Fresh Dijkstra implementation, independent of the benchmark search call."""
    if start not in graph.nodes or goal not in graph.nodes:
        raise ValueError("Frozen OD references a node absent from the graph")
    distance = {start: 0.0}
    queue = [(0.0, start)]
    settled = set()
    while queue:
        cost, node = heapq.heappop(queue)
        if node in settled:
            continue
        if cost > distance.get(node, math.inf) + ABS_TOL:
            continue
        settled.add(node)
        if node == goal:
            return cost
        for edge in graph.adjacency.get(node, ()):
            edge_id = edge.directed_edge_id
            if edge_id in closed:
                continue
            speed = 12.0 if edge_id in slow else 40.0
            candidate = cost + float(edge.distance_km) / speed * 3600.0
            if candidate + ABS_TOL < distance.get(edge.target, math.inf):
                distance[edge.target] = candidate
                heapq.heappush(queue, (candidate, edge.target))
    return None


def stats(values):
    values = [float(v) for v in values if v is not None and math.isfinite(float(v))]
    if not values:
        return {"count": 0, "mean": None, "median": None, "p95": None, "min": None, "max": None}
    ordered = sorted(values)
    p95 = ordered[max(0, min(len(ordered) - 1, math.ceil(0.95 * len(ordered)) - 1))]
    return {
        "count": len(values),
        "mean": statistics.fmean(values),
        "median": statistics.median(values),
        "p95": p95,
        "min": ordered[0],
        "max": ordered[-1],
    }


def render_markdown(report):
    lines = [
        "# A04 — Independent Route Validation",
        "",
        f"- Status: **{report['status']}**",
        f"- Generated (UTC): {report['generated_at_utc']}",
        f"- A03 release commit: {report['provenance']['a03_release_commit']}",
        f"- Graph SHA-256: {report['provenance']['graph_sha256']}",
        f"- D04 model SHA-256: {report['provenance']['model_sha256']}",
        "",
        "## 1. Coverage",
        "",
        "| Item | Count |",
        "|---|---:|",
        f"| Raw result rows | {report['coverage']['raw_rows']} |",
        f"| Stored route records | {report['coverage']['route_records']} |",
        f"| Frozen schedule rows | {report['coverage']['schedule_rows']} |",
        f"| OD/scenario pairs | {report['coverage']['od_scenario_pairs']} |",
        f"| Reachable records | {report['coverage']['reachable_records']} |",
        f"| No-route records | {report['coverage']['no_route_records']} |",
        f"| Failed records | {report['coverage']['failed_records']} |",
        "",
        "## 2. Results by configuration",
        "",
        "| Configuration | Rows | OK | No route | Route checks | Optimal matches | Mean gap (%) | P95 gap (%) | Max gap (%) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name, item in report["by_algorithm"].items():
        gap = item["gap_pct"]
        lines.append(
            f"| {name} | {item['rows']} | {item['reachable']} | {item['no_route']} "
            f"| {item['route_checks_passed']} | {item['optimal_matches']} "
            f"| {gap['mean']} | {gap['p95']} | {gap['max']} |"
        )
    lines += [
        "",
        "## 3. Timing and search diagnostics",
        "",
        "| Configuration | Query median (ms) | Query P95 (ms) | Search median (ms) | Mean expansions |",
        "|---|---:|---:|---:|---:|",
    ]
    for name, item in report["by_algorithm"].items():
        lines.append(
            f"| {name} | {item['query_ms']['median']} | {item['query_ms']['p95']} "
            f"| {item['search_wall_ms']['median']} | {item['expansions']['mean']} |"
        )
    ml = report["ml_diagnostics"]
    lines += [
        "",
        "## 4. A*-ML timing and cache reference",
        "",
        f"- Heuristic requests: {ml['heuristic_requests']}",
        f"- Model predictions: {ml['model_predictions']}",
        f"- Cache hits: {ml['cache_hits']}",
        f"- Cache-hit ratio: {ml['cache_hit_ratio_pct']}%",
        f"- Total inference time: {ml['inference_time_ms']} ms",
        f"- Total feature extraction time: {ml['feature_extraction_ms']} ms",
        f"- Non-finite fallbacks: {ml['nonfinite_fallbacks']}",
        f"- Negative clamps: {ml['negative_clamps']}",
        f"- D05 sampled peak RSS: {report['resource_reference']['sampled_peak_rss_mib']} MiB",
        "",
        "D05 has cache-on counters but no matched cache-disabled control; these counters "
        "do not establish a causal wall-clock speed-up or cache-only memory footprint.",
        "",
        "## 5. Limitations",
        "",
        "- A*-ML is approximate. D04 does not guarantee heuristic admissibility, optimality, or a formal suboptimality bound.",
        "- D05's Gate record discloses historical exposure of the same hospital holdout in earlier A03 runs; it is not a pristine unseen test set.",
        "- Traffic conditions are simulated; results are not observed real-world ambulance ETA.",
        "- No-route is a valid outcome and is retained; failed or mismatched rows are not silently dropped.",
        "",
        "## 6. Validation issues",
        "",
    ]
    if report["issues"]:
        lines.extend(f"- {issue}" for issue in report["issues"][:200])
        if len(report["issues"]) > 200:
            lines.append(f"- Plus {len(report['issues']) - 200} more issue(s); see JSON.")
    else:
        lines.append("No validation issues.")
    lines.append("")
    return "\n".join(lines)


def run_validation(graph_path: Path, d03_dir: Path, d05_dir: Path, output_dir: Path):
    main_dir = d05_dir / "main_go"
    required = [
        d05_dir / "D05_delivery_manifest.json",
        d05_dir / "gate_record.approved.json",
        d05_dir / "metadata.approved.json",
        d05_dir / "main_verification.json",
        main_dir / "execution_manifest.json",
        main_dir / "execution_summary.json",
        main_dir / "execution_environment.json",
        main_dir / "execution_schedule.json",
        main_dir / "raw_results.csv",
        main_dir / "routes.jsonl",
        main_dir / "failures.jsonl",
        main_dir / "prediction_metrics.json",
    ]
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        raise FileNotFoundError("Missing D05 evidence: " + ", ".join(missing))

    read_json = lambda path: json.loads(path.read_text(encoding="utf-8-sig"))
    manifest = read_json(d05_dir / "D05_delivery_manifest.json")
    gate = read_json(d05_dir / "gate_record.approved.json")
    metadata = read_json(d05_dir / "metadata.approved.json")
    main_verification = read_json(d05_dir / "main_verification.json")
    execution_manifest = read_json(main_dir / "execution_manifest.json")
    execution_summary = read_json(main_dir / "execution_summary.json")
    environment = read_json(main_dir / "execution_environment.json")
    prediction_metrics = read_json(main_dir / "prediction_metrics.json")

    issues = []
    def require(condition, message):
        if not condition:
            issues.append(message)

    require(manifest.get("status") == "completed", "D05 delivery manifest is not completed")
    require(manifest.get("verification_status") == "PASS", "D05 verification status is not PASS")
    require(manifest.get("independent_a04_review") == "pending", "D05 A04 review status was not pending at intake")
    require(gate.get("status") == "approved" and gate.get("decision") == "GO", "Approved D05 GO gate is missing")
    require(bool(gate.get("held_out_exposure_review")), "Gate lacks held-out exposure disclosure")
    require(metadata.get("status") == "approved", "D05 graph metadata is not approved")
    require(metadata.get("sha256", "").lower() == GRAPH_SHA, "Approved graph metadata hash mismatch")
    require(manifest.get("a03_release_commit") == A03_COMMIT, "D05 does not reference the expected A03 release")
    require(manifest.get("model_sha256") == MODEL_SHA, "D05 model hash differs from D04 protocol model")

    actual_graph_hash = sha256_file(graph_path)
    require(actual_graph_hash == GRAPH_SHA, "Actual frozen graph SHA-256 mismatch")
    require(manifest.get("graph_sha256") == actual_graph_hash, "D05 manifest graph hash mismatch")

    dataset = D03Dataset.load(
        graph_path, d03_dir, allow_candidate_snapshot=True,
        verify_checksums=True, strict_counts=True
    )
    graph = dataset.graph
    edges = edge_index_for(graph)
    scenario_map = {(s.case_id, s.scenario): s for s in dataset.scenarios}
    signatures = {
        (str(e["case_id"]), str(e["scenario"])): str(e.get("event_signature", ""))
        for e in dataset.event_manifest.get("events", [])
    }

    # Verify D05 output files using its own immutable execution manifest.
    expected_hashes = execution_manifest.get("output_checksums", {})
    verified_hashes = {}
    for filename in [
        "execution_environment.json", "execution_schedule.json",
        "execution_summary.json", "failures.jsonl", "prediction_metrics.json",
        "raw_results.csv", "routes.jsonl",
    ]:
        actual = sha256_file(main_dir / filename)
        verified_hashes[filename] = actual
        require(expected_hashes.get(filename, "").lower() == actual,
                f"D05 artifact checksum mismatch: {filename}")

    with (main_dir / "raw_results.csv").open("r", encoding="utf-8-sig", newline="") as stream:
        raw_rows = list(csv.DictReader(stream))
    route_rows = jsonl_records(main_dir / "routes.jsonl")
    schedule = read_json(main_dir / "execution_schedule.json")
    failure_lines = [line for line in (main_dir / "failures.jsonl").read_text(encoding="utf-8-sig").splitlines() if line.strip()]

    require(len(raw_rows) == EXPECTED_RUNS, f"Expected {EXPECTED_RUNS} raw rows, found {len(raw_rows)}")
    require(len(route_rows) == EXPECTED_RUNS, f"Expected {EXPECTED_RUNS} route records, found {len(route_rows)}")
    require(len(schedule) == EXPECTED_RUNS, f"Expected {EXPECTED_RUNS} schedule rows, found {len(schedule)}")
    require(not failure_lines, f"D05 failure log contains {len(failure_lines)} record(s)")

    def as_int(value, field):
        result = int(value)
        if float(value) != result:
            raise ValueError(f"Non-integral {field}: {value!r}")
        return result

    raw_by_id, route_by_id, schedule_by_id = {}, {}, {}
    for label, records, target in [
        ("raw", raw_rows, raw_by_id),
        ("route", route_rows, route_by_id),
        ("schedule", schedule, schedule_by_id),
    ]:
        for record in records:
            key = as_int(record["run_id"], f"{label}.run_id")
            if key in target:
                issues.append(f"Duplicate {label} run_id {key}")
            target[key] = record

    expected_ids = set(range(1, EXPECTED_RUNS + 1))
    require(set(raw_by_id) == expected_ids, "Raw run IDs are not exactly 1..1350")
    require(set(route_by_id) == expected_ids, "Route run IDs are not exactly 1..1350")
    require(set(schedule_by_id) == expected_ids, "Schedule run IDs are not exactly 1..1350")

    # Independent Dijkstra oracle for each frozen OD/scenario pair.
    oracles = {}
    for key, scenario in scenario_map.items():
        case = dataset.cases[key[0]]
        oracles[key] = independent_dijkstra(
            graph, str(case["start"]), str(case["goal"]),
            set(scenario.slow_directed_edges), set(scenario.closed_directed_edges)
        )
    require(len(oracles) == 90, f"Expected 90 frozen OD/scenario pairs, found {len(oracles)}")

    status_counts = {name: Counter() for name in CONFIGS}
    gaps = defaultdict(list)
    timings = defaultdict(lambda: defaultdict(list))
    optimal_counts = Counter()
    block_configs = defaultdict(set)
    route_checks_passed = 0
    ml_counts = Counter()
    ml_times = Counter()

    for run_id in sorted(expected_ids & set(raw_by_id) & set(route_by_id) & set(schedule_by_id)):
        row, route, job = raw_by_id[run_id], route_by_id[run_id], schedule_by_id[run_id]
        name = str(row.get("algorithm", ""))
        if name not in CONFIGS:
            issues.append(f"run_id={run_id}: unknown config {name!r}")
            continue
        status_counts[name][str(row.get("status", ""))] += 1
        try:
            internal, weight = CONFIGS[name]
            case_id, scenario_name, repeat = str(row["case_id"]), str(row["scenario"]), as_int(row["repeat"], "repeat")
            identity = (case_id, scenario_name, repeat)
            if identity[:2] not in scenario_map:
                raise ValueError("Unknown frozen OD/scenario")
            if (str(job["case_id"]), str(job["scenario"]), as_int(job["repeat"], "schedule.repeat")) != identity:
                raise ValueError("Schedule identity differs from raw record")
            if job.get("config_name") != name or job.get("algorithm") != internal:
                raise ValueError("Schedule configuration differs from raw record")
            if not close(job.get("weight"), weight) or not close(row.get("weight"), weight):
                raise ValueError("Algorithm weight differs from frozen configuration")
            if row.get("objective") != "time":
                raise ValueError("Unexpected objective; A04 expects time")
            case = dataset.cases[case_id]
            scenario = scenario_map[identity[:2]]
            start, goal = str(case["start"]), str(case["goal"])
            if row.get("start") != start or row.get("goal") != goal:
                raise ValueError("Raw start/goal differs from frozen D03")
            if row.get("graph_sha256") != actual_graph_hash:
                raise ValueError("Raw graph hash mismatch")
            if row.get("model_sha256") != MODEL_SHA:
                raise ValueError("Raw model hash mismatch")
            event_hash = canonical_event_hash(
                case_id, scenario_name,
                list(scenario.slow_directed_edges), list(scenario.closed_directed_edges)
            )
            if row.get("event_hash") != event_hash:
                raise ValueError("Event hash differs from frozen D03 event")
            expected_signature = signatures.get(identity[:2], "")
            recorded_signature = str(row.get("event_signature", "") or "").strip()
            # D05 v1 may omit the optional event_signature column value.
            # The required canonical event_hash above still binds every event field;
            # compare the additional signature whenever the runner actually stored it.
            if recorded_signature and expected_signature and recorded_signature != expected_signature:
                raise ValueError("Event signature differs from frozen D03 manifest")
            if row.get("correctness") != "PASS":
                raise ValueError(f"D05 correctness is {row.get('correctness')!r}")
            if route.get("case_id") != case_id or route.get("scenario") != scenario_name:
                raise ValueError("Route OD/scenario differs from raw result")
            if route.get("algorithm") != name or as_int(route["repeat"], "route.repeat") != repeat:
                raise ValueError("Route algorithm/repeat differs from raw result")
            if route.get("status") != row.get("status"):
                raise ValueError("Route status differs from raw result")
            if route.get("correctness") != "PASS" or route.get("error") not in ("", None):
                raise ValueError("Stored route is marked failed or contains an error")

            oracle = oracles[identity[:2]]
            if oracle is None:
                if row.get("status") != "no_route":
                    raise ValueError("Algorithm found a route but independent Dijkstra found none")
                if route.get("path") or route.get("directed_edge_ids"):
                    raise ValueError("No-route record contains route data")
                if row.get("oracle_status") != "no_route":
                    raise ValueError("No-route oracle status mismatch")
                if row.get("optimal_match") not in ("", None):
                    raise ValueError("No-route record has an optimal-match flag")
            else:
                if row.get("status") != "ok":
                    raise ValueError("Algorithm says no-route but independent Dijkstra found a route")
                metrics = recompute_route(
                    graph, edges, start, goal, route.get("path"), route.get("directed_edge_ids"),
                    set(scenario.slow_directed_edges), set(scenario.closed_directed_edges)
                )
                for field, expected in [
                    ("cost", metrics["cost"]), ("eta_s", metrics["eta_s"]),
                    ("distance_km", metrics["distance_km"]),
                    ("oracle_cost", oracle), ("oracle_eta_s", oracle),
                ]:
                    actual = number(row.get(field), field)
                    if actual is None or not close(actual, expected):
                        raise ValueError(f"{field} mismatch: reported={actual}, recomputed={expected}")
                if row.get("oracle_status") != "ok":
                    raise ValueError("Reachable oracle status mismatch")
                gap = 100.0 * (metrics["eta_s"] - oracle) / oracle if oracle > 0 else 0.0
                if gap < -1e-7:
                    raise ValueError("Returned path is cheaper than independent Dijkstra oracle")
                if not close(row.get("gap_pct"), gap):
                    raise ValueError(f"Gap mismatch: reported={row.get('gap_pct')}, recomputed={gap}")
                optimal = close(metrics["eta_s"], oracle)
                if str(row.get("optimal_match", "")).lower() != str(optimal).lower():
                    raise ValueError("Optimal-match flag differs from independent oracle")
                if name in ("Dijkstra", "A*") and not optimal:
                    raise ValueError(f"{name} does not match independent optimum")
                gaps[name].append(gap)
                if optimal:
                    optimal_counts[name] += 1

            # Count every successfully validated record, including valid no-route cases.
            route_checks_passed += 1
            block_configs[(case_id, scenario_name, repeat)].add(name)
            for field in ["query_prepare_ms", "search_wall_ms", "query_ms", "runtime_ms", "expansions", "reopen_count", "stale_pops"]:
                value = number(row.get(field), field)
                if value is not None:
                    if value < 0:
                        raise ValueError(f"Negative {field}")
                    timings[name][field].append(value)

            if name == "A*-ML":
                for field in [
                    "ml_requests", "ml_model_predictions", "ml_cache_hits",
                    "ml_predictor_requests", "ml_cache_entries",
                    "ml_nonfinite_fallbacks", "ml_negative_clamps",
                    "ml_goal_shortcuts", "ml_feature_extraction_calls",
                ]:
                    value = number(row.get(field), field)
                    if value is not None:
                        ml_counts[field] += int(value)
                for field in ["ml_inference_time_ms", "ml_feature_extraction_ms", "ml_event_prepare_ms"]:
                    value = number(row.get(field), field)
                    if value is not None:
                        ml_times[field] += value
        except Exception as exc:
            issues.append(f"run_id={run_id}: {type(exc).__name__}: {exc}")

    for name in CONFIGS:
        require(status_counts[name].get("ok", 0) == 261, f"{name}: expected 261 reachable runs")
        require(status_counts[name].get("no_route", 0) == 9, f"{name}: expected 9 no-route runs")
        require(status_counts[name].get("error", 0) == 0, f"{name}: unexpected error rows")
        require(sum(status_counts[name].values()) == 270, f"{name}: expected 270 rows")

    for key, names in block_configs.items():
        missing_configs = set(CONFIGS) - names
        if missing_configs:
            issues.append(f"Block {key} missing configurations {sorted(missing_configs)}")
    require(len(block_configs) == 270, f"Expected 270 OD/scenario/repeat blocks, found {len(block_configs)}")

    by_algorithm = {}
    for name in CONFIGS:
        by_algorithm[name] = {
            "rows": sum(status_counts[name].values()),
            "reachable": status_counts[name].get("ok", 0),
            "no_route": status_counts[name].get("no_route", 0),
            "error": status_counts[name].get("error", 0),
            "route_checks_passed": len(gaps[name]),
            "optimal_matches": optimal_counts[name],
            "gap_pct": stats(gaps[name]),
            "query_prepare_ms": stats(timings[name]["query_prepare_ms"]),
            "search_wall_ms": stats(timings[name]["search_wall_ms"]),
            "query_ms": stats(timings[name]["query_ms"]),
            "runtime_ms": stats(timings[name]["runtime_ms"]),
            "expansions": stats(timings[name]["expansions"]),
            "reopen_count": stats(timings[name]["reopen_count"]),
            "stale_pops": stats(timings[name]["stale_pops"]),
        }

    requests = int(ml_counts["ml_requests"])
    cache_hits = int(ml_counts["ml_cache_hits"])
    ml_diagnostics = {
        "heuristic_requests": requests,
        "model_predictions": int(ml_counts["ml_model_predictions"]),
        "predictor_requests": int(ml_counts["ml_predictor_requests"]),
        "cache_hits": cache_hits,
        "cache_entries_sum_per_query": int(ml_counts["ml_cache_entries"]),
        "cache_hit_ratio_pct": round(100.0 * cache_hits / requests, 6) if requests else None,
        "nonfinite_fallbacks": int(ml_counts["ml_nonfinite_fallbacks"]),
        "negative_clamps": int(ml_counts["ml_negative_clamps"]),
        "goal_shortcuts": int(ml_counts["ml_goal_shortcuts"]),
        "feature_extraction_calls": int(ml_counts["ml_feature_extraction_calls"]),
        "inference_time_ms": round(ml_times["ml_inference_time_ms"], 6),
        "feature_extraction_ms": round(ml_times["ml_feature_extraction_ms"], 6),
        "event_prepare_ms": round(ml_times["ml_event_prepare_ms"], 6),
    }

    require(execution_summary.get("status") == "PASS" and execution_summary.get("decision") == "GO",
            "D05 execution summary is not PASS/GO")
    require(execution_summary.get("total_runs") == EXPECTED_RUNS, "D05 summary total_runs mismatch")
    require(execution_summary.get("correctness_passed") == EXPECTED_RUNS, "D05 summary correctness count mismatch")
    require(execution_summary.get("failed_runs") == 0, "D05 summary reports failed runs")
    require(execution_summary.get("reachable_runs") == 1305, "D05 summary reachable count mismatch")
    require(execution_summary.get("no_route_runs") == 45, "D05 summary no-route count mismatch")
    require(main_verification.get("status") == "PASS" and main_verification.get("total_runs") == EXPECTED_RUNS,
            "D05 main verification record is not PASS/1350")

    output_dir.mkdir(parents=True, exist_ok=True)
    report = {
        "report_id": "ambulance-a04-independent-validation-v1",
        "task": "A04",
        "status": "PASS" if not issues else "FAIL",
        "generated_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "provenance": {
            "a03_release_commit": manifest.get("a03_release_commit"),
            "graph_sha256": actual_graph_hash,
            "model_sha256": manifest.get("model_sha256"),
            "d03_test_freeze_manifest_sha256": manifest.get("test_freeze_manifest_sha256"),
            "gate_record_sha256": manifest.get("gate_record_sha256"),
            "raw_results_sha256": verified_hashes.get("raw_results.csv"),
            "routes_sha256": verified_hashes.get("routes.jsonl"),
            "schedule_sha256": verified_hashes.get("execution_schedule.json"),
            "execution_manifest_sha256": sha256_file(main_dir / "execution_manifest.json"),
        },
        "coverage": {
            "raw_rows": len(raw_rows),
            "route_records": len(route_rows),
            "schedule_rows": len(schedule),
            "od_scenario_pairs": len(oracles),
            "reachable_records": sum(1 for r in raw_rows if r.get("status") == "ok"),
            "no_route_records": sum(1 for r in raw_rows if r.get("status") == "no_route"),
            "failed_records": sum(1 for r in raw_rows if r.get("status") == "error"),
            "distinct_od_scenario_repeat_blocks": len(block_configs),
        },
        "checks": {
            "d05_output_checksums_verified": len(verified_hashes),
            "route_records_passed": route_checks_passed,
            "independent_dijkstra_pairs_checked": len(oracles),
            "directed_edge_direction_and_closure": "PASS" if not issues else "ISSUES",
        },
        "by_algorithm": by_algorithm,
        "ml_diagnostics": ml_diagnostics,
        "resource_reference": {
            "python": environment.get("python"),
            "cpu_thread_limit": environment.get("cpu_thread_limit"),
            "sampled_peak_rss_mib": environment.get("sampled_peak_rss_mib"),
            "d05_total_execution_seconds": execution_summary.get("total_execution_seconds"),
            "cache_comparison": "No matched cache-disabled control; no causal cache speedup or cache-only memory claim.",
        },
        "prediction_metrics_reference": prediction_metrics,
        "research_integrity": {
            "gate_decision": gate.get("decision"),
            "historical_holdout_exposure_disclosed": bool(gate.get("held_out_exposure_review")),
            "test_set_is_pristine_unseen": False,
            "traffic_is_simulated": True,
            "ml_admissibility_guaranteed": False,
            "ml_optimality_guaranteed": False,
        },
        "issues": issues,
    }
    (output_dir / "a04_validation_report.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    (output_dir / "A04_ROUTE_VALIDATION_REPORT.md").write_text(
        render_markdown(report), encoding="utf-8"
    )
    return report


def main():
    parser = argparse.ArgumentParser(description="Independently validate all D05 main routes for A04.")
    parser.add_argument("--graph", required=True, type=Path)
    parser.add_argument("--d03-dir", required=True, type=Path)
    parser.add_argument("--d05-dir", required=True, type=Path)
    parser.add_argument("--output-dir", type=Path, default=Path("results/a04"))
    args = parser.parse_args()
    try:
        report = run_validation(args.graph, args.d03_dir, args.d05_dir, args.output_dir)
    except Exception as exc:
        print(f"A04 validation could not complete: {type(exc).__name__}: {exc}")
        return 2
    print(json.dumps({
        "status": report["status"],
        "coverage": report["coverage"],
        "checks": report["checks"],
        "issues": report["issues"][:30],
    }, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
