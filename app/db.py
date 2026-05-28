"""Neo4j driver singleton and schema bootstrap."""

import os
from contextlib import contextmanager
from typing import Generator, Optional

from dotenv import load_dotenv
from neo4j import Driver, GraphDatabase, Session

load_dotenv()

_driver: Optional[Driver] = None

NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "puzzlepassword")


def get_driver() -> Driver:
    global _driver
    if _driver is None:
        _driver = GraphDatabase.driver(
            NEO4J_URI,
            auth=(NEO4J_USER, NEO4J_PASSWORD),
        )
    return _driver


def close_driver() -> None:
    global _driver
    if _driver is not None:
        _driver.close()
        _driver = None


@contextmanager
def get_session() -> Generator[Session, None, None]:
    driver = get_driver()
    session = driver.session()
    try:
        yield session
    finally:
        session.close()


SCHEMA_STATEMENTS = [
    """
    CREATE CONSTRAINT puzzle_id_unique IF NOT EXISTS
    FOR (p:Puzzle) REQUIRE p.id IS UNIQUE
    """,
    """
    CREATE CONSTRAINT piece_puzzle_number_unique IF NOT EXISTS
    FOR (p:Piece) REQUIRE (p.puzzle_id, p.number) IS UNIQUE
    """,
    """
    CREATE INDEX piece_missing_index IF NOT EXISTS
    FOR (p:Piece) ON (p.missing)
    """,
    """
    CREATE INDEX piece_puzzle_id_index IF NOT EXISTS
    FOR (p:Piece) ON (p.puzzle_id)
    """,
]


BACKFILL_STATEMENTS = [
    """
    MATCH (piece:Piece)
    WHERE piece.name IS NULL OR piece.name <> toString(piece.number)
    SET piece.name = toString(piece.number)
    """,
]


def bootstrap_schema() -> None:
    with get_session() as session:
        for statement in SCHEMA_STATEMENTS:
            session.run(statement)
        for statement in BACKFILL_STATEMENTS:
            session.run(statement)


def verify_connectivity() -> None:
    driver = get_driver()
    driver.verify_connectivity()
