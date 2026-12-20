
import csv
import hashlib
import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

D04 = (
    ROOT.parent
    / "ambulance-d04-protocol-v1"
)

A03 = (
    ROOT
    / "docs"
    / "a03"
    / "common_runner_pilot"
)


def read_json(path):

    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )


def sha256(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def read_csv(path):

    with path.open(
        encoding="utf-8-sig",
        newline=""
    ) as file:

        return list(csv.DictReader(file))


def read_routes(path):

    return [

        json.loads(line)

        for line in path.read_text(
            encoding="utf-8"
        ).splitlines()

        if line.strip()
    ]


def main():

    print("=" * 60)
    print("A03 COMMON RUNNER PILOT COMPARISON")
    print("=" * 60)

    d04_summary = read_json(
        D04 / "pilot_summary.json"
    )

    a03_summary = read_json(
        A03 / "execution_summary.json"
    )

    a03_manifest = read_json(
        A03 / "execution_manifest.json"
    )

    d04_protocol = read_json(
        D04 / "pilot_protocol.json"
    )

    # 1. Verify both pilot summaries

    assert d04_summary["status"] == "PASS"
    assert a03_summary["status"] == "PASS"

    assert d04_summary["total_runs"] == 45
    assert a03_summary["total_runs"] == 45

    assert a03_summary["correctness_passed"] == 45

    assert not d04_summary["test_data_loaded"]
    assert not a03_summary["test_data_loaded"]

    assert d04_summary["graph_sha256"] == (
        a03_summary["graph_sha256"]
    )

    assert d04_summary["model_sha256"] == (
        a03_summary["model_sha256"]
    )

    print("Shared graph and model identity: PASS")

    # 2. Verify integrity of all outputs

    for filename, expected in (
        d04_summary["output_checksums"].items()
    ):

        assert sha256(
            D04 / filename
        ) == expected

    for filename, expected in (
        a03_manifest["output_checksums"].items()
    ):

        assert sha256(
            A03 / filename
        ) == expected

    for filename, expected in (
        a03_summary["source_checksums"].items()
    ):

        assert sha256(
            ROOT / filename
        ) == expected

    print("Output and source checksums: PASS")

    # 3. Verify identical experiment schedules

    a03_schedule = read_json(
        A03 / "execution_schedule.json"
    )

    assert a03_schedule == d04_protocol["jobs"]

    print("Exact execution schedule: PASS")

    # 4. Load and compare all stored routes

    d04_routes = read_routes(
        D04 / "pilot_routes.jsonl"
    )

    a03_routes = read_routes(
        A03 / "routes.jsonl"
    )

    assert len(d04_routes) == 45
    assert len(a03_routes) == 45

    d04_route_map = {
        row["run_id"]: row
        for row in d04_routes
    }

    a03_route_map = {
        row["run_id"]: row
        for row in a03_routes
    }

    assert len(d04_route_map) == 45
    assert len(a03_route_map) == 45

    assert (
        set(d04_route_map)
        == set(a03_route_map)
    )

    route_fields = [
        "case_id",
        "scenario",
        "algorithm",
        "status",
        "correctness",
        "path",
        "directed_edge_ids"
    ]

    for run_id in d04_route_map:

        a = d04_route_map[run_id]
        b = a03_route_map[run_id]

        for field in route_fields:

            assert a[field] == b[field], (
                f"Run {run_id}: "
                f"route field {field} differs"
            )

    print("Exact route and directed edge match: PASS")

    # 5. Load numerical results

    d04_results = read_csv(
        D04 / "pilot_results.csv"
    )

    a03_results = read_csv(
        A03 / "raw_results.csv"
    )

    assert len(d04_results) == 45
    assert len(a03_results) == 45

    d04_map = {
        int(row["run_id"]): row
        for row in d04_results
    }

    a03_map = {
        int(row["run_id"]): row
        for row in a03_results
    }

    assert len(d04_map) == 45
    assert len(a03_map) == 45

    assert set(d04_map) == set(a03_map)

    exact_fields = [
        "case_id",
        "scenario",
        "algorithm",
        "weight",
        "repeat",
        "start",
        "goal",
        "status",
        "correctness",
        "optimal_match",
        "expansions",
        "unique_expansions",
        "reopen_count",
        "stale_pops",
        "heuristic_calls",
        "heuristic_fallbacks",
        "negative_clamps"
    ]

    numeric_fields = [
        "eta_s",
        "distance_km",
        "cost",
        "oracle_eta_s",
        "gap_pct"
    ]

    ml_fields = [
        "ml_requests",
        "ml_predictor_requests",
        "ml_model_predictions",
        "ml_cache_hits",
        "ml_cache_entries",
        "ml_goal_shortcuts",
        "ml_nonfinite_fallbacks",
        "ml_negative_clamps",
        "ml_feature_extraction_calls"
    ]

    max_differences = {

        field: 0.0

        for field in numeric_fields
    }

    ml_runs_checked = 0

    for run_id in sorted(d04_map):

        a = d04_map[run_id]
        b = a03_map[run_id]

        for field in exact_fields:

            assert a[field] == b[field], (
                f"Run {run_id}: {field} differs"
            )

        for field in numeric_fields:

            x = float(a[field])
            y = float(b[field])

            difference = abs(x - y)

            max_differences[field] = max(
                max_differences[field],
                difference
            )

            assert math.isclose(
                x,
                y,
                rel_tol=1e-8,
                abs_tol=1e-6
            ), (
                f"Run {run_id}: {field} differs"
            )

        if a["algorithm"] == "A*-ML":

            ml_runs_checked += 1

            for field in ml_fields:

                assert a[field] == b[field], (
                    f"Run {run_id}: {field} differs"
                )

    assert ml_runs_checked == 9

    print("ETA, distance and gap consistency: PASS")
    print("Node expansion and reopen counters: PASS")
    print("ML prediction and cache counters: PASS")

    # 6. Save comparison evidence

    report = {
        "status": "PASS",
        "scope": "validation_only",
        "graph_sha256":
            a03_summary["graph_sha256"],
        "model_sha256":
            a03_summary["model_sha256"],
        "runs_compared": 45,
        "ml_runs_compared": 9,
        "exact_schedule_match": True,
        "exact_route_match": True,
        "exact_directed_edge_match": True,
        "exact_expansion_match": True,
        "exact_ml_counter_match": True,
        "max_numeric_differences":
            max_differences,
        "d04_execution_seconds":
            d04_summary["total_execution_seconds"],
        "a03_execution_seconds":
            a03_summary["total_execution_seconds"],
        "d04_peak_ram_mib":
            d04_summary["sampled_peak_rss_mib"],
        "a03_peak_ram_mib":
            a03_summary["sampled_peak_rss_mib"],
        "a03_pilot_summary_sha256":
            sha256(A03 / "execution_summary.json"),
        "source_checksums":
            a03_summary["source_checksums"],
        "test_data_loaded": False
    }

    output = (
        ROOT
        / "docs"
        / "a03"
        / "common_runner_pilot_comparison.json"
    )

    output.write_text(
        json.dumps(
            report,
            indent=2,
            allow_nan=False
        ) + "\n",
        encoding="utf-8"
    )

    print("=" * 60)
    print("Runs compared: 45")
    print("ML runs compared: 9")
    print("Exact route match: True")
    print("Exact expansion match: True")
    print("Exact ML counter match: True")

    print(
        "Maximum ETA difference (s):",
        max_differences["eta_s"]
    )

    print(
        "Maximum gap difference (%):",
        max_differences["gap_pct"]
    )

    print("Test data loaded: False")
    print("Saved:", output)
    print("A03 AND D04 PILOT PARITY PASSED")


if __name__ == "__main__":
    main()
