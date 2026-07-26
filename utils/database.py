"""
utils/database.py — SQLite persistence for the To-Do app.

Handles CRUD for tasks and stores user settings (theme, etc.). The
database file location is resolved by app.py at startup and passed in
via set_data_dir(); this module doesn't need to know whether it's
running in dev or in a compiled binary.
"""

import os
import sqlite3
from datetime import datetime


# Set by app.py at startup via set_data_dir().
_DATA_DIR = None


def set_data_dir(path):
    """Called once by app.py to tell us where to store the database file."""
    global _DATA_DIR
    _DATA_DIR = path


def _db_path():
    """Full path to the SQLite database file."""
    if _DATA_DIR is None:
        # Standalone fallback (e.g. running this module directly for a
        # migration script). Sits next to the project root.
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        base = os.path.join(base, "data")
        os.makedirs(base, exist_ok=True)
    else:
        base = _DATA_DIR
    return os.path.join(base, "todo_app.db")


def _connect():
    """Open a new connection with sensible defaults."""
    conn = sqlite3.connect(_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    """Create tables on first run and seed default settings."""
    conn = _connect()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS tasks (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            title       TEXT    NOT NULL,
            description TEXT    DEFAULT '',
            due_date    TEXT    DEFAULT '',
            priority    TEXT    DEFAULT 'medium',
            category    TEXT    DEFAULT '',
            completed   INTEGER DEFAULT 0,
            created_at  TEXT    NOT NULL,
            updated_at  TEXT    NOT NULL
        );

        CREATE TABLE IF NOT EXISTS settings (
            key   TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
    """)

    # Seed default theme if settings is empty.
    if conn.execute("SELECT COUNT(*) FROM settings").fetchone()[0] == 0:
        conn.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?)",
            ("theme", "light"),
        )

    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# Tasks
# ---------------------------------------------------------------------------

def get_tasks(search="", category="", priority="", status=""):
    """
    Fetch tasks with optional filters.

    search   : substring match against title or description
    category : exact category match
    priority : 'low' | 'medium' | 'high'
    status   : 'active' | 'completed'
    """
    query = "SELECT * FROM tasks WHERE 1=1"
    params = []

    if search:
        query += " AND (title LIKE ? OR description LIKE ?)"
        wildcard = f"%{search}%"
        params.extend([wildcard, wildcard])
    if category:
        query += " AND category = ?"
        params.append(category)
    if priority:
        query += " AND priority = ?"
        params.append(priority)
    if status == "completed":
        query += " AND completed = 1"
    elif status == "active":
        query += " AND completed = 0"

    query += " ORDER BY completed ASC, due_date ASC, created_at DESC"

    conn = _connect()
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_task(task_id):
    """Fetch a single task by ID, or None."""
    conn = _connect()
    row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def create_task(data):
    """Insert a new task and return its full dict representation."""
    now = datetime.now().isoformat()
    conn = _connect()
    cursor = conn.execute(
        """INSERT INTO tasks (title, description, due_date, priority, category,
                              completed, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, 0, ?, ?)""",
        (
            data.get("title", "").strip(),
            data.get("description", "").strip(),
            data.get("due_date", ""),
            data.get("priority", "medium"),
            data.get("category", "").strip(),
            now,
            now,
        ),
    )
    conn.commit()
    task = get_task(cursor.lastrowid)
    conn.close()
    return task


def update_task(task_id, data):
    """Update an existing task. Returns the updated task, or None if missing."""
    existing = get_task(task_id)
    if not existing:
        return None

    now = datetime.now().isoformat()
    conn = _connect()
    conn.execute(
        """UPDATE tasks
              SET title       = ?,
                  description = ?,
                  due_date    = ?,
                  priority    = ?,
                  category    = ?,
                  completed   = ?,
                  updated_at  = ?
            WHERE id = ?""",
        (
            data.get("title", existing["title"]).strip(),
            data.get("description", existing["description"]).strip(),
            data.get("due_date", existing["due_date"]),
            data.get("priority", existing["priority"]),
            data.get("category", existing["category"]).strip(),
            data.get("completed", existing["completed"]),
            now,
            task_id,
        ),
    )
    conn.commit()
    task = get_task(task_id)
    conn.close()
    return task


def delete_task(task_id):
    """Delete a task. Returns True if a row was removed."""
    conn = _connect()
    cursor = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    conn.commit()
    conn.close()
    return cursor.rowcount > 0


def get_categories():
    """Return a sorted list of unique, non-empty category strings."""
    conn = _connect()
    rows = conn.execute(
        "SELECT DISTINCT category FROM tasks WHERE category != '' ORDER BY category"
    ).fetchall()
    conn.close()
    return [r["category"] for r in rows]


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

def get_setting(key):
    """Read a single setting value, or None."""
    conn = _connect()
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    conn.close()
    return row["value"] if row else None


def set_setting(key, value):
    """Upsert a setting."""
    conn = _connect()
    conn.execute(
        "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
        (key, value),
    )
    conn.commit()
    conn.close()
