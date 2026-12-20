import csv
import hashlib
import json
import math
import sys
from pathlib import Path
from collections import Counter


DOCS = Path.home() / "Documents"
ROOT = DOCS / "ambulance-d05"
REPO = DOCS / "ambulance-a03-reference"
D03 = DOCS / "ambulance-d03-protocol-v1"

GRAPH = (
    DOCS / "hanoi-road-snapshot-candidate-v1"
    / "hanoi-road-graph.json"
)

RQ2 = ROOT / "rq2"
MAIN = ROOT / "main_go"

sys.path.insert(0, str(REPO))

from src.data_adapter import D03Dataset
from src.runner import _edge_lookup


def read_json(path):
    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )


def read_csv(path):
    with path.open(
        encoding="utf-8-sig",
        newline=""
    ) as file:
        return list(csv.DictReader(file))


def sha256(path):
    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def close(a, b):
    return math.isclose(
        float(a),
        float(b),
        rel_tol=1e-8,
        abs_tol=1e-6
    )


def difference(a, b):
    if close(a, b):
        return 0.0

    assert a >= b
    return a - b


def main():

    print("=" * 65)
    print("D05 RQ2 FINAL VERIFICATION")
    print("=" * 65)

    # 1. Verify artifact checksums

    manifest = read_json(
        RQ2 / "rq2_manifest.json"
    )

    checksums = manifest["file_checksums"]

    expected_files = {
        "rq2_protocol.json",
        "rq2_raw.csv",
        "rq2_pairs.csv",
        "rq2_routes.jsonl",
        "rq2_failures.jsonl",
        "rq2_summary.json"
    }

    assert set(checksums) == expected_files

    for filename, expected in checksums.items():
        assert sha256(
            RQ2 / filename
        ) == expected, filename

    print("RQ2 artifact checksums: PASS")

    # 2. Verify frozen inputs and source code

    protocol = read_json(
        RQ2 / "rq2_protocol.json"
    )

    assert protocol["graph_sha256"] == sha256(GRAPH)

    assert protocol["test_freeze_sha256"] == sha256(
        D03 / "test_freeze_manifest.json"
    )

    assert protocol["gate_record_sha256"] == sha256(
        ROOT / "gate_record.approved.json"
    )

    assert protocol["main_raw_sha256"] == sha256(
        MAIN / "raw_results.csv"
    )

    assert protocol["script_sha256"] == sha256(
        ROOT / "run_rq2.py"
    )

    assert protocol["a03_release_commit"] == (
        "ccd23734237a325377b392d6faaa83b24751c070"
    )

    for filename, expected in (
        protocol["source_checksums"].items()
    ):
        assert sha256(
            REPO / filename
        ) == expected, filename

    assert protocol["ml_used"] is False
    assert protocol["main_results_modified"] is False
    assert protocol["repeats_per_objective"] == 1

    assert float(
        protocol["normal_speed_kmh"]
    ) == 40.0

    assert float(
        protocol["congested_speed_kmh"]
    ) == 12.0

    print("Frozen inputs and source code: PASS")
    print("Main benchmark unchanged: PASS")

    # 3. Load frozen graph and cases

    dataset = D03Dataset.load(
        GRAPH,
        D03,
        metadata_path=ROOT / "metadata.approved.json",
        allow_candidate_snapshot=False,
        verify_checksums=True,
        strict_counts=True
    )

    frozen = {
        (case["id"], scenario.scenario):
            (case, scenario)
        for case, scenario in dataset.iter_runs()
    }

    assert len(frozen) == 90

    freeze = read_json(
        D03 / "test_freeze_manifest.json"
    )

    expected_no_route = {
        (case_id, "closure")
        for case_id in freeze["validation"][
            "unreachable_closure_cases"
        ]
    }

    assert len(expected_no_route) == 3

    # 4. Check search and pair coverage

    raw = read_csv(
        RQ2 / "rq2_raw.csv"
    )

    pairs = read_csv(
        RQ2 / "rq2_pairs.csv"
    )

    assert len(raw) == 180
    assert len(pairs) == 90

    indexed = {
        (
            row["case_id"],
            row["scenario"],
            row["objective"]
        ): row
        for row in raw
    }

    expected_keys = {
        (case_id, scenario, objective)
        for case_id, scenario in frozen
        for objective in ("distance", "time")
    }

    assert len(indexed) == 180
    assert set(indexed) == expected_keys

    pair_index = {
        (row["case_id"], row["scenario"]): row
        for row in pairs
    }

    assert len(pair_index) == 90
    assert set(pair_index) == set(frozen)

    assert len({
        row["run_id"] for row in raw
    }) == 180

    print("Experiment coverage: PASS")
    print("Unique searches: 180")
    print("Unique OD/scenario pairs: 90")

    # 5. Load stored routes

    routes = [
        json.loads(line)
        for line in (
            RQ2 / "rq2_routes.jsonl"
        ).read_text(encoding="utf-8-sig").splitlines()
        if line.strip()
    ]

    route_index = {
        route["run_id"]: route
        for route in routes
    }

    assert len(routes) == 180
    assert len(route_index) == 180

    assert set(route_index) == {
        row["run_id"] for row in raw
    }

    edges = _edge_lookup(dataset.graph)

    route_checks = 0
    status_counts = Counter()

    for key, row in indexed.items():

        case_id, name, objective = key
        case, scenario = frozen[(case_id, name)]

        expected_status = (
            "no_route"
            if (case_id, name) in expected_no_route
            else "ok"
        )

        assert row["status"] == expected_status
        assert row["correctness"] == "PASS"
        assert not row["error"]

        assert row["algorithm"].lower() == "dijkstra"
        assert row["start"] == case["start"]
        assert row["goal"] == case["goal"]

        assert (
            row["graph_sha256"]
            == protocol["graph_sha256"]
        )

        status_counts[row["status"]] += 1

        route = route_index[row["run_id"]]

        assert route["status"] == row["status"]
        assert route["case_id"] == case_id
        assert route["scenario"] == name
        assert route["objective"] == objective

        if expected_status == "no_route":

            assert not route["path"]
            assert not route["directed_edge_ids"]

            for field in (
                "cost", "eta_s", "distance_km"
            ):
                assert not row[field]

            continue

        model = scenario.cost_model(
            objective=objective,
            normal_speed_kmh=40.0,
            congested_speed_kmh=12.0
        )

        path = route["path"]
        edge_ids = route["directed_edge_ids"]

        assert path[0] == case["start"]
        assert path[-1] == case["goal"]
        assert len(edge_ids) == len(path) - 1

        distance = 0.0
        eta = 0.0
        cost = 0.0

        for i, edge_id in enumerate(edge_ids):

            edge = edges[
                (path[i], path[i + 1], edge_id)
            ]

            edge_cost = model.edge_cost(edge)

            assert edge_cost is not None

            distance += edge.distance_km

            eta += (
                edge.distance_km
                / model.edge_speed(edge)
                * 3600.0
            )

            cost += edge_cost

        assert close(distance, row["distance_km"])
        assert close(eta, row["eta_s"])
        assert close(cost, row["cost"])

        route_checks += 1

    assert status_counts == {
        "ok": 174,
        "no_route": 6
    }

    print("Directed route validity: PASS")
    print("Reachable routes recalculated:", route_checks)
    print("No-route records: PASS")

    # 6. Compare against main Dijkstra oracle

    main_rows = read_csv(
        MAIN / "raw_results.csv"
    )

    assert len(main_rows) == 1350

    oracle = {}

    for row in main_rows:

        if row["algorithm"] != "Dijkstra":
            continue

        key = (
            row["case_id"],
            row["scenario"]
        )

        oracle.setdefault(key, []).append(row)

    assert set(oracle) == set(frozen)

    oracle_checks = 0
    pair_checks = 0
    no_route_pairs = 0

    # 7. Recalculate paired comparison results

    for key, pair in pair_index.items():

        case_id, scenario = key

        distance_row = indexed[
            (case_id, scenario, "distance")
        ]

        time_row = indexed[
            (case_id, scenario, "time")
        ]

        assert len(oracle[key]) == 3

        assert {
            int(row["repeat"])
            for row in oracle[key]
        } == {1, 2, 3}

        for reference in oracle[key]:

            assert (
                reference["status"]
                == time_row["status"]
            )

            for candidate in (
                distance_row, time_row
            ):
                assert (
                    reference["event_hash"]
                    == candidate["event_hash"]
                )
                assert (
                    reference["event_signature"]
                    == candidate["event_signature"]
                )

            if reference["status"] == "ok":

                assert close(
                    reference["eta_s"],
                    time_row["eta_s"]
                )

                assert close(
                    reference["cost"],
                    time_row["cost"]
                )

            oracle_checks += 1

        assert (
            pair["distance_status"]
            == distance_row["status"]
        )

        assert (
            pair["time_status"]
            == time_row["status"]
        )

        assert pair["oracle_agreement"].lower() in {
            "true", "1", "pass"
        }

        assert not pair["error"]

        if key in expected_no_route:

            assert pair["comparison_status"] == "no_route"

            for field in (
                "distance_opt_km",
                "distance_opt_eta_s",
                "time_opt_km",
                "time_opt_eta_s",
                "eta_saved_s",
                "eta_saved_pct",
                "extra_distance_km",
                "extra_distance_pct",
                "main_oracle_eta_s"
            ):
                assert not pair[field]

            no_route_pairs += 1
            continue

        assert pair["comparison_status"] == "ok"

        d_km = float(distance_row["distance_km"])
        d_eta = float(distance_row["eta_s"])

        t_km = float(time_row["distance_km"])
        t_eta = float(time_row["eta_s"])

        assert d_km > 0
        assert d_eta > 0

        saved = difference(d_eta, t_eta)
        extra = difference(t_km, d_km)

        expected_values = {
            "distance_opt_km": d_km,
            "distance_opt_eta_s": d_eta,
            "time_opt_km": t_km,
            "time_opt_eta_s": t_eta,
            "eta_saved_s": saved,
            "eta_saved_pct": 100 * saved / d_eta,
            "extra_distance_km": extra,
            "extra_distance_pct": 100 * extra / d_km,
            "main_oracle_eta_s": t_eta
        }

        for field, value in expected_values.items():
            assert close(
                pair[field], value
            ), (key, field)

        # Constant-speed cases must agree
        # in optimal distance and travel time.

        if scenario in {"normal", "closure"}:

            assert close(d_km, t_km)
            assert close(d_eta, t_eta)

        pair_checks += 1

    assert oracle_checks == 270
    assert pair_checks == 87
    assert no_route_pairs == 3

    print("Main Dijkstra oracle comparisons:", oracle_checks)
    print("Paired metric recalculations:", pair_checks)
    print("No-route pairs retained:", no_route_pairs)
    print("Normal/closure equivalence: PASS")

    # 8. Verify reported summary and failures

    summary = read_json(
        RQ2 / "rq2_summary.json"
    )

    assert summary["status"] == "PASS"
    assert summary["total_searches"] == 180
    assert summary["total_pairs"] == 90
    assert summary["oracle_matches"] == 90
    assert summary["failure_records"] == 0

    assert summary["search_status_counts"] == {
        "ok": 174,
        "no_route": 6
    }

    assert summary["pair_status_counts"] == {
        "ok": 87,
        "no_route": 3
    }

    assert not (
        RQ2 / "rq2_failures.jsonl"
    ).read_text(encoding="utf-8-sig").strip()

    print("Failure log: PASS")
    print("Summary consistency: PASS")

    # 9. Save verification evidence

    report = {
        "status": "PASS",
        "graph_sha256": sha256(GRAPH),
        "rq2_manifest_sha256": sha256(
            RQ2 / "rq2_manifest.json"
        ),
        "main_raw_sha256": sha256(
            MAIN / "raw_results.csv"
        ),
        "a03_release_commit": protocol[
            "a03_release_commit"
        ],
        "verified_output_sha256": checksums,
        "total_searches": 180,
        "total_pairs": 90,
        "reachable_routes_checked": route_checks,
        "no_route_searches": 6,
        "reachable_pairs_checked": pair_checks,
        "no_route_pairs": no_route_pairs,
        "main_oracle_comparisons": oracle_checks,
        "failure_records": 0,
        "main_results_modified": False,
        "ml_used_in_rq2": False,
        "independent_a04_review": "pending"
    }

    output = ROOT / "rq2_validation.json"

    output.write_text(
        json.dumps(report, indent=2) + "\n",
        encoding="utf-8"
    )

    print("=" * 65)
    print("Saved:", output)
    print("D05 RQ2 VERIFICATION PASSED")


if __name__ == "__main__":
    main()