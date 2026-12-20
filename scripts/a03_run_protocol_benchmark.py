
"""Official protocol runner entry point for A03 and D05."""

import argparse
import hashlib
import json
import platform
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np
import psutil
import sklearn

from threadpoolctl import threadpool_limits


ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT))

from src.data_adapter import D03Dataset

from src.ml_integration import MLRoutingEngine

from src.protocol_runner import (
    run_protocol,
    save_protocol_results
)


DEFAULT_GRAPH = (
    ROOT.parent
    / "hanoi-road-snapshot-candidate-v1"
    / "hanoi-road-graph.json"
)

DEFAULT_D03 = (
    ROOT.parent
    / "ambulance-d03-protocol-v1"
)

DEFAULT_D04 = (
    ROOT.parent
    / "ambulance-d04-protocol-v1"
)

GRAPH_SHA = (
    "7a160ba119536bc9095976a6ed552ffb5618"
    "f334f2ea13b207da593267bda1b0"
)

SOURCE_FILES = [
    "src/a02_baseline.py",
    "src/data_adapter.py",
    "src/ml_heuristic.py",
    "src/ml_integration.py",
    "src/runner.py",
    "src/protocol_schedule.py",
    "src/protocol_runner.py",
    "scripts/a03_run_protocol_benchmark.py"
]


def read_json(path):

    return json.loads(
        Path(path).read_text(encoding="utf-8-sig")
    )


def sha256(path):

    digest = hashlib.sha256()

    with Path(path).open("rb") as file:

        for chunk in iter(
            lambda: file.read(1024 * 1024),
            b""
        ):

            digest.update(chunk)

    return digest.hexdigest()


def save_json(path, data):

    with Path(path).open(
        "x",
        encoding="utf-8"
    ) as file:

        json.dump(
            data,
            file,
            indent=2,
            allow_nan=False
        )

        file.write("\n")


def source_checksums():

    return {

        filename: sha256(ROOT / filename)

        for filename in SOURCE_FILES
    }


def git_commit():

    return subprocess.check_output(
        ["git", "-C", str(ROOT), "rev-parse", "HEAD"],
        encoding="utf-8"
    ).strip()


# ==========================================================
# RAM monitor
# ==========================================================

class MemoryMonitor:

    def __init__(self):

        self.process = psutil.Process()
        self.stop_event = threading.Event()

        self.peak = (
            self.process.memory_info().rss
        )

        self.thread = threading.Thread(
            target=self.sample,
            daemon=True
        )

    def sample(self):

        while not self.stop_event.is_set():

            self.peak = max(
                self.peak,
                self.process.memory_info().rss
            )

            self.stop_event.wait(0.05)

    def start(self):
        self.thread.start()

    def stop(self):

        self.stop_event.set()
        self.thread.join()

        self.peak = max(
            self.peak,
            self.process.memory_info().rss
        )

        return self.peak / (1024 ** 2)


# ==========================================================
# Gate verification BEFORE main test loading
# ==========================================================

def verify_gate(args, sources):

    if args.gate_record is None:

        raise ValueError(
            "Main mode requires an approved Gate record"
        )

    if args.pilot_evidence is None:

        raise ValueError(
            "Main mode requires common-runner pilot evidence"
        )

    gate = read_json(
        args.gate_record
    )

    if gate.get("status") != "approved":

        raise ValueError(
            "Official Gate approval is required"
        )

    if gate.get("decision") != args.decision:

        raise ValueError(
            "Gate decision and requested mode differ"
        )

    for field in [
        "approved_by",
        "approved_at_utc",
        "held_out_exposure_review"
    ]:

        if not str(gate.get(field, "")).strip():

            raise ValueError(
                f"Missing Gate review field: {field}"
            )

    if gate.get("graph_sha256") != GRAPH_SHA:

        raise ValueError(
            "Gate graph SHA256 mismatch"
        )

    if gate.get("a03_release_commit") != git_commit():

        raise ValueError(
            "Current A03 commit is not the approved release"
        )

    status = subprocess.check_output(
        [
            "git",
            "-C", str(ROOT),
            "status",
            "--porcelain",
            "--untracked-files=no"
        ],
        encoding="utf-8"
    ).strip()

    if status:

        raise ValueError(
            "Official main runs require clean tracked source"
        )

    # Verify pilot evidence against the exact current code.

    evidence_hash = sha256(
        args.pilot_evidence
    )

    if gate.get(
        "common_runner_pilot_summary_sha256"
    ) != evidence_hash:

        raise ValueError(
            "Approved pilot evidence checksum mismatch"
        )

    evidence = read_json(
        args.pilot_evidence
    )

    if evidence.get("mode") != "pilot":

        raise ValueError(
            "Gate evidence must come from validation pilot"
        )

    if evidence.get("test_data_loaded"):

        raise ValueError(
            "Pilot evidence must be validation-only"
        )

    if evidence.get("source_checksums") != sources:

        raise ValueError(
            "Runner source changed after pilot verification"
        )

    if evidence.get("graph_sha256") != GRAPH_SHA:

        raise ValueError(
            "Pilot graph mismatch"
        )

    required = ["Dijkstra", "A*"]

    if args.decision in {"GO", "NO-GO"}:

        required += ["WA*-1.5", "WA*-2.0"]

    if args.decision == "GO":

        required += ["A*-ML"]

        schema = read_json(
            args.d04_dir / "model_schema.json"
        )

        model_hash = sha256(
            args.d04_dir / "model.joblib"
        )

        if model_hash != schema["model"]["sha256"]:

            raise ValueError(
                "Model checksum mismatch"
            )

        if gate.get("d04_model_sha256") != model_hash:

            raise ValueError(
                "Model is not approved for main runs"
            )

        if evidence.get("model_sha256") != model_hash:

            raise ValueError(
                "Pilot model differs from approved model"
            )

    for algorithm in required:

        stats = evidence.get(
            "configuration_checks", {}
        ).get(algorithm, {})

        if (
            stats.get("runs") != 9
            or stats.get("passed") != 9
        ):

            raise ValueError(
                f"Pilot correctness gate failed: {algorithm}"
            )

    # Approved test freeze manifest identity.

    freeze_path = (
        args.d03_dir / "test_freeze_manifest.json"
    )

    if gate.get(
        "test_freeze_manifest_sha256"
    ) != sha256(freeze_path):

        raise ValueError(
            "Approved D03 test freeze checksum mismatch"
        )

    print("Official Gate record: VERIFIED")

    return gate


# ==========================================================
# Validation-only pilot input loader
# ==========================================================

def load_pilot(args):

    protocol = read_json(
        args.d04_dir / "pilot_protocol.json"
    )

    assert protocol["scope"] == "validation_only"
    assert protocol["total_runs"] == 45

    assert not protocol["test_data_loaded"]

    assert protocol["graph_sha256"] == GRAPH_SHA

    for filename, expected in (
        protocol["artifact_checksums"].items()
    ):

        assert Path(filename).name == filename

        assert sha256(
            args.d04_dir / filename
        ) == expected

    cases = read_json(
        args.d04_dir / "pilot_cases.json"
    )

    events = read_json(
        args.d04_dir / "pilot_scenarios.json"
    )

    oracle_rows = read_json(
        args.d04_dir / "pilot_oracles.json"
    )

    assert len(cases) == 3
    assert len(events) == 9
    assert len(oracle_rows) == 9

    assert all(
        case["split"] == "validation"
        for case in cases
    )

    external_oracles = {

        (
            row["case_id"],
            row["scenario"]
        ): float(row["oracle_eta_s"])

        for row in oracle_rows
    }

    engine = MLRoutingEngine(
        args.graph,
        args.d04_dir
    )

    print("Frozen validation pilot inputs: PASS")

    return (
        engine.graph,
        cases,
        events,
        engine,
        external_oracles,
        protocol["jobs"],
        None
    )


# ==========================================================
# Main input loader
# Called only after official Gate verification
# ==========================================================

def load_main(args):

    metadata_path = args.metadata

    if metadata_path is None:

        metadata_path = (
            args.graph.parent / "metadata.json"
        )

    dataset = D03Dataset.load(
        graph_path=args.graph,
        d03_dir=args.d03_dir,
        metadata_path=metadata_path,
        allow_candidate_snapshot=False,
        verify_checksums=True,
        strict_counts=True
    )

    cases = list(
        dataset.cases.values()
    )

    # The adapter has already verified these scenarios.

    events = read_json(
        args.d03_dir / "scenarios.json"
    )

    assert len(cases) == 30
    assert len(events) == 90

    engine = None

    if args.decision == "GO":

        engine = MLRoutingEngine(
            args.graph,
            args.d04_dir
        )

        graph = engine.graph

    else:

        # Classical fallback does not load the ML model.

        graph = dataset.graph

    freeze = dataset.freeze_manifest

    print("Approved frozen main inputs: PASS")

    return (
        graph,
        cases,
        events,
        engine,
        None,
        None,
        freeze
    )


# ==========================================================
# Check expected main reachability
# ==========================================================

def verify_main_reachability(
    result,
    freeze
):

    expected_unreachable = set(
        freeze["validation"][
            "unreachable_closure_cases"
        ]
    )

    invalid_blocks = set()

    for row in result["rows"]:

        if row["algorithm"] != "Dijkstra":
            continue

        key = (
            row["case_id"],
            row["scenario"],
            row["repeat"]
        )

        expected = (

            "no_route"

            if (
                row["scenario"] == "closure"
                and row["case_id"] in
                expected_unreachable
            )

            else "ok"
        )

        if row["status"] != expected:

            invalid_blocks.add(key)

    for row in result["rows"]:

        key = (
            row["case_id"],
            row["scenario"],
            row["repeat"]
        )

        if key in invalid_blocks:

            row["correctness"] = "FAIL"

            row["error"] = (
                "Reachability differs from frozen D03 evidence"
            )

    by_id = {
        row["run_id"]: row
        for row in result["rows"]
    }

    for route in result["routes"]:

        row = by_id[route["run_id"]]

        route["correctness"] = row["correctness"]
        route["error"] = row["error"]

    passed = sum(
        row["correctness"] == "PASS"
        for row in result["rows"]
    )

    result["summary"]["correctness_passed"] = passed

    result["summary"]["failed_runs"] = (
        len(result["rows"]) - passed
    )

    result["summary"]["status"] = (
        "PASS"
        if passed == len(result["rows"])
        else "FAIL"
    )


# ==========================================================
# Prediction metrics on unique reachable origins
# ==========================================================

def prediction_metrics(rows):

    selected = [

        row for row in rows

        if row["algorithm"] == "A*-ML"

        and row["repeat"] == 1

        and row["correctness"] == "PASS"

        and row["status"] == "ok"
    ]

    if not selected:

        return {
            "status": "not_available",
            "reachable_origin_scenarios": 0
        }

    # Repetitions are timing repeats, not independent
    # prediction samples.

    actual = np.asarray(
        [
            row["oracle_eta_s"]
            for row in selected
        ],
        dtype=np.float64
    )

    def compute(field):

        prediction = np.asarray(
            [
                row[field]
                for row in selected
            ],
            dtype=np.float64
        )

        assert np.isfinite(prediction).all()

        error = prediction - actual

        return {
            "mae_s":
                float(np.mean(np.abs(error))),
            "rmse_s":
                float(np.sqrt(np.mean(error ** 2))),
            "overestimation_rate_pct":
                float(100 * np.mean(error > 1e-6)),
            "max_overestimation_s":
                float(max(0.0, np.max(error)))
        }

    return {
        "status": "completed",
        "reachable_origin_scenarios":
            len(selected),
        "repeat_policy":
            "first repeat per reachable OD/scenario",
        "overestimation_tolerance_s": 1e-6,
        "ml": compute("h_ml_start_s"),
        "geographic": compute("h_geo_start_s")
    }


# ==========================================================
# Command-line interface
# ==========================================================

def main():

    parser = argparse.ArgumentParser(
        description=(
            "Protocol-aligned A03 common runner"
        )
    )

    parser.add_argument(
        "--mode",
        choices=["pilot", "main"],
        required=True
    )

    parser.add_argument(
        "--decision",
        choices=[
            "PILOT",
            "GO",
            "NO-GO",
            "EXACT-ONLY"
        ]
    )

    parser.add_argument(
        "--graph",
        type=Path,
        default=DEFAULT_GRAPH
    )

    parser.add_argument(
        "--d03-dir",
        type=Path,
        default=DEFAULT_D03
    )

    parser.add_argument(
        "--d04-dir",
        type=Path,
        default=DEFAULT_D04
    )

    parser.add_argument(
        "--metadata",
        type=Path
    )

    parser.add_argument(
        "--gate-record",
        type=Path
    )

    parser.add_argument(
        "--pilot-evidence",
        type=Path
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        required=True
    )

    args = parser.parse_args()

    # Validate mode before any dataset loading.

    if args.mode == "pilot":

        if args.decision is None:

            args.decision = "PILOT"

        if args.decision != "PILOT":

            parser.error(
                "Pilot mode requires decision PILOT"
            )

    else:

        if args.decision not in {
            "GO", "NO-GO", "EXACT-ONLY"
        }:

            parser.error(
                "Main mode requires official decision"
            )

        if args.gate_record is None:

            parser.error(
                "Main mode requires --gate-record"
            )

        if args.pilot_evidence is None:

            parser.error(
                "Main mode requires --pilot-evidence"
            )

    if (
        args.output_dir.exists()
        and any(args.output_dir.iterdir())
    ):

        raise FileExistsError(
            "Output directory must be absent or empty"
        )

    sources = source_checksums()

    gate = None

    if args.mode == "main":

        gate = verify_gate(args, sources)

    assert sha256(args.graph) == GRAPH_SHA

    # Begin actual execution only after input approval.

    monitor = MemoryMonitor()
    monitor.start()

    total_started = time.perf_counter()

    try:

        with threadpool_limits(limits=6):

            setup_started = time.perf_counter()

            loaded = (

                load_pilot(args)

                if args.mode == "pilot"

                else load_main(args)
            )

            (
                graph,
                cases,
                events,
                engine,
                oracles,
                expected_jobs,
                freeze
            ) = loaded

            setup_ms = (
                time.perf_counter() - setup_started
            ) * 1000

            print("Setup time (ms):", setup_ms)
            print("Execution mode:", args.mode)
            print("Decision:", args.decision)
            print("OD pairs:", len(cases))
            print("OD/scenario pairs:", len(events))

            result = run_protocol(
                graph=graph,
                cases=cases,
                events=events,
                mode=args.mode,
                decision=args.decision,
                graph_sha256=GRAPH_SHA,
                ml_engine=engine,
                external_oracles=oracles,
                expected_jobs=expected_jobs
            )

            if args.mode == "main":

                verify_main_reachability(
                    result,
                    freeze
                )

    finally:

        peak_ram = monitor.stop()

    # Build reusable Gate evidence.

    configuration_checks = {}

    for row in result["rows"]:

        name = row["algorithm"]

        stats = configuration_checks.setdefault(
            name,
            {
                "runs": 0,
                "passed": 0
            }
        )

        stats["runs"] += 1

        if row["correctness"] == "PASS":

            stats["passed"] += 1

    total_seconds = (
        time.perf_counter() - total_started
    )

    assert source_checksums() == sources

    result["summary"].update({
        "source_checksums": sources,
        "git_head_at_execution": git_commit(),
        "setup_ms": setup_ms,
        "total_execution_seconds": total_seconds,
        "sampled_peak_rss_mib": peak_ram,
        "cpu_thread_limit": 6,
        "configuration_checks":
            configuration_checks,
        "test_data_loaded":
            args.mode == "main",
        "gate_record_sha256": (
            sha256(args.gate_record)
            if gate is not None else None
        )
    })

    save_protocol_results(
        args.output_dir,
        result
    )

    environment = {
        "python": platform.python_version(),
        "operating_system": platform.platform(),
        "processor": platform.processor(),
        "numpy": np.__version__,
        "scikit_learn": sklearn.__version__,
        "physical_cpu_cores":
            psutil.cpu_count(logical=False),
        "logical_cpu_threads":
            psutil.cpu_count(logical=True),
        "cpu_thread_limit": 6,
        "system_ram_gib":
            psutil.virtual_memory().total / (1024 ** 3),
        "sampled_peak_rss_mib": peak_ram,
        "ram_sampling_interval_seconds": 0.05
    }

    save_json(
        args.output_dir / "execution_environment.json",
        environment
    )

    save_json(
        args.output_dir / "prediction_metrics.json",
        prediction_metrics(result["rows"])
    )

    manifest = {

        "output_checksums": {

            path.name: sha256(path)

            for path in sorted(
                args.output_dir.iterdir()
            )

            if path.is_file()
        },

        "source_checksums": sources,

        "test_data_loaded":
            args.mode == "main"
    }

    save_json(
        args.output_dir / "execution_manifest.json",
        manifest
    )

    summary = result["summary"]

    print("=" * 60)
    print("Total runs:", summary["total_runs"])
    print(
        "Correctness passed:",
        summary["correctness_passed"]
    )
    print("Failed runs:", summary["failed_runs"])
    print("No-route runs:", summary["no_route_runs"])
    print(f"Total time (s): {total_seconds:.3f}")
    print(f"Sampled peak RAM (MiB): {peak_ram:.2f}")
    print(
        "Test data loaded:",
        args.mode == "main"
    )
    print("Output directory:", args.output_dir)

    if summary["status"] != "PASS":

        raise SystemExit(
            "COMMON RUNNER COMPLETED WITH FAILURES"
        )

    print("A03 COMMON RUNNER EXECUTION COMPLETED")


if __name__ == "__main__":
    main()
