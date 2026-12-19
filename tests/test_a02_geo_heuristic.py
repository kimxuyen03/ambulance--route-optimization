import hashlib
import json
import math
import os
import unittest
from pathlib import Path

from src.a02_baseline import (
    RoadGraph,
    CostModel,
    search,
    geographic_distance_scale,
    geographic_heuristic,
)


ROOT = Path(__file__).resolve().parents[1]

GRAPH_PATH = (
    ROOT
    / "data"
    / "hanoi-road-snapshot-candidate-v1"
    / "hanoi-road-graph.json"
)

EXPECTED_GRAPH_SHA256 = (
    "7a160ba119536bc9095976a6ed552ffb5618f334f2ea13b207da593267bda1b0"
)


def sha256_file(path):
    with path.open("rb") as file:
        return hashlib.file_digest(
            file, "sha256"
        ).hexdigest()


class GeographicHeuristicTests(unittest.TestCase):

    def setUp(self):

        self.graph = RoadGraph.from_dict({
            "nodes": [
                {
                    "id": "A",
                    "lat": 21.0,
                    "lng": 105.0,
                },
                {
                    "id": "B",
                    "lat": 21.0,
                    "lng": 105.001,
                },
            ],

            "roads": [
                {
                    "id": "R01",
                    "from": "A",
                    "to": "B",
                    "distance_km": 1.0,
                    "bidirectional": True,
                },
            ],
        })

        self.scale = geographic_distance_scale(
            self.graph
        )

        self.events = [
            {
                "slow_directed_edges": [],
                "closed_directed_edges": [],
            },
            {
                "slow_directed_edges": ["0:R01:f"],
                "closed_directed_edges": [],
            },
            {
                "slow_directed_edges": [],
                "closed_directed_edges": ["0:R01:f"],
            },
        ]

    def test_heuristic_at_goal_is_zero(self):

        model = CostModel.from_event(
            self.graph,
            self.events[0],
        )

        h = geographic_heuristic(
            self.graph,
            "A",
            "A",
            model,
            self.scale,
        )

        self.assertEqual(h, 0.0)

    def test_same_heuristic_across_events(self):

        values = []

        for event in self.events:

            model = CostModel.from_event(
                self.graph,
                event,
            )

            h = geographic_heuristic(
                self.graph,
                "A",
                "B",
                model,
                self.scale,
            )

            values.append(h)

        self.assertAlmostEqual(
            values[0], values[1]
        )

        self.assertAlmostEqual(
            values[0], values[2]
        )

    def test_astar_matches_dijkstra_time(self):

        for event in self.events:

            model = CostModel.from_event(
                self.graph,
                event,
            )

            for start, goal in [
                ("A", "B"),
                ("B", "A"),
            ]:

                with self.subTest(
                    start=start,
                    goal=goal,
                    event=event,
                ):

                    oracle = search(
                        self.graph,
                        start,
                        goal,
                        model,
                        "dijkstra",
                    )

                    astar = search(
                        self.graph,
                        start,
                        goal,
                        model,
                        "astar",
                    )

                    self.assertEqual(
                        astar["status"],
                        oracle["status"],
                    )

                    if oracle["status"] == "ok":

                        self.assertAlmostEqual(
                            astar["cost"],
                            oracle["cost"],
                        )


class D03HeuristicAlignmentTests(unittest.TestCase):

    @unittest.skipUnless(
        os.environ.get("D03_DATA_DIR"),
        "Set D03_DATA_DIR to enable D03 alignment test",
    )
    def test_all_validation_heuristics(self):

        import pandas as pd

        d03_dir = Path(
            os.environ["D03_DATA_DIR"]
        )

        val_path = (
            d03_dir / "val_features.csv.gz"
        )

        # Verify the graph snapshot
        self.assertEqual(
            sha256_file(GRAPH_PATH),
            EXPECTED_GRAPH_SHA256,
        )

        # Verify validation data checksum
        recorded = {}

        checksum_file = (
            d03_dir / "D03_SHA256SUMS.txt"
        )

        for line in checksum_file.read_text(
            encoding="utf-8-sig"
        ).splitlines():

            if not line.strip():
                continue

            digest, filename = line.split(maxsplit=1)

            recorded[
                filename.lstrip("*").strip()
            ] = digest.lower()

        self.assertEqual(
            sha256_file(val_path),
            recorded["val_features.csv.gz"],
        )

        graph = RoadGraph.from_json(
            GRAPH_PATH
        )

        scale = geographic_distance_scale(
            graph
        )

        # Load frozen validation events
        with (
            d03_dir / "ml_scenarios.json"
        ).open(encoding="utf-8-sig") as file:

            events = json.load(file)

        models = {}

        for event in events:

            if event["split"] != "validation":
                continue

            key = (
                event["case_id"],
                event["scenario"],
            )

            models[key] = CostModel.from_event(
                graph,
                event,
            )

        self.assertEqual(len(models), 15)

        rows_checked = 0
        goal_rows = 0
        max_difference = 0.0
        overestimate_count = 0

        reader = pd.read_csv(
            val_path,
            usecols=[
                "case_id",
                "scenario",
                "node_id",
                "goal_node_id",
                "h_geo_s",
                "label_eta_s",
            ],
            chunksize=100000,
        )

        for chunk in reader:

            for row in chunk.itertuples(
                index=False
            ):

                model = models[
                    (row.case_id, row.scenario)
                ]

                actual = geographic_heuristic(
                    graph,
                    row.node_id,
                    row.goal_node_id,
                    model,
                    scale,
                )

                expected = float(
                    row.h_geo_s
                )

                difference = abs(
                    actual - expected
                )

                max_difference = max(
                    max_difference,
                    difference,
                )

                # Allow tiny floating-point differences
                self.assertTrue(
                    math.isclose(
                        actual,
                        expected,
                        rel_tol=1e-10,
                        abs_tol=1e-8,
                    ),
                    msg=(
                        f"Heuristic mismatch: "
                        f"{row.node_id}, "
                        f"{row.goal_node_id}, "
                        f"A02={actual}, D03={expected}"
                    ),
                )

                if row.node_id == row.goal_node_id:

                    self.assertEqual(actual, 0.0)
                    goal_rows += 1

                if actual > float(row.label_eta_s) + 1e-6:

                    overestimate_count += 1

                rows_checked += 1

            print(
                "\nValidation rows checked:",
                rows_checked
            )

        self.assertEqual(rows_checked, 552995)
        self.assertEqual(goal_rows, 15)
        self.assertEqual(overestimate_count, 0)

        print("\nFrozen graph SHA256: PASS")
        print("Validation data SHA256: PASS")
        print("Validation scenarios:", len(models))
        print("Geographic distance scale:", scale)
        print("Total rows checked:", rows_checked)
        print("Maximum difference (s):", max_difference)
        print("Goal rows:", goal_rows)
        print("Heuristic overestimations:", overestimate_count)
        print("ALL D03 HEURISTIC CHECKS PASSED")


if __name__ == "__main__":
    unittest.main(verbosity=2)