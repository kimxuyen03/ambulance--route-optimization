
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from threadpoolctl import threadpool_limits


ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT))

from src.ml_integration import MLRoutingEngine


D03 = ROOT.parent / "ambulance-d03-protocol-v1"

D04 = ROOT.parent / "ambulance-d04-protocol-v1"

GRAPH = (
    ROOT.parent
    / "hanoi-road-snapshot-candidate-v1"
    / "hanoi-road-graph.json"
)


def read_json(path):

    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )


def sha256(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def main():

    print("=" * 60)
    print("A03 PROTOCOL ML INTEGRATION")
    print("=" * 60)

    # 1. Verify D04 protocol artifacts

    schema = read_json(
        D04 / "model_schema.json"
    )

    protocol = read_json(
        D04 / "pilot_protocol.json"
    )

    manifest = read_json(
        D03 / "protocol_feature_data_manifest.json"
    )

    assert schema["schema_version"] == (
        "d04-model-protocol-v1"
    )

    assert schema["input"]["feature_count"] == 13

    assert sha256(GRAPH) == schema["graph"]["sha256"]

    assert sha256(
        D04 / "model.joblib"
    ) == schema["model"]["sha256"]

    for filename, expected in (
        protocol["artifact_checksums"].items()
    ):

        assert sha256(D04 / filename) == expected

    cols = schema["input"]["feature_order"]

    assert cols == manifest["feature_order"]

    print("D04 protocol artifact checksums: PASS")

    # 2. Load validation data only

    val_info = manifest["results"]["validation"]

    val_path = D03 / val_info["file"]

    assert sha256(val_path) == val_info["sha256"]

    val = pd.read_csv(val_path)

    assert len(val) == 7500

    required_columns = {
        "goal_id",
        "scenario",
        "node_id",
        *cols
    }

    assert required_columns.issubset(
        val.columns
    )

    print("Validation data SHA256: PASS")

    # 3. Reuse the nine frozen pilot scenarios

    cases = {

        case["id"]: case

        for case in read_json(
            D04 / "pilot_cases.json"
        )
    }

    events = read_json(
        D04 / "pilot_scenarios.json"
    )

    assert len(cases) == 3
    assert len(events) == 9

    assert all(
        c["split"] == "validation"
        for c in cases.values()
    )

    # 4. Load the actual A03 routing engine

    engine = MLRoutingEngine(
        GRAPH,
        D04
    )

    assert len(engine.graph.nodes) == 37941

    assert engine.predictor.feature_count == 13

    assert list(
        engine.predictor.feature_order
    ) == cols

    edge_lookup = {

        edge.directed_edge_id: edge

        for outgoing in (
            engine.graph.adjacency.values()
        )

        for edge in outgoing
    }

    assert len(edge_lookup) == 74866

    print("A03 graph and ML engine loaded: PASS")
    print("Graph nodes:", len(engine.graph.nodes))
    print("Directed edges:", len(edge_lookup))
    print("Model feature count: 13")

    # 5. Compare runtime features and predictions

    max_feature_difference = 0.0
    max_prediction_difference = 0.0

    rows_checked = 0
    goal_checks = 0
    cache_checks = 0

    with threadpool_limits(limits=6):

        for event in events:

            case = cases[event["case_id"]]

            goal = case["goal"]

            cost_model, heuristic = (
                engine.prepare_query(
                    event,
                    goal
                )
            )

            # Check the actual scenario cost model.

            for edge_id in event[
                "slow_directed_edges"
            ]:

                edge = edge_lookup[edge_id]

                assert np.isclose(
                    cost_model.edge_speed(edge),
                    12.0
                )

            for edge_id in event[
                "closed_directed_edges"
            ]:

                edge = edge_lookup[edge_id]

                assert (
                    cost_model.edge_cost(edge)
                    is None
                )

            # Take 25 validation samples per scenario.

            selected = val[
                (val["goal_id"] == case["goal_id"])
                &
                (val["scenario"] == event["scenario"])
            ]

            assert len(selected) >= 25

            selected = selected.sample(
                n=25,
                random_state=20261218
            )

            assert selected["node_id"].nunique() == 25

            offline_features = selected[cols].to_numpy(
                dtype=np.float64
            )

            raw_predictions = (
                engine.predictor.model.predict(
                    offline_features
                )
            )

            expected_predictions = np.where(
                np.isfinite(raw_predictions),
                np.maximum(raw_predictions, 0.0),
                offline_features[:, 0]
            )

            for index, (_, row) in enumerate(
                selected.iterrows()
            ):

                node = str(row["node_id"])

                assert node != goal

                offline = offline_features[index]

                online = np.asarray(
                    engine.extractor.vector(
                        node,
                        goal,
                        heuristic.context
                    ),
                    dtype=np.float64
                )

                assert online.shape == (13,)

                difference = float(
                    np.max(
                        np.abs(online - offline)
                    )
                )

                max_feature_difference = max(
                    max_feature_difference,
                    difference
                )

                assert np.allclose(
                    online,
                    offline,
                    rtol=1e-12,
                    atol=1e-9
                )

                prediction = heuristic(
                    node,
                    goal
                )

                expected = float(
                    expected_predictions[index]
                )

                prediction_difference = abs(
                    prediction - expected
                )

                max_prediction_difference = max(
                    max_prediction_difference,
                    prediction_difference
                )

                assert np.isclose(
                    prediction,
                    expected,
                    rtol=1e-12,
                    atol=1e-9
                )

                # Repeat the same request.
                # It must use the query cache.

                repeated = heuristic(
                    node,
                    goal
                )

                assert repeated == prediction

                rows_checked += 1

            # Goal shortcut must not invoke the model.

            assert heuristic(goal, goal) == 0.0

            goal_checks += 1

            counters = heuristic.get_counters()

            assert counters["model_predictions"] == 25

            assert counters["cache_hits"] == 25

            assert counters["cache_entries"] == 25

            assert counters[
                "feature_extraction_calls"
            ] == 25

            assert counters["goal_shortcuts"] == 1

            # Create another query to confirm cache isolation.

            _, fresh = engine.prepare_query(
                event,
                goal
            )

            assert fresh.get_counters()[
                "cache_entries"
            ] == 0

            assert fresh.get_counters()[
                "model_predictions"
            ] == 0

            cache_checks += 1

            print(
                case["id"],
                event["scenario"],
                "| Feature parity: PASS",
                "| Prediction parity: PASS",
                "| Cache: PASS"
            )

    assert rows_checked == 225
    assert goal_checks == 9
    assert cache_checks == 9

    # 6. Save integration evidence

    output = ROOT / "docs" / "a03"

    output.mkdir(
        parents=True,
        exist_ok=True
    )

    report = {
        "status": "PASS",
        "scope": "validation_only",
        "a03_ml_interface": "protocol_13_features",
        "graph_sha256": schema["graph"]["sha256"],
        "model_sha256": schema["model"]["sha256"],
        "feature_count": 13,
        "scenarios_checked": 9,
        "sampled_rows_checked": rows_checked,
        "goal_zero_checks": goal_checks,
        "cache_isolation_checks": cache_checks,
        "max_feature_difference":
            max_feature_difference,
        "max_prediction_difference_s":
            max_prediction_difference,
        "cost_model_event_checks": "PASS",
        "feature_parity": "PASS",
        "prediction_parity": "PASS",
        "cache_validation": "PASS",
        "common_runner_pilot": "pending",
        "test_data_loaded": False
    }

    report_path = (
        output / "protocol_ml_integration.json"
    )

    report_path.write_text(
        json.dumps(
            report,
            indent=2,
            allow_nan=False
        ) + "\n",
        encoding="utf-8"
    )

    print("=" * 60)
    print("Scenarios checked: 9")
    print("Sampled rows checked:", rows_checked)
    print("Maximum feature difference:", max_feature_difference)
    print("Maximum prediction difference (s):", max_prediction_difference)
    print("Scenario cost model: PASS")
    print("Feature parity: PASS")
    print("Prediction parity: PASS")
    print("Per-query cache: PASS")
    print("Cache isolation: PASS")
    print("h_ML(goal) = 0: PASS")
    print("Test data loaded: False")
    print("Saved:", report_path)
    print("ALL A03 PROTOCOL ML INTEGRATION CHECKS PASSED")


if __name__ == "__main__":
    main()
