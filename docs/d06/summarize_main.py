import csv
import json
import math
import hashlib
import statistics

from collections import Counter
from pathlib import Path


DOCS = Path.home() / "Documents"
ROOT = DOCS / "ambulance-d06"

D05 = DOCS / "ambulance-d05"
MAIN = D05 / "main_go"

A04 = ROOT / "a04_evidence" / "extracted"

ALGORITHMS = [
    "Dijkstra",
    "A*",
    "WA*-1.5",
    "WA*-2.0",
    "A*-ML"
]

SCENARIOS = [
    "normal",
    "congestion",
    "closure"
]

ALL_RUN_METRICS = [
    "query_prepare_ms",
    "search_wall_ms",
    "query_ms",
    "runtime_ms",
    "expansions",
    "reopen_count",
    "stale_pops"
]

REACHABLE_METRICS = [
    "eta_s",
    "distance_km",
    "oracle_eta_s",
    "gap_pct"
]


def sha256(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def read_json(path):

    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )


def close(a, b):

    return math.isclose(
        float(a),
        float(b),
        rel_tol=1e-8,
        abs_tol=1e-6
    )


def p95(values):

    ordered = sorted(values)

    position = math.ceil(
        0.95 * len(ordered)
    )

    return ordered[position - 1]


def calculate_stats(rows, metric):

    values = []

    for row in rows:

        assert row[metric] != "", (
            row["run_id"], metric
        )

        value = float(row[metric])

        assert math.isfinite(value)

        assert value >= 0, (
            row["run_id"], metric, value
        )

        values.append(value)

    if not values:

        return {
            "count": 0,
            "mean": None,
            "median": None,
            "p95": None,
            "min": None,
            "max": None
        }

    return {
        "count": len(values),
        "mean": statistics.mean(values),
        "median": statistics.median(values),
        "p95": p95(values),
        "min": min(values),
        "max": max(values)
    }


def summarize(rows, algorithm, scenario):

    reachable = [
        row for row in rows
        if row["status"] == "ok"
    ]

    no_route = [
        row for row in rows
        if row["status"] == "no_route"
    ]

    errors = [
        row for row in rows
        if row["status"] not in {
            "ok", "no_route"
        }
    ]

    assert (
        len(reachable)
        + len(no_route)
        + len(errors)
        == len(rows)
    )

    completed = reachable + no_route

    optimal_matches = sum(
        row["optimal_match"].lower() == "true"
        for row in reachable
    )

    result = {
        "algorithm": algorithm,
        "scenario": scenario,

        "total_runs": len(rows),
        "reachable_runs": len(reachable),
        "no_route_runs": len(no_route),
        "error_runs": len(errors),

        "optimal_matches": optimal_matches,

        "optimal_match_rate_pct": (
            100 * optimal_matches / len(reachable)
            if reachable else None
        )
    }

    detailed = {}

    for metric in ALL_RUN_METRICS:

        stats = calculate_stats(
            completed, metric
        )

        detailed[metric] = stats

        for key, value in stats.items():

            result[
                metric + "_" + key
            ] = value

    for metric in REACHABLE_METRICS:

        stats = calculate_stats(
            reachable, metric
        )

        detailed[metric] = stats

        for key, value in stats.items():

            result[
                metric + "_" + key
            ] = value

    return result, detailed


def save_csv(path, rows):

    with path.open(
        "w",
        encoding="utf-8",
        newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=list(rows[0].keys())
        )

        writer.writeheader()
        writer.writerows(rows)


def main():

    print("=" * 70)
    print("D06 MAIN BENCHMARK SUMMARY")
    print("=" * 70)

    # 1. Verify frozen input files

    freeze = read_json(
        ROOT / "d06_input_manifest.json"
    )

    assert freeze["status"] == "frozen"
    assert freeze["validation_status"] == "PASS"

    checksums = freeze["source_checksums"]

    assert len(checksums) == 37

    for filename, expected in checksums.items():

        assert sha256(
            DOCS / filename
        ) == expected, filename

    assert (
        freeze["aggregation_policy"]["p95_method"]
        == "nearest_rank"
    )

    print("Frozen source files: 37/37 PASS")

    # 2. Load raw main benchmark

    with (MAIN / "raw_results.csv").open(
        encoding="utf-8-sig",
        newline=""
    ) as file:

        rows = list(csv.DictReader(file))

    assert len(rows) == 1350

    assert len({
        row["run_id"] for row in rows
    }) == 1350

    keys = [
        (
            row["case_id"],
            row["scenario"],
            row["algorithm"],
            row["repeat"]
        )
        for row in rows
    ]

    assert len(set(keys)) == 1350

    assert {
        row["algorithm"] for row in rows
    } == set(ALGORITHMS)

    assert {
        row["scenario"] for row in rows
    } == set(SCENARIOS)

    assert {
        int(row["repeat"]) for row in rows
    } == {1, 2, 3}

    status = Counter(
        row["status"] for row in rows
    )

    assert status == {
        "ok": 1305,
        "no_route": 45
    }

    blocks = Counter(
        (
            row["case_id"],
            row["scenario"],
            row["repeat"]
        )
        for row in rows
    )

    assert len(blocks) == 270
    assert set(blocks.values()) == {5}

    for row in rows:

        assert row["correctness"] == "PASS"
        assert not row["error"]

        assert row["objective"] == "time"

        assert (
            row["graph_sha256"]
            == freeze["graph_sha256"]
        )

        if row["status"] == "no_route":

            assert not row["eta_s"]
            assert not row["gap_pct"]

        else:

            assert row["optimal_match"].lower() in {
                "true", "false"
            }

    print("Raw result coverage: PASS")
    print("Unique experiment combinations: 1350")
    print("Reachable runs: 1305")
    print("No-route runs retained: 45")
    print("Error runs: 0")

    # 3. Load independent A04 reference

    reference = read_json(
        A04 / "a04_validation_report.json"
    )

    assert reference["status"] == "PASS"

    reference_algorithms = reference[
        "by_algorithm"
    ]

    assert set(reference_algorithms) == set(
        ALGORITHMS
    )

    algorithm_summary = []
    scenario_summary = []

    reference_checks = 0

    # 4. Summarize each algorithm

    for algorithm in ALGORITHMS:

        selected = [
            row for row in rows
            if row["algorithm"] == algorithm
        ]

        summary, detailed = summarize(
            selected,
            algorithm,
            "overall"
        )

        assert summary["total_runs"] == 270
        assert summary["reachable_runs"] == 261
        assert summary["no_route_runs"] == 9
        assert summary["error_runs"] == 0

        expected = reference_algorithms[
            algorithm
        ]

        assert summary["total_runs"] == (
            expected["rows"]
        )

        assert summary["reachable_runs"] == (
            expected["reachable"]
        )

        assert summary["no_route_runs"] == (
            expected["no_route"]
        )

        assert summary["error_runs"] == (
            expected["error"]
        )

        assert summary["optimal_matches"] == (
            expected["optimal_matches"]
        )

        # Compare all A04 statistical metrics

        compare_metrics = (
            ALL_RUN_METRICS + ["gap_pct"]
        )

        for metric in compare_metrics:

            for statistic in (
                "count",
                "mean",
                "median",
                "p95",
                "min",
                "max"
            ):

                actual = detailed[
                    metric
                ][statistic]

                target = expected[
                    metric
                ][statistic]

                assert close(actual, target), (
                    algorithm,
                    metric,
                    statistic,
                    actual,
                    target
                )

                reference_checks += 1

        algorithm_summary.append(summary)

        print(
            algorithm,
            "| A04 statistics: PASS"
        )

        # 5. Summarize by traffic scenario

        for scenario in SCENARIOS:

            subset = [
                row for row in selected
                if row["scenario"] == scenario
            ]

            result, _ = summarize(
                subset,
                algorithm,
                scenario
            )

            assert result["total_runs"] == 90
            assert result["error_runs"] == 0

            if scenario == "closure":

                assert (
                    result["reachable_runs"]
                    == 81
                )

                assert (
                    result["no_route_runs"]
                    == 9
                )

            else:

                assert (
                    result["reachable_runs"]
                    == 90
                )

                assert (
                    result["no_route_runs"]
                    == 0
                )

            scenario_summary.append(result)

    assert reference_checks == 240

    assert len(algorithm_summary) == 5
    assert len(scenario_summary) == 15

    assert sum(
        row["total_runs"]
        for row in algorithm_summary
    ) == 1350

    assert sum(
        row["total_runs"]
        for row in scenario_summary
    ) == 1350

    assert sum(
        row["no_route_runs"]
        for row in scenario_summary
    ) == 45

    print("A04 statistical comparisons:", reference_checks)
    print("P95 method: nearest rank")
    print("Algorithm denominators: PASS")
    print("Scenario denominators: PASS")

    # 6. Export summary CSV files

    algorithm_output = (
        ROOT / "main_algorithm_summary.csv"
    )

    scenario_output = (
        ROOT / "main_scenario_summary.csv"
    )

    save_csv(
        algorithm_output,
        algorithm_summary
    )

    save_csv(
        scenario_output,
        scenario_summary
    )

    # 7. Save verification report

    verification = {
        "status": "PASS",
        "task": "D06",
        "input_manifest_sha256": sha256(
            ROOT / "d06_input_manifest.json"
        ),
        "source_raw_sha256": sha256(
            MAIN / "raw_results.csv"
        ),
        "a04_validation_sha256": sha256(
            A04 / "a04_validation_report.json"
        ),
        "total_main_runs": 1350,
        "reachable_runs": 1305,
        "no_route_runs": 45,
        "error_runs": 0,
        "algorithm_summary_rows": 5,
        "scenario_summary_rows": 15,
        "a04_statistical_comparisons": 240,
        "p95_method": "nearest_rank",
        "output_checksums": {
            algorithm_output.name: sha256(
                algorithm_output
            ),
            scenario_output.name: sha256(
                scenario_output
            )
        }
    }

    report_output = (
        ROOT / "main_summary_validation.json"
    )

    report_output.write_text(
        json.dumps(verification, indent=2) + "\n",
        encoding="utf-8"
    )

    # 8. Print concise table

    print("=" * 94)

    print(
        f"{'Algorithm':<12}"
        f"{'Query med':>12}"
        f"{'Query P95':>12}"
        f"{'Expand mean':>14}"
        f"{'ETA med(s)':>13}"
        f"{'Gap mean%':>12}"
        f"{'Optimal':>11}"
    )

    print("-" * 94)

    for row in algorithm_summary:

        optimal = (
            f"{row['optimal_matches']}"
            f"/{row['reachable_runs']}"
        )

        print(
            f"{row['algorithm']:<12}"
            f"{row['query_ms_median']:>12.2f}"
            f"{row['query_ms_p95']:>12.2f}"
            f"{row['expansions_mean']:>14.2f}"
            f"{row['eta_s_median']:>13.2f}"
            f"{row['gap_pct_mean']:>12.4f}"
            f"{optimal:>11}"
        )

    print("=" * 94)

    print("Algorithm summary rows: 5")
    print("Scenario summary rows: 15")
    print("Saved:", algorithm_output.name)
    print("Saved:", scenario_output.name)
    print("Saved:", report_output.name)

    print("D06 MAIN BENCHMARK SUMMARY COMPLETED")


if __name__ == "__main__":
    main()