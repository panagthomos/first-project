# hello tacos panos dora Sofia

## Avatar app

Upload one photo per direction (back, forward, left, right), then walk the avatar around the stage.
Photos are stored in a local SQLite database (`avatar.db`, created automatically).

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python app.py
```

Open http://127.0.0.1:5000, upload your photos, click the stage, and move with the arrow keys or W/A/S/D.
