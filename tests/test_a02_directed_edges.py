import hashlib
import json
import unittest
from pathlib import Path

from src.a02_baseline import RoadGraph


ROOT = Path(__file__).resolve().parents[1]

GRAPH_PATH = (
    ROOT
    / "data"
    / "hanoi-road-snapshot-candidate-v1"
    / "hanoi-road-graph.json"
)

EXPECTED_SHA256 = (
    "7a160ba119536bc9095976a6ed552ffb5618f334f2ea13b207da593267bda1b0"
)


class DirectedEdgeTests(unittest.TestCase):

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
                {
                    "id": "C",
                    "lat": 21.0,
                    "lng": 105.002,
                },
            ],

            "roads": [
                {
                    "id": "R01",
                    "from": "A",
                    "to": "B",
                    "distance_km": 0.2,
                    "bidirectional": False,
                },
                {
                    "id": "R02",
                    "from": "B",
                    "to": "C",
                    "distance_km": 0.3,
                    "bidirectional": True,
                },
            ],
        })

        self.edges = [
            edge
            for outgoing in self.graph.adjacency.values()
            for edge in outgoing
        ]

    def test_directed_edge_id_format(self):

        actual = {
            edge.directed_edge_id: (
                edge.source,
                edge.target,
            )
            for edge in self.edges
        }

        expected = {
            "0:R01:f": ("A", "B"),
            "1:R02:f": ("B", "C"),
            "1:R02:r": ("C", "B"),
        }

        self.assertEqual(actual, expected)

    def test_original_road_ids_preserved(self):

        actual = {
            edge.directed_edge_id: edge.road_id
            for edge in self.edges
        }

        expected = {
            "0:R01:f": "R01",
            "1:R02:f": "R02",
            "1:R02:r": "R02",
        }

        self.assertEqual(actual, expected)

    def test_real_hanoi_graph_directed_ids(self):

        # Verify frozen graph checksum
        with GRAPH_PATH.open("rb") as file:

            actual_sha = hashlib.file_digest(
                file, "sha256"
            ).hexdigest()

        self.assertEqual(
            actual_sha,
            EXPECTED_SHA256
        )

        # Load the actual Hanoi graph
        with GRAPH_PATH.open(
            encoding="utf-8"
        ) as file:
            raw = json.load(file)

        graph = RoadGraph.from_dict(raw)

        self.assertEqual(len(graph.nodes), 37941)

        self.assertEqual(
            graph.directed_edge_count,
            74866
        )

        actual = {}

        # Collect actual directed edges
        for edges in graph.adjacency.values():

            for edge in edges:

                self.assertNotIn(
                    edge.directed_edge_id,
                    actual
                )

                actual[
                    edge.directed_edge_id
                ] = edge

        self.assertEqual(len(actual), 74866)

        expected_ids = set()

        # Independently reconstruct expected D03 IDs
        for index, road in enumerate(raw["roads"]):

            forward_id = (
                f"{index}:{road['id']}:f"
            )

            expected_ids.add(forward_id)

            self.assertIn(forward_id, actual)

            forward = actual[forward_id]

            self.assertEqual(
                forward.source,
                road["from"]
            )

            self.assertEqual(
                forward.target,
                road["to"]
            )

            self.assertEqual(
                forward.road_id,
                road["id"]
            )

            self.assertEqual(
                forward.distance_km,
                float(road["distance_km"])
            )

            if road["bidirectional"]:

                reverse_id = (
                    f"{index}:{road['id']}:r"
                )

                expected_ids.add(reverse_id)

                self.assertIn(reverse_id, actual)

                reverse = actual[reverse_id]

                self.assertEqual(
                    reverse.source,
                    road["to"]
                )

                self.assertEqual(
                    reverse.target,
                    road["from"]
                )

                self.assertEqual(
                    reverse.road_id,
                    road["id"]
                )

                self.assertEqual(
                    reverse.distance_km,
                    float(road["distance_km"])
                )

        self.assertEqual(
            set(actual),
            expected_ids
        )

        print("\nFrozen graph SHA256: PASS")
        print("Real graph nodes:", len(graph.nodes))
        print("Directed edge IDs checked:", len(actual))
        print("Directed edge uniqueness: PASS")
        print("Edge directions: PASS")
        print("Road IDs preserved: PASS")
        print("Edge distances preserved: PASS")


if __name__ == "__main__":
    unittest.main(verbosity=2)