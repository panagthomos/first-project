"""Shared SQLite storage for the walk-through.

A "view" is one photo: what you see standing at a spot, facing one way.
"links" say which view you reach by moving forward/back or turning left/right.
"""
import os
import sqlite3
from pathlib import Path

DIRECTIONS = ("forward", "back", "left", "right")
# Override with the AVATAR_DB environment variable to use a different file.
DB_PATH = Path(os.environ.get("AVATAR_DB", Path(__file__).with_name("avatar.db")))
# Same idea for the photos folder and the map file.
PHOTOS_DIR = Path(os.environ.get("AVATAR_PHOTOS", Path(__file__).with_name("photos")))
TOUR_PATH = Path(os.environ.get("AVATAR_TOUR", Path(__file__).with_name("tour.json")))


def connect() -> sqlite3.Connection:
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def init_db():
    with connect() as db:
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS views (
                id         TEXT PRIMARY KEY,
                source     TEXT NOT NULL,
                mime_type  TEXT NOT NULL,
                data       BLOB NOT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS links (
                from_view  TEXT NOT NULL REFERENCES views(id) ON DELETE CASCADE,
                direction  TEXT NOT NULL CHECK (direction IN ('forward', 'back', 'left', 'right')),
                to_view    TEXT NOT NULL REFERENCES views(id) ON DELETE CASCADE,
                PRIMARY KEY (from_view, direction)
            );
            CREATE TABLE IF NOT EXISTS settings (
                key   TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            """
        )
