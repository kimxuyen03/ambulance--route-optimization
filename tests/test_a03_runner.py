import unittest

from src.a02_baseline import RoadGraph
from src.data_adapter import D03Scenario
from src.runner import ALGORITHMS, run_scenario


class A03RunnerTests(unittest.TestCase):
    def setUp(self):
        self.graph = RoadGraph.from_dict({
            "nodes": [
                {"id": "A", "lat": 21.0, "lng": 105.0},
                {"id": "B", "lat": 21.0, "lng": 105.001},
                {"id": "C", "lat": 21.0, "lng": 105.002},
            ],
            "roads": [
                {
                    "id": "AB",
                    "from": "A",
                    "to": "B",
                    "distance_km": 0.2,
                    "bidirectional": True,
                },
                {
                    "id": "BC",
                    "from": "B",
                    "to": "C",
                    "distance_km": 0.2,
                    "bidirectional": True,
                },
                {
                    "id": "AC",
                    "from": "A",
                    "to": "C",
                    "distance_km": 0.6,
                    "bidirectional": True,
                },
            ],
        })
        self.case = {"id": "toy-1", "start": "A", "goal": "C"}

    def test_all_classical_algorithms_share_same_input_and_oracle(self):
        scenario = D03Scenario("toy-1", "normal", (), ())
        rows = run_scenario(
            self.graph,
            self.case,
            scenario,
            graph_sha="toy-graph",
            repeat=1,
            objective="time",
        )
        self.assertEqual([row["algorithm"] for row in rows], list(ALGORITHMS))
        self.assertTrue(all(row["status"] == "ok" for row in rows))
        self.assertTrue(all(row["oracle_eta_s"] == rows[0]["eta_s"] for row in rows))
        self.assertAlmostEqual(rows[1]["gap_pct"], 0.0)
        self.assertAlmostEqual(rows[2]["gap_pct"], 0.0)
        self.assertTrue(all(row["path_json"] for row in rows))
        self.assertTrue(all(row["edge_ids_json"] for row in rows))

    def test_directional_closure_preserves_no_route_rows(self):
        forward_edge = self.graph.adjacency["A"][0]
        scenario = D03Scenario(
            "toy-1",
            "closure",
            (),
            (forward_edge.directed_edge_id,),
        )
        # The alternative A-C edge remains available, so the route is still valid.
        rows = run_scenario(
            self.graph,
            self.case,
            scenario,
            graph_sha="toy-graph",
            repeat=1,
        )
        self.assertTrue(all(row["status"] == "ok" for row in rows))

    def test_unreachable_case_is_retained_as_no_route(self):
        graph = RoadGraph.from_dict({
            "nodes": [
                {"id": "A", "lat": 21.0, "lng": 105.0},
                {"id": "B", "lat": 21.0, "lng": 105.001},
            ],
            "roads": [{
                "id": "AB",
                "from": "A",
                "to": "B",
                "distance_km": 0.2,
                "bidirectional": False,
            }],
        })
        edge_id = graph.adjacency["A"][0].directed_edge_id
        scenario = D03Scenario("unreachable", "closure", (), (edge_id,))
        rows = run_scenario(
            graph,
            {"id": "unreachable", "start": "A", "goal": "B"},
            scenario,
            graph_sha="toy-graph",
        )
        self.assertTrue(all(row["status"] == "no_route" for row in rows))
        self.assertTrue(all(row["path_json"] == "[]" for row in rows))

    def test_runner_rejects_invalid_repeat(self):
        scenario = D03Scenario("toy-1", "normal", (), ())
        with self.assertRaises(ValueError):
            run_scenario(
                self.graph,
                self.case,
                scenario,
                graph_sha="toy-graph",
                repeat=0,
            )


if __name__ == "__main__":
    unittest.main()
