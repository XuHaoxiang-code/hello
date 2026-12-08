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

    course_id = create_course(database_path, "操作系统", "张老师", 3.5)
    course = get_course(course_id, database_path)
    assert course is not None
    assert course["name"] == "操作系统"
    assert course["teacher"] == "张老师"
    assert course["credits"] == 3.5

    assert update_course(course_id, database_path, "操作系统", "李老师", 4)
    assert get_course(course_id, database_path)["credits"] == 4
    assert len(list_courses(database_path)) == 1

    assert delete_course(course_id, database_path)
    assert get_course(course_id, database_path) is None
    assert not update_course(course_id, database_path, "课程", "教师", 2)
    assert not delete_course(course_id, database_path)


def test_course_values_are_parameterized(tmp_path):
    database_path = tmp_path / "courses.db"
    init_db(database_path)
    name = "SQL'); DROP TABLE courses; --"

    course_id = create_course(database_path, name, "王老师", 2)

    assert get_course(course_id, database_path)["name"] == name
    assert len(list_courses(database_path)) == 1
