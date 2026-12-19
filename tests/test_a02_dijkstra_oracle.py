import csv
import gzip
import hashlib
import json
import math
import os
import unittest
from pathlib import Path

from src.a02_baseline import RoadGraph, CostModel, search


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path):
    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )


@unittest.skipUnless(
    os.environ.get("D03_DATA_DIR")
    and os.environ.get("D04_PILOT_DIR")
    and os.environ.get("HANOI_GRAPH_PATH"),
    "Real pilot data not configured"
)
class DijkstraOracleTests(unittest.TestCase):

    def test_real_validation_oracle(self):

        d03 = Path(os.environ["D03_DATA_DIR"])
        d04 = Path(os.environ["D04_PILOT_DIR"])
        graph_path = Path(
            os.environ["HANOI_GRAPH_PATH"]
        )

        manifest = read_json(
            d04 / "pilot_freeze_manifest.json"
        )

        # 1. Verify frozen pilot inputs
        self.assertEqual(
            sha256(graph_path),
            manifest["graph_sha256"].lower()
        )

        self.assertEqual(
            sha256(d04 / "pilot_cases.json"),
            manifest["pilot_cases_sha256"].lower()
        )

        self.assertEqual(
            sha256(d04 / "pilot_scenarios.json"),
            manifest["pilot_scenarios_sha256"].lower()
        )

        print("\nFrozen pilot inputs: PASS")

        # 2. Load the three OD pairs
        cases = read_json(
            d04 / "pilot_cases.json"
        )

        case_map = {
            case["id"]: case for case in cases
        }

        self.assertEqual(len(case_map), 3)

        for case in cases:
            self.assertEqual(
                case["split"], "validation"
            )

        # 3. Load the nine scenarios
        raw = read_json(
            d04 / "pilot_scenarios.json"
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

        expected_keys = {
            (case_id, scenario)
            for case_id in case_map
            for scenario in (
                "normal", "congestion", "closure"
            )
        }

        self.assertEqual(
            set(events), expected_keys
        )

        # 4. Verify the D03 validation labels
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

        label_path = d03 / "val_labels.csv.gz"

        self.assertEqual(
            sha256(label_path),
            checksums["val_labels.csv.gz"]
        )

        print("Validation labels SHA256: PASS")

        # 5. Find the labels for the nine start nodes
        labels = {}

        with gzip.open(
            label_path,
            "rt",
            encoding="utf-8-sig",
            newline=""
        ) as file:

            for row in csv.DictReader(file):

                key = (
                    row["case_id"],
                    row["scenario"]
                )

                if key not in events:
                    continue

                case = case_map[row["case_id"]]

                if row["node_id"] != case["start"]:
                    continue

                self.assertEqual(
                    row["goal_node_id"],
                    case["goal"]
                )

                self.assertEqual(
                    row["goal_id"],
                    case["goal_id"]
                )

                self.assertEqual(
                    row["split"],
                    "validation"
                )

                signature = events[key][
                    "event_signature"
                ]

                self.assertEqual(
                    row["event_signature"],
                    "" if signature is None
                    else str(signature)
                )

                self.assertNotIn(key, labels)

                self.assertIn(
                    row["reachable"], ("0", "1")
                )

                labels[key] = row

        self.assertEqual(
            set(labels), set(events)
        )

        print("Matching oracle labels:", len(labels))

        # 6. Load the real road graph
        graph = RoadGraph.from_dict(
            read_json(graph_path)
        )

        edge_map = {
            edge.directed_edge_id: edge
            for edges in graph.adjacency.values()
            for edge in edges
        }

        self.assertEqual(len(graph.nodes), 37941)
        self.assertEqual(len(edge_map), 74866)

        print("Graph nodes:", len(graph.nodes))
        print("Directed edges:", len(edge_map))

        # 7. Compare forward Dijkstra with D03 labels
        reachable_count = 0
        unreachable_count = 0
        max_difference = 0.0

        for key in sorted(events):

            event = events[key]
            case = case_map[key[0]]
            label = labels[key]

            start = case["start"]
            goal = case["goal"]

            model = CostModel.from_event(
                graph, event
            )

            result = search(
                graph,
                start,
                goal,
                model,
                algorithm="dijkstra"
            )

            print("-" * 60)
            print("Case:", key[0])
            print("Scenario:", key[1])

            if label["reachable"] == "0":

                self.assertEqual(
                    result["status"], "no_route"
                )

                self.assertFalse(
                    result.get("path")
                )

                unreachable_count += 1

                print("Reverse Dijkstra: no_route")
                print("Forward Dijkstra: no_route")
                print("Reachability: PASS")

                continue

            reachable_count += 1

            self.assertEqual(
                result["status"], "ok"
            )

            expected_eta = float(
                label["label_eta_s"]
            )

            actual_eta = float(result["eta_s"])

            self.assertTrue(
                math.isfinite(expected_eta)
            )

            self.assertTrue(
                math.isfinite(actual_eta)
            )

            self.assertTrue(
                math.isclose(
                    expected_eta,
                    actual_eta,
                    rel_tol=1e-9,
                    abs_tol=1e-6
                )
            )

            self.assertTrue(
                math.isclose(
                    result["cost"],
                    expected_eta,
                    rel_tol=1e-9,
                    abs_tol=1e-6
                )
            )

            # 8. Independently verify route validity
            path = result["path"]

            directed_ids = result[
                "directed_edge_ids"
            ]

            self.assertEqual(path[0], start)
            self.assertEqual(path[-1], goal)

            self.assertEqual(
                len(directed_ids),
                len(path) - 1
            )

            closed = set(
                event["closed_directed_edges"]
            )

            slow = set(
                event["slow_directed_edges"]
            )

            recalculated_costs = []

            for i, edge_id in enumerate(directed_ids):

                self.assertIn(edge_id, edge_map)

                edge = edge_map[edge_id]

                self.assertEqual(
                    edge.source, path[i]
                )

                self.assertEqual(
                    edge.target, path[i + 1]
                )

                self.assertNotIn(edge_id, closed)

                speed = (
                    12.0 if edge_id in slow
                    else 40.0
                )

                recalculated_costs.append(
                    3600.0 * edge.distance_km / speed
                )

            recalculated_eta = math.fsum(
                recalculated_costs
            )

            self.assertTrue(
                math.isclose(
                    recalculated_eta,
                    expected_eta,
                    rel_tol=1e-9,
                    abs_tol=1e-6
                )
            )

            difference = abs(
                actual_eta - expected_eta
            )

            max_difference = max(
                max_difference, difference
            )

            print(
                f"Reverse Dijkstra ETA: "
                f"{expected_eta:.6f} s"
            )

            print(
                f"Forward Dijkstra ETA: "
                f"{actual_eta:.6f} s"
            )

            print(
                f"Absolute difference: "
                f"{difference:.12f} s"
            )

            print("Route validity: PASS")
            print("Oracle agreement: PASS")

        # 9. Final summary
        print("=" * 60)
        print("Total scenarios:", len(events))
        print("Reachable:", reachable_count)
        print("Unreachable:", unreachable_count)

        print(
            "Maximum ETA difference (s):",
            max_difference
        )

        print("Test dataset loaded: False")
        print("ALL DIJKSTRA ORACLE CHECKS PASSED")


if __name__ == "__main__":
    unittest.main()