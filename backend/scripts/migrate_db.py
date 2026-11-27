"""Safe backup-based schema migration for Kavach-Net SQLite database.

Creates a consistent SQLite backup before applying any schema updates and
verifies that existing complaint records remain intact.
"""

from datetime import datetime, timezone
import os
import sqlite3
import sys

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)


def backup_sqlite_db(db_path: str, backup_dir: str) -> str:
    """Create a consistent backup copy of an existing SQLite database."""
    os.makedirs(backup_dir, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    backup_path = os.path.join(backup_dir, f"kavach_backup_{timestamp}.db")

    source_conn = sqlite3.connect(db_path)
    dest_conn = sqlite3.connect(backup_path)
    try:
        source_conn.backup(dest_conn)
    finally:
        dest_conn.close()
        source_conn.close()
    return backup_path


def migrate() -> None:
    """Back up kavach.db (if present) and safely create missing tables."""
    instance_dir = os.path.join(BACKEND_DIR, "instance")
    db_path = os.path.join(instance_dir, "kavach.db")
    backup_dir = os.path.join(instance_dir, "backups")

    complaints_before = None
    if os.path.exists(db_path):
        conn = sqlite3.connect(db_path)
        try:
            tables = {
                row[0]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            if "complaints" in tables:
                complaints_before = conn.execute(
                    "SELECT COUNT(*) FROM complaints"
                ).fetchone()[0]
        finally:
            conn.close()

        backup_path = backup_sqlite_db(db_path, backup_dir)
        print(f"Backup created at: {backup_path}")

    from app import create_app
    from app.extensions import db

    app = create_app()
    with app.app_context():
        db.create_all()

    conn = sqlite3.connect(db_path)
    try:
        conn.execute("PRAGMA foreign_keys=ON")
        tables_after = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        complaints_after = conn.execute(
            "SELECT COUNT(*) FROM complaints"
        ).fetchone()[0]
        fk_violations = conn.execute("PRAGMA foreign_key_check").fetchall()
    finally:
        conn.close()

    if complaints_before is not None and complaints_after != complaints_before:
        raise RuntimeError(
            f"Complaint count mismatch after migration: "
            f"before={complaints_before}, after={complaints_after}"
        )
    if fk_violations:
        raise RuntimeError(f"Foreign key violations detected: {fk_violations}")

    print(f"Tables present: {sorted(tables_after)}")
    print(f"Existing complaints preserved: {complaints_after}")


if __name__ == "__main__":
    migrate()
