"""
app.py — Entry point for the To-Do desktop application.

Starts a Flask server on a fixed local port, then opens a pywebview
window pointed at it. The Flask server handles all API routes and
serves the single-page frontend.
"""

import os
import sys
import time
import threading
import urllib.request
import urllib.error

from flask import Flask, jsonify, render_template, request
import webview

from utils import database as db

APP_NAME = "ToDo"
APP_VERSION = "1.0.0"
PORT = 52735


# ---------------------------------------------------------------------------
# Path resolution
# ---------------------------------------------------------------------------

def _is_compiled():
    """
    True if we're running from the compiled binary (Nuitka onefile).

    We can't check sys.executable because in a Nuitka onefile build it
    points to the temporary extracted interpreter (`python.exe`), not to
    our launcher. sys.argv[0] IS the launcher the user actually invoked.
    """
    launcher = os.path.splitext(os.path.basename(sys.argv[0] or ""))[0]
    return launcher.lower() == APP_NAME.lower()


def _user_data_dir():
    """Per-user, per-OS location for persistent app data."""
    if sys.platform == "win32":
        base = os.environ["APPDATA"]
    elif sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Application Support")
    else:
        base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(base, APP_NAME)


def _resolve_data_dir():
    """
    Where the SQLite database lives.

    Compiled build : per-user OS data directory (survives Nuitka's
                     onefile temp-extraction cleanup on exit).
                       Windows : %APPDATA%\\ToDo
                       macOS   : ~/Library/Application Support/ToDo
                       Linux   : ~/.local/share/ToDo

    Development    : ./data/ next to the project root, so the db stays
                     with the source tree and is easy to gitignore.
    """
    if _is_compiled():
        return _user_data_dir()
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


# Flask assets live next to app.py in dev, and inside Nuitka's temp
# extraction folder in a compiled build. Either way it's __file__'s dir.
ASSETS_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = _resolve_data_dir()

os.makedirs(DATA_DIR, exist_ok=True)
db.set_data_dir(DATA_DIR)


# ---------------------------------------------------------------------------
# Flask setup
# ---------------------------------------------------------------------------

app = Flask(
    __name__,
    template_folder=os.path.join(ASSETS_DIR, "templates"),
    static_folder=os.path.join(ASSETS_DIR, "static"),
)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    """Serve the main (and only) HTML page."""
    theme = db.get_setting("theme") or "light"
    return render_template("index.html", theme=theme)


@app.route("/api/tasks", methods=["GET"])
def list_tasks():
    """List tasks with optional filters: search, category, priority, status."""
    tasks = db.get_tasks(
        search=request.args.get("search", ""),
        category=request.args.get("category", ""),
        priority=request.args.get("priority", ""),
        status=request.args.get("status", ""),
    )
    return jsonify(tasks)


@app.route("/api/tasks", methods=["POST"])
def create_task():
    """Create a new task."""
    data = request.get_json(force=True)
    if not data.get("title", "").strip():
        return jsonify({"error": "Title is required"}), 400
    return jsonify(db.create_task(data)), 201


@app.route("/api/tasks/<int:task_id>", methods=["PUT"])
def update_task(task_id):
    """Update an existing task."""
    task = db.update_task(task_id, request.get_json(force=True))
    if task is None:
        return jsonify({"error": "Task not found"}), 404
    return jsonify(task)


@app.route("/api/tasks/<int:task_id>", methods=["DELETE"])
def delete_task(task_id):
    """Delete a task."""
    if db.delete_task(task_id):
        return jsonify({"ok": True})
    return jsonify({"error": "Task not found"}), 404


@app.route("/api/categories", methods=["GET"])
def list_categories():
    """Return all unique task categories."""
    return jsonify(db.get_categories())


@app.route("/api/settings", methods=["GET"])
def get_settings():
    """Return current settings."""
    return jsonify({"theme": db.get_setting("theme") or "light"})


@app.route("/api/settings", methods=["PUT"])
def update_settings():
    """Update one or more settings."""
    data = request.get_json(force=True)
    if "theme" in data:
        db.set_setting("theme", data["theme"])
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# Startup
# ---------------------------------------------------------------------------

def _start_server():
    """Run Flask in a background daemon thread."""
    app.run(host="127.0.0.1", port=PORT, debug=False, use_reloader=False)


def _wait_for_server(timeout=5):
    """Poll Flask until it responds, so pywebview never opens too early."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/settings")
            return
        except (urllib.error.URLError, ConnectionError):
            time.sleep(0.1)


def main():
    db.init_db()

    threading.Thread(target=_start_server, daemon=True).start()
    _wait_for_server()

    webview.create_window(
        title="To-Do",
        url=f"http://127.0.0.1:{PORT}",
        width=520,
        height=720,
        min_size=(400, 500),
        background_color="#0e1015",   # Matches --bg-root (dark theme).
    )
    webview.start()


if __name__ == "__main__":
    main()
