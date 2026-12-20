
"""Run selected A02/A03 regression suites before release."""

import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

OUTPUT = ROOT / "docs" / "a03"

TEST_FILES = [
    "test_a02_baseline.py",
    "test_a02_d02_snapshot.py",
    "test_a02_directed_costs.py",
    "test_a02_directed_edges.py",
    "test_a02_geo_heuristic.py",
    "test_a02_ml_search.py",
    "test_a02_ml_integration.py",
    "test_a02_dijkstra_oracle.py",
    "test_a03_data_adapter.py",
    "test_a03_runner.py",
    "test_a03_ml_timing.py",
    "test_a03_protocol_schedule.py",
    "test_a03_protocol_runner.py"
]


def sha256(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def read_json(path):

    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )


def main():

    started = time.perf_counter()

    print("=" * 60)
    print("FINAL A03 REGRESSION CHECK")
    print("=" * 60)

    # 1. Verify common-runner pilot evidence

    pilot = read_json(
        OUTPUT
        / "common_runner_pilot"
        / "execution_summary.json"
    )

    parity = read_json(
        OUTPUT
        / "common_runner_pilot_comparison.json"
    )

    assert pilot["status"] == "PASS"

    assert pilot["total_runs"] == 45
    assert pilot["correctness_passed"] == 45

    assert parity["status"] == "PASS"

    assert not pilot["test_data_loaded"]
    assert not parity["test_data_loaded"]

    # Ensure current source is identical to the source
    # used during the successful validation pilot.

    sources = pilot["source_checksums"]

    for filename, expected in sources.items():

        assert sha256(
            ROOT / filename
        ) == expected, (
            f"Source changed since pilot: {filename}"
        )

    print("Common-runner pilot evidence: PASS")
    print("Source checksums unchanged: PASS")

    # 2. Confirm test files are available

    for filename in TEST_FILES:

        assert (
            ROOT / "tests" / filename
        ).is_file(), (
            f"Missing test: {filename}"
        )

    # 3. Run selected suites independently

    results = []

    total_tests = 0

    for index, filename in enumerate(
        TEST_FILES,
        start=1
    ):

        print("-" * 60)

        print(
            f"[{index}/{len(TEST_FILES)}] "
            f"{filename}",
            flush=True
        )

        test_started = time.perf_counter()

        process = subprocess.run(
            [
                sys.executable,
                "-B",
                "-m",
                "unittest",
                "discover",
                "-s",
                "tests",
                "-p",
                filename,
                "-v"
            ],
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding="utf-8",
            errors="replace"
        )

        elapsed = (
            time.perf_counter()
            - test_started
        )

        print(
            process.stdout,
            end=""
        )

        matches = re.findall(
            r"Ran\s+(\d+)\s+tests?",
            process.stdout
        )

        test_count = (
            int(matches[-1])
            if matches else 0
        )

        total_tests += test_count

        passed = (
            process.returncode == 0
            and test_count > 0
        )

        results.append({
            "test_file": filename,
            "status": (
                "PASS" if passed else "FAIL"
            ),
            "tests_run": test_count,
            "return_code": process.returncode,
            "seconds": elapsed
        })

        print(
            "Suite status:",
            "PASS" if passed else "FAIL"
        )

    # 4. Check frozen source again

    for filename, expected in sources.items():

        assert sha256(
            ROOT / filename
        ) == expected, (
            f"Regression modified source: {filename}"
        )

    # 5. Save regression summary

    suites_passed = sum(
        item["status"] == "PASS"
        for item in results
    )

    all_passed = (
        suites_passed == len(TEST_FILES)
    )

    report = {
        "status": "PASS" if all_passed else "FAIL",
        "scope": "selected_protocol_release_regression",
        "suites_run": len(TEST_FILES),
        "suites_passed": suites_passed,
        "total_tests_run": total_tests,
        "results": results,
        "source_checksums": sources,
        "source_unchanged_since_pilot": True,
        "main_test_benchmark_executed": False,
        "excluded_suites": {
            "test_a03_data_adapter_load.py":
                "Real frozen test-dataset loading is "
                "deferred until official Gate review."
        },
        "total_seconds":
            time.perf_counter() - started
    }

    output_path = (
        OUTPUT
        / "protocol_release_regression.json"
    )

    output_path.write_text(
        json.dumps(
            report,
            indent=2,
            allow_nan=False
        ) + "\n",
        encoding="utf-8"
    )

    print("=" * 60)
    print("Test suites run:", len(TEST_FILES))
    print("Test suites passed:", suites_passed)
    print("Total tests run:", total_tests)
    print("Source unchanged since pilot: True")
    print("Main test benchmark executed: False")
    print("Saved:", output_path)

    if not all_passed:

        raise SystemExit(
            "A03 FINAL REGRESSION HAS FAILURES"
        )

    print("ALL A03 FINAL REGRESSION CHECKS PASSED")


if __name__ == "__main__":
    main()
