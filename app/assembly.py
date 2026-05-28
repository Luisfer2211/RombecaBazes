"""BFS assembly planning and human-readable instruction generation."""

from collections import deque
from dataclasses import dataclass, field
from typing import Optional
from uuid import UUID

from app.db import get_session
from app.models import CompassSide, ConnectionRole, OPPOSITE_SIDE
from app.repository import NotFoundError, get_puzzle, puzzle_exists

# Compass directions as (dx, dy); north is up (positive y).
_COMPASS_VECTORS: dict[str, tuple[int, int]] = {
    "N": (0, 1),
    "NE": (1, 1),
    "E": (1, 0),
    "SE": (1, -1),
    "S": (0, -1),
    "SW": (-1, -1),
    "W": (-1, 0),
    "NW": (-1, 1),
}

# Human-readable sides for teacher instructions (plain language + cardinal in parentheses).
SIDE_LABELS_ES: dict[str, str] = {
    "N": "arriba (norte)",
    "NE": "arriba derecha (noreste)",
    "E": "derecha (este)",
    "SE": "abajo derecha (sureste)",
    "S": "abajo (sur)",
    "SW": "abajo izquierda (suroeste)",
    "W": "izquierda (oeste)",
    "NW": "arriba izquierda (noroeste)",
}

BORDER_SIDE_LABELS_ES: dict[str, str] = {
    "N": "norte",
    "S": "sur",
    "E": "este",
    "W": "oeste",
}


def _side_label_es(side: str) -> str:
    return SIDE_LABELS_ES.get(side, side)


def _on_side_of_piece(piece_number: int, side: str) -> str:
    return f"en el lado {_side_label_es(side)} de la pieza {piece_number}"


@dataclass
class GraphEdge:
    neighbor_number: int
    arrow_color: str
    from_side: str
    to_side: str
    from_role: str
    to_role: str


@dataclass
class GraphNode:
    number: int
    principal_color: str
    is_border: bool
    border_sides: list[str]
    missing: bool
    connections: list[GraphEdge] = field(default_factory=list)


@dataclass
class AssemblyStepData:
    step_index: int
    action: str
    piece_number: int
    anchor_piece_number: Optional[int] = None
    instruction: str = ""
    arrow_color: Optional[str] = None
    piece_color: Optional[str] = None
    gap_missing_piece: Optional[int] = None
    relative_direction: Optional[str] = None


class AssemblyError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def load_puzzle_graph(puzzle_id: UUID) -> dict[int, GraphNode]:
    puzzle_id_str = str(puzzle_id)
    with get_session() as session:
        result = session.run(
            """
            MATCH (piece:Piece {puzzle_id: $puzzle_id})
            OPTIONAL MATCH (piece)-[rel:CONNECTS_TO]->(neighbor:Piece {puzzle_id: $puzzle_id})
            RETURN piece.number AS number,
                   piece.principal_color AS principal_color,
                   piece.is_border AS is_border,
                   piece.border_sides AS border_sides,
                   piece.missing AS missing,
                   collect(
                     CASE WHEN neighbor IS NULL THEN NULL ELSE {
                       neighbor_number: neighbor.number,
                       arrow_color: rel.arrow_color,
                       from_side: rel.from_side,
                       to_side: rel.to_side,
                       from_role: rel.from_role,
                       to_role: rel.to_role
                     } END
                   ) AS raw_connections
            ORDER BY number
            """,
            puzzle_id=puzzle_id_str,
        )
        graph: dict[int, GraphNode] = {}
        for record in result:
            connections: list[GraphEdge] = []
            for item in record["raw_connections"] or []:
                if item is None:
                    continue
                connections.append(
                    GraphEdge(
                        neighbor_number=item["neighbor_number"],
                        arrow_color=item["arrow_color"],
                        from_side=item["from_side"],
                        to_side=item["to_side"],
                        from_role=item["from_role"],
                        to_role=item["to_role"],
                    )
                )
            graph[record["number"]] = GraphNode(
                number=record["number"],
                principal_color=record["principal_color"],
                is_border=bool(record["is_border"]),
                border_sides=record["border_sides"] or [],
                missing=bool(record["missing"]),
                connections=connections,
            )
    return graph


def find_connected_components(
    graph: dict[int, GraphNode], *, exclude_missing: bool = True
) -> list[list[int]]:
    visited: set[int] = set()
    components: list[list[int]] = []

    for start in sorted(graph.keys()):
        if start in visited:
            continue
        if exclude_missing and graph[start].missing:
            continue

        component: list[int] = []
        queue: deque[int] = deque([start])
        visited.add(start)

        while queue:
            current = queue.popleft()
            node = graph[current]
            if exclude_missing and node.missing:
                continue
            component.append(current)
            for edge in node.connections:
                neighbor = edge.neighbor_number
                if neighbor in visited:
                    continue
                if neighbor not in graph:
                    continue
                if exclude_missing and graph[neighbor].missing:
                    continue
                visited.add(neighbor)
                queue.append(neighbor)

        if component:
            components.append(sorted(component))

    missing_isolated = [
        number
        for number, node in graph.items()
        if node.missing and number not in visited
    ]
    if missing_isolated:
        components.append(sorted(missing_isolated))

    return components


def _border_description(node: GraphNode) -> str:
    if not node.is_border or not node.border_sides:
        return ""
    sides = ", ".join(BORDER_SIDE_LABELS_ES.get(side, side) for side in node.border_sides)
    return f" Es pieza de borde (lado {sides} del rompecabezas)."


def _role_phrase(from_role: str, to_role: str, piece_a: int, piece_b: int) -> str:
    if from_role == ConnectionRole.TAIL.value and to_role == ConnectionRole.HOLE.value:
        return (
            f"Inserta la cola de la pieza {piece_a} en el hueco de la pieza {piece_b}."
        )
    if from_role == ConnectionRole.HOLE.value and to_role == ConnectionRole.TAIL.value:
        return (
            f"Encaja el hueco de la pieza {piece_a} sobre la cola de la pieza {piece_b}."
        )
    return (
        f"Une la conexión irregular entre la pieza {piece_a} y la pieza {piece_b}."
    )


def _place_start_instruction(node: GraphNode, has_board: bool) -> str:
    lines = [
        f"Coloca la pieza {node.number} ({node.principal_color}) en la mesa.",
        "Gírala para que la flecha NEGRA apunte al NORTE (hacia la parte de arriba del rompecabezas armado).",
        "Si hace falta, usa la brújula de la base: el norte es el borde superior de la imagen terminada.",
    ]
    lines[0] = lines[0] + _border_description(node)
    if has_board:
        lines.append(
            "Este rompecabezas usa tablero: arma fuera del tablero por ahora; "
            "al final colocarás el conjunto completo sobre el tablero."
        )
    return " ".join(lines)


def _attach_instruction(
    new_piece: GraphNode,
    anchor_piece: GraphNode,
    edge_from_new: GraphEdge,
) -> str:
    color = edge_from_new.arrow_color
    lines = [
        f"Toma la pieza {new_piece.number} ({new_piece.principal_color}).",
        "Orienta su flecha NEGRA al NORTE (igual que las piezas que ya están en la mesa).",
        (
            f"Busca la flecha {color} "
            f"{_on_side_of_piece(new_piece.number, edge_from_new.from_side)}."
        ),
        (
            f"Emparéjala con la flecha {color} "
            f"{_on_side_of_piece(anchor_piece.number, edge_from_new.to_side)} "
            f"(pieza {anchor_piece.number}, ya en la mesa)."
        ),
        _role_phrase(
            edge_from_new.from_role,
            edge_from_new.to_role,
            new_piece.number,
            anchor_piece.number,
        ),
    ]
    if new_piece.is_border:
        lines.append(_border_description(new_piece).strip())
    return " ".join(line for line in lines if line)


def _find_edge_between(
    graph: dict[int, GraphNode], piece_a: int, piece_b: int
) -> Optional[GraphEdge]:
    for edge in graph[piece_a].connections:
        if edge.neighbor_number == piece_b:
            return edge
    return None


def _direction_from_to(
    graph: dict[int, GraphNode], source: int, target: int
) -> Optional[str]:
    """Compass direction from source toward target (where target sits relative to source)."""
    forward = _find_edge_between(graph, source, target)
    if forward is not None:
        return forward.from_side
    backward = _find_edge_between(graph, target, source)
    if backward is not None:
        return OPPOSITE_SIDE[CompassSide(backward.from_side)].value
    return None


def _compose_directions(first: str, second: str) -> str:
    x_total = _COMPASS_VECTORS[first][0] + _COMPASS_VECTORS[second][0]
    y_total = _COMPASS_VECTORS[first][1] + _COMPASS_VECTORS[second][1]
    if x_total == 0 and y_total == 0:
        return first
    if y_total == 0:
        return "E" if x_total > 0 else "W"
    if x_total == 0:
        return "N" if y_total > 0 else "S"
    sx = 1 if x_total > 0 else -1
    sy = 1 if y_total > 0 else -1
    for side, (dx, dy) in _COMPASS_VECTORS.items():
        if dx == sx and dy == sy:
            return side
    return first


def _relative_direction_along_path(
    graph: dict[int, GraphNode], path: list[int]
) -> Optional[str]:
    if len(path) < 2:
        return None
    direction: Optional[str] = None
    for index in range(len(path) - 1):
        step_dir = _direction_from_to(graph, path[index], path[index + 1])
        if step_dir is None:
            return None
        direction = step_dir if direction is None else _compose_directions(direction, step_dir)
    return direction


def _path_through_missing(
    graph: dict[int, GraphNode],
    placed: set[int],
    target: int,
    missing_numbers: set[int],
) -> Optional[list[int]]:
    """Shortest path from any placed piece to target, traversing only placed + missing nodes."""
    if target in placed:
        return [target]

    parent: dict[int, Optional[int]] = {}
    queue: deque[int] = deque()
    for piece in sorted(placed):
        parent[piece] = None
        queue.append(piece)

    while queue:
        current = queue.popleft()
        if current == target:
            break
        for edge in graph[current].connections:
            neighbor = edge.neighbor_number
            if neighbor not in graph or neighbor in parent:
                continue
            if neighbor in placed or neighbor in missing_numbers or neighbor == target:
                parent[neighbor] = current
                queue.append(neighbor)
    else:
        return None

    if target not in parent:
        return None

    path: list[int] = []
    node: Optional[int] = target
    while node is not None:
        path.append(node)
        node = parent[node]
    path.reverse()
    return path


def _place_with_gap_instruction(
    target: GraphNode,
    anchor_number: int,
    direction: str,
    missing_bridge: int,
) -> str:
    position = _side_label_es(direction)
    lines = [
        f"Toma la pieza {target.number} ({target.principal_color}).",
        "Orienta su flecha NEGRA al NORTE (igual que las piezas que ya están en la mesa).",
        (
            f"Colócala hacia {position} de la pieza {anchor_number} (ya en la mesa), "
            f"dejando el hueco de una pieza donde normalmente conectaría la pieza {missing_bridge}."
        ),
        (
            f"La pieza {missing_bridge} está faltante: conserva ese espacio como si la pieza estuviera ahí."
        ),
    ]
    if target.is_border:
        lines.append(_border_description(target).strip())
    return " ".join(line for line in lines if line)


def _find_gap_placement_targets(
    graph: dict[int, GraphNode],
    placed: set[int],
    visited: set[int],
    missing_numbers: set[int],
    start_component: list[int],
) -> list[tuple[int, list[int], int, str]]:
    """Return (target, path, bridge_missing, direction) for pieces reachable only via missing."""
    component_set = set(start_component)
    results: list[tuple[int, list[int], int, str]] = []

    for target in sorted(component_set):
        if target in visited or target in missing_numbers:
            continue
        path = _path_through_missing(graph, placed, target, missing_numbers)
        if not path or len(path) < 3:
            continue
        interior_missing = [
            number for number in path[1:-1] if number in missing_numbers
        ]
        if not interior_missing:
            continue
        bridge = interior_missing[0]
        anchor = path[0]
        if anchor not in placed:
            continue
        direction = _relative_direction_along_path(graph, path)
        if direction is None:
            continue
        results.append((target, path, bridge, direction))

    results.sort(key=lambda item: (len(item[1]), item[0]))
    return results


def build_assembly_plan(
    puzzle_id: UUID,
    start_piece: int,
    *,
    placed_pieces: Optional[list[int]] = None,
    additional_missing: Optional[list[int]] = None,
) -> dict:
    if not puzzle_exists(puzzle_id):
        raise NotFoundError("Puzzle not found")

    puzzle = get_puzzle(puzzle_id)
    graph = load_puzzle_graph(puzzle_id)

    if not graph:
        raise AssemblyError("No pieces registered for this puzzle")

    if start_piece not in graph:
        raise AssemblyError(f"Piece {start_piece} is not registered")

    missing_numbers = {
        number for number, node in graph.items() if node.missing
    }
    if additional_missing:
        missing_numbers |= set(additional_missing)

    if start_piece in missing_numbers:
        raise AssemblyError(
            f"Piece {start_piece} is marked missing and cannot be the starting piece"
        )

    all_components = find_connected_components(graph, exclude_missing=True)
    active_components = [c for c in all_components if not all(graph[n].missing for n in c)]

    start_component: Optional[list[int]] = None
    for component in active_components:
        if start_piece in component:
            start_component = component
            break

    if start_component is None:
        raise AssemblyError(
            f"Piece {start_piece} is not in any playable fragment "
            "(it may be missing or disconnected)."
        )

    if placed_pieces is None or len(placed_pieces) == 0:
        placed: set[int] = {start_piece}
        explicit_placed = False
    else:
        placed = set(placed_pieces)
        explicit_placed = True
        if start_piece not in placed:
            placed.add(start_piece)

    for number in placed:
        if number not in graph:
            raise AssemblyError(f"Placed piece {number} is not registered")
        if number in missing_numbers:
            raise AssemblyError(f"Placed piece {number} is marked missing")

    steps: list[AssemblyStepData] = []
    step_index = 0

    show_place_start = placed == {start_piece} and not explicit_placed
    if show_place_start:
        steps.append(
            AssemblyStepData(
                step_index=0,
                action="place_start",
                piece_number=start_piece,
                anchor_piece_number=None,
                instruction=_place_start_instruction(graph[start_piece], puzzle.has_board),
                piece_color=graph[start_piece].principal_color,
            )
        )
        step_index = 1

    queue: deque[int] = deque(sorted(placed))
    visited: set[int] = set(placed)

    while queue:
        current = queue.popleft()
        current_node = graph[current]
        for edge in sorted(current_node.connections, key=lambda item: item.neighbor_number):
            neighbor = edge.neighbor_number
            if neighbor in visited or neighbor in missing_numbers:
                continue
            if neighbor not in graph:
                continue

            neighbor_node = graph[neighbor]
            edge_from_neighbor = _find_edge_between(graph, neighbor, current)
            if edge_from_neighbor is None:
                continue

            steps.append(
                AssemblyStepData(
                    step_index=step_index,
                    action="attach",
                    piece_number=neighbor,
                    anchor_piece_number=current,
                    instruction=_attach_instruction(neighbor_node, current_node, edge_from_neighbor),
                    arrow_color=edge_from_neighbor.arrow_color,
                    piece_color=neighbor_node.principal_color,
                )
            )
            visited.add(neighbor)
            queue.append(neighbor)
            step_index += 1

    gap_targets = _find_gap_placement_targets(
        graph, placed, visited, missing_numbers, start_component
    )
    relative_placement_pieces: list[int] = []
    for target_number, path, bridge, direction in gap_targets:
        if target_number in visited:
            continue
        target_node = graph[target_number]
        anchor_number = path[0]
        steps.append(
            AssemblyStepData(
                step_index=step_index,
                action="place_with_gap",
                piece_number=target_number,
                anchor_piece_number=anchor_number,
                instruction=_place_with_gap_instruction(
                    target_node, anchor_number, direction, bridge
                ),
                piece_color=target_node.principal_color,
                gap_missing_piece=bridge,
                relative_direction=direction,
            )
        )
        visited.add(target_number)
        relative_placement_pieces.append(target_number)
        step_index += 1

    unreachable = sorted(
        number
        for number in start_component
        if number not in visited and number not in missing_numbers
    )
    unreachable_missing = sorted(
        number for number in start_component if number in missing_numbers
    )

    other_components = [
        {
            "piece_numbers": component,
            "contains_start": start_piece in component,
            "size": len(component),
        }
        for component in active_components
    ]

    if puzzle.has_board and visited and not unreachable:
        steps.append(
            AssemblyStepData(
                step_index=len(steps),
                action="finish_board",
                piece_number=start_piece,
                anchor_piece_number=None,
                instruction=(
                    "El fragmento está completo. Levanta con cuidado el rompecabezas armado "
                    "y colócalo sobre el tablero."
                ),
            )
        )

    return {
        "puzzle_id": puzzle_id,
        "puzzle_name": puzzle.name,
        "has_board": puzzle.has_board,
        "start_piece": start_piece,
        "placed_pieces": sorted(placed),
        "missing_pieces": sorted(missing_numbers),
        "assembled_count": len(visited),
        "fragment_total": len(start_component),
        "unreachable_in_fragment": unreachable,
        "relative_placement_pieces": relative_placement_pieces,
        "missing_in_fragment": unreachable_missing,
        "fragment_complete": len(unreachable) == 0,
        "multi_fragment": len(active_components) > 1,
        "components": other_components,
        "steps": [
            {
                "step_index": step.step_index,
                "action": step.action,
                "piece_number": step.piece_number,
                "anchor_piece_number": step.anchor_piece_number,
                "instruction": step.instruction,
                "arrow_color": step.arrow_color,
                "piece_color": step.piece_color,
                "gap_missing_piece": step.gap_missing_piece,
                "relative_direction": step.relative_direction,
            }
            for step in steps
        ],
        "total_steps": len(steps),
    }


def get_fragment_summary(puzzle_id: UUID) -> dict:
    if not puzzle_exists(puzzle_id):
        raise NotFoundError("Puzzle not found")

    puzzle = get_puzzle(puzzle_id)
    graph = load_puzzle_graph(puzzle_id)
    components = find_connected_components(graph, exclude_missing=True)

    playable = [c for c in components if any(not graph[n].missing for n in c)]

    return {
        "puzzle_id": puzzle_id,
        "puzzle_name": puzzle.name,
        "registered_count": len(graph),
        "missing_count": sum(1 for node in graph.values() if node.missing),
        "fragment_count": len(playable),
        "multi_fragment": len(playable) > 1,
        "fragments": [
            {
                "fragment_id": index + 1,
                "piece_numbers": component,
                "size": len(component),
                "missing_inside": sorted(
                    number for number in component if graph[number].missing
                ),
            }
            for index, component in enumerate(playable)
        ],
    }
