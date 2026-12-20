"""A02 research baseline: frozen-graph adapter and shortest-path algorithms.

This module is deliberately separate from the live application router.
It reads the D02 JSON snapshot without changing its source data.
"""
from __future__ import annotations

from dataclasses import dataclass
import csv
import heapq
import json
import math
from pathlib import Path
import time
from typing import Iterable


EARTH_RADIUS_KM = 6371.0088
DEFAULT_SPEED_KMH = 40.0
CONGESTED_SPEED_KMH = 12.0

@dataclass(frozen=True)
class DirectedEdge:
    source: str
    target: str
    road_id: str
    distance_km: float
    metadata: dict
    directed_edge_id: str


class RoadGraph:
    """Directed adjacency list that preserves road identity and parallel roads."""

    def __init__(self, nodes: dict[str, dict], adjacency: dict[str, list[DirectedEdge]]):
        self.nodes = nodes
        self.adjacency = adjacency

    @classmethod
    def from_json(cls, path: str | Path) -> "RoadGraph":
        with Path(path).open("r", encoding="utf-8") as file:
            data = json.load(file)
        return cls.from_dict(data)

    @classmethod
    def from_dict(cls, data: dict) -> "RoadGraph":
        nodes: dict[str, dict] = {}

        for raw in data.get("nodes", []):
            node_id = str(raw["id"])

            if node_id in nodes:
                raise ValueError(f"Duplicate node ID: {node_id}")

            lat = float(raw["lat"])
            lng = float(raw["lng"])

            if not (math.isfinite(lat) and math.isfinite(lng)):
                raise ValueError(
                    f"Invalid coordinates for node {node_id}"
                )

            if not (-90 <= lat <= 90 and -180 <= lng <= 180):
                raise ValueError(
                    f"Coordinates out of range for node {node_id}"
                )

            nodes[node_id] = {
                "id": node_id,
                "lat": lat,
                "lng": lng,
            }

        if not nodes:
            raise ValueError("D02 graph contains no nodes")

        adjacency = {
            node_id: [] for node_id in nodes
        }

        for index, road in enumerate(data.get("roads", [])):
            source = str(road["from"])
            target = str(road["to"])

            if source not in nodes or target not in nodes:
                raise ValueError(
                    f"Road {road.get('id', index)} "
                    "references an unknown node"
                )

            distance = float(road["distance_km"])

            if not math.isfinite(distance) or distance < 0:
                raise ValueError(
                    f"Road {road.get('id', index)} "
                    "has invalid distance"
                )

            road_id = str(
                road.get("id") or f"road_{index}"
            )

            metadata = dict(road.get("metadata") or {})

            forward_id = f"{index}:{road_id}:f"

            adjacency[source].append(
                DirectedEdge(
                    source,
                    target,
                    road_id,
                    distance,
                    metadata,
                    forward_id,
                )
            )

            if road.get("bidirectional", True):
                reverse_id = f"{index}:{road_id}:r"

                adjacency[target].append(
                    DirectedEdge(
                        target,
                        source,
                        road_id,
                        distance,
                        metadata,
                        reverse_id,
                    )
                )

        if not any(adjacency.values()):
            raise ValueError("D02 graph contains no roads")

        return cls(nodes, adjacency)

    @property
    def directed_edge_count(self) -> int:
        return sum(len(edges) for edges in self.adjacency.values())


def haversine_km(a: dict, b: dict) -> float:
    """Haversine distance using the frozen D03 formula."""

    lat1, lon1 = map(
        math.radians,
        (a["lat"], a["lng"]),
    )

    lat2, lon2 = map(
        math.radians,
        (b["lat"], b["lng"]),
    )

    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2)
        * math.sin((lon2 - lon1) / 2) ** 2
    )

    return 12742.0176 * math.asin(
        math.sqrt(min(1.0, max(0.0, h)))
    )


@dataclass
class CostModel:
    """Routing costs with directed D03 traffic events."""

    objective: str = "distance"
    normal_speed_kmh: float = DEFAULT_SPEED_KMH
    congested_speed_kmh: float = CONGESTED_SPEED_KMH

    # Legacy road-level events
    congested_road_ids: frozenset[str] = frozenset()
    closed_road_ids: frozenset[str] = frozenset()

    # D03 directed-edge events
    slow_directed_edges: frozenset[str] = frozenset()
    closed_directed_edges: frozenset[str] = frozenset()

    def __post_init__(self):

        if self.objective not in {"distance", "time"}:
            raise ValueError(
                "objective must be 'distance' or 'time'"
            )

        for name, speed in (
            ("normal_speed_kmh", self.normal_speed_kmh),
            ("congested_speed_kmh", self.congested_speed_kmh),
        ):
            if not math.isfinite(speed) or speed <= 0:
                raise ValueError(
                    f"{name} must be finite and positive"
                )

        self.congested_road_ids = frozenset(
            self.congested_road_ids
        )

        self.closed_road_ids = frozenset(
            self.closed_road_ids
        )

        self.slow_directed_edges = frozenset(
            self.slow_directed_edges
        )

        self.closed_directed_edges = frozenset(
            self.closed_directed_edges
        )

        if self.slow_directed_edges & self.closed_directed_edges:
            raise ValueError(
                "Slow and closed directed edges overlap"
            )

    @classmethod
    def from_event(cls, graph: RoadGraph, event: dict):
        """Create a time cost model from a frozen D03 event."""

        slow = event["slow_directed_edges"]
        closed = event["closed_directed_edges"]

        for name, values in (
            ("slow_directed_edges", slow),
            ("closed_directed_edges", closed),
        ):

            if not isinstance(values, list):
                raise ValueError(f"{name} must be a list")

            if not all(isinstance(value, str) for value in values):
                raise ValueError(
                    f"{name} must contain string IDs"
                )

            if len(values) != len(set(values)):
                raise ValueError(
                    f"Duplicate IDs in {name}"
                )

        known_ids = {
            edge.directed_edge_id
            for outgoing in graph.adjacency.values()
            for edge in outgoing
        }

        unknown = (
            set(slow) | set(closed)
        ) - known_ids

        if unknown:
            raise ValueError(
                f"Unknown directed edge IDs: {sorted(unknown)}"
            )

        return cls(
            objective="time",
            normal_speed_kmh=DEFAULT_SPEED_KMH,
            congested_speed_kmh=CONGESTED_SPEED_KMH,
            slow_directed_edges=frozenset(slow),
            closed_directed_edges=frozenset(closed),
        )

    def is_closed(self, edge: DirectedEdge) -> bool:

        return (
            edge.directed_edge_id in self.closed_directed_edges
            or edge.road_id in self.closed_road_ids
        )

    def edge_speed(self, edge: DirectedEdge) -> float:

        is_congested = (
            edge.directed_edge_id in self.slow_directed_edges
            or edge.road_id in self.congested_road_ids
        )

        if is_congested:
            return self.congested_speed_kmh

        return self.normal_speed_kmh

    def edge_cost(self, edge: DirectedEdge) -> float | None:

        if self.is_closed(edge):
            return None

        if self.objective == "distance":
            return edge.distance_km

        return (
            edge.distance_km
            / self.edge_speed(edge)
            * 3600.0
        )


def geographic_distance_scale(graph: RoadGraph) -> float:
    """Compute the fixed graph-based scale used in D03."""

    scale = 1.0

    for node_id, edges in graph.adjacency.items():

        for edge in edges:

            straight = haversine_km(
                graph.nodes[node_id],
                graph.nodes[edge.target],
            )

            if straight > 0:

                scale = min(
                    scale,
                    edge.distance_km / straight,
                )

    return scale * (1.0 - 1e-12)


def _heuristic_scale(graph: RoadGraph, model: CostModel) -> float:
    """Return a conservative lower bound per geographic km."""

    scale = geographic_distance_scale(graph)

    if model.objective == "distance":
        return scale

    # D03 uses normal 40 km/h and congestion 12 km/h.
    # The maximum also keeps general speed configurations safe.
    max_speed = max(
        model.normal_speed_kmh,
        model.congested_speed_kmh,
    )

    return scale * 3600.0 / max_speed


def geographic_heuristic(
    graph: RoadGraph,
    node_id: str,
    goal_id: str,
    model: CostModel,
    distance_scale: float | None = None,
) -> float:
    """Shared geographical heuristic aligned with D03."""

    if node_id == goal_id:
        return 0.0

    if distance_scale is None:
        distance_scale = geographic_distance_scale(graph)

    straight = haversine_km(
        graph.nodes[node_id],
        graph.nodes[goal_id],
    )

    scaled_distance = distance_scale * straight

    if model.objective == "distance":
        return scaled_distance

    max_speed = max(
        model.normal_speed_kmh,
        model.congested_speed_kmh,
    )

    return scaled_distance * 3600.0 / max_speed


def search(
    graph: RoadGraph,
    start: str,
    goal: str,
    model: CostModel,
    algorithm: str = "astar",
    weight: float = 1.0,
    ml_heuristic=None,
) -> dict:
    """Shared search for Dijkstra, A*, Weighted A* and A*-ML."""

    start = str(start)
    goal = str(goal)

    if start not in graph.nodes:
        raise ValueError(f"Unknown start node: {start}")

    if goal not in graph.nodes:
        raise ValueError(f"Unknown goal node: {goal}")

    valid_algorithms = {
        "dijkstra",
        "astar",
        "weighted_astar",
        "astar_ml",
    }

    if algorithm not in valid_algorithms:
        raise ValueError(f"Unknown algorithm: {algorithm}")

    if not math.isfinite(weight) or weight < 1:
        raise ValueError(
            "weight must be finite and >= 1"
        )

    if algorithm != "weighted_astar":
        weight = 1.0

    if algorithm == "astar_ml":

        if not callable(ml_heuristic):
            raise ValueError(
                "A*-ML requires a callable ML heuristic"
            )

        if model.objective != "time":
            raise ValueError(
                "A*-ML requires objective=time"
            )

    total_start = time.perf_counter()

    # Prepare a shared geographic lower bound
    prep_start = time.perf_counter()

    distance_scale = (
        geographic_distance_scale(graph)
        if algorithm != "dijkstra"
        else 0.0
    )

    heuristic_prep_ms = (
        time.perf_counter() - prep_start
    ) * 1000.0

    heuristic_calls = 0
    fallback_count = 0
    negative_clamps = 0

    def h(node_id: str) -> float:

        nonlocal heuristic_calls
        nonlocal fallback_count
        nonlocal negative_clamps

        # Mandatory goal condition
        if node_id == goal:
            return 0.0

        if algorithm == "dijkstra":
            return 0.0

        if algorithm == "astar_ml":

            heuristic_calls += 1

            prediction = float(
                ml_heuristic(node_id, goal)
            )

            # Safety fallback for nonfinite predictions
            if not math.isfinite(prediction):

                fallback_count += 1

                return geographic_heuristic(
                    graph,
                    node_id,
                    goal,
                    model,
                    distance_scale,
                )

            # Clamp negative predictions
            if prediction < 0:

                negative_clamps += 1

                return 0.0

            return prediction

        return geographic_heuristic(
            graph,
            node_id,
            goal,
            model,
            distance_scale,
        )

    # Shared search state
    frontier = [
        (weight * h(start), 0.0, start)
    ]

    best_g = {
        start: 0.0
    }

    parent: dict[
        str,
        tuple[str, DirectedEdge]
    ] = {}

    expanded_nodes = set()

    expansions = 0
    reopen_count = 0
    stale_pops = 0
    found = False

    while frontier:

        _, current_g, current = heapq.heappop(
            frontier
        )

        # Ignore obsolete priority queue entries
        if current_g > best_g.get(
            current, math.inf
        ) + 1e-12:

            stale_pops += 1

            continue

        if current == goal:

            found = True

            break

        # A previously expanded node may be expanded again
        if current in expanded_nodes:

            reopen_count += 1

        expanded_nodes.add(current)

        expansions += 1

        for edge in graph.adjacency[current]:

            edge_cost = model.edge_cost(edge)

            if edge_cost is None:
                continue

            candidate = (
                current_g + edge_cost
            )

            if candidate + 1e-12 < best_g.get(
                edge.target, math.inf
            ):

                best_g[edge.target] = candidate

                parent[edge.target] = (
                    current,
                    edge,
                )

                priority = (
                    candidate
                    + weight * h(edge.target)
                )

                heapq.heappush(
                    frontier,
                    (
                        priority,
                        candidate,
                        edge.target,
                    ),
                )

    # Handle unreachable OD
    if not found:

        result = {
            "status": "no_route",
            "path": [],
            "road_ids": [],
            "directed_edge_ids": [],
            "cost": None,
            "eta_s": None,
            "distance_km": None,
            "goal_g_cost": None,
        }

    else:

        # Reconstruct exact selected directed-edge path
        path = [goal]
        chosen_edges = []
        current = goal
        visited = set()

        while current != start:

            if current in visited:
                raise RuntimeError(
                    "Cycle in reconstructed route"
                )

            visited.add(current)

            previous, edge = parent[current]

            chosen_edges.append(edge)
            path.append(previous)

            current = previous

        path.reverse()
        chosen_edges.reverse()

        distance_km = 0.0
        eta_s = 0.0
        actual_cost = 0.0

        # Recalculate metrics from the returned route
        for edge in chosen_edges:

            edge_cost = model.edge_cost(edge)

            if edge_cost is None:
                raise RuntimeError(
                    "Route contains a closed edge"
                )

            actual_cost += edge_cost

            distance_km += edge.distance_km

            eta_s += (
                edge.distance_km
                / model.edge_speed(edge)
                * 3600.0
            )

        result = {
            "status": "ok",
            "path": path,
            "road_ids": [
                edge.road_id
                for edge in chosen_edges
            ],
            "directed_edge_ids": [
                edge.directed_edge_id
                for edge in chosen_edges
            ],
            "cost": actual_cost,
            "eta_s": eta_s,
            "distance_km": distance_km,
            "goal_g_cost": best_g[goal],
        }

    result.update({
        "expansions": expansions,
        "unique_expansions": len(expanded_nodes),
        "reopen_count": reopen_count,
        "stale_pops": stale_pops,
        "heuristic_calls": heuristic_calls,
        "heuristic_fallbacks": fallback_count,
        "negative_clamps": negative_clamps,
        "heuristic_prepare_ms": heuristic_prep_ms,
        "runtime_ms": (
            time.perf_counter() - total_start
        ) * 1000.0,
    })

    return result


def write_pilot_csv(rows: Iterable[dict], output_path: str | Path) -> None:
    """Write pilot rows using a stable schema; D03 fields can be added later."""
    fields = ["case_id", "graph_sha", "event_hash", "algorithm", "weight",
              "repeat", "status", "runtime_ms", "expansions", "cost",
              "distance_km", "eta_s", "oracle_cost", "gap_pct", "error"]
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
