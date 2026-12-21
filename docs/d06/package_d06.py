import hashlib
import json
import tempfile
import zipfile

from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parent

DOCUMENTS = ROOT.parent

ZIP_PATH = DOCUMENTS / "ambulance-d06-v1.zip"

ZIP_CHECKSUM_PATH = (
    DOCUMENTS / "ambulance-d06-v1.zip.sha256"
)

MANIFEST_NAME = "D06_delivery_manifest.json"

CHECKSUM_NAME = "D06_SHA256SUMS.txt"


PLOT_NAMES = [
    "P01_query_runtime",
    "P02_node_expansions",
    "P03_eta_and_gap",
    "P04_scenario_runtime",
    "P05_rq2_comparison",
    "P06_ml_prediction",
    "P07_ml_overhead",
    "P08_reverse_cache_reference",
]


PAYLOAD = [
    "README.md",

    "freeze_d06_inputs.py",
    "summarize_main.py",
    "summarize_supplementary.py",
    "plot_d06.py",
    "verify_d06_final.py",
    "package_d06.py",

    "requirements-d06.txt",

    "d06_input_manifest.json",
    "main_summary_validation.json",
    "supplementary_summary_validation.json",
    "plot_manifest.json",
    "d06_final_validation.json",

    "main_algorithm_summary.csv",
    "main_scenario_summary.csv",
    "rq2_summary.csv",
    "ml_prediction_summary.csv",
    "ml_overhead_summary.csv",
    "cache_reference_summary.csv",

    "a04_evidence/a04-independent-route-validation.zip",

    "a04_evidence/extracted/a04_validation_report.json",
    "a04_evidence/extracted/A04_ROUTE_VALIDATION_REPORT.md",
    "a04_evidence/extracted/a04_reverse_cache_reference.json",
    "a04_evidence/extracted/A04_REVERSE_CACHE_REFERENCE.md",
]


for name in PLOT_NAMES:

    for extension in ["png", "pdf"]:

        PAYLOAD.append(
            f"plots/{name}.{extension}"
        )


def sha256(path):

    digest = hashlib.sha256()

    with path.open("rb") as f:

        for chunk in iter(
            lambda: f.read(1024 * 1024),
            b"",
        ):

            digest.update(chunk)

    return digest.hexdigest()


def sha256_bytes(data):

    return hashlib.sha256(
        data
    ).hexdigest()


def read_json(path):

    return json.loads(
        path.read_text(
            encoding="utf-8-sig"
        )
    )


def verify_final_validation():

    report = read_json(
        ROOT / "d06_final_validation.json"
    )

    assert report["status"] == "PASS"

    assert report["gate_decision"] == "GO"

    assert report["main_runs"] == 1350

    assert report["main_reachable_runs"] == 1305

    assert report["main_no_route_runs"] == 45

    assert report["main_error_runs"] == 0

    assert report["rq2_searches"] == 180

    assert report["rq2_pairs"] == 90

    assert report["prediction_samples"] == 87

    assert report["summary_csv_files"] == 6

    assert report["plot_count"] == 8

    assert report["plot_files"] == 16

    assert report["main_results_modified"] is False

    assert report["cache_reference_separate"] is True

    print("Final validation report: PASS")

    return report


def verify_frozen_sources(report):

    checksums = report[
        "verified_source_checksums"
    ]

    assert len(checksums) == 37

    for name, expected in checksums.items():

        path = DOCUMENTS / name

        assert path.is_file(), (
            f"Missing frozen file: {name}"
        )

        assert sha256(path) == expected, (
            f"Frozen source changed: {name}"
        )

    print("Frozen upstream files: 37/37 PASS")


def verify_delivery_outputs(report):

    checksums = report[
        "verified_delivery_checksums"
    ]

    for name, expected in checksums.items():

        assert name in PAYLOAD, (
            f"Validated file missing from payload: {name}"
        )

        path = ROOT / name

        assert path.is_file(), (
            f"Missing validated output: {name}"
        )

        assert sha256(path) == expected, (
            f"Validated output changed: {name}"
        )

    print("Previously validated outputs: PASS")


def verify_readme():

    path = ROOT / "README.md"

    text = path.read_text(
        encoding="utf-8-sig"
    )

    assert text.startswith("# D06")

    headings = [
        line
        for line in text.splitlines()
        if line.startswith("## ")
    ]

    assert len(headings) == 15

    required = [
        "1,350",
        "1,305",
        "50636447927",
        "91.9824",
        "pending_team_review",
        "nearest-rank",
    ]

    assert all(
        term in text
        for term in required
    )

    assert "&#x20;" not in text

    assert not any(
        line.startswith(r"\#")
        for line in text.splitlines()
    )

    print("README structure and key results: PASS")


def verify_a04_artifact():

    path = (
        ROOT
        / "a04_evidence"
        / "a04-independent-route-validation.zip"
    )

    expected = (
        "81013ca00f29e5f049d7d54671221a850"
        "fbd64f3c5b7ffd274caf88197d98317"
    )

    assert sha256(path) == expected

    extracted = (
        ROOT / "a04_evidence" / "extracted"
    )

    filenames = [
        "a04_validation_report.json",
        "A04_ROUTE_VALIDATION_REPORT.md",
        "a04_reverse_cache_reference.json",
        "A04_REVERSE_CACHE_REFERENCE.md",
    ]

    with zipfile.ZipFile(path) as archive:

        assert archive.testzip() is None

        assert set(
            archive.namelist()
        ) == set(filenames)

        for name in filenames:

            assert archive.read(name) == (
                extracted / name
            ).read_bytes(), name

    print("A04 artifact and extracted evidence: PASS")


def verify_payload():

    assert len(PAYLOAD) == 40

    assert len(set(PAYLOAD)) == 40

    inventory = {}

    for name in sorted(PAYLOAD):

        path = ROOT / name

        assert path.is_file(), (
            f"Missing payload file: {name}"
        )

        assert path.stat().st_size > 0, (
            f"Empty payload file: {name}"
        )

        inventory[name] = {
            "sha256": sha256(path),
            "size_bytes": path.stat().st_size,
        }

    print("Delivery payload inventory: 40/40 PASS")

    return inventory


def main():

    print("=" * 70)
    print("D06 DELIVERY PACKAGING")
    print("=" * 70)

    targets = [
        ZIP_PATH,
        ZIP_CHECKSUM_PATH,
        ROOT / MANIFEST_NAME,
        ROOT / CHECKSUM_NAME,
    ]

    for path in targets:

        if path.exists():

            raise FileExistsError(
                f"Delivery output already exists: {path}"
            )

    report = verify_final_validation()

    verify_frozen_sources(report)

    verify_delivery_outputs(report)

    verify_readme()

    verify_a04_artifact()

    inventory = verify_payload()

    manifest = {
        "delivery_id": "ambulance-d06-v1",
        "task": "D06",
        "status": "completed",
        "technical_validation_status": "PASS",
        "review_status": "pending_team_review",

        "created_at_utc": (
            datetime.now(timezone.utc).isoformat()
        ),

        "gate_decision": "GO",

        "graph_sha256": (
            "7a160ba119536bc9095976a6ed552ffb5"
            "618f334f2ea13b207da593267bda1b0"
        ),

        "a03_release_commit": (
            "ccd23734237a325377b392d6faaa83b24751c070"
        ),

        "d04_model_sha256": (
            "ce8e59b8e19fe5ec309006a05da8778"
            "ebc975073a8c896c031244084c60b5db2"
        ),

        "d05_main_raw_sha256": (
            "92dfa1a157ec0b4c40efafc059262133"
            "0168d66364404d69dc0537d7923af4dc"
        ),

        "a04_reference_run_id": "50636447927",

        "a04_artifact_sha256": (
            "81013ca00f29e5f049d7d54671221a850"
            "fbd64f3c5b7ffd274caf88197d98317"
        ),

        "main_runs": 1350,

        "main_reachable_runs": 1305,

        "main_no_route_runs": 45,

        "main_error_runs": 0,

        "rq2_searches": 180,

        "rq2_pairs": 90,

        "rq2_reachable_pairs": 87,

        "rq2_no_route_pairs": 3,

        "ml_prediction_samples": 87,

        "cache_reference_queries": 270,

        "cache_reference_separate": True,

        "p95_method": "nearest rank",

        "summary_csv_files": 6,

        "plot_count": 8,

        "png_files": 8,

        "pdf_files": 8,

        "main_results_modified": False,

        "payload_file_count": len(inventory),

        "archive_file_count": len(inventory) + 2,

        "final_validation_sha256": sha256(
            ROOT / "d06_final_validation.json"
        ),

        "files": inventory,

        "excluded_from_delivery": [
            ".venv",
            "__pycache__",
            "README backups",
            "README normalization utilities",
            "Duplicate D05 raw inputs",
            "Duplicate graph and model artifacts",
        ],
    }

    manifest_bytes = (
        json.dumps(
            manifest,
            indent=2,
            ensure_ascii=False,
        ) + "\n"
    ).encode("utf-8")

    manifest_sha = sha256_bytes(
        manifest_bytes
    )

    checksum_entries = {
        name: metadata["sha256"]
        for name, metadata in inventory.items()
    }

    checksum_entries[
        MANIFEST_NAME
    ] = manifest_sha

    checksum_bytes = (
        "\n".join(
            f"{digest}  {name}"
            for name, digest
            in sorted(
                checksum_entries.items()
            )
        ) + "\n"
    ).encode("utf-8")

    expected_files = set(PAYLOAD) | {
        MANIFEST_NAME,
        CHECKSUM_NAME,
    }

    with tempfile.TemporaryDirectory(
        dir=DOCUMENTS
    ) as temporary:

        temporary_zip = (
            Path(temporary)
            / ZIP_PATH.name
        )

        with zipfile.ZipFile(
            temporary_zip,
            mode="w",
            compression=zipfile.ZIP_DEFLATED,
            compresslevel=9,
        ) as archive:

            for name in sorted(PAYLOAD):

                archive.write(
                    ROOT / name,
                    arcname=name,
                )

            archive.writestr(
                MANIFEST_NAME,
                manifest_bytes,
            )

            archive.writestr(
                CHECKSUM_NAME,
                checksum_bytes,
            )

        print("ZIP creation: PASS")

        with zipfile.ZipFile(
            temporary_zip
        ) as archive:

            assert archive.testzip() is None

            names = archive.namelist()

            assert len(names) == 42

            assert len(set(names)) == 42

            assert set(names) == expected_files

            for name, expected in (
                checksum_entries.items()
            ):

                actual = sha256_bytes(
                    archive.read(name)
                )

                assert actual == expected, (
                    f"Internal checksum mismatch: {name}"
                )

            assert archive.read(
                CHECKSUM_NAME
            ) == checksum_bytes

            embedded = json.loads(
                archive.read(MANIFEST_NAME)
            )

            assert embedded[
                "payload_file_count"
            ] == 40

            assert embedded[
                "archive_file_count"
            ] == 42

        print("ZIP integrity: PASS")

        print("ZIP content inventory: PASS")

        print("Internal SHA256 checks: 41/41 PASS")

        # Ensure packaging did not change source data.
        for name, metadata in inventory.items():

            assert sha256(
                ROOT / name
            ) == metadata["sha256"]

        # Publish files only after archive verification.
        with (ROOT / MANIFEST_NAME).open(
            "xb"
        ) as f:

            f.write(manifest_bytes)

        with (ROOT / CHECKSUM_NAME).open(
            "xb"
        ) as f:

            f.write(checksum_bytes)

        temporary_zip.rename(
            ZIP_PATH
        )

    zip_digest = sha256(ZIP_PATH)

    with ZIP_CHECKSUM_PATH.open(
        "x",
        encoding="utf-8",
    ) as f:

        f.write(
            f"{zip_digest}  {ZIP_PATH.name}\n"
        )

    print("=" * 70)

    print("Payload files: 40")

    print("Files in ZIP: 42")

    print("ZIP integrity: PASS")

    print("Internal checksums: PASS")

    print(
        "ZIP size (MiB):",
        round(
            ZIP_PATH.stat().st_size
            / (1024 ** 2),
            3,
        ),
    )

    print("ZIP SHA256:", zip_digest)

    print("ZIP location:", ZIP_PATH)

    print(
        "Checksum file:",
        ZIP_CHECKSUM_PATH,
    )

    print("D06 DELIVERY PACKAGE COMPLETED")


if __name__ == "__main__":
    main()