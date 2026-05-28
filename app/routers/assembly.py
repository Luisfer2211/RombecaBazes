"""Assembly planning API routes."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Query

from app.assembly import AssemblyError, build_assembly_plan, get_fragment_summary
from app.models import AssemblyPlanRequest, AssemblyPlanResponse, FragmentSummaryResponse
from app.repository import NotFoundError

router = APIRouter(prefix="/api/puzzles/{puzzle_id}", tags=["assembly"])


@router.get("/fragments", response_model=FragmentSummaryResponse)
def list_fragments(puzzle_id: UUID) -> FragmentSummaryResponse:
    try:
        summary = get_fragment_summary(puzzle_id)
        return FragmentSummaryResponse(**summary)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.message) from exc


@router.post("/assembly/plan", response_model=AssemblyPlanResponse)
def create_assembly_plan(
    puzzle_id: UUID, payload: AssemblyPlanRequest
) -> AssemblyPlanResponse:
    try:
        plan = build_assembly_plan(
            puzzle_id,
            payload.start_piece_number,
            placed_pieces=payload.placed_pieces or None,
            additional_missing=payload.additional_missing or None,
        )
        return AssemblyPlanResponse(**plan)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.message) from exc
    except AssemblyError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/assembly/plan", response_model=AssemblyPlanResponse)
def get_assembly_plan(
    puzzle_id: UUID,
    start_piece_number: int = Query(..., ge=1),
    placed_pieces: list[int] = Query(default=[]),
) -> AssemblyPlanResponse:
    try:
        plan = build_assembly_plan(
            puzzle_id,
            start_piece_number,
            placed_pieces=placed_pieces or None,
        )
        return AssemblyPlanResponse(**plan)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.message) from exc
    except AssemblyError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
