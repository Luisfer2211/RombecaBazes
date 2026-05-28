"""
Test that editing one piece does not overwrite the neighbor's connection side.

Requires Neo4j + running uvicorn.
"""

import sys

import httpx

BASE = "http://127.0.0.1:8000"


def main() -> int:
    client = httpx.Client(base_url=BASE, timeout=30.0)
    client.get("/health").raise_for_status()

    puzzle = client.post(
        "/api/puzzles",
        json={"name": "Side independence", "total_pieces": 2, "has_board": False},
    )
    puzzle.raise_for_status()
    puzzle_id = puzzle.json()["id"]

    client.post(
        f"/api/puzzles/{puzzle_id}/pieces",
        json={
            "number": 1,
            "principal_color": "blue",
            "connections": [],
        },
    ).raise_for_status()

    client.post(
        f"/api/puzzles/{puzzle_id}/pieces",
        json={
            "number": 2,
            "principal_color": "red",
            "connections": [
                {
                    "neighbor_number": 1,
                    "arrow_color": "green",
                    "from_side": "W",
                    "from_role": "tail",
                }
            ],
        },
    ).raise_for_status()

    piece1 = client.get(f"/api/puzzles/{puzzle_id}/pieces/1").json()
    assert piece1["connections"][0]["from_side"] == "E"

    client.put(
        f"/api/puzzles/{puzzle_id}/pieces/2",
        json={
            "number": 2,
            "principal_color": "red",
            "connections": [
                {
                    "neighbor_number": 1,
                    "arrow_color": "green",
                    "from_side": "NW",
                    "from_role": "tail",
                }
            ],
        },
    ).raise_for_status()

    piece1_after = client.get(f"/api/puzzles/{puzzle_id}/pieces/1").json()
    piece2_after = client.get(f"/api/puzzles/{puzzle_id}/pieces/2").json()

    assert piece2_after["connections"][0]["from_side"] == "NW"
    assert piece1_after["connections"][0]["from_side"] == "E", (
        "Piece 1 side must stay E when only piece 2 is edited"
    )

    print("Connection side independence OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
