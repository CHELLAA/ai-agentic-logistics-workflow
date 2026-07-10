"""SQLite-backed storage for execution, notification, and trajectory logs."""

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from config.settings import get_settings


_db_initialized = False


def _db_path() -> Path:
    settings = get_settings()
    return Path(settings.DB_PATH)


def init_db() -> None:
    """Initialize SQLite database and required tables."""
    global _db_initialized
    if _db_initialized:
        return

    db_path = _db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS executions (
                confirmation_number TEXT PRIMARY KEY,
                timestamp TEXT NOT NULL,
                original_carrier TEXT,
                new_carrier TEXT,
                route TEXT,
                shipment_ids_json TEXT,
                estimated_time_hours REAL,
                estimated_cost REAL,
                model_name TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS notifications (
                notification_id TEXT PRIMARY KEY,
                timestamp TEXT NOT NULL,
                recipient_type TEXT,
                priority TEXT,
                shipment_ids_json TEXT,
                message TEXT,
                recipient_count INTEGER,
                status TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS trajectories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                scenario_id TEXT NOT NULL,
                model_name TEXT NOT NULL,
                timestamp REAL NOT NULL,
                total_steps INTEGER,
                total_duration_ms REAL,
                steps_json TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_trajectories_lookup
            ON trajectories (scenario_id, model_name)
            """
        )

    _db_initialized = True


def insert_execution(record: dict) -> None:
    """Insert execution record into SQLite."""
    init_db()
    db_path = _db_path()

    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO executions (
                confirmation_number,
                timestamp,
                original_carrier,
                new_carrier,
                route,
                shipment_ids_json,
                estimated_time_hours,
                estimated_cost,
                model_name
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record.get("confirmation_number"),
                record.get("timestamp"),
                record.get("original_carrier"),
                record.get("new_carrier"),
                record.get("route"),
                json.dumps(record.get("shipment_ids", [])),
                record.get("estimated_time_hours"),
                record.get("estimated_cost"),
                record.get("model_name"),
            ),
        )


def insert_notification(record: dict) -> None:
    """Insert notification record into SQLite."""
    init_db()
    db_path = _db_path()

    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO notifications (
                notification_id,
                timestamp,
                recipient_type,
                priority,
                shipment_ids_json,
                message,
                recipient_count,
                status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record.get("notification_id"),
                record.get("timestamp"),
                record.get("recipient_type"),
                record.get("priority"),
                json.dumps(record.get("shipment_ids", [])),
                record.get("message"),
                record.get("recipient_count"),
                record.get("status"),
            ),
        )


def insert_trajectory(record: dict) -> None:
    """Insert trajectory record into SQLite."""
    init_db()
    db_path = _db_path()

    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO trajectories (
                scenario_id,
                model_name,
                timestamp,
                total_steps,
                total_duration_ms,
                steps_json
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                record.get("scenario_id"),
                record.get("model_name"),
                record.get("timestamp"),
                record.get("total_steps"),
                record.get("total_duration_ms"),
                json.dumps(record.get("steps", [])),
            ),
        )


def load_trajectories(scenario_id: str, model_name: str) -> list[dict]:
    """Load trajectory records by scenario and model."""
    init_db()
    db_path = _db_path()

    with sqlite3.connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT scenario_id, model_name, timestamp, total_steps, total_duration_ms, steps_json
            FROM trajectories
            WHERE scenario_id = ? AND model_name = ?
            ORDER BY id ASC
            """,
            (scenario_id, model_name),
        ).fetchall()

    results = []
    for row in rows:
        results.append(
            {
                "scenario_id": row[0],
                "model_name": row[1],
                "timestamp": row[2],
                "total_steps": row[3],
                "total_duration_ms": row[4],
                "steps": json.loads(row[5] or "[]"),
            }
        )
    return results


def db_uri() -> str:
    """Return SQLite URI path string for status/logging."""
    init_db()
    return str(_db_path())
