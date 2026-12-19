"""Read-only adapter for the frozen D02 graph and D03 test inputs.

The adapter never regenerates graph, OD pairs, or traffic events. It verifies
checksums before exposing the inputs to the A03 runner.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
from typing import Iterator

from src.a02_baseline import CostModel, RoadGraph


EXPECTED_SCENARIOS = {"normal", "congestion", "closure"}
EXPECTED_GRAPH_SHA256 = (
    "7a160ba119536bc9095976a6ed552ffb5618f334f2ea13b207da593267bda1b0"
)


def _read_json(path: Path):
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


@dataclass(frozen=True)
class D03Scenario:
    case_id: str
    scenario: str
    slow_directed_edges: tuple[str, ...]
    closed_directed_edges: tuple[str, ...]

    def cost_model(
        self,
        objective: str = "time",
        normal_speed_kmh: float = 40.0,
        congested_speed_kmh: float = 12.0,
    ) -> CostModel:
        """Build the A02 cost model without changing the underlying graph."""
        return CostModel(
            objective=objective,
            normal_speed_kmh=normal_speed_kmh,
            congested_speed_kmh=congested_speed_kmh,
            slow_directed_edges=frozenset(self.slow_directed_edges),
            closed_directed_edges=frozenset(self.closed_directed_edges),
        )


@dataclass(frozen=True)
class D03Dataset:
    graph: RoadGraph
    cases: dict[str, dict]
    scenarios: tuple[D03Scenario, ...]
    graph_sha256: str
    event_manifest: dict
    freeze_manifest: dict
    snapshot_metadata: dict

    @classmethod
    def load(
        cls,
        graph_path: str | Path,
        d03_dir: str | Path,
        *,
        metadata_path: str | Path | None = None,
        allow_candidate_snapshot: bool = False,
        verify_checksums: bool = True,
        strict_counts: bool = True,
    ) -> "D03Dataset":
        """Load frozen inputs; candidate snapshots require explicit opt-in.

        Expected D03 files are cases.json, scenarios.json, event_manifest.json,
        and test_freeze_manifest.json. The graph is supplied separately.
        """
        graph_path = Path(graph_path)
        d03_dir = Path(d03_dir)
        metadata_path = Path(metadata_path) if metadata_path else (
            graph_path.parent / "metadata.json"
        )

        required = {
            "cases": d03_dir / "cases.json",
            "scenarios": d03_dir / "scenarios.json",
            "events": d03_dir / "event_manifest.json",
            "freeze": d03_dir / "test_freeze_manifest.json",
        }
        missing = [str(path) for path in [graph_path, metadata_path, *required.values()]
                   if not path.is_file()]
        if missing:
            raise FileNotFoundError("Missing D02/D03 input file(s): " + ", ".join(missing))

        graph_sha = _sha256(graph_path)
        metadata = _read_json(metadata_path)
        freeze = _read_json(required["freeze"])
        event_manifest = _read_json(required["events"])
        if freeze.get("status") != "frozen":
            raise ValueError(
                f"D03 test inputs are not marked frozen: {freeze.get('status')!r}"
            )

        expected_sha = str(freeze.get("graph_sha256", "")).lower()
        metadata_sha = str(metadata.get("sha256", "")).lower()
        if not expected_sha or graph_sha != expected_sha:
            raise ValueError(
                f"Graph SHA-256 mismatch: actual={graph_sha}, manifest={expected_sha}"
            )
        if metadata_sha and graph_sha != metadata_sha:
            raise ValueError(
                f"Graph SHA-256 does not match snapshot metadata: {metadata_sha}"
            )
        if graph_sha != EXPECTED_GRAPH_SHA256:
            raise ValueError(
                "Graph is not the D03 v1 frozen graph expected by this adapter: "
                f"{graph_sha}"
            )

        snapshot_status = str(metadata.get("status", "")).lower()
        if snapshot_status == "candidate" and not allow_candidate_snapshot:
            raise ValueError(
                "Snapshot is marked candidate, not approved. Pass "
                "allow_candidate_snapshot=True only for an explicitly labelled "
                "internal pilot/review."
            )
        if snapshot_status not in {"candidate", "approved"}:
            raise ValueError(f"Unsupported snapshot status: {snapshot_status!r}")

        if verify_checksums:
            checksum_map = freeze.get("file_checksums", {})
            for key in ("cases.json", "scenarios.json", "event_manifest.json"):
                expected = str(checksum_map.get(key, "")).lower()
                actual = _sha256(required[
                    {"cases.json": "cases", "scenarios.json": "scenarios",
                     "event_manifest.json": "events"}[key]
                ])
                if not expected or actual != expected:
                    raise ValueError(
                        f"D03 checksum mismatch for {key}: actual={actual}, "
                        f"manifest={expected}"
                    )

        if event_manifest.get("graph_sha256", "").lower() != graph_sha:
            raise ValueError("D03 event manifest references a different graph")
        if event_manifest.get("cases_sha256", "").lower() != _sha256(required["cases"]):
            raise ValueError("D03 event manifest cases checksum mismatch")
        if event_manifest.get("scenarios_sha256", "").lower() != _sha256(required["scenarios"]):
            raise ValueError("D03 event manifest scenarios checksum mismatch")

        raw_cases = _read_json(required["cases"])
        raw_scenarios = _read_json(required["scenarios"])
        if not isinstance(raw_cases, list) or not isinstance(raw_scenarios, list):
            raise ValueError("D03 cases.json and scenarios.json must contain JSON arrays")
        if freeze.get("total_od_pairs") != len(raw_cases):
            raise ValueError("D03 frozen OD count does not match cases.json")
        if freeze.get("total_scenarios") != len(raw_scenarios):
            raise ValueError("D03 frozen scenario count does not match scenarios.json")
        if event_manifest.get("total_od_pairs") != len(raw_cases):
            raise ValueError("D03 event manifest OD count does not match cases.json")
        if event_manifest.get("total_scenarios") != len(raw_scenarios):
            raise ValueError("D03 event manifest scenario count does not match scenarios.json")

        # Load the large graph exactly once; repeatedly parsing a 13 MB JSON
        # file for each OD pair would make adapter startup needlessly expensive.
        graph = RoadGraph.from_json(graph_path)
        available_node_ids = set(graph.nodes)
        cases: dict[str, dict] = {}
        for case in raw_cases:
            case_id = str(case["id"])
            if case_id in cases:
                raise ValueError(f"Duplicate D03 case ID: {case_id}")
            start, goal = str(case["start"]), str(case["goal"])
            if start not in available_node_ids:
                raise ValueError(f"Case {case_id} has unknown start node {start}")
            if goal not in available_node_ids:
                raise ValueError(f"Case {case_id} has unknown goal node {goal}")
            cases[case_id] = dict(case)

        available_edge_ids = {
            edge.directed_edge_id
            for outgoing in graph.adjacency.values()
            for edge in outgoing
        }

        scenarios: list[D03Scenario] = []
        seen_pairs: set[tuple[str, str]] = set()
        for raw in raw_scenarios:
            case_id = str(raw["case_id"])
            scenario_name = str(raw["scenario"])
            if case_id not in cases:
                raise ValueError(f"Scenario references unknown case: {case_id}")
            if scenario_name not in EXPECTED_SCENARIOS:
                raise ValueError(f"Unknown D03 scenario name: {scenario_name}")
            pair = (case_id, scenario_name)
            if pair in seen_pairs:
                raise ValueError(f"Duplicate D03 scenario: {pair}")
            seen_pairs.add(pair)

            slow = tuple(str(value) for value in raw.get("slow_directed_edges", []))
            closed = tuple(str(value) for value in raw.get("closed_directed_edges", []))
            if len(set(slow)) != len(slow) or len(set(closed)) != len(closed):
                raise ValueError(f"Duplicate directed edge ID in scenario {pair}")
            if set(slow) & set(closed):
                raise ValueError(f"An edge is both slow and closed in scenario {pair}")
            unknown = (set(slow) | set(closed)) - available_edge_ids
            if unknown:
                sample = sorted(unknown)[:3]
                raise ValueError(
                    f"Scenario {pair} references directed edge IDs absent from graph: {sample}"
                )
            if scenario_name == "normal" and (slow or closed):
                raise ValueError(f"Normal scenario {case_id} must not modify any edge")
            if scenario_name == "congestion" and closed:
                raise ValueError(f"Congestion scenario {case_id} cannot close edges")
            if scenario_name == "closure" and slow:
                raise ValueError(f"Closure scenario {case_id} cannot slow edges")
            scenarios.append(D03Scenario(case_id, scenario_name, slow, closed))

        if strict_counts:
            if len(cases) != 30 or len(scenarios) != 90:
                raise ValueError(
                    f"Expected 30 OD cases and 90 scenarios; got "
                    f"{len(cases)} and {len(scenarios)}"
                )
            expected_pairs = {
                (case_id, name) for case_id in cases for name in EXPECTED_SCENARIOS
            }
            if seen_pairs != expected_pairs:
                raise ValueError("Each D03 OD case must have normal, congestion, and closure")
        manifest_events = event_manifest.get("events", [])
        if len(scenarios) != len(manifest_events):
            raise ValueError("D03 event manifest count does not match scenarios.json")
        manifest_pairs = [
            (str(item.get("case_id")), str(item.get("scenario")))
            for item in manifest_events
        ]
        if len(set(manifest_pairs)) != len(manifest_pairs):
            raise ValueError("D03 event manifest contains duplicate case/scenario pairs")
        if set(manifest_pairs) != seen_pairs:
            raise ValueError("D03 event manifest pairs do not match scenarios.json")

        return cls(
            graph=graph,
            cases=cases,
            scenarios=tuple(scenarios),
            graph_sha256=graph_sha,
            event_manifest=event_manifest,
            freeze_manifest=freeze,
            snapshot_metadata=metadata,
        )

    def iter_runs(self) -> Iterator[tuple[dict, D03Scenario]]:
        """Yield every frozen OD/scenario pair in the source file order."""
        for scenario in self.scenarios:
            yield self.cases[scenario.case_id], scenario

