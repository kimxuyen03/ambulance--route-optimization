
"""Common execution runner for protocol-aligned A03/D05."""

import csv
import hashlib
import json
import math
import time
from pathlib import Path

import numpy as np

from src.a02_baseline import CostModel, search

from src.ml_heuristic import MLHeuristic

from src.protocol_schedule import build_schedule

from src.runner import (
    _edge_lookup,
    _validate_result
)


ABS_TOL = 1e-6
REL_TOL = 1e-8


def close(a, b):

    return math.isclose(
        float(a),
        float(b),
        rel_tol=REL_TOL,
        abs_tol=ABS_TOL
    )


def event_hash(event):

    payload = {
        "case_id": event["case_id"],
        "scenario": event["scenario"],
        "slow_directed_edges": sorted(
            event["slow_directed_edges"]
        ),
        "closed_directed_edges": sorted(
            event["closed_directed_edges"]
        )
    }

    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":")
    ).encode("utf-8")

    return hashlib.sha256(encoded).hexdigest()


# ==========================================================
# Compare finished runs against matching Dijkstra oracles
# ==========================================================

def finalize_against_oracle(
    rows,
    external_oracles=None
):

    external_oracles = external_oracles or {}

    dijkstra = {

        (
            row["case_id"],
            row["scenario"],
            row["repeat"]
        ): row

        for row in rows

        if row["algorithm"] == "Dijkstra"
    }

    # First validate Dijkstra against the independent
    # validation labels when they are available.

    for row in dijkstra.values():

        if row["correctness"] == "FAIL":
            continue

        key = (
            row["case_id"],
            row["scenario"]
        )

        if key in external_oracles:

            expected = float(
                external_oracles[key]
            )

            if (
                row["status"] != "ok"
                or not close(
                    row["eta_s"],
                    expected
                )
            ):

                row["correctness"] = "FAIL"

                row["error"] = (
                    "Dijkstra differs from "
                    "independent validation oracle"
                )

    # Compare every configuration against the Dijkstra
    # run in the same OD/scenario/repeat block.

    for row in rows:

        if row["correctness"] == "FAIL":
            continue

        key = (
            row["case_id"],
            row["scenario"],
            row["repeat"]
        )

        oracle = dijkstra.get(key)

        row["oracle_status"] = None
        row["oracle_eta_s"] = None
        row["oracle_cost"] = None
        row["gap_pct"] = None
        row["optimal_match"] = None

        if (
            oracle is None
            or oracle["correctness"] == "FAIL"
        ):

            row["correctness"] = "FAIL"

            row["error"] = (
                "Missing or invalid Dijkstra oracle"
            )

            continue

        row["oracle_status"] = oracle["status"]

        # Preserve valid no-route cases.

        if oracle["status"] == "no_route":

            if row["status"] == "no_route":

                row["correctness"] = "PASS"

            else:

                row["correctness"] = "FAIL"

                row["error"] = (
                    "Route returned for an unreachable "
                    "oracle case"
                )

            continue

        if row["status"] != "ok":

            row["correctness"] = "FAIL"

            row["error"] = (
                "Algorithm failed on a reachable case"
            )

            continue

        oracle_eta = float(oracle["eta_s"])
        actual_eta = float(row["eta_s"])

        row["oracle_eta_s"] = oracle_eta
        row["oracle_cost"] = float(oracle["cost"])

        optimal = close(
            actual_eta,
            oracle_eta
        )

        row["optimal_match"] = optimal

        if actual_eta < oracle_eta and not optimal:

            row["correctness"] = "FAIL"

            row["error"] = (
                "Result below Dijkstra oracle cost"
            )

            continue

        if (
            row["algorithm"] in {"Dijkstra", "A*"}
            and not optimal
        ):

            row["correctness"] = "FAIL"

            row["error"] = (
                "Exact algorithm differs from oracle"
            )

            continue

        if optimal:

            row["gap_pct"] = 0.0

        elif oracle_eta > 0:

            row["gap_pct"] = (
                100.0
                * (actual_eta - oracle_eta)
                / oracle_eta
            )

        else:

            row["correctness"] = "FAIL"

            row["error"] = (
                "Cannot calculate gap for zero-cost oracle"
            )

            continue

        row["correctness"] = "PASS"

    return rows


# ==========================================================
# Shared execution loop
# ==========================================================

def run_protocol(
    *,
    graph,
    cases,
    events,
    mode,
    decision,
    graph_sha256,
    ml_engine=None,
    external_oracles=None,
    expected_jobs=None
):

    started = time.perf_counter()

    cases = list(cases)
    events = list(events)

    case_map = {
        case["id"]: case
        for case in cases
    }

    event_map = {
        (event["case_id"], event["scenario"]): event
        for event in events
    }

    if len(case_map) != len(cases):

        raise ValueError("Duplicate case ID")

    if len(event_map) != len(events):

        raise ValueError("Duplicate scenario")

    jobs = build_schedule(
        event_map.keys(),
        mode,
        decision
    )

    if set(case_map) != {
        job["case_id"] for job in jobs
    }:

        raise ValueError(
            "Case and schedule membership mismatch"
        )

    if expected_jobs is not None:

        if jobs != expected_jobs:

            raise ValueError(
                "Schedule differs from frozen order"
            )

    uses_ml = any(
        job["algorithm"] == "astar_ml"
        for job in jobs
    )

    # Enforce protocol-aligned model for ML experiments.

    model_sha256 = None

    if uses_ml:

        if ml_engine is None:

            raise ValueError(
                "ML engine required for this schedule"
            )

        if ml_engine.graph is not graph:

            raise ValueError(
                "Algorithms must use the same graph object"
            )

        if ml_engine.schema["schema_version"] != (
            "d04-model-protocol-v1"
        ):

            raise ValueError(
                "Official runner requires protocol model"
            )

        if ml_engine.predictor.feature_count != 13:

            raise ValueError(
                "Expected 13-feature model"
            )

        if ml_engine.schema["graph"]["sha256"] != (
            graph_sha256
        ):

            raise ValueError(
                "ML model and graph hash mismatch"
            )

        model_sha256 = (
            ml_engine.schema["model"]["sha256"]
        )

    # Graph validation and shared edge index.

    edges = _edge_lookup(graph)

    available_ids = {
        edge.directed_edge_id
        for edge in edges.values()
    }

    for event in events:

        slow = event["slow_directed_edges"]
        closed = event["closed_directed_edges"]

        if set(slow) & set(closed):

            raise ValueError(
                "Slow and closed edges overlap"
            )

        if not (
            set(slow) | set(closed)
        ).issubset(available_ids):

            raise ValueError(
                "Scenario references unknown directed edge"
            )

    rows = []
    routes = []

    # Execute the complete schedule without dropping failures.

    for job in jobs:

        case = case_map[job["case_id"]]

        event = event_map[
            (job["case_id"], job["scenario"])
        ]

        start = case["start"]
        goal = case["goal"]

        row = {
            "run_id": job["run_id"],
            "mode": mode,
            "decision": decision,
            "case_id": job["case_id"],
            "scenario": job["scenario"],
            "algorithm": job["config_name"],
            "weight": job["weight"],
            "repeat": job["repeat"],
            "start": start,
            "goal": goal,
            "graph_sha256": graph_sha256,
            "model_sha256": model_sha256,
            "event_hash": event_hash(event),
            "event_signature":
                event.get("event_signature")
                or event.get("signature")
                or "",
            "objective": "time",
            "status": "error",
            "correctness": "FAIL",
            "error": ""
        }

        result = {}
        heuristic = None

        query_started = time.perf_counter()

        try:

            prepare_started = time.perf_counter()

            if job["algorithm"] == "astar_ml":

                cost_model, heuristic = (
                    ml_engine.prepare_query(
                        event,
                        goal
                    )
                )

            else:

                cost_model = CostModel.from_event(
                    graph,
                    event
                )

            if cost_model.objective != "time":

                raise ValueError(
                    "Unexpected routing objective"
                )

            row["query_prepare_ms"] = (
                time.perf_counter()
                - prepare_started
            ) * 1000

            # Same A02 search interface for every method.

            search_started = time.perf_counter()

            result = search(
                graph,
                start,
                goal,
                cost_model,
                algorithm=job["algorithm"],
                weight=job["weight"],
                ml_heuristic=heuristic
            )

            row["search_wall_ms"] = (
                time.perf_counter()
                - search_started
            ) * 1000

            row["query_ms"] = (
                time.perf_counter()
                - query_started
            ) * 1000

            # Route validation is outside measured query time.

            _validate_result(
                result,
                model=cost_model,
                start=start,
                goal=goal,
                edges=edges
            )

            row["status"] = result["status"]

            if row["status"] == "ok":

                for field in [
                    "cost",
                    "eta_s",
                    "distance_km"
                ]:

                    value = float(result[field])

                    if not math.isfinite(value):

                        raise ValueError(
                            f"Nonfinite route metric: {field}"
                        )

                    row[field] = value

            else:

                # No route is not automatically a failure.

                row["cost"] = None
                row["eta_s"] = None
                row["distance_km"] = None

            # A02 diagnostic counters

            for field in [
                "runtime_ms",
                "heuristic_prepare_ms",
                "expansions",
                "unique_expansions",
                "reopen_count",
                "stale_pops",
                "heuristic_calls",
                "heuristic_fallbacks",
                "negative_clamps"
            ]:

                row[field] = result.get(field)

            # A03 runtime counters

            if heuristic is not None:

                counters = heuristic.get_counters()

                row.update({
                    "ml_" + key: value

                    for key, value
                    in counters.items()
                })

                if (
                    row["status"] == "ok"
                    and start != goal
                    and counters["model_predictions"] <= 0
                ):

                    raise ValueError(
                        "ML route has no model predictions"
                    )

                # Origin prediction diagnostics.
                # This work is performed OUTSIDE query timing.

                if row["status"] == "ok":

                    diagnostic_started = (
                        time.perf_counter()
                    )

                    features = np.asarray(
                        ml_engine.extractor.vector(
                            start,
                            goal,
                            heuristic.context
                        ),
                        dtype=np.float64
                    )

                    if start == goal:

                        origin_ml = 0.0

                    elif start in heuristic.cache:

                        origin_ml = (
                            heuristic.cache[start]
                        )

                    else:

                        diagnostic_predictor = MLHeuristic(
                            ml_engine.predictor.model,
                            ml_engine.predictor.feature_order
                        )

                        origin_ml = (
                            diagnostic_predictor.estimate(
                                start,
                                goal,
                                features
                            )
                        )

                    row["h_geo_start_s"] = float(
                        features[0]
                    )

                    row["h_ml_start_s"] = float(
                        origin_ml
                    )

                    row["prediction_diagnostics_ms"] = (
                        time.perf_counter()
                        - diagnostic_started
                    ) * 1000

            row["correctness"] = "PENDING_ORACLE"

        except Exception as exc:

            row["correctness"] = "FAIL"

            row["status"] = "error"

            row["error"] = (
                f"{type(exc).__name__}: {exc}"
            )

            row.setdefault(
                "query_ms",
                (
                    time.perf_counter()
                    - query_started
                ) * 1000
            )

        rows.append(row)

        routes.append({
            "run_id": job["run_id"],
            "case_id": job["case_id"],
            "scenario": job["scenario"],
            "algorithm": job["config_name"],
            "repeat": job["repeat"],
            "path": result.get("path", []),
            "directed_edge_ids":
                result.get("directed_edge_ids", [])
        })

        print(
            f"[{job['run_id']}/{len(jobs)}] "
            f"{job['case_id']} | "
            f"{job['scenario']} | "
            f"{job['config_name']} | "
            f"repeat={job['repeat']} | "
            f"{row['correctness']}",
            flush=True
        )

    # Final oracle comparison does not run extra searches.

    finalize_against_oracle(
        rows,
        external_oracles
    )

    by_id = {
        row["run_id"]: row
        for row in rows
    }

    for route in routes:

        row = by_id[route["run_id"]]

        route["status"] = row["status"]
        route["correctness"] = row["correctness"]
        route["error"] = row["error"]

    passed = sum(
        row["correctness"] == "PASS"
        for row in rows
    )

    summary = {
        "status": (
            "PASS" if passed == len(jobs) else "FAIL"
        ),
        "mode": mode,
        "decision": decision,
        "graph_sha256": graph_sha256,
        "model_sha256": model_sha256,
        "planned_runs": len(jobs),
        "total_runs": len(rows),
        "correctness_passed": passed,
        "failed_runs": len(rows) - passed,
        "reachable_runs": sum(
            row["status"] == "ok"
            for row in rows
        ),
        "no_route_runs": sum(
            row["status"] == "no_route"
            for row in rows
        ),
        "execution_seconds":
            time.perf_counter() - started
    }

    return {
        "jobs": jobs,
        "rows": rows,
        "routes": routes,
        "summary": summary
    }


# ==========================================================
# Shared raw result writer
# ==========================================================

def save_protocol_results(
    output_dir,
    result
):

    output_dir = Path(output_dir)

    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    filenames = [
        "raw_results.csv",
        "routes.jsonl",
        "failures.jsonl",
        "execution_schedule.json",
        "execution_summary.json"
    ]

    for filename in filenames:

        if (output_dir / filename).exists():

            raise FileExistsError(
                f"Output already exists: {filename}"
            )

    rows = result["rows"]

    fields = list(dict.fromkeys(
        key
        for row in rows
        for key in row
    ))

    with (
        output_dir / "raw_results.csv"
    ).open(
        "x",
        encoding="utf-8",
        newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fields
        )

        writer.writeheader()

        writer.writerows(rows)

    with (
        output_dir / "routes.jsonl"
    ).open(
        "x",
        encoding="utf-8"
    ) as file:

        for route in result["routes"]:

            file.write(
                json.dumps(
                    route,
                    allow_nan=False
                ) + "\n"
            )

    with (
        output_dir / "failures.jsonl"
    ).open(
        "x",
        encoding="utf-8"
    ) as file:

        for row in rows:

            if row["correctness"] != "PASS":

                file.write(
                    json.dumps(
                        row,
                        allow_nan=False
                    ) + "\n"
                )

    for filename, content in [
        ("execution_schedule.json", result["jobs"]),
        ("execution_summary.json", result["summary"])
    ]:

        with (
            output_dir / filename
        ).open(
            "x",
            encoding="utf-8"
        ) as file:

            json.dump(
                content,
                file,
                indent=2,
                allow_nan=False
            )

            file.write("\n")
