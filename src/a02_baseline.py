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
    # Stable identifier for one directed arc; compatible with D03 event IDs.
    edge_id: str = ""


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
            lat, lng = float(raw["lat"]), float(raw["lng"])
            if not (math.isfinite(lat) and math.isfinite(lng)):
                raise ValueError(f"Invalid coordinates for node {node_id}")
            if not (-90 <= lat <= 90 and -180 <= lng <= 180):
                raise ValueError(f"Coordinates out of range for node {node_id}")
            nodes[node_id] = {"id": node_id, "lat": lat, "lng": lng}

        if not nodes:
            raise ValueError("D02 graph contains no nodes")

        adjacency = {node_id: [] for node_id in nodes}
        for index, road in enumerate(data.get("roads", [])):
            source, target = str(road["from"]), str(road["to"])
            if source not in nodes or target not in nodes:
                raise ValueError(f"Road {road.get('id', index)} references an unknown node")
            distance = float(road["distance_km"])
            if not math.isfinite(distance) or distance < 0:
                raise ValueError(f"Road {road.get('id', index)} has invalid distance")
            road_id = str(road.get("id") or f"road_{index}")
            metadata = dict(road.get("metadata") or {})

            # Forward arc: from -> to. Keep the original road-record index
            # because D03 event IDs are based on this exact input ordering.
            forward_edge_id = f"{index}:{road_id}:f"
            adjacency[source].append(
                DirectedEdge(
                    source=source,
                    target=target,
                    road_id=road_id,
                    distance_km=distance,
                    metadata=metadata,
                    edge_id=forward_edge_id,
                )
            )

            # Reverse arc exists only when the source road is bidirectional.
            if road.get("bidirectional", True):
                reverse_edge_id = f"{index}:{road_id}:r"
                adjacency[target].append(
                    DirectedEdge(
                        source=target,
                        target=source,
                        road_id=road_id,
                        distance_km=distance,
                        metadata=metadata,
                        edge_id=reverse_edge_id,
                    )
                )

        if not any(adjacency.values()):
            raise ValueError("D02 graph contains no roads")
        return cls(nodes, adjacency)

    @property
    def directed_edge_count(self) -> int:
        return sum(len(edges) for edges in self.adjacency.values())


def haversine_km(a: dict, b: dict) -> float:
    """Great-circle distance between two latitude/longitude coordinates."""
    lat1, lon1 = math.radians(a["lat"]), math.radians(a["lng"])
    lat2, lon2 = math.radians(b["lat"]), math.radians(b["lng"])
    dlat, dlon = lat2 - lat1, lon2 - lon1
    value = (math.sin(dlat / 2) ** 2
             + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2)
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(min(1.0, value)))


@dataclass
class CostModel:
    """Cost model supporting legacy road IDs and D03 directed-edge IDs."""

    objective: str = "distance"
    normal_speed_kmh: float = DEFAULT_SPEED_KMH
    congested_speed_kmh: float = CONGESTED_SPEED_KMH
    # Legacy A02 event selectors: apply to every direction of a road.
    congested_road_ids: frozenset[str] = frozenset()
    closed_road_ids: frozenset[str] = frozenset()
    # D03 event selectors: apply only to the specified directed edge.
    congested_edge_ids: frozenset[str] = frozenset()
    closed_edge_ids: frozenset[str] = frozenset()

    def __post_init__(self):
        if self.objective not in {"distance", "time"}:
            raise ValueError("objective must be 'distance' or 'time'")
        for name, speed in (("normal_speed_kmh", self.normal_speed_kmh),
                            ("congested_speed_kmh", self.congested_speed_kmh)):
            if not math.isfinite(speed) or speed <= 0:
                raise ValueError(f"{name} must be finite and positive")

    def edge_cost(self, edge: DirectedEdge) -> float | None:
        if (edge.edge_id in self.closed_edge_ids
                or edge.road_id in self.closed_road_ids):
            return None
        if self.objective == "distance":
            return edge.distance_km
        return edge.distance_km / self.edge_speed(edge) * 3600.0

    def edge_speed(self, edge: DirectedEdge) -> float:
        is_congested = (
            edge.edge_id in self.congested_edge_ids
            or edge.road_id in self.congested_road_ids
        )
        return (self.congested_speed_kmh if is_congested
                else self.normal_speed_kmh)


def _heuristic_scale(graph: RoadGraph, model: CostModel) -> float:
    """Find a conservative per-km lower bound from the actual graph weights."""
    ratios = []
    for source, edges in graph.adjacency.items():
        for edge in edges:
            geo = haversine_km(graph.nodes[source], graph.nodes[edge.target])
            cost = model.edge_cost(edge)
            if cost is not None and geo > 0:
                ratios.append(cost / geo)
    return min(ratios) * (1.0 - 1e-12) if ratios else 0.0


def search(graph: RoadGraph, start: str, goal: str, model: CostModel,
           algorithm: str = "astar", weight: float = 1.0,
           heuristic_scale: float | None = None) -> dict:
    """Run Dijkstra, A*, or Weighted A* and return route plus comparable metrics.

    A runner may supply a graph-wide lower-bound scale computed once from the
    unmodified graph. Such a scale remains admissible after edge closures or
    congestion slowdowns, and avoids rescanning every graph edge per query.
    """
    start, goal = str(start), str(goal)
    if start not in graph.nodes:
        raise ValueError(f"Unknown start node: {start}")
    if goal not in graph.nodes:
        raise ValueError(f"Unknown goal node: {goal}")
    if algorithm not in {"dijkstra", "astar", "weighted_astar"}:
        raise ValueError("algorithm must be dijkstra, astar, or weighted_astar")
    if not math.isfinite(weight) or weight < 1:
        raise ValueError("weight must be finite and >= 1")
    if algorithm != "weighted_astar":
        weight = 1.0

    if heuristic_scale is not None:
        if not math.isfinite(heuristic_scale) or heuristic_scale < 0:
            raise ValueError("heuristic_scale must be finite and >= 0")
    scale = (
        (heuristic_scale if heuristic_scale is not None
         else _heuristic_scale(graph, model))
        if algorithm != "dijkstra" else 0.0
    )

    def h(node_id: str) -> float:
        if algorithm == "dijkstra":
            return 0.0
        return haversine_km(graph.nodes[node_id], graph.nodes[goal]) * scale

    started = time.perf_counter()
    frontier = [(weight * h(start), 0.0, start)]
    best_g = {start: 0.0}
    parent: dict[str, tuple[str, DirectedEdge]] = {}
    expansions = 0

    while frontier:
        _, current_g, current = heapq.heappop(frontier)
        if current_g > best_g.get(current, math.inf) + 1e-12:
            continue
        if current == goal:
            break
        expansions += 1
        for edge in graph.adjacency[current]:
            edge_cost = model.edge_cost(edge)
            if edge_cost is None:
                continue
            candidate = current_g + edge_cost
            if candidate + 1e-12 < best_g.get(edge.target, math.inf):
                best_g[edge.target] = candidate
                parent[edge.target] = (current, edge)
                priority = candidate + weight * h(edge.target)
                heapq.heappush(frontier, (priority, candidate, edge.target))

    runtime_ms = (time.perf_counter() - started) * 1000.0
    if goal not in best_g:
        return {"status": "no_route", "path": [], "road_ids": [],
                "edge_ids": [], "cost": None, "distance_km": None, "eta_s": None,
                "runtime_ms": runtime_ms, "expansions": expansions}

    path = [goal]
    chosen_edges = []
    current = goal
    while current != start:
        previous, edge = parent[current]
        chosen_edges.append(edge)
        path.append(previous)
        current = previous
    path.reverse()
    chosen_edges.reverse()

    distance_km = sum(edge.distance_km for edge in chosen_edges)
    eta_s = sum(edge.distance_km / model.edge_speed(edge) * 3600.0
                for edge in chosen_edges)
    return {"status": "ok", "path": path,
            "road_ids": [edge.road_id for edge in chosen_edges],
            "edge_ids": [edge.edge_id for edge in chosen_edges],
            "cost": best_g[goal], "distance_km": distance_km, "eta_s": eta_s,
            "runtime_ms": runtime_ms, "expansions": expansions}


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
