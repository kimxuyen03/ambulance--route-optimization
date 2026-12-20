import unittest

from src.ml_heuristic import MLHeuristic
from src.ml_integration import MLQueryHeuristic


class FakeModel:
    n_features_in_ = 9

    def __init__(self):
        self.calls = 0

    def predict(self, features):
        self.calls += 1
        return [42.0]


class FakeExtractor:
    def prepare_event(self, event):
        return {"event": event}

    def vector(self, node_id, goal_id, context):
        return [10.0, 0.0, 0.0, 1.0, 1.0, 90.0, 0.0, 0.0, 0.0]


class MLTimingInstrumentationTests(unittest.TestCase):
    def test_feature_and_inference_timings_are_recorded(self):
        model = FakeModel()
        predictor = MLHeuristic(model)
        heuristic = MLQueryHeuristic(
            FakeExtractor(),
            predictor,
            {"scenario": "normal"},
            "G",
        )

        self.assertEqual(heuristic("S", "G"), 42.0)
        # The goal shortcut must return zero without a feature extraction
        # or a model prediction.
        self.assertEqual(heuristic("G", "G"), 0.0)

        counters = heuristic.get_counters()
        self.assertEqual(model.calls, 1)
        self.assertEqual(counters["requests"], 2)
        self.assertEqual(counters["model_predictions"], 1)
        self.assertEqual(counters["goal_shortcuts"], 1)
        self.assertEqual(counters["feature_extraction_calls"], 1)
        self.assertGreaterEqual(counters["feature_extraction_ms"], 0.0)
        self.assertGreaterEqual(counters["feature_extraction_avg_ms"], 0.0)
        self.assertGreaterEqual(counters["inference_time_ms"], 0.0)
        self.assertGreaterEqual(counters["inference_avg_ms"], 0.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
