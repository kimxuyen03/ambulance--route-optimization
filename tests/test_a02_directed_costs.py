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
)


ROOT = Path(__file__).resolve().parents[1]

GRAPH_PATH = (
    ROOT
    / "data"
    / "hanoi-road-snapshot-candidate-v1"
    / "hanoi-road-graph.json"
)


def sha256_file(path):

    with path.open("rb") as file:
        return hashlib.file_digest(
            file, "sha256"
        ).hexdigest()


class DirectedCostTests(unittest.TestCase):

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

        self.forward = self.graph.adjacency["A"][0]
        self.reverse = self.graph.adjacency["B"][0]

    def make_event(self, slow=None, closed=None):

        return {
            "slow_directed_edges": slow or [],
            "closed_directed_edges": closed or [],
        }

    def test_normal_cost_in_seconds(self):

        model = CostModel.from_event(
            self.graph,
            self.make_event(),
        )

        self.assertEqual(model.objective, "time")

        self.assertAlmostEqual(
            model.edge_cost(self.forward),
            90.0,
        )

        self.assertAlmostEqual(
            model.edge_cost(self.reverse),
            90.0,
        )

    def test_forward_congestion_only(self):

        model = CostModel.from_event(
            self.graph,
            self.make_event(
                slow=["0:R01:f"]
            ),
        )

        self.assertAlmostEqual(
            model.edge_cost(self.forward),
            300.0,
        )

        self.assertAlmostEqual(
            model.edge_cost(self.reverse),
            90.0,
        )

    def test_reverse_congestion_only(self):

        model = CostModel.from_event(
            self.graph,
            self.make_event(
                slow=["0:R01:r"]
            ),
        )

        self.assertAlmostEqual(
            model.edge_cost(self.forward),
            90.0,
        )

        self.assertAlmostEqual(
            model.edge_cost(self.reverse),
            300.0,
        )

    def test_forward_closure_only(self):

        model = CostModel.from_event(
            self.graph,
            self.make_event(
                closed=["0:R01:f"]
            ),
        )

        self.assertIsNone(
            model.edge_cost(self.forward)
        )

        self.assertAlmostEqual(
            model.edge_cost(self.reverse),
            90.0,
        )

        # Verify actual routing behavior
        forward_result = search(
            self.graph,
            "A",
            "B",
            model,
            "dijkstra",
        )

        reverse_result = search(
            self.graph,
            "B",
            "A",
            model,
            "dijkstra",
        )

        self.assertEqual(
            forward_result["status"],
            "no_route",
        )

        self.assertEqual(
            reverse_result["status"],
            "ok",
        )

        self.assertAlmostEqual(
            reverse_result["cost"],
            90.0,
        )

    def test_invalid_event_rejected(self):

        invalid_events = [
            # Unknown edge ID
            {
                "slow_directed_edges": ["unknown_edge"],
                "closed_directed_edges": [],
            },

            # Same edge is both slow and closed
            {
                "slow_directed_edges": ["0:R01:f"],
                "closed_directed_edges": ["0:R01:f"],
            },

            # Duplicate directed edge ID
            {
                "slow_directed_edges": [
                    "0:R01:f",
                    "0:R01:f",
                ],
                "closed_directed_edges": [],
            },
        ]

        for event in invalid_events:

            with self.subTest(event=event):

                with self.assertRaises(ValueError):

                    CostModel.from_event(
                        self.graph,
                        event,
                    )


class RealPilotCostTests(unittest.TestCase):

    @unittest.skipUnless(
        os.environ.get("D04_PILOT_DIR"),
        "Set D04_PILOT_DIR to enable real pilot tests",
    )
    def test_all_frozen_pilot_event_costs(self):

        pilot_dir = Path(
            os.environ["D04_PILOT_DIR"]
        )

        manifest_path = (
            pilot_dir
            / "pilot_freeze_manifest.json"
        )

        scenario_path = (
            pilot_dir
            / "pilot_scenarios.json"
        )

        with manifest_path.open(
            encoding="utf-8"
        ) as file:
            manifest = json.load(file)

        self.assertEqual(
            sha256_file(scenario_path),
            manifest["pilot_scenarios_sha256"]
        )

        self.assertEqual(
            sha256_file(GRAPH_PATH),
            manifest["graph_sha256"]
        )

        with scenario_path.open(
            encoding="utf-8"
        ) as file:
            scenarios = json.load(file)

        graph = RoadGraph.from_json(GRAPH_PATH)

        self.assertEqual(len(scenarios), 9)

        self.assertEqual(
            graph.directed_edge_count,
            74866
        )

        checked_edges = 0

        for event in scenarios:

            model = CostModel.from_event(
                graph,
                event,
            )

            self.assertEqual(
                model.objective,
                "time",
            )

            slow = set(
                event["slow_directed_edges"]
            )

            closed = set(
                event["closed_directed_edges"]
            )

            for outgoing in graph.adjacency.values():

                for edge in outgoing:

                    edge_id = edge.directed_edge_id

                    actual = model.edge_cost(edge)

                    if edge_id in closed:

                        self.assertIsNone(actual)

                    else:

                        speed = (
                            12.0
                            if edge_id in slow
                            else 40.0
                        )

                        expected = (
                            edge.distance_km
                            / speed
                            * 3600.0
                        )

                        self.assertIsNotNone(actual)

                        self.assertTrue(
                            math.isclose(
                                actual,
                                expected,
                                rel_tol=1e-10,
                                abs_tol=1e-9,
                            )
                        )

                    checked_edges += 1

            print(
                "\nPASS:",
                event["case_id"],
                event["scenario"],
            )

        self.assertEqual(
            checked_edges,
            673794,
        )

        print("\nFrozen pilot inputs: PASS")
        print("Pilot scenarios checked: 9")
        print("Directed edge cost checks:", checked_edges)
        print("ALL REAL PILOT COST CHECKS PASSED")


if __name__ == "__main__":
    unittest.main(verbosity=2)