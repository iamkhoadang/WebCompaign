import logging
import sqlite3
from pathlib import Path

from werkzeug.security import check_password_hash

DATABASE_PATH = Path(__file__).resolve().parent.parent / "data" / "challenge.db"


class AccountDataError(Exception):
    """The challenge database cannot be safely read."""


def _connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database():
    try:
        if not DATABASE_PATH.exists():
            raise FileNotFoundError("challenge.db is missing")
        with _connection() as connection:
            connection.execute("SELECT id FROM users LIMIT 1")
            connection.execute("SELECT id FROM campaigns LIMIT 1")
    except (OSError, sqlite3.Error) as error:
        logging.error("Cannot initialize challenge database: %s", error)
        raise AccountDataError from error


def _public_user(row):
    return {key: row[key] for key in ("id", "username", "display_name", "role", "active")}


def load_users():
    try:
        initialize_database()
        with _connection() as connection:
            return [_public_user(row) for row in connection.execute("SELECT id, username, display_name, role, active FROM users ORDER BY id")]
    except sqlite3.Error as error:
        logging.error("Cannot load challenge accounts: %s", error)
        raise AccountDataError from error


def authenticate_user(username, password):
    try:
        initialize_database()
        with _connection() as connection:
            row = connection.execute(
                "SELECT id, username, password_hash, display_name, role, active FROM users WHERE username = ? COLLATE NOCASE",
                ((username or "").strip(),),
            ).fetchone()
        return _public_user(row) if row and check_password_hash(row["password_hash"], password or "") else None
    except sqlite3.Error as error:
        logging.error("Cannot authenticate challenge account: %s", error)
        raise AccountDataError from error


def get_user_by_id(user_id):
    try:
        initialize_database()
        with _connection() as connection:
            row = connection.execute("SELECT id, username, display_name, role, active FROM users WHERE id = ?", (user_id,)).fetchone()
        return _public_user(row) if row else None
    except sqlite3.Error as error:
        logging.error("Cannot read challenge account: %s", error)
        raise AccountDataError from error
