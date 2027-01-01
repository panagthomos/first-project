"""Load the walk-through photos and map into the local database.

The map lives in tour.json (next to this script):

    {
      "start": "living-1",
      "views": {
        "living-1": { "photo": "IMG_8556.HEIC", "forward": "living-2", "right": "kitchen-1" },
        ...
      }
    }

Each view is one photo from the photos folder. "forward"/"back" step to another
spot, "left"/"right" turn to face another way, and "forward-left", "forward-right",
"back-left" and "back-right" step diagonally. Then run:

    python load_photos.py              # uses photos/ and tour.json
    python load_photos.py --photos other/ --tour other.json

HEIC photos (iPhone) are converted to JPEG with macOS's built-in `sips`, since
most browsers can't show HEIC. Re-running replaces the whole tour in the database.
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from db import DIRECTIONS, PHOTOS_DIR, TOUR_PATH, connect, init_db

MAX_SIDE = 1600  # longest side in pixels after conversion
BROWSER_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                 ".gif": "image/gif", ".webp": "image/webp"}
CONVERT_TYPES = {".heic", ".heif"}


class TourError(Exception):
    """A problem with the photos or the map that the user can fix."""


def read_photo(path: Path) -> tuple[str, bytes]:
    """Return (mime_type, bytes), converting HEIC to a resized JPEG."""
    suffix = path.suffix.lower()
    if suffix in BROWSER_TYPES:
        return BROWSER_TYPES[suffix], path.read_bytes()
    if suffix not in CONVERT_TYPES:
        raise TourError(f"unsupported photo type: {path.name}")
    if shutil.which("sips") is None:
        raise TourError(f"{path.name} is HEIC; converting it needs macOS `sips`. "
                        "Convert it to JPEG first.")
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "photo.jpg"
        subprocess.run(
            ["sips", "-s", "format", "jpeg", "-s", "formatOptions", "85",
             "-Z", str(MAX_SIDE), str(path), "--out", str(out)],
            capture_output=True,
        )
        if not out.is_file():
            raise TourError(f"Could not convert {path.name}. Is it a real HEIC photo?")
        return "image/jpeg", out.read_bytes()


def load_tour(tour_path: Path, photos: Path) -> dict:
    try:
        tour = json.loads(tour_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise TourError(f"could not read {tour_path.name}: {e}")

    views = tour.get("views") or {}
    if not views:
        raise TourError("tour has no views")
    if tour.get("start") not in views:
        raise TourError(f"start view {tour.get('start')!r} is not one of the views")
    for name, view in views.items():
        if "photo" not in view:
            raise TourError(f"view {name!r} has no photo")
        if not (photos / view["photo"]).is_file():
            raise TourError(f"view {name!r}: photo not found: {photos / view['photo']}")
        for key, target in view.items():
            if key == "photo":
                continue
            if key not in DIRECTIONS:
                raise TourError(f"view {name!r}: unknown direction {key!r} "
                                f"(use {', '.join(DIRECTIONS)})")
            if target not in views:
                raise TourError(f"view {name!r}: {key} goes to unknown view {target!r}")
    return tour


def load_into_db(tour_path: Path, photos: Path) -> dict:
    """Replace the whole tour in the database with the one in tour_path."""
    tour = load_tour(tour_path, photos)
    init_db()

    # Convert everything first so a failure leaves the database untouched.
    images = {}
    for name, view in tour["views"].items():
        print(f"Reading {view['photo']} for {name} ...")
        images[name] = read_photo(photos / view["photo"])

    with connect() as db:  # one transaction: all or nothing
        db.execute("DELETE FROM links")
        db.execute("DELETE FROM views")
        for name, view in tour["views"].items():
            mime, data = images[name]
            db.execute(
                "INSERT INTO views (id, source, mime_type, data) VALUES (?, ?, ?, ?)",
                (name, view["photo"], mime, data),
            )
        for name, view in tour["views"].items():
            for direction in DIRECTIONS:
                if direction in view:
                    db.execute(
                        "INSERT INTO links (from_view, direction, to_view) VALUES (?, ?, ?)",
                        (name, direction, view[direction]),
                    )
        db.execute(
            "INSERT INTO settings (key, value) VALUES ('start', ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (tour["start"],),
        )
    return tour


def main():
    parser = argparse.ArgumentParser(description="Load walk-through photos into avatar.db")
    parser.add_argument("--photos", type=Path, default=PHOTOS_DIR, help="photos folder")
    parser.add_argument("--tour", type=Path, default=TOUR_PATH, help="tour map file")
    args = parser.parse_args()

    try:
        tour = load_into_db(args.tour, args.photos)
    except TourError as e:
        sys.exit(f"Error: {e}")
    print(f"Loaded {len(tour['views'])} views, starting at {tour['start']!r}.")


if __name__ == "__main__":
    main()
