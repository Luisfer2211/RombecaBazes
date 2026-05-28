# Puzzle Solver (Phases 1–2)

Register puzzle pieces in **Neo4j** while the puzzle is assembled, then run a **teacher demo** that guides assembly step-by-step after the puzzle is taken apart.

## Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (recommended), or [Neo4j Desktop](https://neo4j.com/download/)
- Python 3.11+

## Quick start

### 1. Start Neo4j

```bash
docker compose up -d
```

Neo4j Browser: http://localhost:7474  
Login: `neo4j` / `puzzlepassword` (first login may prompt a password change in Browser; use the same password in `.env`).

### 2. Python environment

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

### 3. Run the app

```bash
uvicorn app.main:app --reload
```

Open http://localhost:8000/

## Workflow

### Registration (puzzle still assembled)

1. **Create puzzle** — name, expected piece count, whether it uses a board, etc.
2. **Register pieces** — each piece with **all** its connections (the full map is stored in the database).
3. **Connections:** the neighbor field is a dropdown of registered pieces only. **My side** is the edge of *this* piece where the arrow sits. When you first link A→B, B gets the opposite side by default; editing B later does **not** change A's side.
4. Neighbors must already exist in the database when you save a connection (register in any order that respects that).

### Demo (puzzle disassembled)

1. Open **http://localhost:8000/demo?puzzle={id}** (link on the register page).
2. Teacher picks **any starting piece** (only that piece is on the table).
3. Follow the script: black arrow north, then attach the next piece using colored arrows.
4. **Mark piece missing & replan** if a piece is lost mid-demo — pieces already on the table stay listed; the plan skips the missing piece.
5. **Gap placement** — if a piece is only reachable through a missing one (e.g. 5 — 9 missing — 10), you get a relative step: place piece 10 to the E of piece 5, leaving space for piece 9.

### Physical labeling convention

- **Black arrow** on each piece points to the puzzle “north” (top of the assembled image).
- **Colored arrows** (red, blue, green, …) are unique **per piece** and mark each connection to a neighbor.

## API

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/puzzles` | Create puzzle |
| GET | `/api/puzzles/{id}` | Puzzle summary + progress |
| GET | `/api/puzzles/{id}/pieces` | List pieces |
| GET | `/api/puzzles/{id}/pieces/{number}` | Piece with connections |
| POST | `/api/puzzles/{id}/pieces` | Create piece |
| PUT | `/api/puzzles/{id}/pieces/{number}` | Update piece |
| DELETE | `/api/puzzles/{id}/pieces/{number}` | Delete piece |
| PATCH | `/api/puzzles/{id}/pieces/{number}/missing` | Set missing flag |
| GET | `/api/puzzles/{id}/fragments` | Connected components (multi-fragment puzzles) |
| POST | `/api/puzzles/{id}/assembly/plan` | Build step-by-step assembly from a start piece |
| GET | `/api/puzzles/{id}/assembly/plan?start_piece_number=N` | Same as POST (no body) |

## Keyboard shortcuts

### Register page

- **Ctrl+Enter** — save piece and advance to next number
- **Enter** (in last connection row) — add another connection row
- **Esc** — clear form for a new piece

### Demo page

- **→ / Enter** — next step
- **←** — previous step

## Verify in Neo4j Browser

```cypher
MATCH (puzzle:Puzzle) RETURN puzzle
MATCH (p:Piece) RETURN p ORDER BY p.number
MATCH (a:Piece)-[r:CONNECTS_TO]->(b:Piece) RETURN a.number, r.arrow_color, b.number
```

Piece nodes store `name` as the piece number (e.g. `"7"`) so Neo4j Browser shows that on each node. If captions look wrong, click a node → set caption to `name`, or restart the app once to backfill existing data.

## Dry-run test (optional)

With Neo4j and the app running:

```bash
.venv\Scripts\python scripts\dry_run_registration.py
```

This creates a small puzzle, verifies auto-mirror, validation, and the missing toggle.

```bash
.venv\Scripts\python scripts\test_assembly.py
```

Tests BFS assembly, missing pieces, and replanning.

## Troubleshooting

- **App won't start** — ensure Neo4j is running: `docker compose ps`
- **Neighbor not registered** — register the neighbor piece first, then add the connection
- **Duplicate arrow color** — each piece can use a color only once; pick another color for a second connection on the same piece

## Project phases

- **Phase 1:** registration UI + Neo4j model
- **Phase 2 (current):** BFS assembly algorithm + teacher demo UI + missing-piece replan
- **Phase 3 (planned):** graph visualization + presentation materials
