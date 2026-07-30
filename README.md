# ToDo - a reference Python desktop app

A small, fully functional to-do list, built as a **reference implementation**
for the stack that can be used to build modern-looking desktop apps with
Python that ship as a single binary:

```
Flask  +  pywebview  +  SQLite  +  Nuitka
```

The app itself does what the name says: add, edit, filter and complete
tasks. But that is not really the point. The point is the project layout,
the way the pieces are wired together, and the dev-to-distribution
workflow. Read the source, fork it, use it as a starting point for
something bigger.

---

## Screenshots

| Empty state (light) | New task modal | Tasks (dark) |
|:---:|:---:|:---:|
| ![Empty state](screenshots/empty-light.png) | ![New task](screenshots/new-task-modal.png) | ![Tasks](screenshots/tasks-dark.png) |

---

## How the stack fits together

The whole thing is one process with three cooperating pieces:

1. **Flask** runs on a fixed loopback address (`127.0.0.1:52735`) inside a
   background daemon thread. It serves the single HTML page and answers a
   small JSON REST API.
2. **pywebview** opens a native OS window (Edge WebView2 on Windows,
   WebKit on macOS, WebKitGTK on Linux) pointed at that address, so the
   UI is regular HTML/CSS/JS running inside a real browser engine. No
   Electron, no bundled Chromium.
3. **SQLite** stores tasks and settings in a single file inside the
   per-user OS data directory.

Startup order (see `main()` in `app.py`):

```
init_db()  ->  spawn Flask thread  ->  poll /api/settings until it 200s
           ->  webview.create_window(url=127.0.0.1:52735)
           ->  webview.start()  # blocks until the window closes
```

The polling step (`_wait_for_server`) matters. Without it, pywebview can
open the window before Flask has finished binding, and you get a blank
error page on first launch. Because the Flask thread is a **daemon**
thread, closing the window kills the whole process cleanly.

**Nuitka** then compiles this entire Python program into one native
executable per OS, bundling the interpreter, all dependencies, and the
`templates/` and `static/` folders. See [Building](#building-a-standalone-binary)
below.

---

## Directory layout

```
todo-app/
├── app.py                 # entry point: Flask app + pywebview launcher
├── build.py               # Nuitka build script (platform-aware)
├── requirements.txt       # pinned deps (Flask, pywebview, Nuitka, ...)
├── LICENSE                # MIT
├── utils/
│   ├── __init__.py        # marks utils/ as a package (no code)
│   └── database.py        # SQLite CRUD for tasks and settings
├── templates/
│   └── index.html         # the single page served at /
├── static/
│   ├── css/style.css      # design tokens + both themes
│   ├── js/app.js          # vanilla JS, fetch-based API client, DOM rendering
│   └── icons/
│       ├── app.ico        # app icon (used for Windows .exe metadata,
│       │                  #   and passed to Nuitka on macOS/Linux too;
│       │                  #   see the note in build.py)
│       ├── app.png        # PNG version, used for the splash screen
│       └── ui/*.png       # UI glyphs (add, edit, delete, calendar, ...)
└── screenshots/           # images referenced by this README
```

There is intentionally no `data/` folder in the repo. It is created at
first launch. See [Where user data lives](#where-user-data-lives).

---

## The pieces, in more detail

### `app.py`: entry point and web layer

Small file, and worth reading top-to-bottom before anything else. Three
things happen here:

- **Path resolution.** Before Flask starts, the app decides where its
  SQLite file should go. In development that is `./data/` next to the
  source; in a compiled build it is the per-user OS data directory. The
  switch is done by `_is_compiled()`, which compares `sys.argv[0]` (the
  launcher the user actually invoked) against `APP_NAME`. It deliberately
  does **not** use `sys.executable`, because in a Nuitka `--onefile`
  build that points at the temporary extracted `python.exe`, not at the
  real launcher.
- **Flask app + routes.** A single `Flask(__name__, ...)` with
  `template_folder` and `static_folder` set explicitly to paths under
  `ASSETS_DIR`. This is what lets the same code find its templates
  whether it is running from source or from Nuitka's temp extraction
  directory.
- **Startup.** `main()` initialises the DB, launches Flask in a daemon
  thread, polls until it responds, then opens the pywebview window.

### `utils/database.py`: persistence

Plain `sqlite3` from the standard library, no ORM. Notable choices:

- The module has a private `_DATA_DIR` module-level variable that is set
  once at startup by `app.py` via `db.set_data_dir(...)`. This keeps the
  database module ignorant of whether the app is running from source or
  from a compiled binary; it just gets told where to put the file.
- Every operation opens a fresh connection, uses it, and closes it.
  Simple, and safe for the low-volume single-writer use case.
- Connections enable **WAL** journal mode (`PRAGMA journal_mode=WAL`) and
  foreign keys (`PRAGMA foreign_keys=ON`).
- Rows come back as `sqlite3.Row` and are converted to plain dicts before
  leaving the module, so the Flask layer can `jsonify()` them directly.

Schema, created idempotently by `init_db()`:

**`tasks`**: `id`, `title`, `description`, `due_date`, `priority`
(`low` / `medium` / `high`, default `medium`), `category`, `completed`
(0/1), `created_at`, `updated_at` (both ISO strings from
`datetime.now().isoformat()`).

**`settings`**: a tiny key/value table. The only key currently used is
`theme` (`light` or `dark`), seeded to `light` on first run.

Task listing (`get_tasks`) applies optional `search`, `category`,
`priority`, `status` filters and always orders by
`completed ASC, due_date ASC, created_at DESC`, so active tasks sit on
top, soonest-due first, and completed tasks fall to the bottom.

### `templates/index.html`: the single page

One HTML file, four regions: a splash screen, a header (title + theme
toggle), a toolbar (search + three filter selects + add button), and the
task list. Two hidden overlays live at the bottom: the add/edit modal
and the delete-confirm dialog. Rendering of individual task cards is
done in JS, not in Jinja; the template only lays out the shell.

The `data-theme` attribute on `<body>` is set server-side from
`db.get_setting("theme")`, so the correct palette is applied before the
first paint (no flash of wrong theme).

An inline `<script>` at the bottom fades the splash screen out after a
hardcoded 5-second timeout. If you fork this, that value is the first
thing you will want to tune.

### `static/js/app.js`: the frontend

Vanilla JavaScript, no framework. All DOM references are grabbed once at
the top of the file. Everything else is a small pile of functions:

- `api(path, options)`: thin `fetch` wrapper that assumes JSON.
- `renderTask(task)`: builds one task card via `createElement`. This is
  done imperatively rather than via `innerHTML` so user content (title,
  description, category) is inserted with `textContent` and cannot
  inject markup.
- `loadTasks()`: reads the current filter/search state, hits
  `GET /api/tasks?...`, and re-renders. Called after every mutation.
- Search input is debounced at 250 ms; filter selects trigger
  `loadTasks()` immediately on change.
- The theme toggle flips `data-theme` on `<body>` and `PUT`s the new
  value to `/api/settings` so it persists.
- Delete uses a two-step flow: click delete on a card, confirm dialog
  opens and remembers the ID in `pendingDeleteId`, confirm button issues
  the `DELETE` and re-fetches. Escape and backdrop clicks close both
  modals.

### `static/css/style.css`: design tokens and two full themes

CSS custom properties define the design tokens (colours, borders,
shadows, priority accents). `:root` / `[data-theme="dark"]` and
`[data-theme="light"]` each define the full set, so theme switching is a
single attribute change on `<body>` with no reflow.

One nice trick worth calling out: all UI icons are single-tone PNGs, and
the light theme sets `--icon-filter: brightness(0)` while the dark theme
sets `--icon-filter: none`. That way one icon set works for both themes.

### `build.py`: Nuitka compilation

Detects the current OS with `platform.system()` and builds the
appropriate Nuitka command line:

- Common flags: `--standalone --onefile`,
  `--include-data-dir=./templates=templates`,
  `--include-data-dir=./static=static`,
  `--nofollow-import-to=tkinter` (skips bundling Tk, which pywebview
  transitively references but this app never uses; keeps the binary
  smaller).
- Windows: `--windows-disable-console` (no console flash on launch),
  `--windows-icon-from-ico=static/icons/app.ico`.
- macOS: `--macos-disable-console`,
  `--macos-app-icon=static/icons/app.ico`.
- Linux: `--linux-icon=static/icons/app.ico`.

Output filename is `ToDo` (`.exe` suffix on Windows). Product metadata
comes from `APP_NAME` and `APP_VERSION` imported directly from `app.py`,
so the version lives in exactly one place.

---

## REST API

All endpoints are relative to `http://127.0.0.1:52735` and return JSON.
This is a localhost-only API. There is no auth and there is no CORS
layer, both by design.

### `GET /`
Serves `templates/index.html`, with the current theme injected into
`<body data-theme="...">`.

### `GET /api/tasks`
List tasks. Optional query parameters:

| Param      | Values                        | Effect                                 |
|------------|-------------------------------|----------------------------------------|
| `search`   | any string                    | Substring match on title OR description|
| `category` | exact string                  | Exact category match                   |
| `priority` | `low` \| `medium` \| `high`   | Exact priority match                   |
| `status`   | `active` \| `completed`       | `active` maps to `completed = 0`; `completed` maps to `completed = 1` |

Returns a JSON array of task objects, ordered
`completed ASC, due_date ASC, created_at DESC`.

### `POST /api/tasks`
Create a task. Body is JSON. Fields accepted: `title` (required,
non-empty after trim), `description`, `due_date`, `priority`,
`category`. Returns the created task and `201`. Returns
`{"error": "Title is required"}` and `400` if `title` is missing or
blank.

### `PUT /api/tasks/<int:task_id>`
Update a task. Any subset of `title`, `description`, `due_date`,
`priority`, `category`, `completed` may be provided; omitted fields keep
their current value. Returns the updated task, or `404` if the ID does
not exist.

### `DELETE /api/tasks/<int:task_id>`
Delete a task. Returns `{"ok": true}`, or `404` if the ID does not exist.

### `GET /api/categories`
Return a sorted list of unique, non-empty category strings currently in
use across all tasks. Used by the frontend to populate the category
filter dropdown.

### `GET /api/settings`
Return `{"theme": "light" | "dark"}`.

### `PUT /api/settings`
Update settings. The route currently only handles the `theme` key;
other keys in the body are ignored. Returns `{"ok": true}`.

---

## Running in development

**Requirements:** Python 3 with `venv`, and a C toolchain (only needed
later when you build with Nuitka; not required for `python app.py`). The
pinned dependencies use a modern Flask 3.x and pywebview 6.x, so Python
3.10 or newer is a safe target.

```bash
# 1. Virtual environment
python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

# 2. Dependencies
pip install -r requirements.txt

# 3. Run
python app.py
```

The database is created at `./data/todo_app.db` on first launch.

**Note on the port.** The app binds to `127.0.0.1:52735` unconditionally.
If that port is already in use (another dev instance, another app),
Flask will fail to start. There is no port-collision handling. If you
plan to run multiple instances, edit `PORT` in `app.py`.

---

## Building a standalone binary

Each OS produces its own binary. A build made on Windows will not run on
macOS or Linux, and vice-versa. Always build on the target platform.

### Prerequisites

Nuitka is already in `requirements.txt`. You additionally need a C
compiler:

| Platform | Install                                                                    |
|----------|----------------------------------------------------------------------------|
| Windows  | Visual Studio Build Tools ("Desktop development with C++" workload), or MinGW64 |
| macOS    | Xcode Command Line Tools (`xcode-select --install`)                        |
| Linux    | `sudo apt install gcc patchelf` (Debian / Ubuntu)                          |

### Build

```bash
python build.py
```

`build.py` prints the exact Nuitka command it is running, then runs it.
First build takes a while (Nuitka compiles CPython + every dependency to
C); subsequent builds are faster thanks to Nuitka's cache.

### Output

| Platform | Result file (in the project root) |
|----------|-----------------------------------|
| Windows  | `ToDo.exe`                        |
| macOS    | `ToDo`                            |
| Linux    | `ToDo`                            |

### Platform notes

**Windows.** The `.exe` is unsigned and may trigger a SmartScreen
warning on first launch. To ship a proper installer, wrap the binary
with [Inno Setup](https://jrsoftware.org/isinfo.php). It is free,
simple, and produces a single `.exe` installer with Start Menu shortcuts
and clean uninstall.

**macOS.** pywebview uses WebKit here. To ship a real `.app` bundle
instead of a bare binary, wrap `ToDo` in a minimal bundle structure and
add an `Info.plist`:

```
ToDo.app/
└── Contents/
    ├── MacOS/
    │   └── ToDo
    └── Info.plist
```

**Linux.** pywebview needs WebKitGTK at runtime; install it on the
target machine before running:

```bash
sudo apt install python3-gi gir1.2-webkit2-4.1   # Debian / Ubuntu
```

The Nuitka `--onefile` output on Linux is a self-extracting binary in
the same spirit as an AppImage.

---

## Where user data lives

The database file (`todo_app.db`) is created on first launch. Its
location depends on how the app is running:

| Environment                     | Location                                              |
|---------------------------------|-------------------------------------------------------|
| Development (`python app.py`)   | `./data/todo_app.db` (next to the source)             |
| Windows, compiled               | `%APPDATA%\ToDo\todo_app.db`                          |
| macOS, compiled                 | `~/Library/Application Support/ToDo/todo_app.db`      |
| Linux, compiled                 | `$XDG_DATA_HOME/ToDo/todo_app.db` (fallback: `~/.local/share/ToDo/todo_app.db`) |

Why the split: Nuitka's `--onefile` mode extracts the app into a
temporary directory on every launch and wipes it on exit. Anything
written next to the binary would disappear when the user closes the
window. The per-user OS data directory is the right home for persistent
state, and it also plays nicely with OS-level backup tools.

---

## Environment variables the app reads

The application itself has **no configuration env vars**. The only OS
environment variables it touches are the ones that locate the per-user
data directory in a compiled build:

| Variable         | Read on   | Used for                                                     |
|------------------|-----------|--------------------------------------------------------------|
| `APPDATA`        | Windows   | Base of the per-user data directory (`%APPDATA%\ToDo\...`)   |
| `XDG_DATA_HOME`  | Linux     | Base of the per-user data directory (falls back to `~/.local/share`) |

---

## Tests

There are none. If you plan to build on this project, the surface that
would most benefit from tests is `utils/database.py`. It is pure,
side-effectful only through the SQLite file, and easy to point at a
temp directory with `set_data_dir(tmpdir)`.

---

## Known rough edges

- **Fixed port, no fallback.** `127.0.0.1:52735` is hardcoded. Port
  collisions cause a startup failure with no user-friendly message.
- **Splash screen is time-based, not readiness-based.**
  `templates/index.html` fades the splash after 5 seconds regardless of
  whether the data has loaded. Fine on fast machines, jarring on slow
  ones. A readiness-based fade would hook into the resolution of the
  first `loadTasks()` call in `app.js`.
- **No pagination on `GET /api/tasks`.** All tasks are returned every
  call. Fine for a personal to-do list; not fine at 10 000 rows.
- **Every DB call opens a new connection.** Cheap on SQLite, but a
  connection pool or a request-scoped connection would be more idiomatic
  if the app grows.
- **`PUT /api/settings` only handles `theme`.** Any other keys in the
  body are silently ignored.

---

## License

MIT. See [LICENSE](./LICENSE).
