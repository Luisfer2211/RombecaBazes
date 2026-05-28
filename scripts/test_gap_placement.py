"""Unit tests for gap placement logic (no Neo4j required)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.assembly import (
    GraphEdge,
    GraphNode,
    _compose_directions,
    _find_gap_placement_targets,
    _relative_direction_along_path,
)


def _build_chain_graph() -> dict[int, GraphNode]:
    """Pieces 5 — 9 — 10 in a line; 9 will be marked missing in tests."""
    return {
        5: GraphNode(
            number=5,
            principal_color="blue",
            is_border=False,
            border_sides=[],
            missing=False,
            connections=[
                GraphEdge(9, "red", "E", "W", "tail", "hole"),
            ],
        ),
        9: GraphNode(
            number=9,
            principal_color="gray",
            is_border=False,
            border_sides=[],
            missing=True,
            connections=[
                GraphEdge(5, "red", "W", "E", "hole", "tail"),
                GraphEdge(10, "blue", "W", "E", "tail", "hole"),
            ],
        ),
        10: GraphNode(
            number=10,
            principal_color="green",
            is_border=True,
            border_sides=["E"],
            missing=False,
            connections=[
                GraphEdge(9, "blue", "E", "W", "hole", "tail"),
            ],
        ),
    }


def test_compose_directions() -> None:
    assert _compose_directions("E", "E") == "E"
    assert _compose_directions("E", "W") in ("E", "W", "N", "S", "NE", "NW", "SE", "SW")


def test_relative_direction_chain() -> None:
    graph = _build_chain_graph()
    path = [5, 9, 10]
    direction = _relative_direction_along_path(graph, path)
    assert direction == "E", f"expected E, got {direction}"


def test_gap_target_detection() -> None:
    graph = _build_chain_graph()
    placed = {5}
    visited = {5}
    missing = {9}
    component = [5, 9, 10]
    targets = _find_gap_placement_targets(graph, placed, visited, missing, component)
    assert len(targets) == 1
    target, path, bridge, direction = targets[0]
    assert target == 10
    assert bridge == 9
    assert direction == "E"
    assert path == [5, 9, 10]


def main() -> None:
    test_compose_directions()
    test_relative_direction_chain()
    test_gap_target_detection()
    print("Gap placement unit tests passed.")


if __name__ == "__main__":
    main()
