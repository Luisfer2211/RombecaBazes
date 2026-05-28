"""Pydantic models for puzzles, pieces, and connections."""

from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator


class CompassSide(str, Enum):
    N = "N"
    NE = "NE"
    E = "E"
    SE = "SE"
    S = "S"
    SW = "SW"
    W = "W"
    NW = "NW"


class BorderSide(str, Enum):
    N = "N"
    S = "S"
    E = "E"
    W = "W"


class ConnectionRole(str, Enum):
    TAIL = "tail"
    HOLE = "hole"
    IRREGULAR = "irregular"


OPPOSITE_SIDE: dict[CompassSide, CompassSide] = {
    CompassSide.N: CompassSide.S,
    CompassSide.S: CompassSide.N,
    CompassSide.E: CompassSide.W,
    CompassSide.W: CompassSide.E,
    CompassSide.NE: CompassSide.SW,
    CompassSide.SW: CompassSide.NE,
    CompassSide.NW: CompassSide.SE,
    CompassSide.SE: CompassSide.NW,
}


def mirror_role(role: ConnectionRole) -> ConnectionRole:
    if role == ConnectionRole.TAIL:
        return ConnectionRole.HOLE
    if role == ConnectionRole.HOLE:
        return ConnectionRole.TAIL
    return ConnectionRole.IRREGULAR


class PuzzleCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    brand: Optional[str] = Field(default=None, max_length=200)
    theme: Optional[str] = Field(default=None, max_length=200)
    material: Optional[str] = Field(default=None, max_length=200)
    total_pieces: int = Field(ge=1, le=5000)
    has_board: bool = False
    notes: Optional[str] = Field(default=None, max_length=2000)


class PuzzleResponse(BaseModel):
    id: UUID
    name: str
    brand: Optional[str] = None
    theme: Optional[str] = None
    material: Optional[str] = None
    total_pieces: int
    has_board: bool
    notes: Optional[str] = None
    created_at: datetime
    registered_count: int = 0
    missing_count: int = 0


class ConnectionInput(BaseModel):
    neighbor_number: int = Field(ge=1)
    arrow_color: str = Field(min_length=1, max_length=50)
    from_side: CompassSide
    to_side: Optional[CompassSide] = None
    from_role: ConnectionRole
    to_role: Optional[ConnectionRole] = None
    approx_x: Optional[float] = None
    approx_y: Optional[float] = None

    @field_validator("arrow_color")
    @classmethod
    def normalize_color(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not normalized:
            raise ValueError("arrow_color cannot be empty")
        return normalized

    def resolved_to_side(self) -> CompassSide:
        if self.to_side is not None:
            return self.to_side
        return OPPOSITE_SIDE[self.from_side]

    def resolved_to_role(self) -> ConnectionRole:
        if self.to_role is not None:
            return self.to_role
        return mirror_role(self.from_role)


class PieceCreate(BaseModel):
    number: int = Field(ge=1)
    is_border: bool = False
    border_sides: list[BorderSide] = Field(default_factory=list)
    principal_color: str = Field(min_length=1, max_length=200)
    shape_notes: Optional[str] = Field(default=None, max_length=2000)
    missing: bool = False
    x: Optional[float] = None
    y: Optional[float] = None
    connections: list[ConnectionInput] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_border_rules(self) -> "PieceCreate":
        if not self.is_border and self.border_sides:
            raise ValueError("border_sides must be empty when is_border is false")
        if self.is_border and not self.border_sides:
            raise ValueError("border_sides required when is_border is true")
        return self

    @model_validator(mode="after")
    def validate_unique_arrow_colors(self) -> "PieceCreate":
        colors = [connection.arrow_color for connection in self.connections]
        if len(colors) != len(set(colors)):
            raise ValueError(
                "arrow_color must be unique per piece (duplicate colors in connections)"
            )
        return self


class PieceUpdate(PieceCreate):
    pass


class ConnectionResponse(BaseModel):
    neighbor_number: int
    arrow_color: str
    from_side: CompassSide
    to_side: CompassSide
    from_role: ConnectionRole
    to_role: ConnectionRole
    approx_x: Optional[float] = None
    approx_y: Optional[float] = None


class PieceSummary(BaseModel):
    number: int
    principal_color: str
    is_border: bool
    border_sides: list[BorderSide]
    connection_count: int
    missing: bool


class PieceResponse(BaseModel):
    number: int
    is_border: bool
    border_sides: list[BorderSide]
    principal_color: str
    shape_notes: Optional[str] = None
    missing: bool
    x: Optional[float] = None
    y: Optional[float] = None
    connections: list[ConnectionResponse]


class MissingToggle(BaseModel):
    missing: bool


class PuzzleCreated(BaseModel):
    id: UUID


class AssemblyPlanRequest(BaseModel):
    start_piece_number: int = Field(ge=1)
    placed_pieces: list[int] = Field(default_factory=list)
    additional_missing: list[int] = Field(default_factory=list)


class AssemblyStep(BaseModel):
    step_index: int
    action: str
    piece_number: int
    anchor_piece_number: Optional[int] = None
    instruction: str
    arrow_color: Optional[str] = None
    piece_color: Optional[str] = None
    gap_missing_piece: Optional[int] = None
    relative_direction: Optional[str] = None


class PuzzleFragment(BaseModel):
    fragment_id: int
    piece_numbers: list[int]
    size: int
    missing_inside: list[int] = Field(default_factory=list)


class FragmentSummaryResponse(BaseModel):
    puzzle_id: UUID
    puzzle_name: str
    registered_count: int
    missing_count: int
    fragment_count: int
    multi_fragment: bool
    fragments: list[PuzzleFragment]


class AssemblyPlanResponse(BaseModel):
    puzzle_id: UUID
    puzzle_name: str
    has_board: bool
    start_piece: int
    placed_pieces: list[int]
    missing_pieces: list[int]
    assembled_count: int
    fragment_total: int
    unreachable_in_fragment: list[int]
    relative_placement_pieces: list[int] = Field(default_factory=list)
    missing_in_fragment: list[int]
    fragment_complete: bool
    multi_fragment: bool
    components: list[dict]
    steps: list[AssemblyStep]
    total_steps: int
