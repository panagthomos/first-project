# hello tacos panos dora Sofia

## Walk-through app

A first-person walk-through of a place built from photos: you see what the person
sees, and can walk forward/back or turn left/right between photos.

### Run it

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python app.py
```

- Intro page: http://127.0.0.1:5000
- Walk the tour: http://127.0.0.1:5000/walk
- Edit the map: http://127.0.0.1:5000/editor

Click the middle of the photo to walk toward that spot, the left/right edges to turn,
the bottom to step back, or a corner to move diagonally. The on-screen arrows work too.

| Move | Keys |
| --- | --- |
| Forward, back, left, right | Arrow keys or W, S, A, D |
| Diagonally forward | Q (left), E (right) |
| Diagonally back | Z (left), C (right) |

Pressing two arrow keys together, such as up and right, also moves diagonally.

The intro page lists the rooms it finds in the photo names: `living-1` and `living-2`
become "Living room". To change its title and text, edit the top of `<main>` in
`templates/intro.html`.

### Map editor

1. Click **Add photos**, or drag photos onto the page. If you add several at once, the
   editor offers to connect them in a straight line, in file name order.
2. Click a photo to stand in it, click a dashed box (straight, sideways or diagonal), then
   click the photo that comes next. The way back is connected for you.
3. Check the map: a dashed yellow line only works one way, and "Can't be reached" means
   no route leads to that photo from the start.

Changes save automatically to the local database (`avatar.db`) and to `tour.json`. Commit
`tour.json` to share the map. Photos are kept in `photos/`, which is not in git, so share
those separately. HEIC photos are converted to JPEG automatically (needs macOS `sips`).

### Load a map without the editor

Put the photos in `photos/`, describe how they connect in `tour.json` (each view has a
`photo` plus optional links: `forward`, `back`, `left`, `right`, `forward-left`,
`forward-right`, `back-left`, `back-right`), then run:

```bash
python3 load_photos.py
```
