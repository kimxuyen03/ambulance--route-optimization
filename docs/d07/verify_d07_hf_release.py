
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from huggingface_hub import HfApi, snapshot_download


ROOT = Path(__file__).resolve().parent

DATASET_REPO = (
    "NgocMinh1107/hanoi-ambulance-routing-dataset"
)

MODEL_REPO = (
    "NgocMinh1107/hanoi-ambulance-routing-ml"
)

EXPECTED_GRAPH_SHA = (
    "7a160ba119536bc9095976a6ed552ffb"
    "5618f334f2ea13b207da593267bda1b0"
)

EXPECTED_MODEL_SHA = (
    "ce8e59b8e19fe5ec309006a05da8778eb"
    "c975073a8c896c031244084c60b5db2"
)

EXPECTED_EXTRACTOR_SHA = (
    "ee40c124355650ccfaa0b85d446046c4e"
    "078318f29f15226c4a7af252866cdde"
)

EXPECTED_TRAIN_SHA = (
    "2be0e3caeb500d9db5af16b65a8abebc"
    "7f04983e33c957a5899a3bd76754f2bf"
)

EXPECTED_VAL_SHA = (
    "f2cea860ae5c7ffdd2133b00ec6d0eeb"
    "802d8f67e56a08624e325ec778f7a274"
)


def sha256(path):

    digest = hashlib.sha256()

    with path.open("rb") as f:

        for chunk in iter(
            lambda: f.read(1024 * 1024), b""
        ):
            digest.update(chunk)

    return digest.hexdigest()


def read_checksums(path):

    checksums = {}

    for line in path.read_text(
        encoding="utf-8-sig"
    ).splitlines():

        if not line.strip():
            continue

        digest, name = line.split(maxsplit=1)

        assert len(digest) == 64

        assert all(
            c in "0123456789abcdef"
            for c in digest
        )

        assert Path(name).name == name

        assert name not in checksums

        checksums[name] = digest

    assert checksums

    return checksums


def verify_repository(
    api,
    repo_type,
    repo_id,
    download_root
):

    print("\n" + "=" * 65)
    print("VERIFYING:", repo_id)
    print("=" * 65)

    local_dir = ROOT / repo_type

    local_checksums = read_checksums(
        local_dir / "SHA256SUMS.txt"
    )

    expected_files = set(local_checksums)
    expected_files.add("SHA256SUMS.txt")

    actual_local_files = {
        p.name for p in local_dir.iterdir()
        if p.is_file()
    }

    assert actual_local_files == expected_files

    for name, digest in local_checksums.items():

        assert sha256(local_dir / name) == digest

    print("Original local payload: PASS")

    info = api.repo_info(
        repo_id=repo_id,
        repo_type=repo_type,
        token=True
    )

    revision = info.sha

    assert revision

    print("Repository revision:", revision)

    remote_files = set(
        api.list_repo_files(
            repo_id=repo_id,
            repo_type=repo_type,
            revision=revision,
            token=True
        )
    )

    missing = expected_files - remote_files

    assert not missing, (
        f"Missing remote files: {missing}"
    )

    additional = remote_files - expected_files

    assert additional.issubset({".gitattributes"}), (
        f"Unexpected remote files: {additional}"
    )

    print("Remote file inventory: PASS")

    destination = download_root / repo_type

    print("Downloading repository at recorded revision...")

    snapshot_download(
        repo_id=repo_id,
        repo_type=repo_type,
        revision=revision,
        local_dir=str(destination),
        allow_patterns=sorted(expected_files),
        force_download=True,
        token=True
    )

    assert sha256(
        destination / "SHA256SUMS.txt"
    ) == sha256(
        local_dir / "SHA256SUMS.txt"
    )

    print("Remote checksum manifest: PASS")

    remote_checksums = read_checksums(
        destination / "SHA256SUMS.txt"
    )

    assert remote_checksums == local_checksums

    records = {}

    for index, (name, expected) in enumerate(
        sorted(local_checksums.items()),
        start=1
    ):

        downloaded = destination / name

        assert downloaded.is_file()

        actual = sha256(downloaded)

        assert actual == expected, (
            f"Remote checksum mismatch: {name}"
        )

        records[name] = {
            "sha256": actual,
            "size_bytes": downloaded.stat().st_size,
            "status": "PASS",
        }

        print(
            f"[{index}/{len(local_checksums)}] "
            f"{name}: PASS"
        )

    if repo_type == "dataset":

        base_url = (
            f"https://huggingface.co/datasets/{repo_id}"
        )

    else:

        base_url = (
            f"https://huggingface.co/{repo_id}"
        )

    result = {
        "status": "PASS",
        "repo_id": repo_id,
        "repo_type": repo_type,
        "url": base_url,
        "revision": revision,
        "revision_url": f"{base_url}/tree/{revision}",
        "private": info.private,
        "payload_files_verified": len(records),
        "checksum_manifest_verified": True,
        "additional_remote_files": sorted(additional),
        "files": records,
    }

    print(
        "Verified payload files:",
        len(records)
    )

    print("Repository byte integrity: PASS")

    return result, destination


def main():

    print("=" * 65)
    print("D07 HUGGING FACE FINAL VERIFICATION")
    print("=" * 65)

    timestamp = datetime.now(timezone.utc)

    tag = timestamp.strftime(
        "%Y%m%dT%H%M%S%fZ"
    )

    download_root = (
        ROOT / "hf_verification_downloads" / tag
    )

    download_root.mkdir(
        parents=True,
        exist_ok=False
    )

    api = HfApi()

    dataset, dataset_dir = verify_repository(
        api,
        "dataset",
        DATASET_REPO,
        download_root
    )

    model, model_dir = verify_repository(
        api,
        "model",
        MODEL_REPO,
        download_root
    )

    critical_files = [
        (
            dataset_dir / "hanoi-road-graph.json",
            EXPECTED_GRAPH_SHA
        ),
        (
            dataset_dir / "protocol_train_features.csv.gz",
            EXPECTED_TRAIN_SHA
        ),
        (
            dataset_dir / "protocol_val_features.csv.gz",
            EXPECTED_VAL_SHA
        ),
        (
            model_dir / "model.joblib",
            EXPECTED_MODEL_SHA
        ),
        (
            model_dir / "feature_extractor.py",
            EXPECTED_EXTRACTOR_SHA
        ),
    ]

    print("\nCRITICAL RESEARCH ARTIFACTS")

    for path, expected in critical_files:

        assert sha256(path) == expected

        print(f"{path.name}: PASS")

    total_payloads = (
        dataset["payload_files_verified"]
        + model["payload_files_verified"]
    )

    report = {
        "task": "D07",
        "status": "PASS",
        "verified_at_utc": timestamp.isoformat(),
        "gate_decision": "GO",
        "dataset_repository": dataset,
        "model_repository": model,
        "total_payload_files_verified": total_payloads,
        "checksum_manifests_verified": 2,
        "graph_sha256": EXPECTED_GRAPH_SHA,
        "model_sha256": EXPECTED_MODEL_SHA,
        "extractor_sha256": EXPECTED_EXTRACTOR_SHA,
        "training_feature_sha256": EXPECTED_TRAIN_SHA,
        "validation_feature_sha256": EXPECTED_VAL_SHA,
        "feature_count": 13,
        "training_samples": 29250,
        "validation_samples": 7500,
        "test_od_pairs": 30,
        "test_scenarios": 90,
        "downloaded_from_hugging_face": True,
        "source_artifacts_modified": False,
        "public_access_review": "pending"
    }

    output = ROOT / "D07_hf_verification.json"

    if output.exists():

        output = ROOT / f"D07_hf_verification_{tag}.json"

    output.write_text(
        json.dumps(report, indent=2) + "\n",
        encoding="utf-8"
    )

    print("\n" + "=" * 65)

    print(
        "Dataset payload files verified:",
        dataset["payload_files_verified"]
    )

    print(
        "Model payload files verified:",
        model["payload_files_verified"]
    )

    print("Total payload files verified:", total_payloads)

    print("Checksum manifests verified: 2")
    print("Official graph SHA256: PASS")
    print("Training features SHA256: PASS")
    print("Validation features SHA256: PASS")
    print("Model SHA256: PASS")
    print("Feature extractor SHA256: PASS")

    print("Dataset revision:", dataset["revision"])
    print("Model revision:", model["revision"])

    print("Saved:", output.name)

    print("=" * 65)
    print("D07 HUGGING FACE FINAL VERIFICATION PASSED")


if __name__ == "__main__":
    main()
