# hello tacos panos dora Sofia

## Walk-through app

A first-person walk-through of a place built from photos: you see what the person
sees, and can walk forward/back or turn left/right between photos.

1. Put the photos in `photos/` and describe how they connect in `tour.json`
   (each view has a `photo` plus optional `forward`, `back`, `left`, `right` links).
2. Load them into the local SQLite database (`avatar.db`). HEIC photos are
   converted to JPEG automatically (needs macOS `sips`):

   ```bash
   python3 load_photos.py
   ```

3. Run the app:

   ```bash
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   .venv/bin/python app.py
   ```

Open http://127.0.0.1:5000. Click the middle of the photo to walk toward that spot,
the left/right edges to turn, or the bottom to step back. Arrow keys / W/A/S/D and
the on-screen arrows work too.
