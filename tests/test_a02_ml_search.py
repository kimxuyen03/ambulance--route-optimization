import unittest

from src.a02_baseline import (
    RoadGraph,
    CostModel,
    search,
)


class MLSearchTests(unittest.TestCase):

    def setUp(self):

        # Create a small directed graph
        # At 40 km/h, 1 km corresponds to 90 seconds

        self.graph = RoadGraph.from_dict({
            "nodes": [
                {
                    "id": "S",
                    "lat": 21.0,
                    "lng": 105.0,
                },
                {
                    "id": "A",
                    "lat": 21.0,
                    "lng": 105.001,
                },
                {
                    "id": "B",
                    "lat": 21.001,
                    "lng": 105.0,
                },
                {
                    "id": "G",
                    "lat": 21.001,
                    "lng": 105.001,
                },
            ],

            "roads": [
                {
                    "id": "S_A",
                    "from": "S",
                    "to": "A",
                    "distance_km": 5.0 / 90.0,
                    "bidirectional": False,
                },
                {
                    "id": "S_B",
                    "from": "S",
                    "to": "B",
                    "distance_km": 2.0 / 90.0,
                    "bidirectional": False,
                },
                {
                    "id": "B_A",
                    "from": "B",
                    "to": "A",
                    "distance_km": 1.0 / 90.0,
                    "bidirectional": False,
                },
                {
                    "id": "A_G",
                    "from": "A",
                    "to": "G",
                    "distance_km": 10.0 / 90.0,
                    "bidirectional": False,
                },
            ],
        })

        self.model = CostModel.from_event(
            self.graph,
            {
                "slow_directed_edges": [],
                "closed_directed_edges": [],
            },
        )

    def test_reopen_improves_route(self):

        def fake_ml(node_id, goal_id):

            values = {
                "S": 0.0,
                "A": 0.0,
                "B": 4.0,
                "G": 0.0,
            }

            return values[node_id]

        result = search(
            self.graph,
            "S",
            "G",
            self.model,
            "astar_ml",
            ml_heuristic=fake_ml,
        )

        self.assertEqual(
            result["status"], "ok"
        )

        self.assertEqual(
            result["path"],
            ["S", "B", "A", "G"]
        )

        self.assertAlmostEqual(
            result["cost"], 13.0
        )

        self.assertAlmostEqual(
            result["eta_s"], 13.0
        )

        self.assertEqual(
            result["reopen_count"], 1
        )

        self.assertEqual(
            result["expansions"],
            result["unique_expansions"] + 1
        )

        self.assertEqual(
            result["directed_edge_ids"],
            [
                "1:S_B:f",
                "2:B_A:f",
                "3:A_G:f",
            ],
        )

    def test_stale_heap_entries_ignored(self):

        result = search(
            self.graph,
            "S",
            "G",
            self.model,
            "astar_ml",
            ml_heuristic=lambda n, g: 0.0,
        )

        self.assertEqual(
            result["status"], "ok"
        )

        self.assertAlmostEqual(
            result["cost"], 13.0
        )

        self.assertGreaterEqual(
            result["stale_pops"], 1
        )

    def test_goal_heuristic_is_zero(self):

        calls = []

        def fake_ml(node_id, goal_id):

            calls.append(node_id)

            return 999.0

        result = search(
            self.graph,
            "G",
            "G",
            self.model,
            "astar_ml",
            ml_heuristic=fake_ml,
        )

        self.assertEqual(
            result["status"], "ok"
        )

        self.assertEqual(
            result["cost"], 0.0
        )

        self.assertEqual(
            result["heuristic_calls"], 0
        )

        self.assertEqual(calls, [])

    def test_nonfinite_heuristic_fallback(self):

        oracle = search(
            self.graph,
            "S",
            "G",
            self.model,
            "dijkstra",
        )

        for value in [
            float("nan"),
            float("inf"),
            float("-inf"),
        ]:

            with self.subTest(value=value):

                result = search(
                    self.graph,
                    "S",
                    "G",
                    self.model,
                    "astar_ml",
                    ml_heuristic=lambda n, g: value,
                )

                self.assertEqual(
                    result["status"],
                    "ok",
                )

                self.assertAlmostEqual(
                    result["cost"],
                    oracle["cost"],
                )

                self.assertGreater(
                    result["heuristic_fallbacks"],
                    0,
                )

    def test_negative_heuristic_clamped(self):

        result = search(
            self.graph,
            "S",
            "G",
            self.model,
            "astar_ml",
            ml_heuristic=lambda n, g: -5.0,
        )

        self.assertEqual(
            result["status"], "ok"
        )

        self.assertAlmostEqual(
            result["cost"], 13.0
        )

        self.assertGreater(
            result["negative_clamps"], 0
        )

    def test_no_route_with_closure(self):

        model = CostModel.from_event(
            self.graph,
            {
                "slow_directed_edges": [],
                "closed_directed_edges": [
                    "3:A_G:f"
                ],
            },
        )

        result = search(
            self.graph,
            "S",
            "G",
            model,
            "astar_ml",
            ml_heuristic=lambda n, g: 0.0,
        )

        self.assertEqual(
            result["status"], "no_route"
        )

        self.assertIsNone(result["cost"])
        self.assertIsNone(result["eta_s"])

        self.assertEqual(
            result["directed_edge_ids"], []
        )

    def test_ml_requires_callable_and_time(self):

        with self.assertRaises(ValueError):

            search(
                self.graph,
                "S",
                "G",
                self.model,
                "astar_ml",
            )

        distance_model = CostModel(
            objective="distance"
        )

        with self.assertRaises(ValueError):

            search(
                self.graph,
                "S",
                "G",
                distance_model,
                "astar_ml",
                ml_heuristic=lambda n, g: 0.0,
            )

    def test_ml_optimality_is_not_guaranteed(self):

        def overestimating_ml(node_id, goal_id):

            return (
                100.0 if node_id == "B"
                else 0.0
            )

        oracle = search(
            self.graph,
            "S",
            "G",
            self.model,
            "dijkstra",
        )

        result = search(
            self.graph,
            "S",
            "G",
            self.model,
            "astar_ml",
            ml_heuristic=overestimating_ml,
        )

        self.assertEqual(
            result["status"],
            "ok"
        )

        self.assertAlmostEqual(
            oracle["cost"],
            13.0
        )

        self.assertAlmostEqual(
            result["cost"],
            15.0
        )

        self.assertGreater(
            result["cost"],
            oracle["cost"]
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)