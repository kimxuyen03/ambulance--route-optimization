
import contextlib
import io
import tempfile
import unittest

from pathlib import Path

from src.a02_baseline import RoadGraph

from src.protocol_runner import (
    finalize_against_oracle,
    run_protocol,
    save_protocol_results
)


def make_row(
    algorithm,
    eta=None,
    status="ok",
    repeat=1
):

    return {
        "case_id": "SYNTHETIC-01",
        "scenario": "closure",
        "algorithm": algorithm,
        "repeat": repeat,
        "status": status,
        "eta_s": eta,
        "cost": eta,
        "correctness": "PENDING_ORACLE",
        "error": ""
    }


class ProtocolRunnerTests(unittest.TestCase):

    # 1. Dijkstra can appear after other algorithms.

    def test_oracle_after_other_algorithms(self):

        rows = [
            make_row("A*-ML", 110.0),
            make_row("A*", 100.0),
            make_row("Dijkstra", 100.0)
        ]

        finalize_against_oracle(rows)

        self.assertTrue(
            all(
                row["correctness"] == "PASS"
                for row in rows
            )
        )

        self.assertAlmostEqual(
            rows[0]["gap_pct"], 10.0
        )

        self.assertEqual(
            rows[1]["gap_pct"], 0.0
        )

    # 2. Valid no-route outcomes are preserved.

    def test_valid_no_route(self):

        rows = [
            make_row(
                "A*",
                status="no_route"
            ),
            make_row(
                "Dijkstra",
                status="no_route"
            )
        ]

        finalize_against_oracle(rows)

        for row in rows:

            self.assertEqual(
                row["correctness"],
                "PASS"
            )

            self.assertIsNone(
                row["gap_pct"]
            )

            self.assertIsNone(
                row["oracle_eta_s"]
            )

    # 3. Returning no route for a reachable case fails.

    def test_false_no_route_rejected(self):

        rows = [
            make_row(
                "A*",
                status="no_route"
            ),
            make_row(
                "Dijkstra",
                100.0
            )
        ]

        finalize_against_oracle(rows)

        self.assertEqual(
            rows[0]["correctness"],
            "FAIL"
        )

    # 4. Returning a route for an unreachable case fails.

    def test_false_reachable_rejected(self):

        rows = [
            make_row("A*-ML", 100.0),
            make_row(
                "Dijkstra",
                status="no_route"
            )
        ]

        finalize_against_oracle(rows)

        self.assertEqual(
            rows[0]["correctness"],
            "FAIL"
        )

    # 5. Exact A* must match Dijkstra.

    def test_astar_optimum_required(self):

        rows = [
            make_row("A*", 105.0),
            make_row("Dijkstra", 100.0)
        ]

        finalize_against_oracle(rows)

        self.assertEqual(
            rows[0]["correctness"],
            "FAIL"
        )

    # 6. An approximate method may not beat the true oracle.

    def test_below_oracle_rejected(self):

        rows = [
            make_row("WA*-1.5", 95.0),
            make_row("Dijkstra", 100.0)
        ]

        finalize_against_oracle(rows)

        self.assertEqual(
            rows[0]["correctness"],
            "FAIL"
        )

    # 7. Independent reverse-Dijkstra labels are verified.

    def test_external_oracle_mismatch(self):

        rows = [
            make_row("A*", 100.0),
            make_row("Dijkstra", 100.0)
        ]

        external = {
            ("SYNTHETIC-01", "closure"): 90.0
        }

        finalize_against_oracle(
            rows,
            external_oracles=external
        )

        self.assertTrue(
            all(
                row["correctness"] == "FAIL"
                for row in rows
            )
        )

    # 8. Every result must use its matching repeat oracle.

    def test_repeat_isolation(self):

        rows = [
            make_row(
                "A*-ML",
                110.0,
                repeat=1
            ),
            make_row(
                "A*-ML",
                120.0,
                repeat=2
            ),
            make_row(
                "Dijkstra",
                100.0,
                repeat=1
            ),
            make_row(
                "Dijkstra",
                120.0,
                repeat=2
            )
        ]

        finalize_against_oracle(rows)

        self.assertAlmostEqual(
            rows[0]["gap_pct"], 10.0
        )

        self.assertAlmostEqual(
            rows[1]["gap_pct"], 0.0
        )

    # 9. Run the actual common execution loop
    # on a tiny synthetic graph.
    #
    # No hospital test inputs are used.

    def test_synthetic_classical_fallback_pipeline(self):

        graph_data = {
            "nodes": [
                {
                    "id": "node_A",
                    "lat": 21.0,
                    "lng": 105.8
                },
                {
                    "id": "node_B",
                    "lat": 21.001,
                    "lng": 105.8
                }
            ],
            "roads": [
                {
                    "id": "road_AB",
                    "from": "node_A",
                    "to": "node_B",
                    "distance_km": 0.12,
                    "bidirectional": False
                }
            ]
        }

        graph = RoadGraph.from_dict(
            graph_data
        )

        edge_id = graph.adjacency[
            "node_A"
        ][0].directed_edge_id

        cases = []
        events = []

        # 30 synthetic OD cases.
        # All use the same tiny artificial graph.

        for index in range(30):

            case_id = f"SYNTHETIC-{index:02d}"

            cases.append({
                "id": case_id,
                "start": "node_A",
                "goal": "node_B"
            })

            for scenario in [
                "normal",
                "congestion",
                "closure"
            ]:

                events.append({
                    "case_id": case_id,
                    "scenario": scenario,

                    "slow_directed_edges": (
                        [edge_id]
                        if scenario == "congestion"
                        else []
                    ),

                    "closed_directed_edges": (
                        [edge_id]
                        if scenario == "closure"
                        else []
                    )
                })

        # Execute 540 tiny synthetic searches:
        # 30 cases x 3 events x 2 methods x 3 repeats.

        with contextlib.redirect_stdout(
            io.StringIO()
        ):

            result = run_protocol(
                graph=graph,
                cases=cases,
                events=events,
                mode="main",
                decision="EXACT-ONLY",
                graph_sha256="synthetic-test-graph"
            )

        summary = result["summary"]

        self.assertEqual(
            summary["status"], "PASS"
        )

        self.assertEqual(
            summary["total_runs"], 540
        )

        self.assertEqual(
            summary["correctness_passed"], 540
        )

        self.assertEqual(
            summary["reachable_runs"], 360
        )

        self.assertEqual(
            summary["no_route_runs"], 180
        )

        self.assertEqual(
            summary["failed_runs"], 0
        )

        # Verify normal and congestion travel times.

        for row in result["rows"]:

            if row["scenario"] == "normal":

                self.assertAlmostEqual(
                    row["eta_s"],
                    10.8
                )

            elif row["scenario"] == "congestion":

                self.assertAlmostEqual(
                    row["eta_s"],
                    36.0
                )

            else:

                self.assertEqual(
                    row["status"],
                    "no_route"
                )

                self.assertIsNone(
                    row["gap_pct"]
                )

        # Verify output writer preserves no-route cases.

        with tempfile.TemporaryDirectory() as temp:

            output = Path(temp)

            save_protocol_results(
                output,
                result
            )

            self.assertTrue(
                (output / "raw_results.csv").is_file()
            )

            self.assertTrue(
                (output / "execution_summary.json").is_file()
            )

            self.assertEqual(
                (
                    output / "failures.jsonl"
                ).read_text(encoding="utf-8"),
                ""
            )


if __name__ == "__main__":
    unittest.main()
