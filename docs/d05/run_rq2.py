import csv
import json
import math
import hashlib
import subprocess
import sys
import time
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter


DOCS = Path.home() / "Documents"
ROOT = DOCS / "ambulance-d05"
REPO = DOCS / "ambulance-a03-reference"
D03 = DOCS / "ambulance-d03-protocol-v1"

GRAPH = (
    DOCS
    / "hanoi-road-snapshot-candidate-v1"
    / "hanoi-road-graph.json"
)

MAIN = ROOT / "main_go"
OUT = ROOT / "rq2"

sys.path.insert(0, str(REPO))

from src.a02_baseline import search
from src.data_adapter import D03Dataset
from src.runner import _edge_lookup, _validate_result


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save_json(path, data):
    path.write_text(
        json.dumps(data, indent=2) + "\n",
        encoding="utf-8"
    )


def save_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=list(rows[0].keys())
        )
        writer.writeheader()
        writer.writerows(rows)


def save_jsonl(path, rows):
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")


def close(a, b):
    return math.isclose(
        float(a), float(b),
        rel_tol=1e-8,
        abs_tol=1e-6
    )


def nonnegative_difference(a, b):
    if close(a, b):
        return 0.0

    assert a >= b, f"Unexpected negative difference: {a-b}"
    return a - b


def main():
    started = time.perf_counter()

    print("=" * 65)
    print("D05 RQ2 - DISTANCE VS ETA")
    print("=" * 65)

    # Verify frozen inputs and approved Gate
    gate = read_json(ROOT / "gate_record.approved.json")
    verification = read_json(ROOT / "main_verification.json")
    summary = read_json(MAIN / "execution_summary.json")
    freeze = read_json(D03 / "test_freeze_manifest.json")

    assert gate["status"] == "approved"
    assert gate["decision"] == "GO"
    assert verification["status"] == "PASS"

    head = subprocess.check_output(
        ["git", "-C", str(REPO), "rev-parse", "HEAD"]
    ).decode().strip()

    assert head == gate["a03_release_commit"]

    assert not subprocess.check_output(
        ["git", "-C", str(REPO), "status", "--porcelain"]
    ).strip()

    assert sha256(GRAPH) == gate["graph_sha256"]

    assert sha256(
        D03 / "test_freeze_manifest.json"
    ) == gate["test_freeze_manifest_sha256"]

    for name, expected in summary["source_checksums"].items():
        assert sha256(REPO / name) == expected, name

    for name, expected in verification[
        "verified_output_sha256"
    ].items():
        assert sha256(MAIN / name) == expected, name

    assert not OUT.exists(), "RQ2 output directory already exists"

    print("Frozen inputs and A03 source: PASS")
    print("Main benchmark integrity: PASS")

    # Load the original main Dijkstra references
    with (MAIN / "raw_results.csv").open(
        encoding="utf-8-sig", newline=""
    ) as f:
        main_rows = list(csv.DictReader(f))

    references = {}

    for row in main_rows:
        if row["algorithm"] != "Dijkstra":
            continue

        key = (row["case_id"], row["scenario"])
        references.setdefault(key, []).append(row)

    assert len(references) == 90
    assert all(len(rows) == 3 for rows in references.values())

    # Load the frozen road graph and test scenarios
    dataset = D03Dataset.load(
        GRAPH,
        D03,
        metadata_path=ROOT / "metadata.approved.json",
        allow_candidate_snapshot=False,
        verify_checksums=True,
        strict_counts=True
    )

    cases = list(dataset.iter_runs())

    assert len(cases) == 90
    assert dataset.graph_sha256 == gate["graph_sha256"]

    edges = _edge_lookup(dataset.graph)

    OUT.mkdir()

    protocol = {
        "experiment": "RQ2_distance_vs_eta",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "algorithm": "Dijkstra",
        "objectives": ["distance", "time"],
        "repeats_per_objective": 1,
        "planned_pairs": 90,
        "planned_searches": 180,
        "normal_speed_kmh": 40.0,
        "congested_speed_kmh": 12.0,
        "graph_sha256": gate["graph_sha256"],
        "test_freeze_sha256": gate["test_freeze_manifest_sha256"],
        "a03_release_commit": head,
        "gate_record_sha256": sha256(
            ROOT / "gate_record.approved.json"
        ),
        "main_raw_sha256": sha256(MAIN / "raw_results.csv"),
        "script_sha256": sha256(Path(__file__)),
        "source_checksums": summary["source_checksums"],
        "ml_used": False,
        "main_results_modified": False,
        "timing_policy": "RQ2 quality comparison; separate from main timing benchmark",
        "repeat_policy": "One deterministic search per objective per OD/scenario"
    }

    save_json(OUT / "rq2_protocol.json", protocol)

    raw_rows = []
    pair_rows = []
    routes = []
    failures = []

    expected_no_route = {
        (case_id, "closure")
        for case_id in freeze["validation"][
            "unreachable_closure_cases"
        ]
    }

    print("RQ2 pairs:", len(cases))
    print("Planned searches: 180")
    print("-" * 65)

    for index, (case, scenario) in enumerate(cases, 1):

        case_id = case["id"]
        scenario_name = scenario.scenario

        start = case["start"]
        goal = case["goal"]

        key = (case_id, scenario_name)
        refs = references[key]

        results = {}

        for objective in ("distance", "time"):

            run_id = f"{case_id}|{scenario_name}|{objective}"

            result = {}
            error = ""

            try:
                model = scenario.cost_model(
                    objective=objective,
                    normal_speed_kmh=40.0,
                    congested_speed_kmh=12.0
                )

                result = search(
                    dataset.graph,
                    start,
                    goal,
                    model,
                    algorithm="dijkstra",
                    weight=1.0
                )

                _validate_result(
                    result,
                    model=model,
                    start=start,
                    goal=goal,
                    edges=edges
                )

                status = result["status"]

                assert status in ("ok", "no_route")

                expected_status = (
                    "no_route" if key in expected_no_route
                    else "ok"
                )

                assert status == expected_status

                if status == "ok":
                    assert float(result["eta_s"]) > 0
                    assert float(result["distance_km"]) > 0

                correctness = "PASS"

            except Exception as exc:
                status = "error"
                correctness = "FAIL"
                error = f"{type(exc).__name__}: {exc}"

                failures.append({
                    "run_id": run_id,
                    "error": error
                })

            row = {
                "run_id": run_id,
                "case_id": case_id,
                "scenario": scenario_name,
                "algorithm": "Dijkstra",
                "objective": objective,
                "start": start,
                "goal": goal,
                "graph_sha256": dataset.graph_sha256,
                "event_hash": refs[0]["event_hash"],
                "event_signature": refs[0]["event_signature"],
                "status": status,
                "correctness": correctness,
                "cost": result.get("cost") if status == "ok" else None,
                "eta_s": result.get("eta_s") if status == "ok" else None,
                "distance_km": result.get("distance_km") if status == "ok" else None,
                "expansions": result.get("expansions"),
                "runtime_ms": result.get("runtime_ms"),
                "error": error
            }

            raw_rows.append(row)
            results[objective] = row

            routes.append({
                "run_id": run_id,
                "case_id": case_id,
                "scenario": scenario_name,
                "objective": objective,
                "status": status,
                "error": error,
                "path": result.get("path"),
                "directed_edge_ids": result.get("directed_edge_ids"),
                "road_ids": result.get("road_ids")
            })

        distance = results["distance"]
        eta = results["time"]

        pair = {
            "case_id": case_id,
            "scenario": scenario_name,
            "distance_status": distance["status"],
            "time_status": eta["status"],
            "distance_opt_km": distance["distance_km"],
            "distance_opt_eta_s": distance["eta_s"],
            "time_opt_km": eta["distance_km"],
            "time_opt_eta_s": eta["eta_s"],
            "eta_saved_s": None,
            "eta_saved_pct": None,
            "extra_distance_km": None,
            "extra_distance_pct": None,
            "main_oracle_eta_s": None,
            "oracle_agreement": False,
            "comparison_status": "error",
            "error": ""
        }

        try:
            assert distance["status"] == eta["status"]
            assert distance["status"] in ("ok", "no_route")

            assert all(
                r["status"] == eta["status"]
                for r in refs
            )

            if eta["status"] == "no_route":

                pair["comparison_status"] = "no_route"
                pair["oracle_agreement"] = True

            else:
                d_km = float(distance["distance_km"])
                d_eta = float(distance["eta_s"])

                t_km = float(eta["distance_km"])
                t_eta = float(eta["eta_s"])

                assert close(distance["cost"], d_km)
                assert close(eta["cost"], t_eta)

                assert all(
                    close(t_eta, r["eta_s"])
                    for r in refs
                ), "RQ2 time result disagrees with main Dijkstra"

                saved = nonnegative_difference(d_eta, t_eta)
                extra = nonnegative_difference(t_km, d_km)

                pair.update({
                    "eta_saved_s": saved,
                    "eta_saved_pct": 100.0 * saved / d_eta,
                    "extra_distance_km": extra,
                    "extra_distance_pct": 100.0 * extra / d_km,
                    "main_oracle_eta_s": float(refs[0]["eta_s"]),
                    "oracle_agreement": True,
                    "comparison_status": "ok"
                })

        except Exception as exc:
            pair["error"] = f"{type(exc).__name__}: {exc}"

            failures.append({
                "case_id": case_id,
                "scenario": scenario_name,
                "stage": "pair_comparison",
                "error": pair["error"]
            })

        pair_rows.append(pair)

        print(
            f"[{index}/90] {case_id} | "
            f"{scenario_name} | "
            f"{pair['comparison_status']}"
        )

    # Verify expected coverage
    assert len(raw_rows) == 180
    assert len(pair_rows) == 90
    assert len(routes) == 180

    counts = Counter(
        row["comparison_status"] for row in pair_rows
    )

    run_counts = Counter(
        row["status"] for row in raw_rows
    )

    passed = (
        not failures
        and counts == {"ok": 87, "no_route": 3}
        and run_counts == {"ok": 174, "no_route": 6}
        and all(r["oracle_agreement"] for r in pair_rows)
    )

    save_csv(OUT / "rq2_raw.csv", raw_rows)
    save_csv(OUT / "rq2_pairs.csv", pair_rows)
    save_jsonl(OUT / "rq2_routes.jsonl", routes)
    save_jsonl(OUT / "rq2_failures.jsonl", failures)

    result_summary = {
        "status": "PASS" if passed else "FAIL",
        "planned_searches": 180,
        "total_searches": len(raw_rows),
        "total_pairs": len(pair_rows),
        "search_status_counts": dict(run_counts),
        "pair_status_counts": dict(counts),
        "failure_records": len(failures),
        "oracle_matches": sum(
            r["oracle_agreement"] for r in pair_rows
        ),
        "execution_seconds": time.perf_counter() - started
    }

    save_json(OUT / "rq2_summary.json", result_summary)

    manifest = {
        "experiment": "RQ2_distance_vs_eta",
        "status": result_summary["status"],
        "file_checksums": {
            p.name: sha256(p)
            for p in sorted(OUT.iterdir())
            if p.is_file()
        }
    }

    save_json(OUT / "rq2_manifest.json", manifest)

    print("=" * 65)
    print("Total searches:", len(raw_rows))
    print("Total OD/scenario pairs:", len(pair_rows))
    print("Reachable pairs:", counts["ok"])
    print("No-route pairs:", counts["no_route"])
    print("Failure records:", len(failures))
    print("Oracle matches:", result_summary["oracle_matches"])
    print("Output directory:", OUT)

    if not passed:
        raise RuntimeError("RQ2 verification failed; outputs retained")

    print("RQ2 EXPERIMENT COMPLETED")


if __name__ == "__main__":
    main()