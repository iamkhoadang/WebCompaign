import sqlite3

from .auth_service import DATABASE_PATH


def _connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def get_campaigns():
    with _connection() as connection:
        return [dict(row) for row in connection.execute("SELECT id, name, status, description FROM campaigns ORDER BY display_order")]


def get_campaign(campaign_id):
    with _connection() as connection:
        row = connection.execute("SELECT id, name, status, description FROM campaigns WHERE id = ?", (campaign_id,)).fetchone()
    return dict(row) if row else None
