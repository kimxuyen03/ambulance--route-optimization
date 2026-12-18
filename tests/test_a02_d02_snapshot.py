"""Integration checks for the frozen D02 candidate snapshot.

Run with:
    python -m unittest tests.test_a02_d02_snapshot -v

This is a technical validation of the candidate input, not approval of it as
the official benchmark dataset.
"""
from __future__ import annotations

from collections import Counter, deque
import hashlib
import json
import math
from pathlib import Path
import unittest

from src.a02_baseline import CostModel, RoadGraph, haversine_km, search


ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT_DIR = ROOT / "data" / "hanoi-road-snapshot-candidate-v1"
GRAPH_PATH = SNAPSHOT_DIR / "hanoi-road-graph.json"
METADATA_PATH = SNAPSHOT_DIR / "metadata.json"
HOSPITAL_PATH = SNAPSHOT_DIR / "hospital_manifest.json"


@unittest.skipUnless(GRAPH_PATH.is_file(), "D02 candidate graph is not present")
class D02SnapshotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with METADATA_PATH.open("r", encoding="utf-8") as file:
            cls.metadata = json.load(file)
        with HOSPITAL_PATH.open("r", encoding="utf-8") as file:
            cls.hospital_manifest = json.load(file)
        with GRAPH_PATH.open("r", encoding="utf-8") as file:
            cls.raw_graph = json.load(file)
        cls.graph_sha256 = hashlib.sha256(GRAPH_PATH.read_bytes()).hexdigest()
        cls.graph = RoadGraph.from_dict(cls.raw_graph)

    def test_file_checksum_and_size_match_metadata(self):
        self.assertEqual(GRAPH_PATH.stat().st_size, self.metadata["file_size_bytes"])
        self.assertEqual(self.graph_sha256, self.metadata["sha256"].lower())

        checksum_file = SNAPSHOT_DIR / "SHA256SUMS.txt"
        recorded_sha = checksum_file.read_text(encoding="utf-8").split()[0].lower()
        self.assertEqual(self.graph_sha256, recorded_sha)

        # Keep the candidate status explicit; do not silently call it approved.
        self.assertEqual(self.metadata["status"], "candidate")
        self.assertEqual(self.hospital_manifest["status"], "candidate")
        self.assertEqual(self.hospital_manifest["graph_sha256"], self.graph_sha256)

    def test_node_road_and_directed_arc_counts_match_metadata(self):
        stats = self.metadata["graph_statistics"]
        nodes = self.raw_graph["nodes"]
        roads = self.raw_graph["roads"]

        self.assertEqual(len(nodes), stats["node_count"])
        self.assertEqual(len(roads), stats["road_record_count"])
        self.assertEqual(len(self.graph.nodes), stats["node_count"])

        node_ids = [str(node["id"]) for node in nodes]
        road_ids = [str(road["id"]) for road in roads]
        self.assertEqual(len(node_ids), len(set(node_ids)), "Duplicate node IDs found")
        self.assertEqual(len(road_ids), len(set(road_ids)), "Duplicate road IDs found")

        one_way = 0
        two_way = 0
        expected_arcs = 0
        for road in roads:
            self.assertIsInstance(road["bidirectional"], bool)
            distance = float(road["distance_km"])
            self.assertTrue(math.isfinite(distance))
            self.assertGreater(distance, 0.0)
            self.assertIn(str(road["from"]), self.graph.nodes)
            self.assertIn(str(road["to"]), self.graph.nodes)
            if road["bidirectional"]:
                two_way += 1
                expected_arcs += 2
            else:
                one_way += 1
                expected_arcs += 1

        self.assertEqual(one_way, stats["one_way_records"])
        self.assertEqual(two_way, stats["two_way_records"])
        self.assertEqual(expected_arcs, stats["directed_arcs_before_deduplication"])
        self.assertEqual(self.graph.directed_edge_count, expected_arcs)

    def test_adapter_preserves_every_road_id_metadata_and_direction(self):
        expected = {}
        for road in self.raw_graph["roads"]:
            road_id = str(road["id"])
            source, target = str(road["from"]), str(road["to"])
            expected[road_id] = {
                "pairs": {(source, target)}
                         | ({(target, source)} if road["bidirectional"] else set()),
                "distance_km": float(road["distance_km"]),
                "metadata": road.get("metadata") or {},
            }

        actual = {}
        for source, edges in self.graph.adjacency.items():
            for edge in edges:
                actual.setdefault(edge.road_id, []).append(edge)

        self.assertEqual(set(actual), set(expected))
        for road_id, details in expected.items():
            with self.subTest(road_id=road_id):
                edges = actual[road_id]
                actual_pairs = {(edge.source, edge.target) for edge in edges}
                self.assertEqual(actual_pairs, details["pairs"])
                self.assertEqual(len(edges), len(details["pairs"]))
                for edge in edges:
                    self.assertAlmostEqual(edge.distance_km, details["distance_km"])
                    self.assertEqual(edge.metadata, details["metadata"])

    def test_candidate_hospital_nodes_exist_and_snap_distances_match(self):
        hospitals = self.hospital_manifest["hospitals"]
        self.assertEqual(len(hospitals), self.hospital_manifest["hospital_count"])

        incoming = Counter(
            edge.target
            for edges in self.graph.adjacency.values()
            for edge in edges
        )

        for hospital in hospitals:
            with self.subTest(hospital=hospital["hospital_id"]):
                node_id = hospital["snapped_node_id"]
                self.assertIn(node_id, self.graph.nodes)
                self.assertGreater(len(self.graph.adjacency[node_id]), 0)
                self.assertGreater(incoming[node_id], 0)

                snapped = self.graph.nodes[node_id]
                documented = hospital["snapped_node_coordinates"]
                self.assertAlmostEqual(snapped["lat"], documented["lat"], places=7)
                self.assertAlmostEqual(snapped["lng"], documented["lng"], places=7)

                actual_snap_m = haversine_km(
                    hospital["entrance_coordinates"], snapped
                ) * 1000.0
                self.assertAlmostEqual(
                    actual_snap_m, hospital["snap_distance_m"], delta=0.05
                )

    def _reachable_smoke_destination(self, start: str, target_depth: int = 8) -> str:
        """Choose a deterministic reachable node for an offline connectivity smoke test."""
        queue = deque([(start, 0)])
        visited = {start}
        furthest = start
        furthest_depth = 0

        while queue:
            current, depth = queue.popleft()
            if depth > furthest_depth:
                furthest, furthest_depth = current, depth
            if depth >= target_depth:
                return current
            for edge in self.graph.adjacency[current]:
                if edge.target not in visited:
                    visited.add(edge.target)
                    queue.append((edge.target, depth + 1))

        if furthest == start:
            self.fail(f"Hospital node {start} has no reachable outgoing road")
        return furthest

    def _assert_route_edges_are_valid(self, result):
        self.assertEqual(len(result["road_ids"]), len(result["path"]) - 1)
        for source, target, road_id in zip(
            result["path"], result["path"][1:], result["road_ids"]
        ):
            matches = [
                edge for edge in self.graph.adjacency[source]
                if edge.target == target and edge.road_id == road_id
            ]
            self.assertTrue(matches, f"Route contains invalid edge {source}->{target} ({road_id})")

    def test_dijkstra_astar_and_weighted_astar_on_real_snapshot(self):
        # This is a deterministic connectivity smoke case, not an official D03 OD.
        start = self.hospital_manifest["hospitals"][0]["snapped_node_id"]
        goal = self._reachable_smoke_destination(start)

        for objective in ("distance", "time"):
            with self.subTest(objective=objective):
                model = CostModel(objective=objective, normal_speed_kmh=40.0)
                oracle = search(self.graph, start, goal, model, "dijkstra")
                astar = search(self.graph, start, goal, model, "astar")

                self.assertEqual(oracle["status"], "ok")
                self.assertEqual(astar["status"], "ok")
                self.assertAlmostEqual(astar["cost"], oracle["cost"], places=8)
                self._assert_route_edges_are_valid(oracle)
                self._assert_route_edges_are_valid(astar)

                if objective == "distance":
                    for weight in (1.5, 2.0):
                        weighted = search(
                            self.graph, start, goal, model,
                            "weighted_astar", weight=weight
                        )
                        self.assertEqual(weighted["status"], "ok")
                        self._assert_route_edges_are_valid(weighted)
                        self.assertGreaterEqual(
                            weighted["cost"], oracle["cost"] - 1e-9
                        )

                self.assertAlmostEqual(
                    oracle["eta_s"],
                    oracle["distance_km"] / 40.0 * 3600.0,
                    places=6,
                )


if __name__ == "__main__":
    unittest.main()
