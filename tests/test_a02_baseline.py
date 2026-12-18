import unittest

from src.a02_baseline import CostModel, RoadGraph, search


def tiny_graph():
    return RoadGraph.from_dict({
        "nodes": [
            {"id": "A", "lat": 21.0000, "lng": 105.0000},
            {"id": "B", "lat": 21.0000, "lng": 105.0010},
            {"id": "C", "lat": 21.0000, "lng": 105.0020},
            {"id": "D", "lat": 21.0010, "lng": 105.0010},
        ],
        "roads": [
            {"id": "ab_short_slow", "from": "A", "to": "B",
             "distance_km": 0.2, "bidirectional": False},
            {"id": "ab_long_fast", "from": "A", "to": "B",
             "distance_km": 0.3, "bidirectional": False},
            {"id": "bc", "from": "B", "to": "C",
             "distance_km": 0.2, "bidirectional": True},
            {"id": "ad", "from": "A", "to": "D",
             "distance_km": 0.5, "bidirectional": True},
            {"id": "dc", "from": "D", "to": "C",
             "distance_km": 0.5, "bidirectional": True},
        ],
    })


class A02BaselineTests(unittest.TestCase):
    def setUp(self):
        self.graph = tiny_graph()

    def test_adapter_preserves_parallel_edges_and_ids(self):
        edges = self.graph.adjacency["A"]
        self.assertEqual(
            [edge.road_id for edge in edges if edge.target == "B"],
            ["ab_short_slow", "ab_long_fast"],
        )

    def test_adapter_respects_one_way_direction(self):
        one_way_graph = RoadGraph.from_dict({
            "nodes": [
                {"id": "A", "lat": 21.0, "lng": 105.0},
                {"id": "B", "lat": 21.0, "lng": 105.001},
            ],
            "roads": [
                {"id": "A_to_B", "from": "A", "to": "B",
                 "distance_km": 0.2, "bidirectional": False},
            ],
        })
        forward = search(one_way_graph, "A", "B",
                         CostModel("distance"), "dijkstra")
        backward = search(one_way_graph, "B", "A",
                          CostModel("distance"), "dijkstra")
        self.assertEqual(forward["status"], "ok")
        self.assertEqual(forward["road_ids"], ["A_to_B"])
        self.assertEqual(backward["status"], "no_route")

    def test_distance_cost_model(self):
        result = search(self.graph, "A", "C", CostModel("distance"), "dijkstra")
        self.assertAlmostEqual(result["cost"], 0.4)
        self.assertEqual(result["road_ids"], ["ab_short_slow", "bc"])

    def test_time_cost_model_can_choose_different_parallel_road(self):
        model = CostModel("time", normal_speed_kmh=40, congested_speed_kmh=12)
        # Make the shorter parallel road congested; the longer one remains faster.
        model.congested_road_ids = frozenset({"ab_short_slow"})
        result = search(self.graph, "A", "B", model, "dijkstra")
        self.assertEqual(result["road_ids"], ["ab_long_fast"])
        self.assertAlmostEqual(result["cost"], 0.3 / 40 * 3600)

    def test_closed_roads_are_excluded(self):
        model = CostModel("distance", closed_road_ids=frozenset({"ab_short_slow", "ab_long_fast"}))
        result = search(self.graph, "A", "C", model, "dijkstra")
        self.assertEqual(result["road_ids"], ["ad", "dc"])

    def test_astar_matches_dijkstra_optimal_cost(self):
        model = CostModel("distance")
        dijkstra = search(self.graph, "A", "C", model, "dijkstra")
        astar = search(self.graph, "A", "C", model, "astar")
        self.assertAlmostEqual(astar["cost"], dijkstra["cost"])
        self.assertEqual(astar["status"], "ok")

    def test_weighted_astar_returns_valid_path(self):
        result = search(self.graph, "A", "C", CostModel("distance"),
                        "weighted_astar", weight=1.5)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["path"][0], "A")
        self.assertEqual(result["path"][-1], "C")
        self.assertLessEqual(result["cost"], 1.5 * 1.0 + 1e-9)

    def test_same_node(self):
        result = search(self.graph, "A", "A", CostModel("distance"), "astar")
        self.assertEqual(result["path"], ["A"])
        self.assertEqual(result["cost"], 0)
        self.assertEqual(result["road_ids"], [])

    def test_invalid_objective_and_weight(self):
        with self.assertRaises(ValueError):
            CostModel("duration")
        with self.assertRaises(ValueError):
            search(self.graph, "A", "C", CostModel("distance"),
                   "weighted_astar", weight=0.5)


if __name__ == "__main__":
    unittest.main()
