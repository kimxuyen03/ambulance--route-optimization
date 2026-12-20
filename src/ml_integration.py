"""Connect the trained D04 model to A02 routing."""

import hashlib
import importlib
import json
import sys
import time
from pathlib import Path

from .a02_baseline import RoadGraph, CostModel
from .ml_heuristic import MLHeuristic


FROZEN_GRAPH_SHA256 = (
    "7a160ba119536bc9095976a6ed552ffb5"
    "618f334f2ea13b207da593267bda1b0"
)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class MLQueryHeuristic:

    def __init__(
        self,
        extractor,
        predictor,
        event,
        goal_id
    ):
        self.extractor = extractor
        self.predictor = predictor
        self.goal_id = goal_id
        self.feature_extraction_time_ns = 0
        self.feature_extraction_calls = 0

        # Enable prediction caching for the new protocol.
        # Preserve legacy test behavior for the old schema.
        self.use_cache = (
            getattr(predictor, "feature_count", 9) == 13
        )

        self.cache = {}
        self.cache_hits = 0
        self.requests = 0

        if self.use_cache:

            if event.get("scenario") not in {
                "normal", "congestion", "closure"
            }:
                raise ValueError(
                    "Explicit scenario is required"
                )

            for field in [
                "slow_directed_edges",
                "closed_directed_edges"
            ]:
                if field not in event:
                    raise ValueError(
                        f"Missing event field: {field}"
                    )

        # Prepare traffic information once per query.
        event_started = time.perf_counter_ns()

        self.context = extractor.prepare_event(event)

        self.event_prepare_ms = (
            time.perf_counter_ns() - event_started
        ) / 1_000_000.0

    def __call__(self, node_id, goal_id):

        if goal_id != self.goal_id:
            raise ValueError("Unexpected goal ID")

        self.requests += 1

        # Heuristic at the goal must be zero
        if node_id == goal_id:
            return self.predictor.estimate(
                node_id, goal_id
            )

        # Reuse predictions only within this query.
        if self.use_cache and node_id in self.cache:

            self.cache_hits += 1

            return self.cache[node_id]

        # Calculate the features for the selected schema.
        feature_started = time.perf_counter_ns()
        self.feature_extraction_calls += 1
        try:
            features = self.extractor.vector(
                node_id,
                goal_id,
                self.context
            )
        finally:
            self.feature_extraction_time_ns += (
                time.perf_counter_ns() - feature_started
            )

        # Predict the remaining travel time
        prediction = self.predictor.estimate(
            node_id,
            goal_id,
            features
        )

        if self.use_cache:
            self.cache[node_id] = prediction

        return prediction

    def get_counters(self):
        counters = self.predictor.get_counters()

        predictor_requests = counters.get(
            "requests",
            self.requests - self.cache_hits
        )

        counters.update({
            "requests": self.requests,
            "predictor_requests": predictor_requests,
            "cache_hits": self.cache_hits,
            "cache_entries": len(self.cache),
            "event_prepare_ms": self.event_prepare_ms,
            "feature_extraction_calls": self.feature_extraction_calls,
            "feature_extraction_ms": (
                self.feature_extraction_time_ns / 1_000_000.0
            ),
            "feature_extraction_avg_ms": (
                self.feature_extraction_time_ns
                / self.feature_extraction_calls / 1_000_000.0
                if self.feature_extraction_calls else None
            ),
        })
        return counters


class MLRoutingEngine:

    def __init__(self, graph_path, artifact_dir):

        graph_path = Path(graph_path).resolve()
        artifact_dir = Path(artifact_dir).resolve()

        # Verify the frozen road graph
        graph_hash = sha256(graph_path)

        if graph_hash != FROZEN_GRAPH_SHA256:
            raise ValueError("Frozen graph SHA256 mismatch")

        # Read the model schema
        schema = json.loads(
            (artifact_dir / "model_schema.json")
            .read_text(encoding="utf-8-sig")
        )

        self.schema = schema

        graph_info = schema["graph"]

        recorded_hash = (
            graph_info.get("sha256")
            or graph_info.get("graph_sha256")
        )

        if recorded_hash != graph_hash:
            raise ValueError("Model schema graph mismatch")

        # Verify runtime dependencies before importing
        dependencies = schema["input"][
            "runtime_dependencies"
        ]

        if "generate_events.py" not in dependencies:
            raise ValueError("Missing dependency metadata")

        for filename, expected_hash in dependencies.items():

            if Path(filename).name != filename:
                raise ValueError("Invalid dependency filename")

            dependency_path = artifact_dir / filename

            if sha256(dependency_path) != expected_hash:
                raise ValueError(
                    f"Dependency checksum mismatch: {filename}"
                )

        # Load the verified trained model
        self.predictor = MLHeuristic.from_artifacts(
            artifact_dir
        )

        # Load the original D03 feature extractor
        sys.path.insert(0, str(artifact_dir))

        try:
            for name in (
                "generate_events",
                "feature_extractor"
            ):
                if name in sys.modules:
                    module = sys.modules[name]

                    if Path(module.__file__).resolve() != (
                        artifact_dir / f"{name}.py"
                    ):
                        raise ImportError(
                            f"Unexpected module location: {name}"
                        )

            module = importlib.import_module(
                "feature_extractor"
            )

            for name in (
                "generate_events",
                "feature_extractor"
            ):
                loaded = sys.modules[name]

                if Path(loaded.__file__).resolve() != (
                    artifact_dir / f"{name}.py"
                ):
                    raise ImportError(
                        f"Unexpected module source: {name}"
                    )

        finally:
            sys.path.remove(str(artifact_dir))

        if list(module.FEATURE_NAMES) != list(
            self.predictor.feature_order
        ):
            raise ValueError(
                "Runtime feature extractor order mismatch"
            )

        # Load the same graph for both components
        raw_graph = json.loads(
            graph_path.read_text(encoding="utf-8")
        )

        self.graph = RoadGraph.from_dict(raw_graph)

        self.extractor = module.RoadFeatureExtractor(
            raw_graph,
            normal_speed=40.0,
            slow_speed=12.0
        )

    def prepare_query(self, event, goal_id):

        if goal_id not in self.graph.nodes:
            raise ValueError("Unknown goal node")

        # Shared D03-compatible routing cost model
        cost_model = CostModel.from_event(
            self.graph,
            event
        )

        # Independent prediction counters for each query
        predictor = MLHeuristic(
            self.predictor.model,
            self.predictor.feature_order
        )

        heuristic = MLQueryHeuristic(
            self.extractor,
            predictor,
            event,
            goal_id
        )

        return cost_model, heuristic