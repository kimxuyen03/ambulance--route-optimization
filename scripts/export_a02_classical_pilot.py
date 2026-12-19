import csv
import hashlib
import json
import subprocess
from collections import Counter
from pathlib import Path


A02 = Path(__file__).resolve().parents[1]

D04 = A02.parent / "ambulance-d04"

OUTPUT = A02 / "docs" / "a02"

SOURCE_CSV = D04 / "pilot_results.csv"

OUTPUT_CSV = OUTPUT / "classical_pilot.csv"

OUTPUT_MANIFEST = (
    OUTPUT / "classical_pilot_manifest.json"
)


def sha256(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def read_json(path):

    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )


# 1. Verify the original D04 pilot
protocol = read_json(
    D04 / "pilot_protocol.json"
)

summary = read_json(
    D04 / "pilot_summary.json"
)

repro = read_json(
    D04 / "pilot_reproducibility.json"
)

assert summary["status"] == "PASS"

assert summary["completed_runs"] == 45

assert summary["correctness_passed"] == 45

assert repro["status"] == "PASS"

assert summary["test_data_loaded"] is False

assert protocol["split"] == "validation"

assert sha256(SOURCE_CSV) == (
    summary["pilot_results_sha256"]
)

assert sha256(
    D04 / "pilot_protocol.json"
) == summary["protocol_sha256"]

print("D04 source pilot verification: PASS")


# 2. Verify the A02 source commit
source_commit = protocol["a02_commit"]

subprocess.run(
    [
        "git",
        "-C",
        str(A02),
        "merge-base",
        "--is-ancestor",
        source_commit,
        "HEAD"
    ],
    check=True
)

print("A02 source ancestry: PASS")


# 3. Read all original pilot rows
with SOURCE_CSV.open(
    encoding="utf-8-sig",
    newline=""
) as file:

    reader = csv.DictReader(file)

    fields = reader.fieldnames

    rows = list(reader)

assert len(rows) == 45


# 4. Select only classical configurations
classical_names = [
    "Dijkstra",
    "A*",
    "WA*-1.5",
    "WA*-2.0"
]

classical_configs = {
    config["name"]: config

    for config in protocol["algorithms"]

    if config["algorithm"] != "astar_ml"
}

assert set(classical_configs) == set(
    classical_names
)

selected = [
    row for row in rows

    if row["algorithm_name"]
    in classical_names
]

assert len(selected) == 36


# 5. Verify experiment coverage
raw = read_json(
    D04 / "pilot_scenarios.json"
)

scenarios = (
    raw if isinstance(raw, list)
    else raw["scenarios"]
)

expected = {
    (
        event["case_id"],
        event["scenario"],
        config["name"],
        float(config["weight"]),
        1
    )

    for event in scenarios

    for config in classical_configs.values()
}

actual = []

for row in selected:

    config = classical_configs[
        row["algorithm_name"]
    ]

    assert row["correctness"] == "PASS"

    assert row["status"] == "ok"

    assert row["graph_sha"] == (
        protocol["graph_sha256"]
    )

    assert row["algorithm"] == (
        config["algorithm"]
    )

    actual.append((
        row["case_id"],
        row["scenario"],
        row["algorithm_name"],
        float(row["weight"]),
        int(row["repeat"])
    ))

assert len(actual) == len(set(actual))

assert set(actual) == expected

counts = Counter(
    row["algorithm_name"]

    for row in selected
)

for name in classical_names:

    assert counts[name] == 9

print("Classical experiment coverage: PASS")


# 6. Export the original rows without changing metrics
OUTPUT.mkdir(
    parents=True,
    exist_ok=True
)

with OUTPUT_CSV.open(
    "w",
    encoding="utf-8",
    newline=""
) as file:

    writer = csv.DictWriter(
        file,
        fieldnames=fields,
        lineterminator="\n"
    )

    writer.writeheader()

    writer.writerows(selected)


# 7. Verify the exported content
with OUTPUT_CSV.open(
    encoding="utf-8",
    newline=""
) as file:

    exported = list(
        csv.DictReader(file)
    )

assert exported == selected

print("Exported row equality: PASS")


# 8. Create provenance manifest
manifest = {
    "artifact": "classical_pilot.csv",

    "purpose": (
        "Classical baseline pilot results for A02"
    ),

    "provenance": (
        "Unmodified classical rows extracted from "
        "the original verified D04 pilot"
    ),

    "independent_new_experiment": False,

    "source_file": "D04/pilot_results.csv",

    "source_csv_sha256": sha256(SOURCE_CSV),

    "a02_execution_commit": source_commit,

    "graph_sha256":
        protocol["graph_sha256"],

    "pilot_protocol_sha256":
        sha256(D04 / "pilot_protocol.json"),

    "pilot_cases_sha256":
        protocol["pilot_cases_sha256"],

    "pilot_scenarios_sha256":
        protocol["pilot_scenarios_sha256"],

    "split": "validation",

    "od_count": 3,

    "scenario_count": 9,

    "algorithm_count": 4,

    "repeats": 1,

    "thread_limit":
        protocol["thread_limit"],

    "rows": len(exported),

    "rows_per_algorithm": dict(counts),

    "correctness_passed": len(exported),

    "test_data_loaded": False,

    "csv_sha256": sha256(OUTPUT_CSV)
}

with OUTPUT_MANIFEST.open(
    "w",
    encoding="utf-8",
    newline="\n"
) as file:

    json.dump(
        manifest,
        file,
        indent=2,
        ensure_ascii=False
    )

    file.write("\n")


# 9. Print final summary
print("=" * 60)

for name in classical_names:
    print(name, ":", counts[name])

print("Total classical runs:", len(exported))

print("Excluded ML runs:", len(rows) - len(exported))

print("Test data loaded: False")

print("Saved: docs/a02/classical_pilot.csv")

print("Saved: docs/a02/classical_pilot_manifest.json")

print("CLASSICAL PILOT EXPORT PASSED")