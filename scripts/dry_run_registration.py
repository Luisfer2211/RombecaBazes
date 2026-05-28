"""
Dry-run registration against a running API (Neo4j + uvicorn must be up).

Usage:
    .venv\\Scripts\\python scripts\\dry_run_registration.py
"""

import sys

import httpx

BASE = "http://127.0.0.1:8000"


def main() -> int:
    client = httpx.Client(base_url=BASE, timeout=30.0)

    health = client.get("/health")
    if health.status_code != 200:
        print("Health check failed:", health.text)
        return 1

    puzzle = client.post(
        "/api/puzzles",
        json={
            "name": "Dry-run puzzle",
            "total_pieces": 4,
            "has_board": False,
            "theme": "test",
        },
    )
    puzzle.raise_for_status()
    puzzle_id = puzzle.json()["id"]
    print("Created puzzle:", puzzle_id)

    pieces = [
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
    ]

    for piece in pieces:
        response = client.post(f"/api/puzzles/{puzzle_id}/pieces", json=piece)
        response.raise_for_status()
        print("Registered piece", piece["number"])

    piece2 = client.get(f"/api/puzzles/{puzzle_id}/pieces/2")
    piece2.raise_for_status()
    connections = piece2.json()["connections"]
    assert len(connections) == 1
    assert connections[0]["neighbor_number"] == 1
    assert connections[0]["arrow_color"] == "red"
    print("Auto-mirror OK: piece 2 has connection to piece 1")

    piece1 = client.get(f"/api/puzzles/{puzzle_id}/pieces/1")
    piece1.raise_for_status()
    back = piece1.json()["connections"]
    assert len(back) == 1 and back[0]["neighbor_number"] == 2
    print("Auto-mirror OK: piece 1 has reverse connection to piece 2")

    dup = client.post(
        f"/api/puzzles/{puzzle_id}/pieces",
        json={
            "number": 3,
            "principal_color": "yellow",
            "connections": [
                {
                    "neighbor_number": 99,
                    "arrow_color": "blue",
                    "from_side": "E",
                    "from_role": "hole",
                }
            ],
        },
    )
    assert dup.status_code == 400, dup.text
    print("Validation OK: rejects missing neighbor")

    dup_color = client.post(
        f"/api/puzzles/{puzzle_id}/pieces",
        json={
            "number": 3,
            "principal_color": "yellow",
            "connections": [
                {
                    "neighbor_number": 1,
                    "arrow_color": "red",
                    "from_side": "E",
                    "from_role": "hole",
                },
                {
                    "neighbor_number": 2,
                    "arrow_color": "red",
                    "from_side": "S",
                    "from_role": "tail",
                },
            ],
        },
    )
    assert dup_color.status_code == 422, dup_color.text
    print("Validation OK: rejects duplicate arrow color on same piece")

    missing = client.patch(
        f"/api/puzzles/{puzzle_id}/pieces/1/missing",
        json={"missing": True},
    )
    missing.raise_for_status()
    assert missing.json()["missing"] is True
    print("Missing toggle OK")

    summary = client.get(f"/api/puzzles/{puzzle_id}")
    summary.raise_for_status()
    data = summary.json()
    assert data["registered_count"] == 2
    assert data["missing_count"] == 1
    print("Summary OK:", data["registered_count"], "pieces,", data["missing_count"], "missing")
    print("Dry-run passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
