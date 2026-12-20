
import unittest

from collections import Counter

from src.protocol_schedule import build_schedule


def synthetic_pairs(count):

    return [
        (f"CASE{i:02d}", scenario)
        for i in range(1, count + 1)
        for scenario in (
            "normal",
            "congestion",
            "closure"
        )
    ]


class ProtocolScheduleTests(unittest.TestCase):

    def test_validation_pilot(self):

        jobs = build_schedule(
            synthetic_pairs(3),
            mode="pilot",
            decision="PILOT"
        )

        self.assertEqual(len(jobs), 45)

        self.assertEqual(
            set(j["repeat"] for j in jobs),
            {1}
        )

        counts = Counter(
            j["config_name"] for j in jobs
        )

        self.assertEqual(len(counts), 5)

        self.assertEqual(
            set(counts.values()),
            {9}
        )

    def test_main_go(self):

        jobs = build_schedule(
            synthetic_pairs(30),
            mode="main",
            decision="GO"
        )

        self.assertEqual(len(jobs), 1350)

        self.assertEqual(
            set(j["repeat"] for j in jobs),
            {1, 2, 3}
        )

        counts = Counter(
            j["config_name"] for j in jobs
        )

        self.assertEqual(
            counts,
            {
                "Dijkstra": 270,
                "A*": 270,
                "WA*-1.5": 270,
                "WA*-2.0": 270,
                "A*-ML": 270
            }
        )

    def test_main_no_go(self):

        jobs = build_schedule(
            synthetic_pairs(30),
            mode="main",
            decision="NO-GO"
        )

        self.assertEqual(len(jobs), 1080)

        self.assertEqual(
            set(
                j["config_name"]
                for j in jobs
            ),
            {
                "Dijkstra",
                "A*",
                "WA*-1.5",
                "WA*-2.0"
            }
        )

    def test_exact_only_fallback(self):

        jobs = build_schedule(
            synthetic_pairs(30),
            mode="main",
            decision="EXACT-ONLY"
        )

        self.assertEqual(len(jobs), 540)

        self.assertEqual(
            set(
                j["config_name"]
                for j in jobs
            ),
            {"Dijkstra", "A*"}
        )

    def test_reproducible_order(self):

        pairs = synthetic_pairs(30)

        first = build_schedule(
            pairs,
            mode="main",
            decision="GO"
        )

        second = build_schedule(
            list(reversed(pairs)),
            mode="main",
            decision="GO"
        )

        self.assertEqual(first, second)

    def test_duplicate_input_rejected(self):

        pairs = synthetic_pairs(3)

        pairs.append(pairs[0])

        with self.assertRaises(ValueError):

            build_schedule(
                pairs,
                mode="pilot",
                decision="PILOT"
            )

    def test_missing_scenario_rejected(self):

        pairs = synthetic_pairs(3)

        pairs.pop()

        with self.assertRaises(ValueError):

            build_schedule(
                pairs,
                mode="pilot",
                decision="PILOT"
            )

    def test_invalid_decision_rejected(self):

        with self.assertRaises(ValueError):

            build_schedule(
                synthetic_pairs(30),
                mode="main",
                decision="PILOT"
            )


if __name__ == "__main__":
    unittest.main()
