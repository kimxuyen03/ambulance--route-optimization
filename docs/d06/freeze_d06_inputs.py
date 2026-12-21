import hashlib
import json
import math
import zipfile

from datetime import datetime, timezone
from pathlib import Path


DOCS = Path.home() / "Documents"

ROOT = DOCS / "ambulance-d06"
D05 = DOCS / "ambulance-d05"

A04 = ROOT / "a04_evidence"
EXTRACTED = A04 / "extracted"

A04_ZIP = (
    A04 / "a04-independent-route-validation.zip"
)

A04_ZIP_SHA = (
    "81013ca00f29e5f049d7d54671221a850"
    "fbd64f3c5b7ffd274caf88197d98317"
)

A04_COMMIT = (
    "aa26869bb80ba631b11c00b5fb162a5b27d265b9"
)

A03_COMMIT = (
    "ccd23734237a325377b392d6faaa83b24751c070"
)

MAIN = D05 / "main_go"
RQ2 = D05 / "rq2"

SOURCE_FILES = {}


def sha256(path):

    digest = hashlib.sha256()

    with path.open("rb") as file:

        for chunk in iter(
            lambda: file.read(1024 * 1024),
            b""
        ):
            digest.update(chunk)

    return digest.hexdigest()


def read_json(path):

    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )


def register(path):

    assert path.is_file(), path

    SOURCE_FILES[
        path.relative_to(DOCS).as_posix()
    ] = sha256(path)


def close(a, b):

    return math.isclose(
        float(a),
        float(b),
        rel_tol=1e-8,
        abs_tol=1e-6
    )


def main():

    print("=" * 65)
    print("D06 INPUT FREEZE")
    print("=" * 65)

    # 1. Verify complete D05 delivery

    delivery = read_json(
        D05 / "D05_delivery_manifest.json"
    )

    assert delivery["delivery_id"] == "ambulance-d05-v1"
    assert delivery["verification_status"] == "PASS"
    assert delivery["gate_decision"] == "GO"
    assert delivery["payload_file_count"] == 30

    assert len(delivery["files"]) == 30

    for item in delivery["files"]:

        path = D05 / item["file"]

        assert path.is_file(), path

        assert path.stat().st_size == (
            item["size_bytes"]
        ), path

        assert sha256(path) == item["sha256"], path

        register(path)

    register(D05 / "D05_delivery_manifest.json")
    register(D05 / "D05_SHA256SUMS.txt")

    print("D05 delivery files: 30/30 PASS")

    # 2. Verify exact A04 artifact

    assert sha256(A04_ZIP) == A04_ZIP_SHA

    with zipfile.ZipFile(A04_ZIP) as archive:

        assert archive.testzip() is None

        names = archive.namelist()

        assert len(names) == 4

        assert set(names) == {
            "a04_validation_report.json",
            "A04_ROUTE_VALIDATION_REPORT.md",
            "a04_reverse_cache_reference.json",
            "A04_REVERSE_CACHE_REFERENCE.md"
        }

        for filename in names:

            path = EXTRACTED / filename

            assert (
                path.read_bytes()
                == archive.read(filename)
            ), filename

            register(path)

    register(A04_ZIP)

    print("A04 artifact SHA256: PASS")
    print("A04 extracted files: 4/4 PASS")

    # 3. Verify main benchmark evidence

    main_summary = read_json(
        MAIN / "execution_summary.json"
    )

    main_validation = read_json(
        D05 / "main_verification.json"
    )

    a04_validation = read_json(
        EXTRACTED / "a04_validation_report.json"
    )

    assert main_summary["status"] == "PASS"
    assert main_validation["status"] == "PASS"
    assert a04_validation["status"] == "PASS"

    assert main_summary["total_runs"] == 1350
    assert main_summary["correctness_passed"] == 1350
    assert main_summary["reachable_runs"] == 1305
    assert main_summary["no_route_runs"] == 45
    assert main_summary["failed_runs"] == 0

    coverage = a04_validation["coverage"]
    checks = a04_validation["checks"]

    assert coverage["raw_rows"] == 1350
    assert coverage["route_records"] == 1350
    assert coverage["schedule_rows"] == 1350

    assert coverage["od_scenario_pairs"] == 90
    assert coverage["reachable_records"] == 1305
    assert coverage["no_route_records"] == 45
    assert coverage["failed_records"] == 0

    assert checks["d05_output_checksums_verified"] == 7
    assert checks["route_records_passed"] == 1350

    assert (
        checks["independent_dijkstra_pairs_checked"]
        == 90
    )

    assert (
        checks["directed_edge_direction_and_closure"]
        == "PASS"
    )

    assert not a04_validation["issues"]

    print("D05 and A04 coverage agreement: PASS")
    print("Independent route validation: PASS")

    # 4. Verify source identities

    provenance = a04_validation["provenance"]

    assert (
        provenance["a03_release_commit"]
        == A03_COMMIT
    )

    assert (
        main_summary["git_head_at_execution"]
        == A03_COMMIT
    )

    assert (
        provenance["graph_sha256"]
        == main_summary["graph_sha256"]
    )

    assert (
        provenance["model_sha256"]
        == main_summary["model_sha256"]
    )

    source_checks = {
        "raw_results_sha256":
            MAIN / "raw_results.csv",

        "routes_sha256":
            MAIN / "routes.jsonl",

        "schedule_sha256":
            MAIN / "execution_schedule.json",

        "execution_manifest_sha256":
            MAIN / "execution_manifest.json",

        "gate_record_sha256":
            D05 / "gate_record.approved.json"
    }

    for key, path in source_checks.items():

        assert sha256(path) == provenance[key], key

    gate = read_json(
        D05 / "gate_record.approved.json"
    )

    assert gate["decision"] == "GO"

    assert (
        provenance["d03_test_freeze_manifest_sha256"]
        == gate["test_freeze_manifest_sha256"]
    )

    print("A03 commit and graph/model identities: PASS")
    print("A04-to-D05 source checksums: PASS")

    # 5. Verify RQ2 evidence

    rq2_validation = read_json(
        D05 / "rq2_validation.json"
    )

    rq2_summary = read_json(
        RQ2 / "rq2_summary.json"
    )

    rq2_comparison = read_json(
        D05 / "rq2_comparison_summary.json"
    )

    assert rq2_validation["status"] == "PASS"
    assert rq2_summary["status"] == "PASS"
    assert rq2_comparison["status"] == "PASS"

    assert rq2_summary["total_searches"] == 180
    assert rq2_summary["total_pairs"] == 90

    assert rq2_summary["pair_status_counts"] == {
        "ok": 87,
        "no_route": 3
    }

    assert rq2_validation["main_raw_sha256"] == (
        provenance["raw_results_sha256"]
    )

    assert rq2_comparison["source_pairs_sha256"] == (
        sha256(RQ2 / "rq2_pairs.csv")
    )

    assert rq2_comparison["summary_csv_sha256"] == (
        sha256(D05 / "rq2_comparison_summary.csv")
    )

    print("RQ2 evidence and source checksums: PASS")

    # 6. Verify independent cache reference

    cache = read_json(
        EXTRACTED / "a04_reverse_cache_reference.json"
    )

    assert cache["status"] == "PASS"

    cache_provenance = cache["provenance"]

    assert (
        cache_provenance["a03_release_commit"]
        == A03_COMMIT
    )

    assert (
        cache_provenance["graph_sha256"]
        == provenance["graph_sha256"]
    )

    assert (
        cache_provenance["d05_raw_results_sha256"]
        == provenance["raw_results_sha256"]
    )

    assert (
        cache_provenance["d05_schedule_sha256"]
        == provenance["schedule_sha256"]
    )

    workload = cache["workload"]

    assert workload["dijkstra_queries"] == 270
    assert workload["queries_validated"] == 270

    assert (
        workload["distinct_od_scenario_pairs"]
        == 90
    )

    assert (
        workload["distinct_goal_event_cache_keys"]
        == 63
    )

    assert workload["cache_reuse_queries"] == 207
    assert workload["no_route_queries"] == 9

    assert (
        workload["distinct_goal_event_cache_keys"]
        + workload["cache_reuse_queries"]
        == workload["dijkstra_queries"]
    )

    timing = cache["timing_ms"]

    warm = timing[
        "warm_lookup_and_route_reconstruction"
    ]

    cold = timing[
        "cold_amortized_per_query"
    ]

    assert warm["count"] == 270
    assert cold["count"] == 270

    expected_cold_total = (
        timing["static_reverse_index_build"]
        + timing["event_tree_build_total"]
        + warm["mean"] * 270
    )

    assert close(
        expected_cold_total,
        timing["cold_total_workload"]
    )

    assert close(
        timing["cold_total_workload"] / 270,
        cold["mean"]
    )

    assert (
        timing[
            "warm_queries_faster_than_dijkstra_count"
        ] == 270
    )

    assert (
        timing[
            "cold_amortized_queries_faster_than_dijkstra_count"
        ] == 131
    )

    print("Cache reference provenance: PASS")
    print("Cache workload and timing accounting: PASS")

    # 7. Freeze D06 input manifest

    manifest = {
        "manifest_id": "ambulance-d06-inputs-v1",
        "task": "D06",
        "status": "frozen",
        "validation_status": "PASS",

        "frozen_at_utc": (
            datetime.now(timezone.utc).isoformat()
        ),

        "gate_decision": "GO",
        "a03_release_commit": A03_COMMIT,

        "a04": {
            "source_branch": (
                "feature/A04-route-validation"
            ),
            "source_commit": A04_COMMIT,
            "github_actions_run_id": "50636447927",
            "artifact_sha256": A04_ZIP_SHA,
            "validation_status": "PASS",
            "main_independent_validation": True,
            "rq2_independent_validation": (
                "Not established by A04 artifact"
            )
        },

        "d05": {
            "delivery_id": "ambulance-d05-v1",
            "main_runs": 1350,
            "reachable_runs": 1305,
            "no_route_runs": 45,
            "failed_runs": 0,
            "rq2_searches": 180,
            "rq2_reachable_pairs": 87
        },

        "aggregation_policy": {
            "main_primary_runtime": "query_ms",
            "search_only_runtime": "search_wall_ms",
            "runtime_denominator": (
                "All completed ok and no_route runs"
            ),
            "expansion_denominator": (
                "All completed ok and no_route runs"
            ),
            "eta_gap_denominator": (
                "Reachable runs only"
            ),
            "p95_method": "nearest_rank",
            "prediction_metric_denominator": (
                "87 unique reachable OD/scenario pairs"
            ),
            "rq2_metric_denominator": (
                "87 unique reachable pairs"
            ),
            "cache_reference_separate": True,
            "preserve_no_route_records": True,
            "preserve_failure_records": True,
            "no_test_driven_tuning": True
        },

        "graph_sha256": provenance["graph_sha256"],
        "model_sha256": provenance["model_sha256"],

        "source_file_count": len(SOURCE_FILES),

        "source_checksums": dict(
            sorted(SOURCE_FILES.items())
        )
    }

    assert len(SOURCE_FILES) == 37

    output = ROOT / "d06_input_manifest.json"

    if output.exists():
        raise FileExistsError(output)

    output.write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8"
    )

    print("=" * 65)
    print("Gate decision: GO")
    print("Main benchmark runs: 1350")
    print("RQ2 searches: 180")
    print("Cache reference queries: 270")
    print("Frozen source files:", len(SOURCE_FILES))
    print("Saved:", output)
    print("D06 INPUTS FROZEN")


if __name__ == "__main__":
    main()