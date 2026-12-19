import hashlib
import json
import time
from pathlib import Path

import joblib
import numpy as np
import sklearn


FEATURE_ORDER = [
    "h_geo_s",
    "delta_lat_deg",
    "delta_lng_deg",
    "open_in_degree",
    "open_out_degree",
    "mean_out_cost_s",
    "slow_edge_count",
    "closed_edge_count",
    "nearest_affected_edge_km",
]


def sha256_file(path):
    with path.open("rb") as file:
        return hashlib.file_digest(
            file, "sha256"
        ).hexdigest()


class MLHeuristic:

    def __init__(self, model):

        self.model = model

        self.reset_counters()

    def reset_counters(self):

        self.request_count = 0
        self.prediction_count = 0
        self.fallback_count = 0
        self.negative_count = 0
        self.goal_count = 0
        self.inference_time_ns = 0

    @classmethod
    def from_artifacts(cls, directory):

        directory = Path(directory)

        schema_path = directory / "model_schema.json"
        model_path = directory / "model.joblib"

        with schema_path.open(
            encoding="utf-8"
        ) as file:
            schema = json.load(file)

        # Verify model checksum
        if sha256_file(model_path) != schema["model"]["sha256"]:
            raise ValueError("Model SHA256 mismatch")

        # Verify framework version
        if (
            sklearn.__version__
            != schema["model"]["framework_version"]
        ):
            raise ValueError(
                "Scikit-learn version mismatch"
            )

        # Verify feature order
        if (
            schema["input"]["feature_order"]
            != FEATURE_ORDER
        ):
            raise ValueError("Feature order mismatch")

        # Verify the exact D03 feature interface
        for file_key, hash_key in [
            (
                "feature_extractor_file",
                "feature_extractor_sha256",
            ),
            (
                "feature_manifest_file",
                "feature_manifest_sha256",
            ),
        ]:

            path = directory / schema["input"][file_key]

            expected = schema["input"][hash_key]
            actual = sha256_file(path)

            if actual != expected:
                raise ValueError(
                    f"Feature interface mismatch: {path.name}"
                )

        # Load the trusted local model
        model = joblib.load(model_path)

        if model.n_features_in_ != len(FEATURE_ORDER):
            raise ValueError(
                "Model feature count mismatch"
            )

        return cls(model)

    def estimate(self, node_id, goal_node_id, features=None):

        self.request_count += 1

        # Rule 1: h(goal) = 0
        if node_id == goal_node_id:

            self.goal_count += 1

            return 0.0

        # Validate feature vector
        X = np.asarray(
            features,
            dtype=np.float64,
        )

        if X.shape != (len(FEATURE_ORDER),):
            raise ValueError(
                "Expected exactly nine input features"
            )

        if not np.isfinite(X).all():
            raise ValueError(
                "Nonfinite input feature"
            )

        # First feature is the geographical heuristic
        h_geo = float(X[0])

        if h_geo < 0:
            raise ValueError(
                "Geographical heuristic cannot be negative"
            )

        # Predict remaining travel time
        self.prediction_count += 1

        inference_started = time.perf_counter_ns()
        try:
            result = self.model.predict(
                X.reshape(1, -1)
            )
        finally:
            self.inference_time_ns += (
                time.perf_counter_ns() - inference_started
            )

        result = np.asarray(result)

        if result.shape != (1,):
            raise ValueError(
                "Unexpected prediction shape"
            )

        prediction = float(result[0])

        # Rule 2: fallback for NaN or infinity
        if not np.isfinite(prediction):

            self.fallback_count += 1

            return h_geo

        # Rule 3: clamp negative predictions to zero
        if prediction < 0:

            self.negative_count += 1

            return 0.0

        return prediction

    def get_counters(self):

        return {
            "requests": self.request_count,
            "model_predictions": self.prediction_count,
            "nonfinite_fallbacks": self.fallback_count,
            "negative_clamps": self.negative_count,
            "goal_shortcuts": self.goal_count,
            "inference_time_ms": self.inference_time_ns / 1_000_000.0,
            "inference_avg_ms": (
                self.inference_time_ns / self.prediction_count / 1_000_000.0
                if self.prediction_count else None
            ),
        }
