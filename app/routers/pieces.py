"""Piece API routes."""

from uuid import UUID

from fastapi import APIRouter, HTTPException
from app import repository
from app.models import MissingToggle, PieceCreate, PieceResponse, PieceSummary, PieceUpdate
from app.repository import ConflictError, NotFoundError, RepositoryError

router = APIRouter(prefix="/api/puzzles/{puzzle_id}/pieces", tags=["pieces"])


def _handle_repository_error(exc: RepositoryError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=exc.message)


@router.get("", response_model=list[PieceSummary])
def list_pieces(puzzle_id: UUID) -> list[PieceSummary]:
    if not repository.puzzle_exists(puzzle_id):
        raise HTTPException(status_code=404, detail="Puzzle not found")
    return repository.list_pieces(puzzle_id)


@router.get("/{number}", response_model=PieceResponse)
def get_piece(puzzle_id: UUID, number: int) -> PieceResponse:
    try:
        return repository.get_piece(puzzle_id, number)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.message) from exc


@router.post("", response_model=PieceResponse, status_code=201)
def create_piece(puzzle_id: UUID, payload: PieceCreate) -> PieceResponse:
    try:
        return repository.create_piece(puzzle_id, payload)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.message) from exc
    except ConflictError as exc:
        raise HTTPException(status_code=409, detail=exc.message) from exc
    except RepositoryError as exc:
        raise _handle_repository_error(exc) from exc


@router.put("/{number}", response_model=PieceResponse)
def update_piece(puzzle_id: UUID, number: int, payload: PieceUpdate) -> PieceResponse:
    try:
        return repository.update_piece(puzzle_id, number, payload)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.message) from exc
    except RepositoryError as exc:
        raise _handle_repository_error(exc) from exc


@router.delete("/{number}", status_code=204)
def delete_piece(puzzle_id: UUID, number: int) -> None:
    try:
        repository.delete_piece(puzzle_id, number)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.message) from exc


@router.patch("/{number}/missing", response_model=PieceResponse)
def toggle_missing(puzzle_id: UUID, number: int, payload: MissingToggle) -> PieceResponse:
    try:
        return repository.set_piece_missing(puzzle_id, number, payload.missing)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.message) from exc
