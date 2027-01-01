"""Avatar app: upload a photo per direction, then walk the avatar around.

Photos are stored as BLOBs in a local SQLite database (avatar.db).
"""
import sqlite3
from pathlib import Path

from flask import Flask, Response, abort, g, jsonify, redirect, render_template, request, url_for

DIRECTIONS = ("back", "forward", "left", "right")
ALLOWED_TYPES = {"image/png", "image/jpeg", "image/gif", "image/webp"}
DB_PATH = Path(__file__).with_name("avatar.db")

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024  # 10 MB per upload


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    with sqlite3.connect(DB_PATH) as db:
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS avatar_images (
                direction  TEXT PRIMARY KEY,
                mime_type  TEXT NOT NULL,
                data       BLOB NOT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )


@app.route("/")
def index():
    return render_template("index.html", directions=DIRECTIONS)


@app.route("/api/images")
def list_images():
    """Which directions have a photo, with a cache-busting version stamp."""
    rows = get_db().execute("SELECT direction, updated_at FROM avatar_images").fetchall()
    return jsonify({r["direction"]: r["updated_at"] for r in rows})


@app.route("/image/<direction>")
def get_image(direction):
    if direction not in DIRECTIONS:
        abort(404)
    row = get_db().execute(
        "SELECT mime_type, data FROM avatar_images WHERE direction = ?", (direction,)
    ).fetchone()
    if row is None:
        abort(404)
    return Response(row["data"], mimetype=row["mime_type"])


@app.route("/upload/<direction>", methods=["POST"])
def upload_image(direction):
    if direction not in DIRECTIONS:
        abort(404)
    file = request.files.get("photo")
    if file is None or file.filename == "":
        abort(400, "No file uploaded")
    if file.mimetype not in ALLOWED_TYPES:
        abort(400, f"Unsupported image type: {file.mimetype}")
    db = get_db()
    db.execute(
        """
        INSERT INTO avatar_images (direction, mime_type, data, updated_at)
        VALUES (?, ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(direction) DO UPDATE SET
            mime_type = excluded.mime_type,
            data = excluded.data,
            updated_at = CURRENT_TIMESTAMP
        """,
        (direction, file.mimetype, file.read()),
    )
    db.commit()
    return redirect(url_for("index"))


@app.route("/delete/<direction>", methods=["POST"])
def delete_image(direction):
    if direction not in DIRECTIONS:
        abort(404)
    db = get_db()
    db.execute("DELETE FROM avatar_images WHERE direction = ?", (direction,))
    db.commit()
    return redirect(url_for("index"))


init_db()

if __name__ == "__main__":
    app.run(debug=True, port=5000)
