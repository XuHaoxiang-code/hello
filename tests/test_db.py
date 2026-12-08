import sqlite3
from datetime import datetime

from hello.db import (
    create_course,
    delete_course,
    get_course,
    init_db,
    list_courses,
    update_course,
)


def test_course_crud(tmp_path):
    database_path = tmp_path / "courses.db"
    init_db(database_path)
    init_db(database_path)

    assert list_courses(database_path) == []

    course_id = create_course(
        database_path, "操作系统", "张老师", 3.5, 64, "核心课程"
    )
    course = get_course(course_id, database_path)
    assert course is not None
    assert course["name"] == "操作系统"
    assert course["teacher"] == "张老师"
    assert course["credits"] == 3.5
    assert course["hours"] == 64
    assert course["remark"] == "核心课程"
    assert datetime.fromisoformat(course["created_at"]).tzinfo is not None
    created_at = course["created_at"]

    assert update_course(
        course_id, database_path, "操作系统", "李老师", 4, 48, "更新备注"
    )
    course = get_course(course_id, database_path)
    assert course["credits"] == 4
    assert course["hours"] == 48
    assert course["remark"] == "更新备注"
    assert course["created_at"] == created_at
    assert len(list_courses(database_path)) == 1

    assert delete_course(course_id, database_path)
    assert get_course(course_id, database_path) is None
    assert not update_course(
        course_id, database_path, "课程", "教师", 2, 16, ""
    )
    assert not delete_course(course_id, database_path)


def test_course_values_are_parameterized(tmp_path):
    database_path = tmp_path / "courses.db"
    init_db(database_path)
    name = "SQL'); DROP TABLE courses; --"

    course_id = create_course(database_path, name, "王老师", 2, 32, "引号 '")

    assert get_course(course_id, database_path)["name"] == name
    assert len(list_courses(database_path)) == 1


def test_search_courses_by_name_teacher_and_remark(tmp_path):
    database_path = tmp_path / "courses.db"
    init_db(database_path)
    create_course(database_path, "操作系统", "张老师", 3.5, 64, "进程与内存")
    create_course(database_path, "数据结构", "李老师", 3, 48, "算法基础")
    wildcard_id = create_course(
        database_path, "100% 覆盖", "王老师", 2, 32, "SQL_事务"
    )

    assert [row["name"] for row in list_courses(database_path, " 操作 ")] == [
        "操作系统"
    ]
    assert [row["name"] for row in list_courses(database_path, "李老师")] == [
        "数据结构"
    ]
    assert [row["name"] for row in list_courses(database_path, "算法")] == [
        "数据结构"
    ]
    assert len(list_courses(database_path, "数据")) == 1
    assert list_courses(database_path, "不存在") == []
    assert [row["id"] for row in list_courses(database_path, "%")] == [
        wildcard_id
    ]
    assert [row["id"] for row in list_courses(database_path, "_事务")] == [
        wildcard_id
    ]
    assert list_courses(database_path, "' OR 1=1 --") == []


def test_init_db_preserves_legacy_courses(tmp_path):
    database_path = tmp_path / "courses.db"
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            """
            CREATE TABLE courses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                teacher TEXT NOT NULL,
                credits REAL NOT NULL CHECK (credits > 0)
            )
            """
        )
        connection.execute(
            "INSERT INTO courses (name, teacher, credits) VALUES (?, ?, ?)",
            ("旧课程", "旧教师", 2.5),
        )

    init_db(database_path)
    init_db(database_path)

    course = list_courses(database_path)[0]
    assert course["name"] == "旧课程"
    assert course["teacher"] == "旧教师"
    assert course["credits"] == 2.5
    assert course["hours"] is None
    assert course["remark"] == ""
    assert course["created_at"] is None
