"""FastAPI application entry point."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from neo4j.exceptions import ServiceUnavailable

from app.db import bootstrap_schema, close_driver, verify_connectivity
from app.routers import assembly, pieces, puzzles

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        verify_connectivity()
        bootstrap_schema()
    except ServiceUnavailable as exc:
        raise RuntimeError(
            "Cannot connect to Neo4j. Start it with: docker compose up -d"
        ) from exc
    yield
    close_driver()


app = FastAPI(
    title="Puzzle Solver",
    description="Register puzzle pieces and connections in Neo4j",
    lifespan=lifespan,
)

app.include_router(puzzles.router)
app.include_router(pieces.router)
app.include_router(assembly.router)

app.mount("/static", StaticFiles(directory=FRONTEND_DIR / "static"), name="static")


@app.get("/")
def index_page() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/register")
def register_page() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "register.html")


@app.get("/demo")
def demo_page() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "demo.html")


@app.get("/health")
def health() -> dict[str, str]:
    try:
        verify_connectivity()
        return {"status": "ok", "neo4j": "connected"}
    except ServiceUnavailable as exc:
        raise HTTPException(status_code=503, detail="Neo4j unavailable") from exc
