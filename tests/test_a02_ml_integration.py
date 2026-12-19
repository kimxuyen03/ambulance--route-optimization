import csv
import gzip
import hashlib
import json
import math
import os
import unittest
from collections import defaultdict
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from src.ml_integration import MLRoutingEngine


FEATURE_NAMES = [
    "h_geo_s",
    "delta_lat_deg",
    "delta_lng_deg",
    "open_in_degree",
    "open_out_degree",
    "mean_out_cost_s",
    "slow_edge_count",
    "closed_edge_count",
    "nearest_affected_edge_km",
]


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@unittest.skipUnless(
    os.environ.get("D03_DATA_DIR")
    and os.environ.get("D04_PILOT_DIR")
    and os.environ.get("HANOI_GRAPH_PATH"),
    "Real integration data not configured"
)
class MLIntegrationTests(unittest.TestCase):

    def test_real_validation_feature_parity(self):

        d03 = Path(os.environ["D03_DATA_DIR"])
        d04 = Path(os.environ["D04_PILOT_DIR"])

        graph_path = Path(
            os.environ["HANOI_GRAPH_PATH"]
        )

        # Verify the frozen pilot inputs
        manifest = json.loads(
            (d04 / "pilot_freeze_manifest.json")
            .read_text(encoding="utf-8-sig")
        )

        scenario_path = d04 / "pilot_scenarios.json"

        self.assertEqual(
            sha256(scenario_path),
            manifest["pilot_scenarios_sha256"].lower()
        )

        self.assertEqual(
            sha256(d04 / "model.joblib"),
            manifest["model_sha256"].lower()
        )

        print("\nFrozen pilot inputs: PASS")

        # Read the nine frozen validation scenarios
        raw = json.loads(
            scenario_path.read_text(
                encoding="utf-8-sig"
            )
        )

        scenarios = (
            raw if isinstance(raw, list)
            else raw["scenarios"]
        )

        events = {
            (event["case_id"], event["scenario"]): event
            for event in scenarios
        }

        self.assertEqual(len(events), 9)

        # Verify the original validation feature file
        checksums = {}

        for line in (
            d03 / "D03_SHA256SUMS.txt"
        ).read_text(
            encoding="utf-8-sig"
        ).splitlines():

            parts = line.strip().split(maxsplit=1)

            if len(parts) == 2:
                filename = Path(
                    parts[1].lstrip("*").strip()
                ).name

                checksums[filename] = parts[0].lower()

        feature_path = d03 / "val_features.csv.gz"

        self.assertEqual(
            sha256(feature_path),
            checksums["val_features.csv.gz"]
        )

        print("Validation data checksum: PASS")

        # Load graph, model and feature extractor
        engine = MLRoutingEngine(graph_path, d04)

        counts = defaultdict(int)
        checked = defaultdict(int)
        queries = {}
        goals = {}
        goal_checks = set()

        max_feature_difference = 0.0
        max_prediction_difference = 0.0

        # Compare sampled validation rows
        with threadpool_limits(limits=1):

            with gzip.open(
                feature_path,
                "rt",
                encoding="utf-8-sig",
                newline=""
            ) as file:

                reader = csv.DictReader(file)

                for row in reader:

                    key = (
                        row["case_id"],
                        row["scenario"]
                    )

                    if key not in events:
                        continue

                    event = events[key]

                    goal_id = row["goal_node_id"]
                    node_id = row["node_id"]

                    signature = event["event_signature"]

                    self.assertEqual(
                        row["event_signature"],
                        "" if signature is None
                        else str(signature)
                    )

                    counts[key] += 1

                    if key not in queries:

                        _, heuristic = (
                            engine.prepare_query(
                                event,
                                goal_id
                            )
                        )

                        queries[key] = heuristic
                        goals[key] = goal_id

                    self.assertEqual(
                        goal_id, goals[key]
                    )

                    # Check one row every 500 rows,
                    # and always check the goal node
                    if (
                        counts[key] % 500 != 1
                        and node_id != goal_id
                    ):
                        continue

                    heuristic = queries[key]

                    expected = np.array(
                        [
                            float(row[name])
                            for name in FEATURE_NAMES
                        ],
                        dtype=np.float64
                    )

                    actual = np.array(
                        engine.extractor.vector(
                            node_id,
                            goal_id,
                            heuristic.context
                        ),
                        dtype=np.float64
                    )

                    self.assertEqual(actual.shape, (9,))

                    np.testing.assert_allclose(
                        actual,
                        expected,
                        rtol=1e-12,
                        atol=1e-9
                    )

                    difference = float(
                        np.max(
                            np.abs(actual - expected)
                        )
                    )

                    max_feature_difference = max(
                        max_feature_difference,
                        difference
                    )

                    # Compare the real ML predictions
                    if node_id == goal_id:
                        expected_prediction = 0.0
                        goal_checks.add(key)

                    else:
                        raw_prediction = float(
                            engine.predictor.model.predict(
                                expected.reshape(1, -1)
                            )[0]
                        )

                        if not math.isfinite(
                            raw_prediction
                        ):
                            expected_prediction = expected[0]

                        else:
                            expected_prediction = max(
                                0.0,
                                raw_prediction
                            )

                    actual_prediction = heuristic(
                        node_id, goal_id
                    )

                    self.assertTrue(
                        math.isclose(
                            expected_prediction,
                            actual_prediction,
                            rel_tol=1e-10,
                            abs_tol=1e-8
                        )
                    )

                    max_prediction_difference = max(
                        max_prediction_difference,
                        abs(
                            expected_prediction
                            - actual_prediction
                        )
                    )

                    checked[key] += 1

        # Confirm all nine scenarios were tested
        self.assertEqual(
            set(checked), set(events)
        )

        self.assertEqual(
            goal_checks, set(events)
        )

        print("-" * 60)

        for key in sorted(checked):
            print(
                key,
                "Rows checked:",
                checked[key],
                "PASS"
            )

        print("-" * 60)
        print("Scenarios checked:", len(checked))
        print("Goal rows checked:", len(goal_checks))
        print("Sampled rows checked:", sum(checked.values()))

        print(
            "Maximum feature difference:",
            max_feature_difference
        )

        print(
            "Maximum prediction difference (s):",
            max_prediction_difference
        )

        print("Feature parity: PASS")
        print("Prediction parity: PASS")
        print("h_ML(goal) = 0: PASS")
        print("Test dataset loaded: False")
        print("ALL ML INTEGRATION CHECKS PASSED")


if __name__ == "__main__":
    unittest.main()