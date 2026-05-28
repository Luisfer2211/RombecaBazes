"""Neo4j repository with Cypher queries."""

from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID, uuid4

from neo4j.exceptions import ConstraintError

from app.db import get_session
from app.models import (
    ConnectionInput,
    ConnectionResponse,
    ConnectionRole,
    PieceCreate,
    PieceResponse,
    PieceSummary,
    PuzzleCreate,
    PuzzleResponse,
)


class RepositoryError(Exception):
    """Base repository error."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class NotFoundError(RepositoryError):
    def __init__(self, message: str):
        super().__init__(message, status_code=404)


class ConflictError(RepositoryError):
    def __init__(self, message: str):
        super().__init__(message, status_code=409)


def _piece_node_name(number: int) -> str:
    """Neo4j Browser uses `name` as the default node caption."""
    return str(number)


def _connection_props(connection: ConnectionInput, *, outgoing: bool) -> dict[str, Any]:
    if outgoing:
        return {
            "arrow_color": connection.arrow_color,
            "from_side": connection.from_side.value,
            "to_side": connection.resolved_to_side().value,
            "from_role": connection.from_role.value,
            "to_role": connection.resolved_to_role().value,
            "approx_x": connection.approx_x,
            "approx_y": connection.approx_y,
        }
    return {
        "arrow_color": connection.arrow_color,
        "from_side": connection.resolved_to_side().value,
        "to_side": connection.from_side.value,
        "from_role": connection.resolved_to_role().value,
        "to_role": connection.from_role.value,
        "approx_x": connection.approx_x,
        "approx_y": connection.approx_y,
    }


def _validate_neighbors_exist(
    puzzle_id: str, connections: list[ConnectionInput], self_number: int
) -> None:
    if not connections:
        return
    neighbor_numbers = [connection.neighbor_number for connection in connections]
    if self_number in neighbor_numbers:
        raise RepositoryError("A piece cannot connect to itself")

    with get_session() as session:
        result = session.run(
            """
            UNWIND $neighbor_numbers AS neighbor_number
            OPTIONAL MATCH (neighbor:Piece {puzzle_id: $puzzle_id, number: neighbor_number})
            RETURN neighbor_number, neighbor IS NOT NULL AS exists
            """,
            puzzle_id=puzzle_id,
            neighbor_numbers=neighbor_numbers,
        )
        missing = [record["neighbor_number"] for record in result if not record["exists"]]

    if missing:
        missing_str = ", ".join(str(number) for number in sorted(missing))
        raise RepositoryError(
            f"Neighbor piece(s) not registered yet: {missing_str}. "
            "Register neighbor pieces first or fix the piece numbers."
        )


def _validate_neighbor_colors(
    puzzle_id: str, piece_number: int, connections: list[ConnectionInput]
) -> None:
    """Ensure arrow colors are unique on neighbor pieces for the mirrored edges."""
    if not connections:
        return

    with get_session() as session:
        for connection in connections:
            result = session.run(
                """
                MATCH (neighbor:Piece {puzzle_id: $puzzle_id, number: $neighbor_number})
                OPTIONAL MATCH (neighbor)-[existing:CONNECTS_TO]->(other:Piece)
                WHERE existing.arrow_color = $arrow_color
                  AND other.number <> $piece_number
                RETURN count(existing) AS conflict_count
                """,
                puzzle_id=puzzle_id,
                neighbor_number=connection.neighbor_number,
                arrow_color=connection.arrow_color,
                piece_number=piece_number,
            )
            record = result.single()
            if record and record["conflict_count"] > 0:
                raise RepositoryError(
                    f"Neighbor piece {connection.neighbor_number} already uses "
                    f"arrow color '{connection.arrow_color}' on another connection"
                )


def _sync_connections_for_piece(
    tx: Any, puzzle_id: str, piece_number: int, connections: list[ConnectionInput]
) -> None:
    """Sync this piece's outgoing edges; mirror only on CREATE (never overwrite neighbor sides)."""
    keep_neighbors = [connection.neighbor_number for connection in connections]
    tx.run(
        """
        MATCH (piece:Piece {puzzle_id: $puzzle_id, number: $piece_number})
              -[outgoing:CONNECTS_TO]->(neighbor:Piece)
        WHERE NOT neighbor.number IN $keep_neighbors
        OPTIONAL MATCH (neighbor)-[incoming:CONNECTS_TO]->(piece)
        DELETE outgoing, incoming
        """,
        puzzle_id=puzzle_id,
        piece_number=piece_number,
        keep_neighbors=keep_neighbors,
    )

    for connection in connections:
        outgoing_props = _connection_props(connection, outgoing=True)
        default_incoming = _connection_props(connection, outgoing=False)
        tx.run(
            """
            MATCH (source:Piece {puzzle_id: $puzzle_id, number: $piece_number})
            MATCH (target:Piece {puzzle_id: $puzzle_id, number: $neighbor_number})
            MERGE (source)-[outgoing:CONNECTS_TO]->(target)
            SET outgoing = $outgoing_props
            """,
            puzzle_id=puzzle_id,
            piece_number=piece_number,
            neighbor_number=connection.neighbor_number,
            outgoing_props=outgoing_props,
        )
        tx.run(
            """
            MATCH (source:Piece {puzzle_id: $puzzle_id, number: $piece_number})
            MATCH (neighbor:Piece {puzzle_id: $puzzle_id, number: $neighbor_number})
            MERGE (neighbor)-[incoming:CONNECTS_TO]->(source)
            ON CREATE SET incoming = $default_incoming
            SET incoming.arrow_color = $arrow_color
            """,
            puzzle_id=puzzle_id,
            piece_number=piece_number,
            neighbor_number=connection.neighbor_number,
            default_incoming=default_incoming,
            arrow_color=connection.arrow_color,
        )


def _delete_piece_connections(tx: Any, puzzle_id: str, piece_number: int) -> None:
    tx.run(
        """
        MATCH (piece:Piece {puzzle_id: $puzzle_id, number: $piece_number})
        OPTIONAL MATCH (piece)-[rel:CONNECTS_TO]-()
        DELETE rel
        """,
        puzzle_id=puzzle_id,
        piece_number=piece_number,
    )


def create_puzzle(data: PuzzleCreate) -> UUID:
    puzzle_id = uuid4()
    created_at = datetime.now(timezone.utc).isoformat()
    with get_session() as session:
        session.run(
            """
            CREATE (puzzle:Puzzle {
                id: $id,
                name: $name,
                brand: $brand,
                theme: $theme,
                material: $material,
                total_pieces: $total_pieces,
                has_board: $has_board,
                notes: $notes,
                created_at: $created_at
            })
            """,
            id=str(puzzle_id),
            name=data.name,
            brand=data.brand,
            theme=data.theme,
            material=data.material,
            total_pieces=data.total_pieces,
            has_board=data.has_board,
            notes=data.notes,
            created_at=created_at,
        )
    return puzzle_id


def get_puzzle(puzzle_id: UUID) -> PuzzleResponse:
    with get_session() as session:
        result = session.run(
            """
            MATCH (puzzle:Puzzle {id: $puzzle_id})
            OPTIONAL MATCH (piece:Piece {puzzle_id: $puzzle_id})
            RETURN puzzle,
                   count(piece) AS registered_count,
                   sum(CASE WHEN piece.missing THEN 1 ELSE 0 END) AS missing_count
            """,
            puzzle_id=str(puzzle_id),
        )
        record = result.single()
        if record is None or record["puzzle"] is None:
            raise NotFoundError("Puzzle not found")

        puzzle = record["puzzle"]
        return PuzzleResponse(
            id=UUID(puzzle["id"]),
            name=puzzle["name"],
            brand=puzzle.get("brand"),
            theme=puzzle.get("theme"),
            material=puzzle.get("material"),
            total_pieces=puzzle["total_pieces"],
            has_board=puzzle.get("has_board", False),
            notes=puzzle.get("notes"),
            created_at=puzzle["created_at"],
            registered_count=record["registered_count"],
            missing_count=record["missing_count"] or 0,
        )


def list_pieces(puzzle_id: UUID) -> list[PieceSummary]:
    with get_session() as session:
        result = session.run(
            """
            MATCH (piece:Piece {puzzle_id: $puzzle_id})
            OPTIONAL MATCH (piece)-[rel:CONNECTS_TO]->(:Piece)
            WITH piece, count(rel) AS connection_count
            RETURN piece, connection_count
            ORDER BY piece.number
            """,
            puzzle_id=str(puzzle_id),
        )
        summaries: list[PieceSummary] = []
        for record in result:
            piece = record["piece"]
            border_sides = piece.get("border_sides") or []
            summaries.append(
                PieceSummary(
                    number=piece["number"],
                    principal_color=piece["principal_color"],
                    is_border=piece.get("is_border", False),
                    border_sides=border_sides,
                    connection_count=record["connection_count"],
                    missing=piece.get("missing", False),
                )
            )
        return summaries


def get_piece(puzzle_id: UUID, number: int) -> PieceResponse:
    with get_session() as session:
        piece_result = session.run(
            """
            MATCH (piece:Piece {puzzle_id: $puzzle_id, number: $number})
            RETURN piece
            """,
            puzzle_id=str(puzzle_id),
            number=number,
        )
        piece_record = piece_result.single()
        if piece_record is None:
            raise NotFoundError(f"Piece {number} not found")

        piece = piece_record["piece"]
        connections_result = session.run(
            """
            MATCH (piece:Piece {puzzle_id: $puzzle_id, number: $number})
                  -[rel:CONNECTS_TO]->(neighbor:Piece)
            RETURN neighbor.number AS neighbor_number,
                   rel.arrow_color AS arrow_color,
                   rel.from_side AS from_side,
                   rel.to_side AS to_side,
                   rel.from_role AS from_role,
                   rel.to_role AS to_role,
                   rel.approx_x AS approx_x,
                   rel.approx_y AS approx_y
            ORDER BY neighbor.number
            """,
            puzzle_id=str(puzzle_id),
            number=number,
        )
        connections = [
            ConnectionResponse(
                neighbor_number=record["neighbor_number"],
                arrow_color=record["arrow_color"],
                from_side=record["from_side"],
                to_side=record["to_side"],
                from_role=record["from_role"],
                to_role=record["to_role"],
                approx_x=record["approx_x"],
                approx_y=record["approx_y"],
            )
            for record in connections_result
        ]

        return PieceResponse(
            number=piece["number"],
            is_border=piece.get("is_border", False),
            border_sides=piece.get("border_sides") or [],
            principal_color=piece["principal_color"],
            shape_notes=piece.get("shape_notes"),
            missing=piece.get("missing", False),
            x=piece.get("x"),
            y=piece.get("y"),
            connections=connections,
        )


def create_piece(puzzle_id: UUID, data: PieceCreate) -> PieceResponse:
    puzzle_id_str = str(puzzle_id)
    _validate_neighbors_exist(puzzle_id_str, data.connections, data.number)

    with get_session() as session:
        puzzle_exists = session.run(
            "MATCH (puzzle:Puzzle {id: $puzzle_id}) RETURN puzzle LIMIT 1",
            puzzle_id=puzzle_id_str,
        ).single()
        if puzzle_exists is None:
            raise NotFoundError("Puzzle not found")

        existing = session.run(
            """
            MATCH (piece:Piece {puzzle_id: $puzzle_id, number: $number})
            RETURN piece LIMIT 1
            """,
            puzzle_id=puzzle_id_str,
            number=data.number,
        ).single()
        if existing is not None:
            raise ConflictError(f"Piece {data.number} already exists")

    _validate_neighbor_colors(puzzle_id_str, data.number, data.connections)

    border_sides = [side.value for side in data.border_sides]
    try:
        with get_session() as session:
            session.execute_write(
                _create_piece_transaction,
                puzzle_id_str,
                data,
                border_sides,
            )
    except ConstraintError as exc:
        raise ConflictError(f"Piece {data.number} already exists") from exc

    return get_piece(puzzle_id, data.number)


def _create_piece_transaction(
    tx: Any, puzzle_id: str, data: PieceCreate, border_sides: list[str]
) -> None:
    tx.run(
        """
        MATCH (puzzle:Puzzle {id: $puzzle_id})
        CREATE (piece:Piece {
            puzzle_id: $puzzle_id,
            number: $number,
            name: $display_name,
            is_border: $is_border,
            border_sides: $border_sides,
            principal_color: $principal_color,
            shape_notes: $shape_notes,
            missing: $missing,
            x: $x,
            y: $y
        })
        CREATE (piece)-[:BELONGS_TO]->(puzzle)
        """,
        puzzle_id=puzzle_id,
        number=data.number,
        display_name=_piece_node_name(data.number),
        is_border=data.is_border,
        border_sides=border_sides,
        principal_color=data.principal_color,
        shape_notes=data.shape_notes,
        missing=data.missing,
        x=data.x,
        y=data.y,
    )
    _sync_connections_for_piece(tx, puzzle_id, data.number, data.connections)


def update_piece(puzzle_id: UUID, number: int, data: PieceCreate) -> PieceResponse:
    if number != data.number:
        raise RepositoryError("Piece number in URL must match body number")

    puzzle_id_str = str(puzzle_id)
    get_piece(puzzle_id, number)
    _validate_neighbors_exist(puzzle_id_str, data.connections, data.number)
    _validate_neighbor_colors(puzzle_id_str, data.number, data.connections)

    border_sides = [side.value for side in data.border_sides]
    with get_session() as session:
        session.execute_write(
            _update_piece_transaction,
            puzzle_id_str,
            number,
            data,
            border_sides,
        )

    return get_piece(puzzle_id, number)


def _update_piece_transaction(
    tx: Any,
    puzzle_id: str,
    number: int,
    data: PieceCreate,
    border_sides: list[str],
) -> None:
    tx.run(
        """
        MATCH (piece:Piece {puzzle_id: $puzzle_id, number: $number})
        SET piece.name = $display_name,
            piece.is_border = $is_border,
            piece.border_sides = $border_sides,
            piece.principal_color = $principal_color,
            piece.shape_notes = $shape_notes,
            piece.missing = $missing,
            piece.x = $x,
            piece.y = $y
        """,
        puzzle_id=puzzle_id,
        number=number,
        display_name=_piece_node_name(number),
        is_border=data.is_border,
        border_sides=border_sides,
        principal_color=data.principal_color,
        shape_notes=data.shape_notes,
        missing=data.missing,
        x=data.x,
        y=data.y,
    )
    _sync_connections_for_piece(tx, puzzle_id, number, data.connections)


def delete_piece(puzzle_id: UUID, number: int) -> None:
    get_piece(puzzle_id, number)
    with get_session() as session:
        session.run(
            """
            MATCH (piece:Piece {puzzle_id: $puzzle_id, number: $number})
            DETACH DELETE piece
            """,
            puzzle_id=str(puzzle_id),
            number=number,
        )


def set_piece_missing(puzzle_id: UUID, number: int, missing: bool) -> PieceResponse:
    with get_session() as session:
        result = session.run(
            """
            MATCH (piece:Piece {puzzle_id: $puzzle_id, number: $number})
            SET piece.missing = $missing
            RETURN piece
            """,
            puzzle_id=str(puzzle_id),
            number=number,
            missing=missing,
        )
        if result.single() is None:
            raise NotFoundError(f"Piece {number} not found")
    return get_piece(puzzle_id, number)


def puzzle_exists(puzzle_id: UUID) -> bool:
    with get_session() as session:
        result = session.run(
            "MATCH (puzzle:Puzzle {id: $puzzle_id}) RETURN puzzle LIMIT 1",
            puzzle_id=str(puzzle_id),
        )
        return result.single() is not None
