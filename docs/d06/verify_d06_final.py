import csv
import hashlib
import json
import math
import re
import statistics
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parent

DOCUMENTS = ROOT.parent

D05 = DOCUMENTS / "ambulance-d05"

ALGORITHMS = [
    "Dijkstra",
    "A*",
    "WA*-1.5",
    "WA*-2.0",
    "A*-ML",
]

SCENARIOS = [
    "normal",
    "congestion",
    "closure",
]

SUMMARY_FILES = [
    "main_algorithm_summary.csv",
    "main_scenario_summary.csv",
    "rq2_summary.csv",
    "ml_prediction_summary.csv",
    "ml_overhead_summary.csv",
    "cache_reference_summary.csv",
]

VALIDATION_FILES = [
    "main_summary_validation.json",
    "supplementary_summary_validation.json",
]

EXPECTED_PLOTS = [
    "P01_query_runtime",
    "P02_node_expansions",
    "P03_eta_and_gap",
    "P04_scenario_runtime",
    "P05_rq2_comparison",
    "P06_ml_prediction",
    "P07_ml_overhead",
    "P08_reverse_cache_reference",
]


def sha256(path):

    digest = hashlib.sha256()

    with path.open("rb") as f:

        for chunk in iter(
            lambda: f.read(1024 * 1024),
            b"",
        ):

            digest.update(chunk)

    return digest.hexdigest()


def read_json(path):

    return json.loads(
        path.read_text(
            encoding="utf-8-sig"
        )
    )


def read_csv(path):

    with path.open(
        encoding="utf-8-sig",
        newline="",
    ) as f:

        return list(csv.DictReader(f))


def close(actual, expected, label):

    actual = float(actual)
    expected = float(expected)

    assert math.isfinite(actual), label
    assert math.isfinite(expected), label

    assert math.isclose(
        actual,
        expected,
        rel_tol=1e-8,
        abs_tol=1e-6,
    ), (
        f"{label}: actual={actual}, "
        f"expected={expected}"
    )


def collect_source_checksums(manifest):

    found = {}

    def is_digest(value):

        return (
            isinstance(value, str)
            and re.fullmatch(
                r"[0-9a-fA-F]{64}",
                value,
            ) is not None
        )

    def register(path_value, digest):

        if not isinstance(path_value, str):
            return

        if not is_digest(digest):
            return

        normalized = (
            path_value
            .replace("\\", "/")
            .lower()
        )

        if not (
            "ambulance-d05/" in normalized
            or "ambulance-d06/a04_evidence/"
            in normalized
        ):
            return

        path = Path(path_value)

        if not path.is_absolute():
            path = DOCUMENTS / path

        path = path.resolve()

        try:

            relative = path.relative_to(
                DOCUMENTS.resolve()
            ).as_posix()

        except ValueError:

            raise ValueError(
                f"Source outside Documents: {path}"
            )

        if not relative.lower().startswith(
            (
                "ambulance-d05/",
                "ambulance-d06/a04_evidence/",
            )
        ):

            return

        digest = digest.lower()

        if relative in found:

            assert found[relative] == digest, (
                f"Conflicting checksum: {relative}"
            )

        found[relative] = digest

    def walk(node):

        if isinstance(node, dict):

            digest = next(
                (
                    node.get(key)
                    for key in [
                        "sha256",
                        "file_sha256",
                        "checksum",
                    ]
                    if is_digest(node.get(key))
                ),
                None,
            )

            if digest:

                for value in node.values():

                    register(value, digest)

            for key, value in node.items():

                if is_digest(value):

                    register(key, value)

                elif isinstance(value, dict):

                    register(
                        key,
                        value.get("sha256"),
                    )

                walk(value)

        elif isinstance(node, list):

            for item in node:
                walk(item)

    walk(manifest)

    return found


def verify_frozen_sources():

    manifest = read_json(
        ROOT / "d06_input_manifest.json"
    )

    assert manifest["status"] == "frozen"

    assert manifest["validation_status"] == "PASS"

    checksums = collect_source_checksums(
        manifest
    )

    assert len(checksums) == 37, (
        f"Expected 37 frozen files; "
        f"found {len(checksums)}"
    )

    for name, expected in checksums.items():

        path = DOCUMENTS / name

        assert path.is_file(), (
            f"Missing source: {name}"
        )

        assert sha256(path) == expected, (
            f"Frozen source changed: {name}"
        )

    print("Frozen source files: 37/37 PASS")

    return checksums


def verify_summary_checksums():

    plot_manifest = read_json(
        ROOT / "plot_manifest.json"
    )

    assert plot_manifest["status"] == "PASS"

    checksums = plot_manifest[
        "source_checksums"
    ]

    assert set(checksums) == set(
        SUMMARY_FILES
    )

    for name, expected in checksums.items():

        assert sha256(
            ROOT / name
        ) == expected, name

    for name in VALIDATION_FILES:

        report = read_json(
            ROOT / name
        )

        assert report["status"] == "PASS"

        expected = plot_manifest[
            "source_validation_checksums"
        ][name]

        assert sha256(
            ROOT / name
        ) == expected, name

    assert sha256(
        ROOT / "plot_d06.py"
    ) == plot_manifest[
        "plot_script_sha256"
    ]

    print("Summary CSV checksums: 6/6 PASS")
    print("Summary validation reports: PASS")
    print("Plot source script: PASS")

    return plot_manifest


def calculate_stats(data):

    assert data

    ordered = sorted(data)

    rank = math.ceil(
        0.95 * len(data)
    )

    return {
        "count": len(data),
        "mean": statistics.mean(data),
        "median": statistics.median(data),
        "p95": ordered[rank - 1],
        "min": ordered[0],
        "max": ordered[-1],
    }


def verify_main():

    raw_path = (
        D05 / "main_go" / "raw_results.csv"
    )

    assert sha256(raw_path) == (
        "92dfa1a157ec0b4c40efafc059262133"
        "0168d66364404d69dc0537d7923af4dc"
    )

    raw = read_csv(raw_path)

    assert len(raw) == 1350

    statuses = Counter(
        r["status"] for r in raw
    )

    assert statuses == {
        "ok": 1305,
        "no_route": 45,
    }

    assert len({
        r["run_id"] for r in raw
    }) == 1350

    assert len({
        (
            r["case_id"],
            r["scenario"],
            r["algorithm"],
            r["repeat"],
        )
        for r in raw
    }) == 1350

    assert all(
        r["correctness"] == "PASS"
        for r in raw
    )

    algorithm_rows = read_csv(
        ROOT / "main_algorithm_summary.csv"
    )

    scenario_rows = read_csv(
        ROOT / "main_scenario_summary.csv"
    )

    assert len(algorithm_rows) == 5
    assert len(scenario_rows) == 15

    assert {
        r["algorithm"]
        for r in algorithm_rows
    } == set(ALGORITHMS)

    assert {
        (
            r["algorithm"],
            r["scenario"],
        )
        for r in scenario_rows
    } == {
        (a, s)
        for a in ALGORITHMS
        for s in SCENARIOS
    }

    groups = []

    for row in algorithm_rows:

        selected = [
            r for r in raw
            if r["algorithm"]
            == row["algorithm"]
        ]

        groups.append(
            (row, selected)
        )

    for row in scenario_rows:

        selected = [
            r for r in raw
            if (
                r["algorithm"]
                == row["algorithm"]
                and r["scenario"]
                == row["scenario"]
            )
        ]

        groups.append(
            (row, selected)
        )

    comparisons = 0

    for summary, selected in groups:

        reachable = [
            r for r in selected
            if r["status"] == "ok"
        ]

        no_route = [
            r for r in selected
            if r["status"] == "no_route"
        ]

        assert len(selected) == int(
            summary["total_runs"]
        )

        assert len(reachable) == int(
            summary["reachable_runs"]
        )

        assert len(no_route) == int(
            summary["no_route_runs"]
        )

        assert int(
            summary["error_runs"]
        ) == 0

        optimal = sum(
            r["optimal_match"].strip().lower()
            == "true"
            for r in reachable
        )

        assert optimal == int(
            summary["optimal_matches"]
        )

        metrics = {
            "query_ms": selected,
            "expansions": selected,
            "eta_s": reachable,
            "gap_pct": reachable,
        }

        for key, rows in metrics.items():

            data = [
                float(r[key])
                for r in rows
            ]

            calculated = calculate_stats(
                data
            )

            for stat, expected in (
                calculated.items()
            ):

                field = f"{key}_{stat}"

                close(
                    summary[field],
                    expected,
                    field,
                )

                comparisons += 1

    assert comparisons == 480

    print("Main benchmark coverage: PASS")
    print("Main reachable runs: 1305")
    print("Main no-route runs retained: 45")
    print("Main error runs: 0")
    print("Main statistical groups: 20")
    print(
        "Independent statistical comparisons:",
        comparisons,
    )

    return raw, comparisons


def verify_rq2():

    source = (
        D05 / "rq2_comparison_summary.csv"
    )

    target = ROOT / "rq2_summary.csv"

    assert sha256(source) == sha256(target)

    rows = read_csv(target)

    assert len(rows) == 4

    lookup = {
        r["scenario"]: r
        for r in rows
    }

    expected = {
        "normal": (30, 30, 0, 0),
        "congestion": (30, 30, 0, 28),
        "closure": (30, 27, 3, 0),
        "overall": (90, 87, 3, 28),
    }

    for scenario, counts in expected.items():

        row = lookup[scenario]

        actual = (
            int(row["total_pairs"]),
            int(row["reachable_pairs"]),
            int(row["no_route_pairs"]),
            int(row["eta_improved_pairs"]),
        )

        assert actual == counts

    validation = read_json(
        D05 / "rq2_validation.json"
    )

    assert validation["status"] == "PASS"

    assert validation["total_searches"] == 180

    assert validation["total_pairs"] == 90

    assert validation["failure_records"] == 0

    print("RQ2 source equality: PASS")
    print("RQ2 denominator checks: PASS")
    print("RQ2 reachable pairs: 87")
    print("RQ2 no-route pairs retained: 3")


def verify_ml_prediction(raw):

    rows = read_csv(
        ROOT / "ml_prediction_summary.csv"
    )

    assert len(rows) == 2

    samples = [
        r for r in raw
        if (
            r["algorithm"] == "A*-ML"
            and r["status"] == "ok"
            and int(r["repeat"]) == 1
        )
    ]

    assert len(samples) == 87

    assert len({
        (
            r["case_id"],
            r["scenario"],
        )
        for r in samples
    }) == 87

    for row in rows:

        heuristic = (
            row["heuristic"]
            .strip()
            .lower()
        )

        columns = {
            "ml": "h_ml_start_s",
            "geographic": "h_geo_start_s",
        }

        column = columns[heuristic]

        errors = [
            float(r[column])
            - float(r["oracle_eta_s"])
            for r in samples
        ]

        tolerance = float(
            row[
                "overestimation_tolerance_s"
            ]
        )

        close(tolerance, 1e-6, "Tolerance")

        over = sum(
            error > tolerance
            for error in errors
        )

        assert int(
            row["sample_count"]
        ) == 87

        assert int(
            row["overestimation_count"]
        ) == over

        close(
            row["mae_s"],
            statistics.mean(
                abs(e) for e in errors
            ),
            "MAE",
        )

        close(
            row["rmse_s"],
            math.sqrt(
                statistics.mean(
                    e * e for e in errors
                )
            ),
            "RMSE",
        )

        close(
            row["overestimation_rate_pct"],
            over / 87 * 100,
            "Overestimation rate",
        )

        close(
            row["max_overestimation_s"],
            max(0.0, max(errors)),
            "Maximum overestimation",
        )

    print("ML prediction metrics: PASS")
    print("Unique prediction samples: 87")


def verify_ml_overhead(raw):

    ml = [
        r for r in raw
        if r["algorithm"] == "A*-ML"
    ]

    assert len(ml) == 270

    summaries = read_csv(
        ROOT / "ml_overhead_summary.csv"
    )

    assert len(summaries) == 4

    for summary in summaries:

        if int(
            summary["total_runs"]
        ) == 270:

            selected = ml

        else:

            selected = [
                r for r in ml
                if r["scenario"]
                == summary["scenario"]
            ]

        assert len(selected) == int(
            summary["total_runs"]
        )

        mappings = {
            "heuristic_requests":
                "ml_requests",
            "model_predictions":
                "ml_model_predictions",
            "cache_hits":
                "ml_cache_hits",
            "inference_time_ms":
                "ml_inference_time_ms",
            "feature_extraction_ms":
                "ml_feature_extraction_ms",
            "total_query_ms":
                "query_ms",
        }

        for summary_key, raw_key in (
            mappings.items()
        ):

            total = math.fsum(
                float(r[raw_key])
                for r in selected
            )

            close(
                summary[summary_key],
                total,
                summary_key,
            )

        requests = int(
            summary["heuristic_requests"]
        )

        predictions = int(
            summary["model_predictions"]
        )

        hits = int(
            summary["cache_hits"]
        )

        assert (
            requests == predictions + hits
        )

        close(
            summary["cache_hit_ratio_pct"],
            100 * hits / requests,
            "Cache hit rate",
        )

        close(
            summary[
                "inference_share_of_query_pct"
            ],
            100
            * float(
                summary["inference_time_ms"]
            )
            / float(
                summary["total_query_ms"]
            ),
            "Inference share",
        )

    print("ML overhead accounting: PASS")
    print("ML prediction cache accounting: PASS")


def verify_cache_reference():

    rows = read_csv(
        ROOT / "cache_reference_summary.csv"
    )

    assert rows

    assert {
        str(r["source_run_id"]).strip()
        for r in rows
    } == {"50636447927"}

    lookup = {
        r["metric"]: float(r["value"])
        for r in rows
    }

    assert lookup["dijkstra_queries"] == 270

    assert (
        lookup[
            "distinct_goal_event_cache_keys"
        ] == 63
    )

    assert lookup[
        "cache_reuse_queries"
    ] == 207

    assert lookup[
        "queries_validated"
    ] == 270

    assert lookup["no_route_queries"] == 9

    assert (
        lookup[
            "distinct_goal_event_cache_keys"
        ]
        + lookup["cache_reuse_queries"]
        == lookup["dijkstra_queries"]
    )

    close(
        lookup[
            "warm_lookup_and_route_reconstruction_mean"
        ],
        0.4367663407407407,
        "Warm cache mean",
    )

    close(
        lookup[
            "cold_amortized_per_query_mean"
        ],
        50.98058432222223,
        "Cold cache mean",
    )

    close(
        lookup["tracemalloc_peak_mib"],
        13503136 / (1024 ** 2),
        "Cache tracemalloc memory",
    )

    print("A04 cache reference identity: PASS")
    print("Cache workload and timing: PASS")
    print("Cache reference remains separate: PASS")


def verify_plots(manifest):

    assert manifest["plot_count"] == 8
    assert manifest["png_count"] == 8
    assert manifest["pdf_count"] == 8
    assert manifest["png_dpi"] == 300

    assert (
        manifest["main_results_modified"]
        is False
    )

    assert (
        manifest["cache_reference_separate"]
        is True
    )

    expected = {
        f"plots/{name}.{extension}"
        for name in EXPECTED_PLOTS
        for extension in [
            "png",
            "pdf",
        ]
    }

    actual = set()
    checksums = {}

    for figure in manifest["figures"]:

        for output in figure["outputs"]:

            name = output["file"]

            assert name in expected

            assert name not in actual

            path = ROOT / name

            assert path.is_file()

            assert path.stat().st_size == (
                output["size_bytes"]
            )

            digest = sha256(path)

            assert digest == output["sha256"]

            if path.suffix == ".png":

                with Image.open(path) as image:

                    assert image.format == "PNG"

                    dpi = image.info.get("dpi")

                    assert dpi is not None

                    assert all(
                        abs(d - 300) < 1
                        for d in dpi
                    )

                    image.verify()

            elif path.suffix == ".pdf":

                content = path.read_bytes()

                assert content.startswith(
                    b"%PDF"
                )

                assert content.rstrip().endswith(
                    b"%%EOF"
                )

            actual.add(name)

            checksums[name] = digest

    assert actual == expected

    disk_files = {
        p.relative_to(ROOT).as_posix()
        for p in (ROOT / "plots").iterdir()
        if p.is_file()
    }

    assert disk_files == expected

    print("Plot file inventory: 16/16 PASS")
    print("Plot SHA256 checks: 16/16 PASS")
    print("PNG readability and 300 DPI: PASS")
    print("PDF signature and EOF: PASS")

    return checksums


def main():

    print("=" * 70)
    print("D06 FINAL DELIVERY VALIDATION")
    print("=" * 70)

    output = (
        ROOT / "d06_final_validation.json"
    )

    if output.exists():

        raise FileExistsError(
            "Final validation already exists."
        )

    frozen = verify_frozen_sources()

    manifest = verify_summary_checksums()

    raw, comparisons = verify_main()

    verify_rq2()

    verify_ml_prediction(raw)

    verify_ml_overhead(raw)

    verify_cache_reference()

    plots = verify_plots(manifest)

    files = (
        SUMMARY_FILES
        + VALIDATION_FILES
        + [
            "d06_input_manifest.json",
            "plot_manifest.json",
            "freeze_d06_inputs.py",
            "summarize_main.py",
            "summarize_supplementary.py",
            "plot_d06.py",
            "verify_d06_final.py",
            "requirements-d06.txt",
        ]
    )

    delivery_checksums = {
        name: sha256(ROOT / name)
        for name in files
    }

    delivery_checksums.update(plots)

    report = {
        "status": "PASS",
        "task": "D06",
        "validated_at_utc": (
            datetime.now(
                timezone.utc
            ).isoformat()
        ),
        "gate_decision": "GO",
        "frozen_source_files": len(frozen),
        "main_runs": 1350,
        "main_reachable_runs": 1305,
        "main_no_route_runs": 45,
        "main_error_runs": 0,
        "main_statistical_comparisons":
            comparisons,
        "rq2_searches": 180,
        "rq2_pairs": 90,
        "rq2_reachable_pairs": 87,
        "rq2_no_route_pairs": 3,
        "prediction_samples": 87,
        "ml_overhead_runs": 270,
        "cache_reference_run_id":
            "50636447927",
        "cache_reference_queries": 270,
        "cache_reference_separate": True,
        "summary_csv_files": 6,
        "plot_count": 8,
        "plot_files": 16,
        "p95_method": "nearest rank",
        "main_results_modified": False,
        "verified_source_checksums": frozen,
        "verified_delivery_checksums":
            delivery_checksums,
        "review_status":
            "pending_team_review",
    }

    with output.open(
        "x",
        encoding="utf-8",
    ) as f:

        json.dump(
            report,
            f,
            indent=2,
        )

        f.write("\n")

    print("=" * 70)
    print("Gate decision: GO")
    print("Frozen files verified: 37")
    print("Main experimental runs: 1350")
    print("RQ2 searches: 180")
    print("Prediction samples: 87")
    print("Summary CSV files: 6")
    print("Research figures: 8")
    print("Plot files: 16")
    print("Saved: d06_final_validation.json")
    print("D06 FINAL DELIVERY VALIDATION PASSED")


if __name__ == "__main__":
    main()