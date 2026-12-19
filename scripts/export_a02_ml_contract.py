import hashlib
import inspect
import json
import shutil
import subprocess
import sys
from pathlib import Path


A02 = Path(__file__).resolve().parents[1]

D04 = A02.parent / "ambulance-d04"

OUTPUT = A02 / "docs" / "a02"

sys.path.insert(0, str(A02))

from src.a02_baseline import search

from src.ml_heuristic import MLHeuristic

from src.ml_integration import (
    MLRoutingEngine,
    MLQueryHeuristic
)


def sha256(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def read_json(path):

    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )


# 1. Verify the frozen D04 model schema
protocol = read_json(
    D04 / "pilot_protocol.json"
)

schema_path = D04 / "model_schema.json"

schema = read_json(schema_path)

assert sha256(schema_path) == (
    protocol["model_schema_sha256"]
)

assert sha256(
    D04 / "model.joblib"
) == protocol["model_sha256"]

print("Frozen D04 model schema: PASS")


# 2. Verify the original feature order
feature_order = [
    "h_geo_s",
    "delta_lat_deg",
    "delta_lng_deg",
    "open_in_degree",
    "open_out_degree",
    "mean_out_cost_s",
    "slow_edge_count",
    "closed_edge_count",
    "nearest_affected_edge_km"
]

model_input = schema["input"]

matching_keys = [
    key

    for key, value in model_input.items()

    if isinstance(value, list)
    and value == feature_order
]

assert matching_keys, (
    "Feature order not found in model schema"
)

print("Feature count:", len(feature_order))
print("Feature order: PASS")


# 3. Verify feature implementation and manifest
assert sha256(
    D04 / "feature_extractor.py"
) == model_input[
    "feature_extractor_sha256"
].lower()

assert sha256(
    D04 / "feature_manifest.json"
) == model_input[
    "feature_manifest_sha256"
].lower()

for filename, expected_hash in model_input[
    "runtime_dependencies"
].items():

    assert sha256(
        D04 / filename
    ) == expected_hash.lower()

print("Feature implementation and dependencies: PASS")


# 4. Verify the A02 execution commit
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


# 5. Copy the exact model and feature schemas
OUTPUT.mkdir(
    parents=True,
    exist_ok=True
)

documents = {
    "model_schema.json":
        "d04_model_schema.json",

    "feature_manifest.json":
        "d03_feature_manifest.json"
}

for source_name, destination_name in documents.items():

    source = D04 / source_name

    destination = OUTPUT / destination_name

    shutil.copy2(
        source,
        destination
    )

    assert sha256(source) == sha256(destination)

    print(destination_name, "PASS")


# 6. Create the A02 ML interface contract
contract = {
    "schema_version": "a02-ml-interface-v1",

    "a02_execution_commit":
        source_commit,

    "routing_objective":
        "time",

    "cost_unit":
        "seconds",

    "graph_sha256":
        protocol["graph_sha256"],

    "traffic_assumptions": {
        "normal_speed_kmh": 40.0,

        "congestion_speed_kmh": 12.0,

        "closed_edges_available": False
    },

    "feature_input": {
        "count": 9,

        "order": feature_order,

        "dtype": "float64",

        "vector_shape": [9],

        "source":
            "Original D03 RoadFeatureExtractor"
    },

    "prediction_output": {
        "quantity":
            "Estimated remaining travel time",

        "unit":
            "seconds"
    },

    "entrypoints": {
        "routing_engine": {
            "module":
                "src.ml_integration",

            "class":
                "MLRoutingEngine",

            "constructor_signature":
                str(inspect.signature(MLRoutingEngine))
        },

        "prepare_query": {
            "signature":
                str(inspect.signature(
                    MLRoutingEngine.prepare_query
                )),

            "returns": [
                "CostModel",
                "MLQueryHeuristic"
            ]
        },

        "heuristic_callback": {
            "signature":
                str(inspect.signature(
                    MLQueryHeuristic.__call__
                ))
        },

        "prediction_wrapper": {
            "signature":
                str(inspect.signature(
                    MLHeuristic.estimate
                ))
        },

        "search": {
            "signature":
                str(inspect.signature(search)),

            "algorithm":
                "astar_ml",

            "model_weight": 1.0
        }
    },

    "runtime_contract": {
        "goal_heuristic_zero": True,

        "negative_prediction_handling":
            "Clamp to zero",

        "nonfinite_prediction_fallback":
            "Geographic heuristic h_geo_s",

        "invalid_feature_vector":
            "Reject invalid input",

        "node_reopening": True,

        "stale_heap_entries":
            "Skip",

        "oracle":
            "Dijkstra using the same cost model",

        "ml_admissibility_guaranteed": False,

        "ml_optimality_bound_claimed": False
    },

    "d04_artifacts": {
        "model_file":
            "model.joblib",

        "model_sha256":
            protocol["model_sha256"],

        "model_schema_reference":
            "d04_model_schema.json",

        "model_schema_sha256":
            sha256(schema_path),

        "feature_manifest_reference":
            "d03_feature_manifest.json",

        "feature_manifest_sha256":
            model_input[
                "feature_manifest_sha256"
            ].lower(),

        "feature_extractor_sha256":
            model_input[
                "feature_extractor_sha256"
            ].lower(),

        "runtime_dependencies":
            model_input[
                "runtime_dependencies"
            ]
    },

    "validation": {
        "scope":
            "Validation OD pairs only",

        "feature_parity_samples": 675,

        "maximum_feature_difference": 0.0,

        "maximum_prediction_difference": 0.0,

        "goal_heuristic_check":
            "PASS",

        "real_graph_pilot_correctness":
            "45/45 PASS",

        "test_data_used": False
    }
}


# 7. Save ML interface schema
output_path = (
    OUTPUT / "ml_interface_schema.json"
)

with output_path.open(
    "w",
    encoding="utf-8",
    newline="\n"
) as file:

    json.dump(
        contract,
        file,
        indent=2,
        ensure_ascii=False
    )

    file.write("\n")


# 8. Verify saved references
saved = read_json(output_path)

assert saved["feature_input"]["order"] == (
    feature_order
)

assert sha256(
    OUTPUT / "d04_model_schema.json"
) == saved["d04_artifacts"][
    "model_schema_sha256"
]

assert sha256(
    OUTPUT / "d03_feature_manifest.json"
) == saved["d04_artifacts"][
    "feature_manifest_sha256"
]

print("=" * 60)

print("A02 ML interface: PASS")

print("Model schema reference: PASS")

print("Feature manifest reference: PASS")

print("Saved: docs/a02/ml_interface_schema.json")

print("Saved: docs/a02/d04_model_schema.json")

print("Saved: docs/a02/d03_feature_manifest.json")

print("ML INTERFACE EXPORT PASSED")