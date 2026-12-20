import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.data_adapter import D03Dataset


def write_json(path: Path, payload) -> str:
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


class D03DatasetLoadTests(unittest.TestCase):
    def build_fixture(self, root: Path, *, bad_edge: bool = False, status: str = "approved"):
        graph_dir = root / "snapshot"
        d03_dir = root / "d03"
        graph_dir.mkdir()
        d03_dir.mkdir()

        graph = {
            "nodes": [
                {"id": "A", "lat": 21.0, "lng": 105.0},
                {"id": "B", "lat": 21.0, "lng": 105.001},
            ],
            "roads": [{
                "id": "road_AB",
                "from": "A",
                "to": "B",
                "distance_km": 0.2,
                "bidirectional": True,
            }],
        }
        graph_path = graph_dir / "hanoi-road-graph.json"
        graph_sha = write_json(graph_path, graph)
        metadata_path = graph_dir / "metadata.json"
        metadata_path.write_text(
            json.dumps({"status": status, "sha256": graph_sha}),
            encoding="utf-8",
        )

        cases_path = d03_dir / "cases.json"
        cases_sha = write_json(cases_path, [
            {"id": "case-1", "start": "A", "goal": "B"}
        ])
        slow_id = "unknown:road:f" if bad_edge else "0:road_AB:f"
        scenarios_path = d03_dir / "scenarios.json"
        scenarios_sha = write_json(scenarios_path, [
            {
                "case_id": "case-1",
                "scenario": "normal",
                "slow_directed_edges": [],
                "closed_directed_edges": [],
            },
            {
                "case_id": "case-1",
                "scenario": "congestion",
                "slow_directed_edges": [slow_id],
                "closed_directed_edges": [],
            },
            {
                "case_id": "case-1",
                "scenario": "closure",
                "slow_directed_edges": [],
                "closed_directed_edges": ["0:road_AB:r"],
            },
        ])
        events_path = d03_dir / "event_manifest.json"
        events_sha = write_json(events_path, {
            "graph_sha256": graph_sha,
            "cases_sha256": cases_sha,
            "scenarios_sha256": scenarios_sha,
            "total_od_pairs": 1,
            "total_scenarios": 3,
            "events": [
                {"case_id": "case-1", "scenario": "normal"},
                {"case_id": "case-1", "scenario": "congestion"},
                {"case_id": "case-1", "scenario": "closure"},
            ],
        })
        write_json(d03_dir / "test_freeze_manifest.json", {
            "status": "frozen",
            "total_od_pairs": 1,
            "total_scenarios": 3,
            "graph_sha256": graph_sha,
            "file_checksums": {
                "cases.json": cases_sha,
                "scenarios.json": scenarios_sha,
                "event_manifest.json": events_sha,
            },
        })
        return graph_path, metadata_path, d03_dir, graph_sha

    def test_loads_frozen_manifest_and_directional_events(self):
        with tempfile.TemporaryDirectory() as temp:
            graph_path, metadata_path, d03_dir, graph_sha = self.build_fixture(
                Path(temp)
            )
            with patch("src.data_adapter.EXPECTED_GRAPH_SHA256", graph_sha):
                dataset = D03Dataset.load(
                    graph_path,
                    d03_dir,
                    metadata_path=metadata_path,
                    strict_counts=False,
                )

            self.assertEqual(len(dataset.cases), 1)
            self.assertEqual(len(dataset.scenarios), 3)
            congestion = next(item for item in dataset.scenarios
                              if item.scenario == "congestion")
            self.assertEqual(congestion.slow_directed_edges, ("0:road_AB:f",))
            model = congestion.cost_model()
            forward = dataset.graph.adjacency["A"][0]
            reverse = dataset.graph.adjacency["B"][0]
            self.assertEqual(model.edge_speed(forward), 12.0)
            self.assertEqual(model.edge_speed(reverse), 40.0)

    def test_rejects_event_edge_absent_from_graph(self):
        with tempfile.TemporaryDirectory() as temp:
            graph_path, metadata_path, d03_dir, graph_sha = self.build_fixture(
                Path(temp), bad_edge=True
            )
            with patch("src.data_adapter.EXPECTED_GRAPH_SHA256", graph_sha):
                with self.assertRaisesRegex(ValueError, "absent from graph"):
                    D03Dataset.load(
                        graph_path,
                        d03_dir,
                        metadata_path=metadata_path,
                        strict_counts=False,
                    )

    def test_candidate_snapshot_requires_explicit_opt_in(self):
        with tempfile.TemporaryDirectory() as temp:
            graph_path, metadata_path, d03_dir, graph_sha = self.build_fixture(
                Path(temp), status="candidate"
            )
            with patch("src.data_adapter.EXPECTED_GRAPH_SHA256", graph_sha):
                with self.assertRaisesRegex(ValueError, "marked candidate"):
                    D03Dataset.load(
                        graph_path,
                        d03_dir,
                        metadata_path=metadata_path,
                        strict_counts=False,
                    )


if __name__ == "__main__":
    unittest.main()
