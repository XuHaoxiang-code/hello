import os
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path


def get_database_path(database_path: str | Path | None = None) -> Path:
    if database_path is not None:
        return Path(database_path)
    return Path(os.environ.get("HELLO_DB_PATH", "courses.db"))


def _connect(database_path: str | Path | None = None) -> sqlite3.Connection:
    connection = sqlite3.connect(get_database_path(database_path))
    connection.row_factory = sqlite3.Row
    return connection


def init_db(database_path: str | Path | None = None) -> None:
    with closing(_connect(database_path)) as connection, connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS courses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                teacher TEXT NOT NULL,
                credits REAL NOT NULL CHECK (credits > 0),
                hours INTEGER CHECK (
                    hours IS NULL OR (typeof(hours) = 'integer' AND hours > 0)
                ),
                remark TEXT NOT NULL DEFAULT '',
                created_at TEXT
            )
            """
        )
        columns = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(courses)")
        }
        if "hours" not in columns:
            connection.execute(
                """
                ALTER TABLE courses ADD COLUMN hours INTEGER CHECK (
                    hours IS NULL OR (typeof(hours) = 'integer' AND hours > 0)
                )
                """
            )
        if "remark" not in columns:
            connection.execute(
                "ALTER TABLE courses ADD COLUMN remark TEXT NOT NULL DEFAULT ''"
            )
        if "created_at" not in columns:
            connection.execute("ALTER TABLE courses ADD COLUMN created_at TEXT")

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL COLLATE NOCASE UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )


def list_courses(
    database_path: str | Path | None = None, keyword: str = ""
) -> list[sqlite3.Row]:
    keyword = keyword.strip()
    query = "SELECT id, name, teacher, credits, hours, remark, created_at FROM courses"
    parameters: tuple[str, ...] = ()
    if keyword:
        escaped = (
            keyword.replace("!", "!!").replace("%", "!%").replace("_", "!_")
        )
        pattern = f"%{escaped}%"
        query += """
            WHERE name LIKE ? ESCAPE '!'
               OR teacher LIKE ? ESCAPE '!'
               OR remark LIKE ? ESCAPE '!'
        """
        parameters = (pattern, pattern, pattern)
    query += " ORDER BY id"

    with closing(_connect(database_path)) as connection:
        return connection.execute(query, parameters).fetchall()


def get_course(
    course_id: int, database_path: str | Path | None = None
) -> sqlite3.Row | None:
    with closing(_connect(database_path)) as connection:
        return connection.execute(
            """
            SELECT id, name, teacher, credits, hours, remark, created_at
            FROM courses
            WHERE id = ?
            """,
            (course_id,),
        ).fetchone()


def create_course(
    database_path: str | Path | None,
    name: str,
    teacher: str,
    credits: float,
    hours: int,
    remark: str = "",
) -> int:
    created_at = datetime.now().astimezone().isoformat(
        sep=" ", timespec="seconds"
    )
    with closing(_connect(database_path)) as connection, connection:
        cursor = connection.execute(
            """
            INSERT INTO courses (name, teacher, credits, hours, remark, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (name, teacher, credits, hours, remark, created_at),
        )
        return cursor.lastrowid


def update_course(
    course_id: int,
    database_path: str | Path | None,
    name: str,
    teacher: str,
    credits: float,
    hours: int,
    remark: str = "",
) -> bool:
    with closing(_connect(database_path)) as connection, connection:
        cursor = connection.execute(
            """
            UPDATE courses
            SET name = ?, teacher = ?, credits = ?, hours = ?, remark = ?
            WHERE id = ?
            """,
            (name, teacher, credits, hours, remark, course_id),
        )
        return cursor.rowcount > 0


def delete_course(
    course_id: int, database_path: str | Path | None = None
) -> bool:
    with closing(_connect(database_path)) as connection, connection:
        cursor = connection.execute(
            "DELETE FROM courses WHERE id = ?", (course_id,)
        )
        return cursor.rowcount > 0


def create_user(
    database_path: str | Path | None,
    username: str,
    password_hash: str,
) -> int:
    created_at = datetime.now().astimezone().isoformat(
        sep=" ", timespec="seconds"
    )
    with closing(_connect(database_path)) as connection, connection:
        cursor = connection.execute(
            """
            INSERT INTO users (username, password_hash, created_at)
            VALUES (?, ?, ?)
            """,
            (username, password_hash, created_at),
        )
        return cursor.lastrowid


def get_user_by_username(
    username: str, database_path: str | Path | None = None
) -> sqlite3.Row | None:
    with closing(_connect(database_path)) as connection:
        return connection.execute(
            """
            SELECT id, username, password_hash, created_at
            FROM users
            WHERE username = ? COLLATE NOCASE
            """,
            (username,),
        ).fetchone()


def get_user_by_id(
    user_id: int, database_path: str | Path | None = None
) -> sqlite3.Row | None:
    with closing(_connect(database_path)) as connection:
        return connection.execute(
            """
            SELECT id, username, password_hash, created_at
            FROM users
            WHERE id = ?
            """,
            (user_id,),
        ).fetchone()
