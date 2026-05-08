"""SQLite persistence for saved topologies."""
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional
from uuid import UUID

from app.config import settings
from app.models import Topology


def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(settings.db_path)
    c.row_factory = sqlite3.Row
    return c


def init_db() -> None:
    with _conn() as c:
        c.execute(
            """CREATE TABLE IF NOT EXISTS topologies (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                data TEXT NOT NULL,
                created_at TEXT NOT NULL
            )"""
        )


def save_topology(topology: Topology) -> str:
    with _conn() as c:
        c.execute(
            "INSERT OR REPLACE INTO topologies (id, name, data, created_at) VALUES (?,?,?,?)",
            (
                str(topology.id),
                topology.name,
                topology.model_dump_json(),
                topology.created_at.isoformat(),
            ),
        )
    return str(topology.id)


def list_topologies() -> list[dict]:
    with _conn() as c:
        rows = c.execute(
            "SELECT id, name, created_at FROM topologies ORDER BY created_at DESC LIMIT 100"
        ).fetchall()
    return [dict(r) for r in rows]


def get_topology(topology_id: str) -> Optional[Topology]:
    with _conn() as c:
        row = c.execute("SELECT data FROM topologies WHERE id=?", (topology_id,)).fetchone()
    if row is None:
        return None
    return Topology.model_validate_json(row["data"])


def delete_topology(topology_id: str) -> bool:
    with _conn() as c:
        cur = c.execute("DELETE FROM topologies WHERE id=?", (topology_id,))
    return cur.rowcount > 0
