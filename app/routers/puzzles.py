"""Puzzle API routes."""

from uuid import UUID

from fastapi import APIRouter, HTTPException

from app import repository
from app.models import PuzzleCreate, PuzzleCreated, PuzzleResponse
from app.repository import NotFoundError, RepositoryError

router = APIRouter(prefix="/api/puzzles", tags=["puzzles"])


@router.post("", response_model=PuzzleCreated, status_code=201)
def create_puzzle(payload: PuzzleCreate) -> PuzzleCreated:
    puzzle_id = repository.create_puzzle(payload)
    return PuzzleCreated(id=puzzle_id)


@router.get("/{puzzle_id}", response_model=PuzzleResponse)
def get_puzzle(puzzle_id: UUID) -> PuzzleResponse:
    try:
        return repository.get_puzzle(puzzle_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.message) from exc
