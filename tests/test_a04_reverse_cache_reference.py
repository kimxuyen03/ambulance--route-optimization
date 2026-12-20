import unittest

from src.a02_baseline import RoadGraph
from scripts.a04_reverse_cache_reference import (
    build_reverse_index,
    build_reverse_tree,
    event_key,
    reconstruct_route,
)


class ReverseCacheReferenceTests(unittest.TestCase):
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
        self.reverse = build_reverse_index(self.graph)

    def edge_id(self, source, target):
        matches = [
            edge.directed_edge_id
            for source_id, target_id, _ in [
                (edge.source, edge.target, edge.directed_edge_id)
                for outgoing in self.graph.adjacency.values()
                for edge in outgoing
            ]
            if source_id == source and target_id == target
        ]
        self.assertEqual(len(matches), 1)
        return matches[0]

    def test_reverse_tree_reconstructs_shortest_route(self):
        tree = build_reverse_tree(self.reverse, "g", set(), set())
        route = reconstruct_route(tree, "s", "g")
        self.assertEqual(route["path"], ["s", "m", "g"])
        self.assertAlmostEqual(route["eta_s"], 180.0)

    def test_slow_directed_edge_changes_eta(self):
        slow = {self.edge_id("s", "m")}
        tree = build_reverse_tree(self.reverse, "g", slow, set())
        route = reconstruct_route(tree, "s", "g")
        self.assertAlmostEqual(route["eta_s"], 390.0)

    def test_closed_edge_uses_alternate_route(self):
        closed = {self.edge_id("s", "m")}
        tree = build_reverse_tree(self.reverse, "g", set(), closed)
        route = reconstruct_route(tree, "s", "g")
        self.assertEqual(route["path"], ["s", "x", "g"])

    def test_no_route_and_goal_shortcut(self):
        tree = build_reverse_tree(self.reverse, "g", set(), set())
        self.assertIsNone(reconstruct_route(tree, "g", "s"))
        self.assertEqual(reconstruct_route(tree, "g", "g")["path"], ["g"])

    def test_event_key_is_order_independent(self):
        self.assertEqual(event_key(["b", "a"], ["c"]), event_key(["a", "b"], ["c"]))


if __name__ == "__main__":
    unittest.main()
