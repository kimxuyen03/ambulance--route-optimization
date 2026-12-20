#!/usr/bin/env python3
"""Fetch the owner's frozen D03/D04 ZIPs and run the A03 reproducibility gates.

The archives are downloaded into the ephemeral GitHub Actions workspace only.
They are never committed or included in the output artifact.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import zipfile

import requests


ROOT = Path(__file__).resolve().parents[1]
GRAPH = ROOT / "data" / "hanoi-road-snapshot-candidate-v1" / "hanoi-road-graph.json"
METADATA = GRAPH.with_name("metadata.json")
D03_ID = os.environ.get("D03_DRIVE_FILE_ID", "").strip()
D04_ID = os.environ.get("D04_DRIVE_FILE_ID", "").strip()
WORK = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "a03-external-inputs"
OUT = ROOT / "results" / "a03-d03-full-benchmark"
REPEATS = int(os.environ.get("A03_REPEATS", "4"))
WEIGHT = float(os.environ.get("A03_WEIGHT", "1.5"))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def google_drive_download(file_id: str, destination: Path) -> None:
    if not file_id:
        raise RuntimeError("Missing Google Drive file ID environment variable.")
    session = requests.Session()
    base = "https://drive.google.com/uc"
    response = session.get(
        base, params={"export": "download", "id": file_id},
        stream=True, timeout=(30, 180),
    )
    response.raise_for_status()

    content_type = response.headers.get("content-type", "").lower()
    if "text/html" in content_type:
        body = response.text[:2_000_000]
        token = None
        for cookie in session.cookies:
            if cookie.name.startswith("download_warning"):
                token = cookie.value
                break
        if not token:
            patterns = [
                r'name="confirm"\s+value="([^"]+)"',
                r'[?&]confirm=([0-9A-Za-z_-]+)',
                r'"confirm"\s*:\s*"([^"]+)"',
            ]
            for pattern in patterns:
                match = re.search(pattern, body)
                if match:
                    token = match.group(1)
                    break
        response.close()
        if token:
            response = session.get(
                base,
                params={"export": "download", "id": file_id, "confirm": token},
                stream=True, timeout=(30, 180),
            )
            response.raise_for_status()
        else:
            response = session.get(
                "https://drive.usercontent.google.com/download",
                params={"id": file_id, "export": "download", "confirm": "t"},
                stream=True, timeout=(30, 180),
            )
            response.raise_for_status()

    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("wb") as f:
        for chunk in response.iter_content(chunk_size=1024 * 1024):
            if chunk:
                f.write(chunk)
    response.close()

    if not zipfile.is_zipfile(destination):
        sample = destination.read_bytes()[:500].decode("utf-8", errors="replace")
        destination.unlink(missing_ok=True)
        raise RuntimeError(
            f"Google Drive did not return a ZIP for file ID {file_id}. "
            "Check that sharing is Anyone with the link / Viewer. "
            f"Response preview: {sample[:250]!r}"
        )
    print(f"Downloaded {destination.name}: {destination.stat().st_size:,} bytes")


def safe_extract(archive: Path, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as zf:
        for item in zf.infolist():
            target = (destination / item.filename).resolve()
            if not target.is_relative_to(destination.resolve()):
                raise RuntimeError(f"Unsafe ZIP path rejected: {item.filename}")
        zf.extractall(destination)


def discover_d03_root(root: Path) -> Path:
    candidates = []
    for manifest in root.rglob("test_freeze_manifest.json"):
        folder = manifest.parent
        if all((folder / name).is_file() for name in (
            "cases.json", "scenarios.json", "event_manifest.json"
        )):
            candidates.append(folder)
    if len(candidates) != 1:
        raise RuntimeError(
            "Could not identify one D03 folder containing all four frozen files. "
            f"Found {len(candidates)} candidate folders."
        )
    return candidates[0]


def discover_d04_root(root: Path) -> tuple[Path, dict, Path]:
    schemas = list(root.rglob("model_schema.json"))
    if not schemas:
        schemas = list(root.rglob("d04_model_schema.json"))
    good = []
    for schema_path in schemas:
        try:
            schema = json.loads(schema_path.read_text(encoding="utf-8-sig"))
            inp = schema["input"]
            model_name = schema["model"]["file"]
            required = [
                model_name,
                inp["feature_extractor_file"],
                inp["feature_manifest_file"],
                *inp.get("runtime_dependencies", {}).keys(),
            ]
            if all((schema_path.parent / name).is_file() for name in required):
                good.append((schema_path.parent, schema, schema_path))
        except Exception:
            continue
    if len(good) != 1:
        raise RuntimeError(
            "Could not identify one complete D04 runtime folder "
            "(model + schema + feature extractor + manifest + dependencies). "
            f"Found {len(good)} candidate folders."
        )
    folder, schema, schema_path = good[0]
    # MLRoutingEngine expects this canonical filename.
    canonical = folder / "model_schema.json"
    if schema_path != canonical:
        shutil.copy2(schema_path, canonical)
    return folder, schema, canonical


def install_exact_sklearn(schema: dict) -> None:
    version = str(schema["model"]["framework_version"])
    import importlib.metadata
    try:
        installed = importlib.metadata.version("scikit-learn")
    except importlib.metadata.PackageNotFoundError:
        installed = None
    if installed != version:
        print(f"Installing D04-pinned scikit-learn=={version} (current={installed})")
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "--quiet",
             f"scikit-learn=={version}", "joblib"],
            check=True,
        )


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def summary_rows(rows: list[dict], group_fields: tuple[str, ...]) -> list[dict]:
    groups: dict[tuple, list[dict]] = {}
    for row in rows:
        key = tuple(row.get(name) for name in group_fields)
        groups.setdefault(key, []).append(row)
    output = []
    for key, items in sorted(groups.items(), key=lambda x: tuple(map(str, x[0]))):
        successful = [r for r in items if r["status"] == "ok"]
        record = {name: value for name, value in zip(group_fields, key)}
        record["samples"] = len(items)
        record["ok"] = sum(r["status"] == "ok" for r in items)
        record["no_route"] = sum(r["status"] == "no_route" for r in items)
        record["error"] = sum(r["status"] == "error" for r in items)
        for source, target in (
            ("runtime_ms", "avg_runtime_ms"),
            ("expansions", "avg_expansions"),
            ("gap_pct", "avg_gap_pct"),
        ):
            values = [
                float(r[source]) for r in successful
                if r.get(source) not in (None, "")
            ]
            record[target] = sum(values) / len(values) if values else None
        output.append(record)
    return output


def run_classical(dataset):
    from src.runner import ALGORITHMS, run_dataset, write_raw_csv

    rows = run_dataset(
        dataset, repeats=REPEATS, objective="time", weight=WEIGHT
    )
    raw_path = OUT / "a03_d03_classical_raw.csv"
    write_raw_csv(rows, raw_path)
    groups = summary_rows(rows, ("algorithm", "scenario"))
    summary_path = OUT / "a03_d03_classical_summary.csv"
    fields = [
        "algorithm", "scenario", "samples", "ok", "no_route", "error",
        "avg_runtime_ms", "avg_expansions", "avg_gap_pct",
    ]
    write_csv(summary_path, groups, fields)
    expected = len(dataset.scenarios) * len(ALGORITHMS) * REPEATS
    errors = [r for r in rows if r["status"] == "error"]
    if len(rows) != expected:
        raise RuntimeError(f"Expected {expected} classical rows, wrote {len(rows)}")
    if errors:
        raise RuntimeError(
            f"Classical benchmark contains {len(errors)} error rows; "
            f"first error={errors[0]['error']}"
        )
    print(
        f"CLASSICAL PASS: scenarios={len(dataset.scenarios)}, "
        f"algorithms={len(ALGORITHMS)}, repeats={REPEATS}, rows={len(rows)}"
    )
    return rows


class TimedPredictor:
    def __init__(self, model):
        self.model = model
        self.elapsed_ms = 0.0
        self.calls = 0

    def predict(self, values):
        started = time.perf_counter()
        try:
            return self.model.predict(values)
        finally:
            self.elapsed_ms += (time.perf_counter() - started) * 1000.0
            self.calls += 1


class TimedHeuristic:
    def __init__(self, heuristic):
        self.heuristic = heuristic
        self.elapsed_ms = 0.0

    def __call__(self, node_id, goal_id):
        started = time.perf_counter()
        try:
            return self.heuristic(node_id, goal_id)
        finally:
            self.elapsed_ms += (time.perf_counter() - started) * 1000.0


def run_astar_ml(dataset, d04_root: Path, schema: dict, classical_rows: list[dict]):
    import sklearn
    from threadpoolctl import threadpool_limits
    from src.a02_baseline import search
    from src.ml_integration import MLRoutingEngine
    from src.runner import _edge_lookup, _validate_result

    expected_version = str(schema["model"]["framework_version"])
    if sklearn.__version__ != expected_version:
        raise RuntimeError(
            f"scikit-learn version mismatch: expected={expected_version}, "
            f"actual={sklearn.__version__}"
        )

    engine = MLRoutingEngine(GRAPH, d04_root)
    edges = _edge_lookup(dataset.graph)
    signatures = {
        (str(e["case_id"]), str(e["scenario"])): e.get("event_signature")
        for e in dataset.event_manifest.get("events", [])
    }
    oracle = {
        (r["case_id"], r["scenario"], int(r["repeat"])): r
        for r in classical_rows if r["algorithm"] == "dijkstra"
    }

    fields = [
        "case_id", "scenario", "graph_sha", "event_signature", "algorithm",
        "repeat", "objective", "status", "runtime_ms", "event_prepare_ms",
        "heuristic_prepare_ms", "ml_heuristic_eval_ms", "model_predict_ms",
        "ml_prediction_calls", "ml_fallbacks", "ml_negative_clamps",
        "ml_goal_shortcuts", "expansions", "unique_expansions", "reopen_count",
        "stale_pops", "cost", "distance_km", "eta_s", "oracle_cost",
        "oracle_eta_s", "gap_pct", "path_json", "edge_ids_json", "error",
    ]
    rows: list[dict] = []

    with threadpool_limits(limits=1):
        for scenario in dataset.scenarios:
            case = dataset.cases[scenario.case_id]
            signature = signatures.get((scenario.case_id, scenario.scenario))
            event = {
                "case_id": scenario.case_id,
                "scenario": scenario.scenario,
                "slow_directed_edges": list(scenario.slow_directed_edges),
                "closed_directed_edges": list(scenario.closed_directed_edges),
                "event_signature": signature,
            }
            for repeat in range(1, REPEATS + 1):
                row = {
                    "case_id": scenario.case_id,
                    "scenario": scenario.scenario,
                    "graph_sha": dataset.graph_sha256,
                    "event_signature": signature or "",
                    "algorithm": "astar_ml",
                    "repeat": repeat,
                    "objective": "time",
                    "status": "error",
                    "runtime_ms": None,
                    "event_prepare_ms": None,
                    "heuristic_prepare_ms": None,
                    "ml_heuristic_eval_ms": None,
                    "model_predict_ms": None,
                    "ml_prediction_calls": None,
                    "ml_fallbacks": None,
                    "ml_negative_clamps": None,
                    "ml_goal_shortcuts": None,
                    "expansions": None,
                    "unique_expansions": None,
                    "reopen_count": None,
                    "stale_pops": None,
                    "cost": None,
                    "distance_km": None,
                    "eta_s": None,
                    "oracle_cost": None,
                    "oracle_eta_s": None,
                    "gap_pct": None,
                    "path_json": "[]",
                    "edge_ids_json": "[]",
                    "error": "",
                }
                timed_model = None
                timed_heuristic = None
                counters = {}
                try:
                    prep_started = time.perf_counter()
                    cost_model, heuristic = engine.prepare_query(
                        event, str(case["goal"])
                    )
                    row["event_prepare_ms"] = (
                        time.perf_counter() - prep_started
                    ) * 1000.0
                    timed_model = TimedPredictor(heuristic.predictor.model)
                    heuristic.predictor.model = timed_model
                    timed_heuristic = TimedHeuristic(heuristic)

                    started = time.perf_counter()
                    result = search(
                        dataset.graph,
                        str(case["start"]),
                        str(case["goal"]),
                        cost_model,
                        algorithm="astar_ml",
                        weight=1.0,
                        ml_heuristic=timed_heuristic,
                    )
                    row["runtime_ms"] = (
                        time.perf_counter() - started
                    ) * 1000.0
                    _validate_result(
                        result,
                        model=cost_model,
                        start=str(case["start"]),
                        goal=str(case["goal"]),
                        edges=edges,
                    )
                    row["status"] = result["status"]
                    row["heuristic_prepare_ms"] = result.get("heuristic_prepare_ms")
                    row["ml_heuristic_eval_ms"] = timed_heuristic.elapsed_ms
                    row["model_predict_ms"] = timed_model.elapsed_ms
                    row["ml_prediction_calls"] = timed_model.calls
                    row["expansions"] = result.get("expansions")
                    row["unique_expansions"] = result.get("unique_expansions")
                    row["reopen_count"] = result.get("reopen_count")
                    row["stale_pops"] = result.get("stale_pops")
                    row["cost"] = result.get("cost")
                    row["distance_km"] = result.get("distance_km")
                    row["eta_s"] = result.get("eta_s")
                    row["path_json"] = json.dumps(
                        result.get("path", []), separators=(",", ":")
                    )
                    row["edge_ids_json"] = json.dumps(
                        result.get("directed_edge_ids", []), separators=(",", ":")
                    )
                    counters = heuristic.get_counters()
                    row["ml_fallbacks"] = counters["nonfinite_fallbacks"]
                    row["ml_negative_clamps"] = counters["negative_clamps"]
                    row["ml_goal_shortcuts"] = counters["goal_shortcuts"]
                except Exception as exc:
                    row["error"] = f"{type(exc).__name__}: {exc}"

                oracle_row = oracle[(scenario.case_id, scenario.scenario, repeat)]
                row["oracle_cost"] = oracle_row["cost"]
                row["oracle_eta_s"] = oracle_row["eta_s"]
                if not row["error"]:
                    if oracle_row["status"] == "no_route":
                        if row["status"] != "no_route":
                            row["status"] = "error"
                            row["error"] = (
                                "A*-ML found a route while Dijkstra reported no_route"
                            )
                    elif row["status"] != "ok":
                        row["status"] = "error"
                        row["error"] = (
                            "A*-ML did not find a route while Dijkstra found one"
                        )
                    else:
                        oracle_cost = float(oracle_row["cost"])
                        actual_cost = float(row["cost"])
                        if oracle_cost > 0:
                            row["gap_pct"] = (
                                100.0 * (actual_cost - oracle_cost) / oracle_cost
                            )
                        elif math.isclose(actual_cost, 0.0, abs_tol=1e-12):
                            row["gap_pct"] = 0.0
                rows.append(row)

    raw_path = OUT / "a03_d03_astar_ml_raw.csv"
    write_csv(raw_path, rows, fields)
    groups = summary_rows(rows, ("algorithm", "scenario"))
    summary_path = OUT / "a03_d03_astar_ml_summary.csv"
    write_csv(summary_path, groups, [
        "algorithm", "scenario", "samples", "ok", "no_route", "error",
        "avg_runtime_ms", "avg_expansions", "avg_gap_pct",
    ])
    errors = [r for r in rows if r["status"] == "error"]
    expected_rows = len(dataset.scenarios) * REPEATS
    if len(rows) != expected_rows:
        raise RuntimeError(f"Expected {expected_rows} A*-ML rows, wrote {len(rows)}")
    if errors:
        raise RuntimeError(
            f"A*-ML benchmark contains {len(errors)} error rows; "
            f"first error={errors[0]['error']}"
        )
    print(
        f"A*-ML PASS: scenarios={len(dataset.scenarios)}, repeats={REPEATS}, "
        f"rows={len(rows)}, model={schema['model']['type']}, "
        f"model_sha256={schema['model']['sha256']}"
    )
    return rows


def main() -> None:
    if not GRAPH.is_file() or not METADATA.is_file():
        raise FileNotFoundError(f"Repository frozen graph/metadata missing: {GRAPH}")
    if REPEATS != 4:
        print(f"WARNING: A03 canonical benchmark expects 4 repeats; got {REPEATS}")

    if WORK.exists():
        shutil.rmtree(WORK)
    WORK.mkdir(parents=True)
    d03_zip = WORK / "ambulance-d03.zip"
    d04_zip = WORK / "ambulance-d04.zip"
    google_drive_download(D03_ID, d03_zip)
    google_drive_download(D04_ID, d04_zip)

    d03_extract = WORK / "d03"
    d04_extract = WORK / "d04"
    safe_extract(d03_zip, d03_extract)
    safe_extract(d04_zip, d04_extract)
    d03_root = discover_d03_root(d03_extract)
    d04_root, model_schema, schema_path = discover_d04_root(d04_extract)

    print(f"D03 root: {d03_root}")
    print(f"D04 root: {d04_root}")
    print(f"D04 model schema: {schema_path}")
    print(f"D04 model framework: {model_schema['model']['framework']} "
          f"{model_schema['model']['framework_version']}")
    print(f"D04 model SHA256 declared: {model_schema['model']['sha256']}")

    install_exact_sklearn(model_schema)

    from src.data_adapter import D03Dataset

    dataset = D03Dataset.load(
        GRAPH, d03_root, metadata_path=METADATA,
        allow_candidate_snapshot=True, verify_checksums=True, strict_counts=True,
    )
    print(
        f"D03 frozen inputs PASS: OD={len(dataset.cases)}, "
        f"scenarios={len(dataset.scenarios)}, graph_sha256={dataset.graph_sha256}"
    )

    OUT.mkdir(parents=True, exist_ok=True)
    classical_rows = run_classical(dataset)
    ml_rows = run_astar_ml(dataset, d04_root, model_schema, classical_rows)

    manifest = {
        "date_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "graph_sha256": dataset.graph_sha256,
        "snapshot_status": dataset.snapshot_metadata.get("status"),
        "od_pairs": len(dataset.cases),
        "scenarios": len(dataset.scenarios),
        "repeats": REPEATS,
        "classical_rows": len(classical_rows),
        "astar_ml_rows": len(ml_rows),
        "classical_status_counts": {
            status: sum(r["status"] == status for r in classical_rows)
            for status in ("ok", "no_route", "error")
        },
        "astar_ml_status_counts": {
            status: sum(r["status"] == status for r in ml_rows)
            for status in ("ok", "no_route", "error")
        },
        "d03_files": {
            name: sha256(d03_root / name) for name in (
                "cases.json", "scenarios.json", "event_manifest.json",
                "test_freeze_manifest.json",
            )
        },
        "d04_model_sha256": model_schema["model"]["sha256"],
        "d04_schema_path": str(schema_path.relative_to(WORK)),
        "classification": (
            "internal candidate-graph benchmark; graph approval and data-split "
            "review remain separate acceptance gates"
        ),
    }
    (OUT / "a03_external_benchmark_manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    print("A03 EXTERNAL BENCHMARK COMPLETED")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
