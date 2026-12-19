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

        # Prepare traffic information once per query
        self.context = extractor.prepare_event(event)

    def __call__(self, node_id, goal_id):

        if goal_id != self.goal_id:
            raise ValueError("Unexpected goal ID")

        # Heuristic at the goal must be zero
        if node_id == goal_id:
            return self.predictor.estimate(
                node_id, goal_id
            )

        # Calculate the original nine D03 features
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
        return self.predictor.estimate(
            node_id,
            goal_id,
            features
        )

    def get_counters(self):
        counters = self.predictor.get_counters()
        counters.update({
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
            self.predictor.model
        )

        heuristic = MLQueryHeuristic(
            self.extractor,
            predictor,
            event,
            goal_id
        )

        return cost_model, heuristic