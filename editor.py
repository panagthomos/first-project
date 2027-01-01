"""The visual map editor: add photos and connect them in the browser.

Every change is saved to the database and written to tour.json, so the map can
be committed to git and load_photos.py always rebuilds the same tour.
"""
import json
import os
import re
import sqlite3
from contextlib import closing
from pathlib import Path

from flask import Blueprint, jsonify, render_template, request

from db import DIRECTIONS, PHOTOS_DIR, TOUR_PATH, connect
from load_photos import TourError, load_into_db, read_photo

editor = Blueprint("editor", __name__)


@editor.before_request
def only_from_our_page():
    # Browsers don't let other websites send this header, so a page you happen
    # to visit can't change your tour while the app is running.
    if request.method != "GET" and request.headers.get("X-Tour-Editor") != "1":
        return jsonify(error="Changes are only accepted from the map editor."), 403


@editor.errorhandler(TourError)
def tour_error(e):
    return jsonify(error=str(e)), 400


@editor.errorhandler(413)
def too_big(_e):
    return jsonify(error="That photo is larger than 50 MB."), 413


# ---------- The tour as a dictionary, in the same shape as tour.json ----------

def export_tour(db) -> dict:
    start = db.execute("SELECT value FROM settings WHERE key = 'start'").fetchone()
    views = {r["id"]: {"photo": r["source"]}
             for r in db.execute("SELECT id, source FROM views ORDER BY rowid")}
    links = {(r["from_view"], r["direction"]): r["to_view"]
             for r in db.execute("SELECT from_view, direction, to_view FROM links")}
    for name, view in views.items():
        for direction in DIRECTIONS:
            if (name, direction) in links:
                view[direction] = links[name, direction]
    return {"start": start["value"] if start and start["value"] in views else None,
            "views": views}


def write_tour(tour: dict):
    """Write tour.json with one view per line, so git diffs stay readable."""
    def dump(value):
        return json.dumps(value, ensure_ascii=False)

    lines = ",\n".join(f"    {dump(name)}: {dump(view)}" for name, view in tour["views"].items())
    body = f"{{\n{lines}\n  }}" if lines else "{}"
    tmp = TOUR_PATH.with_name(TOUR_PATH.name + ".tmp")
    tmp.write_text(f'{{\n  "start": {dump(tour["start"])},\n  "views": {body}\n}}\n',
                   encoding="utf-8")
    os.replace(tmp, TOUR_PATH)


def file_differs(db) -> bool:
    """True if tour.json holds a different map, e.g. after a git pull."""
    if not TOUR_PATH.exists():
        return False
    try:
        on_disk = json.loads(TOUR_PATH.read_text(encoding="utf-8"))
        if not on_disk.get("views"):
            return False  # nothing in the file to lose
    except (ValueError, AttributeError):
        return True
    return on_disk != export_tour(db)


def state(db):
    tour = export_tour(db)
    versions = {r["id"]: r["updated_at"] for r in db.execute("SELECT id, updated_at FROM views")}
    return jsonify(
        start=tour["start"],
        fileDiffers=file_differs(db),
        views=[{"id": name, "photo": view["photo"], "version": versions[name],
                "links": {d: view[d] for d in DIRECTIONS if d in view}}
               for name, view in tour["views"].items()],
    )


def refuse_if_file_differs(db):
    if file_differs(db):
        raise TourError("tour.json has a different map. Reload the page and choose which to keep.")


def set_start(db, name):
    db.execute("DELETE FROM settings WHERE key = 'start'")
    if name is not None:
        db.execute("INSERT INTO settings (key, value) VALUES ('start', ?)", (name,))


def json_body() -> dict:
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise TourError("Expected a JSON object.")
    return body


# ---------- Pages and API ----------

@editor.route("/editor")
def page():
    return render_template("editor.html")


@editor.route("/api/editor")
def get_state():
    with closing(connect()) as db:
        return state(db)


@editor.route("/api/editor/map", methods=["PUT"])
def save_map():
    """Replace the start view and all links: {start, links: {view: {direction: view}}}."""
    body = json_body()
    start, links = body.get("start"), body.get("links")
    with closing(connect()) as db:
        refuse_if_file_differs(db)
        names = {r["id"] for r in db.execute("SELECT id FROM views")}
        if not isinstance(links, dict) or set(links) != names:
            raise TourError("The photos changed in another window. Reload the page.")
        if start not in names and not (start is None and not names):
            raise TourError("The start photo is not on the map.")
        rows = []
        for name, view_links in links.items():
            if not isinstance(view_links, dict):
                raise TourError("Links must be an object.")
            for direction, target in view_links.items():
                if direction not in DIRECTIONS or target not in names or target == name:
                    raise TourError(f"Can't connect {name} {direction} to {target}.")
                rows.append((name, direction, target))
        with db:
            db.execute("DELETE FROM links")
            db.executemany(
                "INSERT INTO links (from_view, direction, to_view) VALUES (?, ?, ?)", rows)
            set_start(db, start)
        write_tour(export_tour(db))
        return state(db)


@editor.route("/api/editor/photos", methods=["POST"])
def add_photo():
    """Add one uploaded photo: keep the original in photos/ and put it on the map."""
    upload = request.files.get("photo")
    filename = re.sub(r"[^\w.\- ()]", "_", Path(upload.filename or "").name).lstrip(".") if upload else ""
    if not Path(filename).stem or not Path(filename).suffix:
        raise TourError("Choose a photo to add.")
    data = upload.read()

    with closing(connect()) as db:
        refuse_if_file_differs(db)
        PHOTOS_DIR.mkdir(parents=True, exist_ok=True)
        path, n = PHOTOS_DIR / filename, 2
        while path.exists() and path.read_bytes() != data:  # same name, different photo
            path = PHOTOS_DIR / f"{Path(filename).stem}-{n}{Path(filename).suffix}"
            n += 1
        if db.execute("SELECT 1 FROM views WHERE source = ?", (path.name,)).fetchone():
            raise TourError(f"{path.name} is already on the map.")

        is_new = not path.exists()
        if is_new:
            path.write_bytes(data)
        try:
            mime, image = read_photo(path)
        except TourError:
            if is_new:
                path.unlink()
            raise

        names = {r["id"] for r in db.execute("SELECT id FROM views")}
        name, n = path.stem, 2
        while name in names:
            name = f"{path.stem}-{n}"
            n += 1
        with db:
            db.execute("INSERT INTO views (id, source, mime_type, data) VALUES (?, ?, ?, ?)",
                       (name, path.name, mime, image))
            if export_tour(db)["start"] is None:
                set_start(db, name)
        write_tour(export_tour(db))
        return jsonify(id=name), 201


@editor.route("/api/editor/rename", methods=["POST"])
def rename():
    body = json_body()
    old, new = body.get("from"), str(body.get("to") or "").strip()
    if not new or len(new) > 60 or "/" in new or new in (".", ".."):
        raise TourError("Use a name of 1 to 60 characters, without a slash.")
    with closing(connect()) as db:
        refuse_if_file_differs(db)
        was_start = export_tour(db)["start"] == old
        try:
            with db:
                db.execute("BEGIN")
                db.execute("PRAGMA defer_foreign_keys = ON")
                if db.execute("UPDATE views SET id = ? WHERE id = ?", (new, old)).rowcount == 0:
                    raise TourError(f"{old} is no longer on the map.")
                db.execute("UPDATE links SET from_view = ? WHERE from_view = ?", (new, old))
                db.execute("UPDATE links SET to_view = ? WHERE to_view = ?", (new, old))
                if was_start:
                    set_start(db, new)
        except sqlite3.IntegrityError:
            raise TourError(f"There is already a photo called {new}.")
        write_tour(export_tour(db))
        return state(db)


@editor.route("/api/editor/remove", methods=["POST"])
def remove():
    """Take a photo off the map. The original stays in photos/."""
    name = json_body().get("id")
    with closing(connect()) as db:
        refuse_if_file_differs(db)
        with db:
            db.execute("DELETE FROM views WHERE id = ?", (name,))  # its links go too
            tour = export_tour(db)
            set_start(db, tour["start"] or next(iter(tour["views"]), None))
        write_tour(export_tour(db))
        return state(db)


@editor.route("/api/editor/resolve", methods=["POST"])
def resolve():
    """tour.json and the database disagree: keep one of them."""
    keep = json_body().get("keep")
    if keep == "file":
        load_into_db(TOUR_PATH, PHOTOS_DIR)
    elif keep == "database":
        with closing(connect()) as db:
            write_tour(export_tour(db))
    else:
        raise TourError("Choose which map to keep.")
    with closing(connect()) as db:
        return state(db)
