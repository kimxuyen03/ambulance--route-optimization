import csv
import json
import hashlib
import math
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path.home() / "Documents" / "ambulance-d05"
MAIN = ROOT / "main_go"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def close(a, b):
    return math.isclose(
        float(a), float(b),
        rel_tol=1e-8,
        abs_tol=1e-6
    )


def main():
    print("=" * 65)
    print("D05 FINAL MAIN BENCHMARK VERIFICATION")
    print("=" * 65)

    # 1. Verify output checksums
    manifest = read_json(MAIN / "execution_manifest.json")

    entries = next(
        (
            manifest[k]
            for k in [
                "file_checksums",
                "files",
                "checksums",
                "output_checksums",
                "file_sha256",
                "artifacts"
            ]
            if isinstance(manifest.get(k), (dict, list))
        ),
        None
    )

    assert entries, "Unrecognized execution manifest structure"

    if isinstance(entries, list):
        entries = {
            next(
                item[k]
                for k in ["file", "filename", "path", "name"]
                if k in item
            ): item["sha256"]
            for item in entries
        }

    required = [
        "raw_results.csv",
        "routes.jsonl",
        "failures.jsonl",
        "execution_schedule.json",
        "execution_summary.json",
        "execution_environment.json",
        "prediction_metrics.json"
    ]

    verified_hashes = {}

    for name in required:
        assert name in entries, f"Missing checksum: {name}"

        expected = entries[name]

        if isinstance(expected, dict):
            expected = expected["sha256"]

        actual = sha256(MAIN / name)

        assert actual == expected.lower(), name
        verified_hashes[name] = actual

        print(f"{name}: SHA256 PASS")

    # 2. Verify execution summary and gate
    summary = read_json(MAIN / "execution_summary.json")
    gate = read_json(ROOT / "gate_record.approved.json")

    assert summary["status"] == "PASS"
    assert summary["mode"] == "main"
    assert summary["decision"] == "GO"
    assert summary["total_runs"] == 1350
    assert summary["correctness_passed"] == 1350
    assert summary["failed_runs"] == 0
    assert summary["reachable_runs"] == 1305
    assert summary["no_route_runs"] == 45

    assert summary["graph_sha256"] == gate["graph_sha256"]
    assert summary["model_sha256"] == gate["d04_model_sha256"]
    assert summary["git_head_at_execution"] == gate["a03_release_commit"]

    assert summary["gate_record_sha256"] == sha256(
        ROOT / "gate_record.approved.json"
    )

    print("Execution summary and Gate: PASS")

    # 3. Verify optimality flags
    with (MAIN / "raw_results.csv").open(
        encoding="utf-8-sig", newline=""
    ) as file:
        rows = list(csv.DictReader(file))

    assert len(rows) == 1350
    assert all(r["correctness"] == "PASS" for r in rows)

    reachable = [r for r in rows if r["status"] == "ok"]
    no_route = [r for r in rows if r["status"] == "no_route"]

    assert len(reachable) == 1305
    assert len(no_route) == 45

    optimal_counts = Counter()

    for row in reachable:
        expected_optimal = close(
            row["cost"], row["oracle_cost"]
        )

        assert row["optimal_match"] in ("True", "False")

        actual_optimal = row["optimal_match"] == "True"

        assert expected_optimal == actual_optimal, row["run_id"]

        if actual_optimal:
            optimal_counts[row["algorithm"]] += 1

    assert optimal_counts["Dijkstra"] == 261
    assert optimal_counts["A*"] == 261

    print("Optimality flags: PASS")

    for name in ["Dijkstra", "A*", "WA*-1.5", "WA*-2.0", "A*-ML"]:
        print(f"{name}: {optimal_counts[name]}/261 optimal")

    # 4. Recalculate prediction metrics
    prediction = read_json(MAIN / "prediction_metrics.json")

    samples = [
        r for r in reachable
        if r["algorithm"] == "A*-ML"
        and int(r["repeat"]) == 1
    ]

    assert len(samples) == 87
    assert len({
        (r["case_id"], r["scenario"])
        for r in samples
    }) == 87

    assert prediction["reachable_origin_scenarios"] == 87

    tolerance = prediction["overestimation_tolerance_s"]

    for name, column in [
        ("ml", "h_ml_start_s"),
        ("geographic", "h_geo_start_s")
    ]:
        errors = [
            float(r[column]) - float(r["oracle_eta_s"])
            for r in samples
        ]

        assert all(math.isfinite(e) for e in errors)

        calculated = {
            "mae_s": sum(abs(e) for e in errors) / len(errors),
            "rmse_s": math.sqrt(
                sum(e * e for e in errors) / len(errors)
            ),
            "overestimation_rate_pct": (
                100 * sum(e > tolerance for e in errors)
                / len(errors)
            ),
            "max_overestimation_s": max(0.0, max(errors))
        }

        for metric, value in calculated.items():
            assert close(
                value, prediction[name][metric]
            ), f"{name}: {metric}"

        print(f"{name} prediction metrics: PASS")

    # 5. Save verification record
    report = {
        "status": "PASS",
        "verified_at_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "D05 preliminary main results verification",
        "decision": "GO",
        "total_runs": len(rows),
        "correctness_passed": 1350,
        "reachable_runs": len(reachable),
        "no_route_runs": len(no_route),
        "failed_runs": 0,
        "optimal_counts": dict(optimal_counts),
        "prediction_samples": 87,
        "prediction_metrics_check": "PASS",
        "verified_output_sha256": verified_hashes,
        "gate_record_sha256": sha256(
            ROOT / "gate_record.approved.json"
        ),
        "a03_release_commit": gate["a03_release_commit"],
        "independent_a04_review": "pending"
    }

    output = ROOT / "main_verification.json"

    with output.open("x", encoding="utf-8") as file:
        json.dump(report, file, indent=2)

    print("=" * 65)
    print("Saved:", output)
    print("D05 MAIN BENCHMARK VERIFICATION PASSED")


if __name__ == "__main__":
    main()