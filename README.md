# ToDo: A Cross-Platform Desktop To-Do List Manager

An open-source reference project demonstrating how to build lightweight,
modern-looking desktop applications using Python. The stack -- Flask for
backend logic, pywebview for native windowing, and Nuitka for compilation --
produces a single binary that runs on Windows, macOS, and Linux without
requiring Python on the end user's machine.

This repo is intended as an architectural reference. The to-do app itself is
fully functional, but the real value is the project structure, the
dev-to-distribution workflow, and the patterns for wiring a web-based UI to a
Python backend inside a native window. Fork it, study it, and use it as a
starting point for your own applications.

---

## Screenshots

| Empty state (light) | New task modal | Tasks (dark) |
|:---:|:---:|:---:|
| ![Empty state](screenshots/empty-light.png) | ![New task](screenshots/new-task-modal.png) | ![Tasks](screenshots/tasks-dark.png) |

---

## Features

- Add, edit, delete, and complete tasks.
- Due dates and priority levels (color-coded: high / medium / low).
- Category tags with a filter dropdown.
- Full-text search bar.
- Dark / light theme toggle -- persisted across restarts.
- Smooth CSS transitions on every interaction.
- SQLite-backed persistence.

---

## Architecture

```
app.py                 <- entry point: starts Flask in a thread, opens a pywebview window
build.py               <- compiles the project into a distributable binary with Nuitka
utils/
  __init__.py
  database.py          <- SQLite CRUD for tasks + settings
templates/
  index.html           <- single-page UI served by Flask
static/
  css/style.css        <- two full themes via CSS custom properties
  js/app.js            <- vanilla JS: fetch-based API calls, DOM rendering
  icons/
    app.ico            <- application icon (window titlebar + OS taskbar)
    app.png            <- application icon (PNG, used on macOS / Linux)
    ui/*.png           <- UI icons
data/                  <- SQLite database (dev only; compiled builds use the
                          per-user OS data directory — see "Where user data lives" below)
```

**How it works:** `app.py` launches a Flask HTTP server on `127.0.0.1:52735`
inside a daemon thread, then opens a pywebview native window pointed at that
address. The browser engine inside pywebview renders the HTML/CSS/JS frontend
while Flask handles all data through a small REST API backed by SQLite. When
the window is closed the daemon thread exits with it.

---

## Running in Development

### Prerequisites

- Python 3.10+

### Setup

```bash
# 1. Create and activate a virtual environment.
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate

# 2. Install dependencies.
pip install -r requirements.txt

# 3. Run the app.
python app.py
```

The SQLite database is created automatically at `data/todo_app.db` on first launch.

---

## Building a Standalone Binary

> **Important:** each OS produces its own binary. A build made on Windows will
> not run on macOS or Linux, and vice-versa. Always build on the target platform.

### Prerequisites

Nuitka is included in `requirements.txt`. You also need a C compiler:

| Platform | Install |
|----------|---------|
| Windows  | Visual Studio Build Tools ("Desktop development with C++" workload) or MinGW64 |
| macOS    | Xcode Command Line Tools (`xcode-select --install`) |
| Linux    | `sudo apt install gcc patchelf` (Debian/Ubuntu) |

### Build

```bash
python build.py
```

`build.py` detects the current OS and runs Nuitka with the correct flags.
The result is a single self-contained binary -- no Python installation needed
on the target machine.

### Output location and naming

| Platform | Output file |
|----------|-------------|
| Windows  | `ToDo.exe` in the project root |
| macOS    | `ToDo` in the project root |
| Linux    | `ToDo` in the project root |

### Platform-specific notes

**Windows**

The binary may trigger a SmartScreen warning on first run because it is
unsigned. This is expected for self-distributed unsigned executables.

To go further and ship a proper Windows installer, use
[Inno Setup](https://jrsoftware.org/isinfo.php). Point it at `ToDo.exe` and
it will produce a single `.exe` installer that handles install/uninstall,
Start Menu shortcuts, and optional desktop icons. Inno Setup is free, has a
GUI wizard to get started, and the resulting installer will also clear the
SmartScreen warning after enough users run it (reputation-based).

**macOS**

pywebview uses WebKit on macOS. To distribute a proper `.app` bundle with a
dock icon, wrap the binary in a minimal `.app` folder structure:

```
ToDo.app/
  Contents/
    MacOS/
      ToDo          <- the compiled binary
    Info.plist
```

**Linux**

pywebview requires WebKitGTK. Install it before running or distributing:

```bash
sudo apt install python3-gi gir1.2-webkit2-4.1   # Debian / Ubuntu
```

The `--onefile` Nuitka output on Linux is a self-extracting binary similar
to an AppImage.

---

## Where user data lives

The SQLite database (`todo_app.db`) is created automatically on first launch.
Its location depends on how the app is being run:

| Environment | Location |
|-------------|----------|
| Development (`python app.py`) | `./data/todo_app.db` in the project root |
| Windows (compiled)            | `%APPDATA%\ToDo\todo_app.db` |
| macOS (compiled)              | `~/Library/Application Support/ToDo/todo_app.db` |
| Linux (compiled)              | `~/.local/share/ToDo/todo_app.db` (or `$XDG_DATA_HOME/ToDo/`) |

Compiled builds cannot store data next to the binary because Nuitka's
`--onefile` mode extracts the app into a temporary directory that gets
wiped on exit — anything written there would be lost. The per-user OS
data directory is the correct home for persistent state.

---

## License

MIT -- see [LICENSE](./LICENSE).
