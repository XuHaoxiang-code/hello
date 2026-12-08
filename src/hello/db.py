import os
import sqlite3
from contextlib import closing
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
                credits REAL NOT NULL CHECK (credits > 0)
            )
            """
        )


def list_courses(database_path: str | Path | None = None) -> list[sqlite3.Row]:
    with closing(_connect(database_path)) as connection:
        return connection.execute(
            "SELECT id, name, teacher, credits FROM courses ORDER BY id"
        ).fetchall()


def get_course(
    course_id: int, database_path: str | Path | None = None
) -> sqlite3.Row | None:
    with closing(_connect(database_path)) as connection:
        return connection.execute(
            "SELECT id, name, teacher, credits FROM courses WHERE id = ?",
            (course_id,),
        ).fetchone()


def create_course(
    database_path: str | Path | None,
    name: str,
    teacher: str,
    credits: float,
) -> int:
    with closing(_connect(database_path)) as connection, connection:
        cursor = connection.execute(
            "INSERT INTO courses (name, teacher, credits) VALUES (?, ?, ?)",
            (name, teacher, credits),
        )
        return cursor.lastrowid


def update_course(
    course_id: int,
    database_path: str | Path | None,
    name: str,
    teacher: str,
    credits: float,
) -> bool:
    with closing(_connect(database_path)) as connection, connection:
        cursor = connection.execute(
            """
            UPDATE courses
            SET name = ?, teacher = ?, credits = ?
            WHERE id = ?
            """,
            (name, teacher, credits, course_id),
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
