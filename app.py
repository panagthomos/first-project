"""First-person walk-through: look around and walk between photos.

Photos and the map live in the local SQLite database (avatar.db). Fill it with
load_photos.py, or add and connect photos in the browser at /editor.
"""
from flask import Flask, Response, abort, g, jsonify, render_template

from db import connect, init_db
from editor import editor

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50 MB per uploaded photo
app.register_blueprint(editor)


def get_db():
    if "db" not in g:
        g.db = connect()
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/tour")
def tour():
    """The whole map: start view, and for each view its links and a cache-busting version."""
    db = get_db()
    start = db.execute("SELECT value FROM settings WHERE key = 'start'").fetchone()
    views = {
        r["id"]: {"version": r["updated_at"], "links": {}}
        for r in db.execute("SELECT id, updated_at FROM views")
    }
    for r in db.execute("SELECT from_view, direction, to_view FROM links"):
        views[r["from_view"]]["links"][r["direction"]] = r["to_view"]
    return jsonify({"start": start["value"] if start else None, "views": views})


@app.route("/view/<view_id>")
def view_image(view_id):
    row = get_db().execute(
        "SELECT mime_type, data FROM views WHERE id = ?", (view_id,)
    ).fetchone()
    if row is None:
        abort(404)
    return Response(row["data"], mimetype=row["mime_type"],
                    headers={"Cache-Control": "public, max-age=86400"})


init_db()

if __name__ == "__main__":
    app.run(debug=True, port=5000)
