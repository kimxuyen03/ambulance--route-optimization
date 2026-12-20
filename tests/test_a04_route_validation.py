import unittest

from src.a02_baseline import RoadGraph
from scripts.a04_validate_routes import (
    canonical_event_hash,
    edge_index_for,
    independent_dijkstra,
    recompute_route,
)


class A04ValidationTests(unittest.TestCase):
    def setUp(self):
        self.graph = RoadGraph.from_dict({
            "nodes": [
                {"id": "s", "lat": 21.0, "lng": 105.0},
                {"id": "m", "lat": 21.0, "lng": 105.01},
                {"id": "g", "lat": 21.0, "lng": 105.02},
                {"id": "x", "lat": 21.01, "lng": 105.01},
            ],
            "roads": [
                {"id": "sm", "from": "s", "to": "m", "distance_km": 1.0, "bidirectional": False},
                {"id": "mg", "from": "m", "to": "g", "distance_km": 1.0, "bidirectional": False},
                {"id": "sx", "from": "s", "to": "x", "distance_km": 1.0, "bidirectional": False},
                {"id": "xg", "from": "x", "to": "g", "distance_km": 1.0, "bidirectional": False},
            ],
        })
        self.edges = edge_index_for(self.graph)

    def edge_id(self, source, target):
        found = [
            edge.directed_edge_id for (src, dst, _), edge in self.edges.items()
            if src == source and dst == target
        ]
        self.assertEqual(len(found), 1)
        return found[0]

    def test_route_recomputation(self):
        ids = [self.edge_id("s", "m"), self.edge_id("m", "g")]
        actual = recompute_route(
            self.graph, self.edges, "s", "g", ["s", "m", "g"], ids, set(), set()
        )
        self.assertAlmostEqual(actual["distance_km"], 2.0)
        self.assertAlmostEqual(actual["eta_s"], 180.0)

    def test_slow_edge_recomputation(self):
        ids = [self.edge_id("s", "m"), self.edge_id("m", "g")]
        actual = recompute_route(
            self.graph, self.edges, "s", "g", ["s", "m", "g"], ids, {ids[0]}, set()
        )
        self.assertAlmostEqual(actual["eta_s"], 390.0)

    def test_rejects_wrong_directed_edge(self):
        ids = [self.edge_id("s", "x"), self.edge_id("m", "g")]
        with self.assertRaisesRegex(ValueError, "Unknown/reversed"):
            recompute_route(
                self.graph, self.edges, "s", "g", ["s", "m", "g"], ids, set(), set()
            )

    def test_rejects_closed_edge(self):
        ids = [self.edge_id("s", "m"), self.edge_id("m", "g")]
        with self.assertRaisesRegex(ValueError, "closed"):
            recompute_route(
                self.graph, self.edges, "s", "g", ["s", "m", "g"], ids, set(), {ids[0]}
            )

    def test_independent_dijkstra(self):
        actual = independent_dijkstra(self.graph, "s", "g", set(), set())
        self.assertAlmostEqual(actual, 180.0)

    def test_independent_dijkstra_no_route_respects_one_way(self):
        self.assertIsNone(independent_dijkstra(self.graph, "g", "s", set(), set()))

    def test_event_hash_order_independent(self):
        first = canonical_event_hash("H01", "closure", ["b", "a"], ["c"])
        second = canonical_event_hash("H01", "closure", ["a", "b"], ["c"])
        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
