import hashlib
import json
import zipfile

from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parent
DOCS = ROOT.parent

ZIP_PATH = DOCS / "ambulance-d05-v1.zip"
ZIP_CHECKSUM = DOCS / "ambulance-d05-v1.zip.sha256"
TEMP_ZIP = DOCS / "ambulance-d05-v1.zip.tmp"

MANIFEST_NAME = "D05_delivery_manifest.json"
CHECKSUM_NAME = "D05_SHA256SUMS.txt"

GRAPH_SHA = (
    "7a160ba119536bc9095976a6ed552ffb"
    "5618f334f2ea13b207da593267bda1b0"
)

MODEL_SHA = (
    "ce8e59b8e19fe5ec309006a05da8778e"
    "bc975073a8c896c031244084c60b5db2"
)

A03_COMMIT = (
    "ccd23734237a325377b392d6faaa83b24751c070"
)

ROOT_FILES = [
    "README.md",
    "gate_record.approved.json",
    "gate_record.pending.json",
    "metadata.approved.json",
    "main_verification.json",
    "main_go_refused_existing_output.log",
    "rq2.log",
    "rq2_validation.json",
    "rq2_comparison_summary.csv",
    "rq2_comparison_summary.json",
    "run_rq2.py",
    "verify_rq2.py",
    "verify_main_final.py",
    "summarize_rq2.py",
    "package_d05.py"
]

MAIN_FILES = [
    "execution_environment.json",
    "execution_manifest.json",
    "execution_schedule.json",
    "execution_summary.json",
    "failures.jsonl",
    "prediction_metrics.json",
    "raw_results.csv",
    "routes.jsonl"
]

RQ2_FILES = [
    "rq2_failures.jsonl",
    "rq2_manifest.json",
    "rq2_pairs.csv",
    "rq2_protocol.json",
    "rq2_raw.csv",
    "rq2_routes.jsonl",
    "rq2_summary.json"
]

PAYLOAD = (
    ROOT_FILES
    + ["main_go/" + f for f in MAIN_FILES]
    + ["rq2/" + f for f in RQ2_FILES]
)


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


def main():

    print("=" * 70)
    print("D05 DELIVERY PACKAGE")
    print("=" * 70)

    # 1. Protect existing delivery files

    for path in (
        ZIP_PATH,
        ZIP_CHECKSUM,
        TEMP_ZIP
    ):

        if path.exists():
            raise FileExistsError(path)

    # 2. Check complete payload inventory

    assert len(PAYLOAD) == 30
    assert len(set(PAYLOAD)) == 30

    for filename in PAYLOAD:

        path = ROOT / filename

        if not path.is_file():
            raise FileNotFoundError(path)

    print("Delivery file inventory: PASS")
    print("Payload files:", len(PAYLOAD))

    # 3. Load verification evidence

    main_summary = read_json(
        ROOT / "main_go/execution_summary.json"
    )

    main_validation = read_json(
        ROOT / "main_verification.json"
    )

    rq2_summary = read_json(
        ROOT / "rq2/rq2_summary.json"
    )

    rq2_validation = read_json(
        ROOT / "rq2_validation.json"
    )

    rq2_comparison = read_json(
        ROOT / "rq2_comparison_summary.json"
    )

    gate = read_json(
        ROOT / "gate_record.approved.json"
    )

    metadata = read_json(
        ROOT / "metadata.approved.json"
    )

    assert all(
        record["status"] == "PASS"
        for record in (
            main_summary,
            main_validation,
            rq2_summary,
            rq2_validation,
            rq2_comparison
        )
    )

    assert gate["decision"] == "GO"
    assert gate["status"].lower() == "approved"

    assert metadata["status"].lower() == "approved"
    assert metadata["sha256"].lower() == GRAPH_SHA

    print("Approved Gate and snapshot metadata: PASS")

    # 4. Verify frozen upstream artifacts

    graph = (
        DOCS
        / "hanoi-road-snapshot-candidate-v1"
        / "hanoi-road-graph.json"
    )

    d03 = DOCS / "ambulance-d03-protocol-v1"
    d04 = DOCS / "ambulance-d04-protocol-v1"
    repo = DOCS / "ambulance-a03-reference"

    assert sha256(graph) == GRAPH_SHA

    assert sha256(
        d04 / "model.joblib"
    ) == MODEL_SHA

    assert sha256(
        d03 / "test_freeze_manifest.json"
    ) == gate["test_freeze_manifest_sha256"]

    assert sha256(
        ROOT / "gate_record.approved.json"
    ) == main_summary["gate_record_sha256"]

    assert main_summary["graph_sha256"] == GRAPH_SHA
    assert main_summary["model_sha256"] == MODEL_SHA

    assert (
        main_summary["git_head_at_execution"]
        == A03_COMMIT
    )

    assert (
        gate["a03_release_commit"] == A03_COMMIT
    )

    for filename, expected in (
        main_summary["source_checksums"].items()
    ):

        assert sha256(
            repo / filename
        ) == expected, filename

    print("Frozen graph, model and A03 source: PASS")

    # 5. Verify main benchmark results

    assert main_summary["decision"] == "GO"

    assert main_summary["planned_runs"] == 1350
    assert main_summary["total_runs"] == 1350
    assert main_summary["correctness_passed"] == 1350

    assert main_summary["reachable_runs"] == 1305
    assert main_summary["no_route_runs"] == 45
    assert main_summary["failed_runs"] == 0
    assert main_summary["test_data_loaded"] is True

    main_checks = main_validation[
        "verified_output_sha256"
    ]

    normalized_main_checks = {
        Path(filename).name: expected
        for filename, expected in main_checks.items()
    }

    expected_main_checks = (
        set(MAIN_FILES) - {"execution_manifest.json"}
    )

    assert (
        set(normalized_main_checks)
        == expected_main_checks
    )

    for filename, expected in (
        normalized_main_checks.items()
    ):

        assert sha256(
            ROOT / "main_go" / filename
        ) == expected, filename

    assert not (
        ROOT / "main_go/failures.jsonl"
    ).read_text(encoding="utf-8-sig").strip()

    print("Main benchmark artifacts: PASS")

    # 6. Verify RQ2 results

    assert rq2_summary["total_searches"] == 180
    assert rq2_summary["total_pairs"] == 90
    assert rq2_summary["failure_records"] == 0
    assert rq2_summary["oracle_matches"] == 90

    assert rq2_summary["search_status_counts"] == {
        "ok": 174,
        "no_route": 6
    }

    assert rq2_summary["pair_status_counts"] == {
        "ok": 87,
        "no_route": 3
    }

    assert rq2_validation["main_results_modified"] is False
    assert rq2_validation["ml_used_in_rq2"] is False

    assert rq2_validation["main_raw_sha256"] == sha256(
        ROOT / "main_go/raw_results.csv"
    )

    assert rq2_validation["rq2_manifest_sha256"] == sha256(
        ROOT / "rq2/rq2_manifest.json"
    )

    rq2_checks = rq2_validation[
        "verified_output_sha256"
    ]

    assert set(rq2_checks) == (
        set(RQ2_FILES) - {"rq2_manifest.json"}
    )

    for filename, expected in rq2_checks.items():

        assert sha256(
            ROOT / "rq2" / filename
        ) == expected, filename

    assert not (
        ROOT / "rq2/rq2_failures.jsonl"
    ).read_text(encoding="utf-8-sig").strip()

    assert rq2_comparison["source_pairs_sha256"] == sha256(
        ROOT / "rq2/rq2_pairs.csv"
    )

    assert rq2_comparison["rq2_validation_sha256"] == sha256(
        ROOT / "rq2_validation.json"
    )

    assert rq2_comparison["summary_csv_sha256"] == sha256(
        ROOT / "rq2_comparison_summary.csv"
    )

    print("RQ2 artifacts and comparison summary: PASS")

    # 7. Verify README and log classification

    readme = (
        ROOT / "README.md"
    ).read_text(encoding="utf-8-sig")

    assert sum(
        line.startswith("## ")
        for line in readme.splitlines()
    ) == 17

    for value in (
        "1,350",
        "17.0909",
        "4.8405",
        A03_COMMIT
    ):
        assert value in readme

    refused_log = (
        ROOT / "main_go_refused_existing_output.log"
    ).read_text(encoding="utf-8-sig")

    assert "FileExistsError" in refused_log

    assert (
        "Output directory must be absent or empty"
        in refused_log
    )

    rq2_log = (
        ROOT / "rq2.log"
    ).read_text(encoding="utf-8-sig")

    assert "RQ2 EXPERIMENT COMPLETED" in rq2_log

    print("README and execution log classification: PASS")

    # 8. Create delivery manifest

    inventory = []

    for filename in sorted(PAYLOAD):

        path = ROOT / filename

        inventory.append({
            "file": filename,
            "size_bytes": path.stat().st_size,
            "sha256": sha256(path)
        })

    manifest = {
        "delivery_id": "ambulance-d05-v1",
        "task": "D05",
        "protocol_version": "L03 v1.0",
        "status": "completed",
        "verification_status": "PASS",
        "independent_a04_review": "pending",
        "d06_final_aggregation": "pending",

        "created_at_utc": (
            datetime.now(timezone.utc).isoformat()
        ),

        "gate_decision": "GO",
        "graph_sha256": GRAPH_SHA,
        "model_sha256": MODEL_SHA,
        "a03_release_commit": A03_COMMIT,

        "test_freeze_manifest_sha256": (
            gate["test_freeze_manifest_sha256"]
        ),

        "gate_record_sha256": sha256(
            ROOT / "gate_record.approved.json"
        ),

        "main_benchmark": {
            "total_runs": 1350,
            "correctness_passed": 1350,
            "reachable_runs": 1305,
            "no_route_runs": 45,
            "failed_runs": 0,
            "total_execution_seconds": (
                main_summary["total_execution_seconds"]
            ),
            "sampled_peak_rss_mib": (
                main_summary["sampled_peak_rss_mib"]
            )
        },

        "rq2": {
            "separate_experiment": True,
            "total_searches": 180,
            "total_pairs": 90,
            "reachable_pairs": 87,
            "no_route_pairs": 3,
            "failure_records": 0,
            "main_oracle_comparisons": 270,
            "ml_used": False
        },

        "log_policy": {
            "successful_main_execution": (
                "Verified main_go output artifacts"
            ),
            "refused_invocation_log": (
                "main_go_refused_existing_output.log"
            ),
            "refused_invocation_is_experiment_failure": False
        },

        "reproduction_requires_upstream_artifacts": True,

        "excluded_artifacts": [
            "Python virtual environment",
            "Temporary files and caches",
            "Full A03 repository",
            "D01/D02 graph payload",
            "D03 training and validation data",
            "D04 model weights",
            "README backups"
        ],

        "payload_file_count": len(inventory),
        "files": inventory
    }

    manifest_path = ROOT / MANIFEST_NAME

    manifest_path.write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
        newline="\n"
    )

    print("Saved:", MANIFEST_NAME)

    # 9. Generate internal SHA256 list

    checksum_map = {
        item["file"]: item["sha256"]
        for item in inventory
    }

    checksum_map[MANIFEST_NAME] = sha256(
        manifest_path
    )

    checksum_path = ROOT / CHECKSUM_NAME

    checksum_path.write_text(
        "".join(
            f"{digest}  {filename}\n"
            for filename, digest
            in sorted(checksum_map.items())
        ),
        encoding="utf-8",
        newline="\n"
    )

    print("Saved:", CHECKSUM_NAME)

    # 10. Create archive

    archive_files = sorted(
        PAYLOAD + [MANIFEST_NAME, CHECKSUM_NAME]
    )

    assert len(archive_files) == 32
    assert len(set(archive_files)) == 32

    try:

        with zipfile.ZipFile(
            TEMP_ZIP,
            mode="x",
            compression=zipfile.ZIP_DEFLATED,
            compresslevel=6
        ) as archive:

            for filename in archive_files:

                archive.write(
                    ROOT / filename,
                    arcname=filename
                )

        print("ZIP creation: PASS")

        # 11. Verify the archive

        with zipfile.ZipFile(
            TEMP_ZIP, "r"
        ) as archive:

            assert archive.testzip() is None

            assert set(
                archive.namelist()
            ) == set(archive_files)

            assert len(
                archive.namelist()
            ) == 32

            for filename, expected in (
                checksum_map.items()
            ):

                actual = hashlib.sha256(
                    archive.read(filename)
                ).hexdigest()

                assert actual == expected, filename

            assert archive.read(
                CHECKSUM_NAME
            ) == checksum_path.read_bytes()

        print("ZIP integrity: PASS")
        print("Internal SHA256 verification: PASS")

        TEMP_ZIP.rename(ZIP_PATH)

    except Exception:

        if TEMP_ZIP.exists():
            TEMP_ZIP.unlink()

        raise

    # 12. Generate external ZIP checksum

    zip_sha = sha256(ZIP_PATH)

    ZIP_CHECKSUM.write_text(
        f"{zip_sha}  {ZIP_PATH.name}\n",
        encoding="utf-8",
        newline="\n"
    )

    print("=" * 70)
    print("Payload files:", len(PAYLOAD))
    print("Files in ZIP:", len(archive_files))
    print("Main runs: 1350")
    print("Separate RQ2 searches: 180")
    print("ZIP integrity: PASS")
    print("All internal checksums: PASS")

    print(
        "ZIP size (MiB):",
        round(
            ZIP_PATH.stat().st_size / 1024**2,
            2
        )
    )

    print("ZIP SHA256:", zip_sha)
    print("ZIP location:", ZIP_PATH)
    print("Checksum file:", ZIP_CHECKSUM)

    print("D05 DELIVERY PACKAGE COMPLETED")


if __name__ == "__main__":
    main()