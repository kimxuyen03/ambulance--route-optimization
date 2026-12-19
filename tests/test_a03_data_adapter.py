import unittest

from src.a02_baseline import RoadGraph, search
from src.data_adapter import D03Scenario


class D03ScenarioAdapterTests(unittest.TestCase):
    def setUp(self):
        self.graph = RoadGraph.from_dict({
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
        })

    def test_congestion_event_changes_only_selected_direction(self):
        forward = self.graph.adjacency["A"][0]
        scenario = D03Scenario(
            case_id="case-1",
            scenario="congestion",
            slow_directed_edges=(forward.directed_edge_id,),
            closed_directed_edges=(),
        )
        model = scenario.cost_model()
        result_forward = search(self.graph, "A", "B", model, "dijkstra")
        result_reverse = search(self.graph, "B", "A", model, "dijkstra")

        self.assertAlmostEqual(result_forward["eta_s"], 0.2 / 12 * 3600)
        self.assertAlmostEqual(result_reverse["eta_s"], 0.2 / 40 * 3600)

    def test_closure_event_closes_only_selected_direction(self):
        forward = self.graph.adjacency["A"][0]
        scenario = D03Scenario(
            case_id="case-1",
            scenario="closure",
            slow_directed_edges=(),
            closed_directed_edges=(forward.directed_edge_id,),
        )
        model = scenario.cost_model()
        result_forward = search(self.graph, "A", "B", model, "dijkstra")
        result_reverse = search(self.graph, "B", "A", model, "dijkstra")

        self.assertEqual(result_forward["status"], "no_route")
        self.assertEqual(result_reverse["status"], "ok")

    def test_normal_scenario_keeps_default_speeds(self):
        scenario = D03Scenario(
            case_id="case-1",
            scenario="normal",
            slow_directed_edges=(),
            closed_directed_edges=(),
        )
        model = scenario.cost_model()
        result = search(self.graph, "A", "B", model, "dijkstra")
        self.assertAlmostEqual(result["eta_s"], 0.2 / 40 * 3600)


if __name__ == "__main__":
    unittest.main()
