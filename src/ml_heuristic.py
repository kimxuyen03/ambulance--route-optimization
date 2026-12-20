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


# Protocol-aligned D04 features.
# FEATURE_ORDER above is retained for legacy regression tests.
PROTOCOL_FEATURE_ORDER = [
    "h_geo_s",
    "haversine_km",
    "abs_delta_lat_deg",
    "abs_delta_lng_deg",
    "open_out_degree",
    "open_in_degree",
    "mean_out_cost_s",
    "slow_edge_count",
    "closed_edge_count",
    "is_normal",
    "is_congestion",
    "is_closure",
    "nearest_affected_endpoint_km",
]


def sha256_file(path):
    with path.open("rb") as file:
        return hashlib.file_digest(
            file, "sha256"
        ).hexdigest()


class MLHeuristic:

    def __init__(self, model, feature_order=None):

        if feature_order is None:

            count = getattr(
                model, "n_features_in_", len(FEATURE_ORDER)
            )

            if count == len(PROTOCOL_FEATURE_ORDER):
                feature_order = PROTOCOL_FEATURE_ORDER
            else:
                feature_order = FEATURE_ORDER

        self.feature_order = tuple(feature_order)
        self.feature_count = len(self.feature_order)

        if self.feature_order not in (
            tuple(FEATURE_ORDER),
            tuple(PROTOCOL_FEATURE_ORDER)
        ):
            raise ValueError("Unsupported feature order")

        if getattr(
            model, "n_features_in_", self.feature_count
        ) != self.feature_count:
            raise ValueError("Model feature count mismatch")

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

        # Select the exact supported feature schema.
        version = schema.get(
            "schema_version", "d04-model-v1"
        )

        if version == "d04-model-protocol-v1":
            expected_order = PROTOCOL_FEATURE_ORDER

        elif version == "d04-model-v1":
            expected_order = FEATURE_ORDER

        else:
            raise ValueError(
                f"Unsupported model schema: {version}"
            )

        input_schema = schema["input"]

        if input_schema["feature_order"] != expected_order:
            raise ValueError("Feature order mismatch")

        if input_schema.get(
            "feature_count", len(expected_order)
        ) != len(expected_order):
            raise ValueError("Feature count mismatch")

        if input_schema["feature_extractor_file"] != (
            "feature_extractor.py"
        ):
            raise ValueError("Unexpected feature extractor file")

        if input_schema["feature_manifest_file"] != (
            "feature_manifest.json"
        ):
            raise ValueError("Unexpected feature manifest file")

        if version == "d04-model-protocol-v1":

            if input_schema.get(
                "scenario_key_required"
            ) != "scenario":

                raise ValueError(
                    "Protocol schema requires explicit scenario"
                )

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

        if model.n_features_in_ != len(expected_order):
            raise ValueError(
                "Model feature count mismatch"
            )

        return cls(model, expected_order)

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

        if X.shape != (self.feature_count,):

            if self.feature_count == 9:
                message = "Expected exactly nine input features"
            else:
                message = (
                    f"Expected exactly "
                    f"{self.feature_count} input features"
                )

            raise ValueError(message)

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
