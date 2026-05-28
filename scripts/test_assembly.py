"""
Assembly API tests (requires Neo4j + running uvicorn).

Usage:
    .venv\\Scripts\\python scripts\\test_assembly.py
"""

import sys

import httpx

BASE = "http://127.0.0.1:8000"


def main() -> int:
    client = httpx.Client(base_url=BASE, timeout=30.0)
    client.get("/health").raise_for_status()

    puzzle = client.post(
        "/api/puzzles",
        json={"name": "Assembly test", "total_pieces": 4, "has_board": True},
    )
    puzzle.raise_for_status()
    puzzle_id = puzzle.json()["id"]

    for piece in [
        {
            "number": 1,
            "is_border": True,
            "border_sides": ["N", "W"],
            "principal_color": "blue",
            "connections": [],
        },
        {
            "number": 2,
            "is_border": True,
            "border_sides": ["N"],
            "principal_color": "green",
            "connections": [
                {
                    "neighbor_number": 1,
                    "arrow_color": "red",
                    "from_side": "W",
                    "from_role": "tail",
                }
            ],
        },
        {
            "number": 3,
            "principal_color": "yellow",
            "connections": [
                {
                    "neighbor_number": 2,
                    "arrow_color": "blue",
                    "from_side": "N",
                    "from_role": "hole",
                }
            ],
        },
    ]:
        client.post(f"/api/puzzles/{puzzle_id}/pieces", json=piece).raise_for_status()

    fragments = client.get(f"/api/puzzles/{puzzle_id}/fragments")
    fragments.raise_for_status()
    assert fragments.json()["fragment_count"] == 1

    plan = client.post(
        f"/api/puzzles/{puzzle_id}/assembly/plan",
        json={"start_piece_number": 2},
    )
    plan.raise_for_status()
    data = plan.json()
    assert data["start_piece"] == 2
    assert data["steps"][0]["action"] == "place_start"
    assert any(step["action"] == "attach" for step in data["steps"])
    assert data["steps"][-1]["action"] == "finish_board"
    print("Assembly plan OK:", data["total_steps"], "steps")

    client.patch(
        f"/api/puzzles/{puzzle_id}/pieces/3/missing",
        json={"missing": True},
    ).raise_for_status()

    replan = client.post(
        f"/api/puzzles/{puzzle_id}/assembly/plan",
        json={"start_piece_number": 2, "placed_pieces": [2, 1]},
    )
    replan.raise_for_status()
    replanned = replan.json()
    assert 3 in replanned["missing_pieces"]
    assert not any(step["piece_number"] == 3 for step in replanned["steps"])
    print("Replan with missing OK")

    # Gap placement: 5 — 9 — 10 with 9 missing
    gap_puzzle = client.post(
        "/api/puzzles",
        json={"name": "Gap test", "total_pieces": 3, "has_board": False},
    )
    gap_puzzle.raise_for_status()
    gap_id = gap_puzzle.json()["id"]
    for piece in [
        {
            "number": 5,
            "principal_color": "blue",
            "connections": [
                {
                    "neighbor_number": 9,
                    "arrow_color": "red",
                    "from_side": "E",
                    "from_role": "tail",
                }
            ],
        },
        {
            "number": 9,
            "principal_color": "gray",
            "connections": [
                {
                    "neighbor_number": 5,
                    "arrow_color": "red",
                    "from_side": "W",
                    "from_role": "hole",
                },
                {
                    "neighbor_number": 10,
                    "arrow_color": "blue",
                    "from_side": "W",
                    "from_role": "tail",
                },
            ],
        },
        {
            "number": 10,
            "principal_color": "green",
            "is_border": True,
            "border_sides": ["E"],
            "connections": [
                {
                    "neighbor_number": 9,
                    "arrow_color": "blue",
                    "from_side": "E",
                    "from_role": "hole",
                }
            ],
        },
    ]:
        client.post(f"/api/puzzles/{gap_id}/pieces", json=piece).raise_for_status()

    client.patch(
        f"/api/puzzles/{gap_id}/pieces/9/missing",
        json={"missing": True},
    ).raise_for_status()

    gap_plan = client.post(
        f"/api/puzzles/{gap_id}/assembly/plan",
        json={"start_piece_number": 5, "placed_pieces": [5]},
    )
    gap_plan.raise_for_status()
    gap_data = gap_plan.json()
    gap_steps = [step for step in gap_data["steps"] if step["action"] == "place_with_gap"]
    assert len(gap_steps) == 1
    assert gap_steps[0]["piece_number"] == 10
    assert gap_steps[0]["gap_missing_piece"] == 9
    assert gap_data["placed_pieces"] == [5]
    print("Gap placement API OK")

    print("Assembly tests passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
