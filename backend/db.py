"""The UnderCover database: SQLite, seeded from data/."""

import json
import os
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

DATA = Path(__file__).parent.parent / "data"
DEFAULT_DB = Path(__file__).parent / "undercover.db"

SCHEMA = """
CREATE TABLE claims (
    claim_id TEXT PRIMARY KEY, position INTEGER, state TEXT, data TEXT
);
CREATE TABLE policies (policy_id TEXT PRIMARY KEY, data TEXT);
CREATE TABLE customers (customer_id TEXT PRIMARY KEY, data TEXT);
CREATE TABLE handlers (handler_id TEXT PRIMARY KEY, data TEXT);
CREATE TABLE decisions (
    claim_id TEXT PRIMARY KEY, decision TEXT, payout REAL, reason TEXT,
    policy_section TEXT, decided_at TEXT
);
CREATE TABLE payments (
    claim_id TEXT PRIMARY KEY, amount REAL, signed_off_by TEXT, paid_at TEXT
);
CREATE TABLE steps (
    id INTEGER PRIMARY KEY AUTOINCREMENT, claim_id TEXT, text TEXT, recorded_at TEXT
);
"""


def path() -> Path:
    """Return the database file, from UNDERCOVER_DB if set."""
    return Path(os.getenv("UNDERCOVER_DB", DEFAULT_DB))


def load(name: str) -> list[dict]:
    """Load a JSON file from data/."""
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def seed() -> dict[str, int]:
    """Create the database afresh from data/ and return what was loaded."""
    path().unlink(missing_ok=True)
    claims = load("claims.json")
    policies = load("policies.json")
    customers = load("customers.json")
    handlers = load("handlers.json")
    with closing(sqlite3.connect(path())) as db, db:
        db.executescript(SCHEMA)
        db.executemany(
            "INSERT INTO claims VALUES (?, ?, 'waiting', ?)",
            [(c["claim_id"], i, json.dumps(c)) for i, c in enumerate(claims)],
        )
        db.executemany(
            "INSERT INTO policies VALUES (?, ?)",
            [(p["policy_id"], json.dumps(p)) for p in policies],
        )
        db.executemany(
            "INSERT INTO customers VALUES (?, ?)",
            [(c["customer_id"], json.dumps(c)) for c in customers],
        )
        db.executemany(
            "INSERT INTO handlers VALUES (?, ?)",
            [(h["handler_id"], json.dumps(h)) for h in handlers],
        )
    return {
        "claims": len(claims),
        "policies": len(policies),
        "customers": len(customers),
        "handlers": len(handlers),
    }


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    """Open the database for one unit of work, seeding it first if it's missing."""
    if not path().exists():
        seed()
    db = sqlite3.connect(path())
    db.row_factory = sqlite3.Row
    try:
        with db:
            yield db
    finally:
        db.close()
