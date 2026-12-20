"""Run reproducible A03 classical benchmark and D04 A*-ML comparison.

The D02 snapshot is currently labelled candidate, so outputs are explicitly
marked internal-review evidence rather than an official team-approved result.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.a02_baseline import search
from src.data_adapter import D03Dataset
from src.ml_integration import MLRoutingEngine
from src.runner import (
    ALGORITHMS,
    _edge_lookup,
    _validate_result,
    run_dataset,
    write_raw_csv,
)


ML_FIELDS = [
    "case_id", "scenario", "graph_sha", "event_signature",
    "algorithm", "objective", "repeat", "status",
    "runtime_ms", "ml_query_prepare_ms", "heuristic_prepare_ms",
    "expansions", "unique_expansions", "reopen_count", "stale_pops",
    "heuristic_calls", "ml_requests", "ml_predictions",
    "ml_fallbacks", "ml_negative_clamps", "ml_goal_shortcuts",
    "feature_extraction_calls", "feature_extraction_ms",
    "feature_extraction_avg_ms", "ml_inference_ms",
    "ml_inference_avg_ms",
    "cost", "distance_km", "eta_s", "oracle_cost", "oracle_eta_s",
    "gap_pct", "path_json", "edge_ids_json", "error",
]


def _stats(rows: list[dict], key: str) -> dict:
    values = [float(row[key]) for row in rows if row.get(key) is not None and math.isfinite(float(row[key]))]
    if not values:
        return {"count": 0, "mean": None, "median": None, "p95": None, "min": None, "max": None}
    ordered = sorted(values)
    p95 = ordered[min(len(ordered) - 1, math.ceil(0.95 * len(ordered)) - 1)]
    return {
        "count": len(values),
        "mean": statistics.fmean(values),
        "median": statistics.median(values),
        "p95": p95,
        "min": ordered[0],
        "max": ordered[-1],
    }


def _write_csv(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=ML_FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _run_ml(dataset: D03Dataset, graph_path: Path, d04_dir: Path, repeats: int) -> list[dict]:
    # Constructor verifies the D04 model, feature interface, dependency and graph hashes.
    engine = MLRoutingEngine(graph_path, d04_dir)
    edges = _edge_lookup(dataset.graph)
    signatures = {
        (str(event["case_id"]), str(event["scenario"])): event.get("event_signature")
        for event in dataset.event_manifest.get("events", [])
    }
    raw_scenarios = {}
    # The frozen D03 scenarios are represented by the verified adapter.
    for scenario in dataset.scenarios:
        raw_scenarios[(scenario.case_id, scenario.scenario)] = {
            "case_id": scenario.case_id,
            "scenario": scenario.scenario,
            "slow_directed_edges": list(scenario.slow_directed_edges),
            "closed_directed_edges": list(scenario.closed_directed_edges),
        }

    rows: list[dict] = []
    for scenario in dataset.scenarios:
        case = dataset.cases[scenario.case_id]
        start, goal = str(case["start"]), str(case["goal"])
        event = raw_scenarios[(scenario.case_id, scenario.scenario)]
        event_signature = signatures.get((scenario.case_id, scenario.scenario), "")
        for repeat in range(1, repeats + 1):
            started = time.perf_counter()
            result: dict = {}
            heuristic = None
            model = None
            status = "error"
            error = ""
            prepare_ms = None
            try:
                prepare_started = time.perf_counter()
                model, heuristic = engine.prepare_query(event, goal)
                prepare_ms = (time.perf_counter() - prepare_started) * 1000.0
                result = search(
                    dataset.graph,
                    start,
                    goal,
                    model,
                    algorithm="astar_ml",
                    ml_heuristic=heuristic,
                )
                _validate_result(
                    result,
                    model=model,
                    start=start,
                    goal=goal,
                    edges=edges,
                )
                status = result["status"]
            except Exception as exc:
                error = f"{type(exc).__name__}: {exc}"
                result = {}

            runtime_ms = (time.perf_counter() - started) * 1000.0
            counters = heuristic.get_counters() if heuristic is not None else {}
            rows.append({
                "case_id": scenario.case_id,
                "scenario": scenario.scenario,
                "graph_sha": dataset.graph_sha256,
                "event_signature": event_signature or "",
                "algorithm": "astar_ml",
                "objective": "time",
                "repeat": repeat,
                "status": status,
                "runtime_ms": runtime_ms,
                "ml_query_prepare_ms": prepare_ms,
                "heuristic_prepare_ms": result.get("heuristic_prepare_ms"),
                "expansions": result.get("expansions"),
                "unique_expansions": result.get("unique_expansions"),
                "reopen_count": result.get("reopen_count"),
                "stale_pops": result.get("stale_pops"),
                "heuristic_calls": result.get("heuristic_calls"),
                "ml_requests": counters.get("requests"),
                "ml_predictions": counters.get("model_predictions"),
                "ml_fallbacks": counters.get("nonfinite_fallbacks"),
                "ml_negative_clamps": counters.get("negative_clamps"),
                "ml_goal_shortcuts": counters.get("goal_shortcuts"),
                "feature_extraction_calls": counters.get("feature_extraction_calls"),
                "feature_extraction_ms": counters.get("feature_extraction_ms"),
                "feature_extraction_avg_ms": counters.get("feature_extraction_avg_ms"),
                "ml_inference_ms": counters.get("inference_time_ms"),
                "ml_inference_avg_ms": counters.get("inference_avg_ms"),
                "cost": result.get("cost"),
                "distance_km": result.get("distance_km"),
                "eta_s": result.get("eta_s"),
                "oracle_cost": None,
                "oracle_eta_s": None,
                "gap_pct": None,
                "path_json": json.dumps(result.get("path", []), separators=(",", ":")),
                "edge_ids_json": json.dumps(result.get("directed_edge_ids", []), separators=(",", ":")),
                "error": error,
            })
    return rows


def _summary(rows: list[dict], group_key: str) -> dict:
    grouped: dict[str, list[dict]] = {}
    for row in rows:
        grouped.setdefault(str(row[group_key]), []).append(row)
    output = {}
    for name, group in grouped.items():
        output[name] = {
            "rows": len(group),
            "statuses": dict(Counter(row["status"] for row in group)),
            "runtime_ms": _stats(group, "runtime_ms"),
            "expansions": _stats(group, "expansions"),
            "gap_pct": _stats(group, "gap_pct"),
        }
    return output


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--graph", required=True)
    parser.add_argument("--d03-dir", required=True)
    parser.add_argument("--d04-dir", required=True)
    parser.add_argument("--output-dir", default="results")
    parser.add_argument("--repeats", type=int, default=4,
                        help="Repeats for Dijkstra, A*, and Weighted A*")
    parser.add_argument("--ml-repeats", type=int, default=3,
                        help="Repeats for A*-ML; 3 gives 1,080 classical + 270 ML = 1,350 rows")
    parser.add_argument("--allow-candidate-snapshot", action="store_true")
    args = parser.parse_args()

    if args.repeats < 1 or args.ml_repeats < 1:
        raise SystemExit("--repeats and --ml-repeats must be >= 1")
    if args.ml_repeats > args.repeats:
        raise SystemExit("--ml-repeats cannot exceed --repeats because each ML row requires a matching Dijkstra oracle repeat")
    if (args.repeats, args.ml_repeats) != (4, 3):
        raise SystemExit(
            "The frozen A03 benchmark is configured for exactly 1,350 rows: "
            "use --repeats 4 --ml-repeats 3"
        )

    graph_path = Path(args.graph)
    d03_dir = Path(args.d03_dir)
    d04_dir = Path(args.d04_dir)
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)

    dataset = D03Dataset.load(
        graph_path,
        d03_dir,
        allow_candidate_snapshot=args.allow_candidate_snapshot,
        verify_checksums=True,
        strict_counts=True,
    )
    if len(dataset.cases) != 30 or len(dataset.scenarios) != 90:
        raise RuntimeError("D03 contract requires 30 OD cases and exactly 90 scenarios")

    # Classical benchmark: 90 scenarios x 3 algorithms x repeats.
    classical_rows = run_dataset(
        dataset, repeats=args.repeats, objective="time", weight=1.5
    )
    expected_classical = 90 * len(ALGORITHMS) * args.repeats
    if len(classical_rows) != expected_classical:
        raise RuntimeError(f"Classical row count mismatch: {len(classical_rows)} != {expected_classical}")
    classical_errors = [row for row in classical_rows if row["status"] == "error"]
    if classical_errors:
        raise RuntimeError(
            "Classical benchmark contains errors: "
            + "; ".join(f'{r["case_id"]}/{r["scenario"]}/{r["algorithm"]}: {r["error"]}' for r in classical_errors[:10])
        )
    classical_csv = write_raw_csv(classical_rows, out / "a03_classical_d03_90scenarios_raw.csv")

    # D04 A*-ML benchmark. Three repeats are paired with the first three
    # Dijkstra repeats, yielding the agreed 1,350 total rows:
    # 90 x 3 classical algorithms x 4 + 90 x 3 A*-ML = 1,350.
    with threadpool_limits(limits=1):
        ml_rows = _run_ml(dataset, graph_path, d04_dir, args.ml_repeats)
    expected_ml = 90 * args.ml_repeats
    if len(ml_rows) != expected_ml:
        raise RuntimeError(f"A*-ML row count mismatch: {len(ml_rows)} != {expected_ml}")
    if len(classical_rows) + len(ml_rows) != 1350:
        raise RuntimeError(
            "Frozen A03 benchmark must contain exactly 1,350 rows; got "
            f"{len(classical_rows) + len(ml_rows)}"
        )

    oracle = {
        (row["case_id"], row["scenario"], int(row["repeat"])): row
        for row in classical_rows if row["algorithm"] == "dijkstra"
    }
    for row in ml_rows:
        key = (row["case_id"], row["scenario"], int(row["repeat"]))
        baseline = oracle[key]
        row["oracle_cost"] = baseline["cost"]
        row["oracle_eta_s"] = baseline["eta_s"]
        if row["status"] == "error":
            continue
        if row["status"] != baseline["status"]:
            actual_status = row["status"]
            row["status"] = "error"
            row["error"] = f'A*-ML status {actual_status} differs from Dijkstra {baseline["status"]}'
            continue
        if row["status"] == "ok" and baseline["cost"] is not None:
            if float(baseline["cost"]) > 0:
                row["gap_pct"] = 100.0 * (float(row["cost"]) - float(baseline["cost"])) / float(baseline["cost"])
            else:
                row["gap_pct"] = 0.0 if math.isclose(float(row["cost"]), 0.0, abs_tol=1e-12) else None

    ml_errors = [row for row in ml_rows if row["status"] == "error"]
    ml_csv = out / "a03_astar_ml_d03_90scenarios_raw.csv"
    _write_csv(ml_rows, ml_csv)

    summary = {
        "status": "PASS" if not ml_errors else "FAIL",
        "benchmark_scope": "internal_candidate_snapshot",
        "snapshot_status": dataset.snapshot_metadata.get("status"),
        "graph_sha256": dataset.graph_sha256,
        "d03_freeze_id": dataset.freeze_manifest.get("freeze_id"),
        "d03_freeze_status": dataset.freeze_manifest.get("status"),
        "d03_od_pairs": len(dataset.cases),
        "d03_scenarios": len(dataset.scenarios),
        "classical_repeats": args.repeats,
        "astar_ml_repeats": args.ml_repeats,
        "classical_expected_rows": expected_classical,
        "classical_actual_rows": len(classical_rows),
        "total_expected_rows": expected_classical + expected_ml,
        "total_actual_rows": len(classical_rows) + len(ml_rows),
        "total_rows_target": 1350,
        "total_rows_target_met": (
            len(classical_rows) + len(ml_rows) == 1350
        ),
        "classical_statuses": dict(Counter(row["status"] for row in classical_rows)),
        "classical_by_algorithm": _summary(classical_rows, "algorithm"),
        "astar_ml_expected_rows": expected_ml,
        "astar_ml_actual_rows": len(ml_rows),
        "astar_ml_statuses": dict(Counter(row["status"] for row in ml_rows)),
        "astar_ml_by_scenario": _summary(ml_rows, "scenario"),
        "astar_ml_runtime_ms": _stats(ml_rows, "runtime_ms"),
        "astar_ml_expansions": _stats(ml_rows, "expansions"),
        "ml_feature_extraction_ms": _stats(ml_rows, "feature_extraction_ms"),
        "ml_feature_extraction_avg_ms": _stats(ml_rows, "feature_extraction_avg_ms"),
        "ml_inference_ms": _stats(ml_rows, "ml_inference_ms"),
        "ml_inference_avg_ms": _stats(ml_rows, "ml_inference_avg_ms"),
        "ml_prediction_count": sum(int(row.get("ml_predictions") or 0) for row in ml_rows),
        "threadpool_limit": 1,
        "astar_ml_gap_pct": _stats(ml_rows, "gap_pct"),
        "astar_ml_error_count": len(ml_errors),
        "astar_ml_errors_sample": ml_errors[:10],
        "important_note": (
            "A*-ML predictions are not guaranteed admissible; the Dijkstra comparison "
            "reports empirical path-cost gap and does not claim an optimality bound. "
            "The underlying D02 graph remains candidate/unapproved, so this run is "
            "internal review evidence, not an official approved benchmark."
        ),
        "outputs": {
            "classical_raw_csv": str(classical_csv),
            "astar_ml_raw_csv": str(ml_csv),
        },
    }
    (out / "a03_full_benchmark_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))

    if ml_errors:
        raise SystemExit(f"A*-ML benchmark has {len(ml_errors)} error rows")


if __name__ == "__main__":
    main()
