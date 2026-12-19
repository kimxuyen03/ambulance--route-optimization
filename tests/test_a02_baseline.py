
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

    def test_directed_edge_ids_are_unique_by_direction(self):
        forward = [
            edge for edge in self.graph.adjacency["B"]
            if edge.road_id == "bc"
            and edge.source == "B"
            and edge.target == "C"
        ]
        reverse = [
            edge for edge in self.graph.adjacency["C"]
            if edge.road_id == "bc"
            and edge.source == "C"
            and edge.target == "B"
        ]

        self.assertEqual(len(forward), 1)
        self.assertEqual(len(reverse), 1)
        self.assertTrue(forward[0].directed_edge_id.endswith(":f"))
        self.assertTrue(reverse[0].directed_edge_id.endswith(":r"))
        self.assertNotEqual(
            forward[0].directed_edge_id,
            reverse[0].directed_edge_id,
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

        forward = search(
            one_way_graph, "A", "B",
            CostModel("distance"), "dijkstra"
        )
        backward = search(
            one_way_graph, "B", "A",
            CostModel("distance"), "dijkstra"
        )

        self.assertEqual(forward["status"], "ok")
        self.assertEqual(forward["road_ids"], ["A_to_B"])
        self.assertEqual(backward["status"], "no_route")

    def test_closing_one_direction_keeps_reverse_direction_open(self):
        graph = RoadGraph.from_dict({
            "nodes": [
                {"id": "A", "lat": 21.0, "lng": 105.0},
                {"id": "B", "lat": 21.0, "lng": 105.001},
            ],
            "roads": [
                {
                    "id": "road_AB",
                    "from": "A",
                    "to": "B",
                    "distance_km": 0.2,
                    "bidirectional": True,
                }
            ],
        })

        forward_edge = graph.adjacency["A"][0]
        reverse_edge = graph.adjacency["B"][0]

        model = CostModel(
            objective="distance",
            closed_directed_edges=frozenset({
                forward_edge.directed_edge_id
            }),
        )

        forward = search(graph, "A", "B", model, "dijkstra")
        reverse = search(graph, "B", "A", model, "dijkstra")

        self.assertEqual(forward["status"], "no_route")
        self.assertEqual(forward["directed_edge_ids"], [])
        self.assertEqual(reverse["status"], "ok")
        self.assertEqual(
            reverse["directed_edge_ids"],
            [reverse_edge.directed_edge_id],
        )

    def test_congestion_can_apply_to_one_direction_only(self):
        graph = RoadGraph.from_dict({
            "nodes": [
                {"id": "A", "lat": 21.0, "lng": 105.0},
                {"id": "B", "lat": 21.0, "lng": 105.001},
            ],
            "roads": [
                {
                    "id": "road_AB",
                    "from": "A",
                    "to": "B",
                    "distance_km": 0.2,
                    "bidirectional": True,
                }
            ],
        })

        forward_edge = graph.adjacency["A"][0]

        model = CostModel(
            objective="time",
            normal_speed_kmh=40,
            congested_speed_kmh=12,
            slow_directed_edges=frozenset({
                forward_edge.directed_edge_id
            }),
        )

        forward = search(graph, "A", "B", model, "dijkstra")
        reverse = search(graph, "B", "A", model, "dijkstra")

        self.assertGreater(forward["eta_s"], reverse["eta_s"])
        self.assertAlmostEqual(forward["eta_s"], 0.2 / 12 * 3600)
        self.assertAlmostEqual(reverse["eta_s"], 0.2 / 40 * 3600)

    def test_distance_cost_model(self):
        result = search(
            self.graph, "A", "C",
            CostModel("distance"), "dijkstra"
        )

        self.assertAlmostEqual(result["cost"], 0.4)
        self.assertEqual(result["road_ids"], ["ab_short_slow", "bc"])

    def test_time_cost_model_can_choose_different_parallel_road(self):
        slow_edge = next(
            edge for edge in self.graph.adjacency["A"]
            if edge.road_id == "ab_short_slow"
        )

        model = CostModel(
            objective="time",
            normal_speed_kmh=40,
            congested_speed_kmh=12,
            slow_directed_edges=frozenset({
                slow_edge.directed_edge_id
            }),
        )

        result = search(self.graph, "A", "B", model, "dijkstra")

        self.assertEqual(result["road_ids"], ["ab_long_fast"])
        self.assertAlmostEqual(result["cost"], 0.3 / 40 * 3600)

    def test_closed_roads_are_excluded(self):
        closed_edges = frozenset(
            edge.directed_edge_id
            for edge in self.graph.adjacency["A"]
            if edge.road_id in {"ab_short_slow", "ab_long_fast"}
        )

        model = CostModel(
            "distance",
            closed_road_ids=frozenset({
                "ab_short_slow",
                "ab_long_fast",
            }),
        )

        result = search(self.graph, "A", "C", model, "dijkstra")

        self.assertEqual(result["road_ids"], ["ad", "dc"])

    def test_astar_matches_dijkstra_optimal_cost(self):
        model = CostModel("distance")

        dijkstra = search(self.graph, "A", "C", model, "dijkstra")
        astar = search(self.graph, "A", "C", model, "astar")

        self.assertAlmostEqual(astar["cost"], dijkstra["cost"])
        self.assertEqual(astar["status"], "ok")

    def test_weighted_astar_returns_valid_path(self):
        result = search(
            self.graph, "A", "C",
            CostModel("distance"),
            "weighted_astar",
            weight=1.5,
        )

        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["path"][0], "A")
        self.assertEqual(result["path"][-1], "C")
        self.assertLessEqual(result["cost"], 1.5 * 1.0 + 1e-9)

    def test_same_node(self):
        result = search(
            self.graph, "A", "A",
            CostModel("distance"), "astar"
        )

        self.assertEqual(result["path"], ["A"])
        self.assertEqual(result["cost"], 0)
        self.assertEqual(result["road_ids"], [])

    def test_invalid_objective_and_weight(self):
        with self.assertRaises(ValueError):
            CostModel("duration")

        with self.assertRaises(ValueError):
            search(
                self.graph, "A", "C",
                CostModel("distance"),
                "weighted_astar",
                weight=0.5,
            )


if __name__ == "__main__":
    unittest.main()
