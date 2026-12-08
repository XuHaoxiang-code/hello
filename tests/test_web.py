import pytest
from fastapi.testclient import TestClient

from hello.db import create_course, get_course, list_courses
from hello.web import create_app


@pytest.fixture
def database_path(tmp_path):
    return tmp_path / "courses.db"


@pytest.fixture
def client(database_path):
    with TestClient(create_app(database_path)) as test_client:
        yield test_client


def test_list_home_page_and_static_file(client):
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/courses"

    response = client.get("/courses")
    assert response.status_code == 200
    assert "暂无课程" in response.text
    assert client.get("/static/style.css").status_code == 200


def test_create_course(client, database_path):
    response = client.post(
        "/courses",
        data={"name": " 操作系统 ", "teacher": " 张老师 ", "credits": "3.5"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    courses = list_courses(database_path)
    assert len(courses) == 1
    assert courses[0]["name"] == "操作系统"
    assert courses[0]["teacher"] == "张老师"
    assert courses[0]["credits"] == 3.5
    assert "操作系统" in client.get("/courses").text


@pytest.mark.parametrize(
    ("data", "error"),
    [
        ({"name": "", "teacher": "张老师", "credits": "3"}, "请输入课程名称"),
        ({"name": "课程", "teacher": " ", "credits": "3"}, "请输入授课教师"),
        ({"name": "课程", "teacher": "张老师", "credits": "abc"}, "学分必须是数字"),
        ({"name": "课程", "teacher": "张老师", "credits": "0"}, "有效数字"),
        ({"name": "课程", "teacher": "张老师", "credits": "-1"}, "有效数字"),
        ({"name": "课程", "teacher": "张老师", "credits": "nan"}, "有效数字"),
        ({"name": "课程", "teacher": "张老师", "credits": "inf"}, "有效数字"),
    ],
)
def test_invalid_course_is_rejected(client, database_path, data, error):
    response = client.post("/courses", data=data)

    assert response.status_code == 400
    assert error in response.text
    assert list_courses(database_path) == []


def test_edit_course_and_keep_database_on_invalid_input(client, database_path):
    course_id = create_course(database_path, "数据结构", "李老师", 3)

    assert client.get(f"/courses/{course_id}/edit").status_code == 200
    response = client.post(
        f"/courses/{course_id}",
        data={"name": "数据结构", "teacher": "王老师", "credits": "4"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert get_course(course_id, database_path)["teacher"] == "王老师"
    assert get_course(course_id, database_path)["credits"] == 4

    response = client.post(
        f"/courses/{course_id}",
        data={"name": "被修改的名称", "teacher": "王老师", "credits": "-2"},
    )
    assert response.status_code == 400
    assert 'value="被修改的名称"' in response.text
    assert get_course(course_id, database_path)["name"] == "数据结构"
    assert get_course(course_id, database_path)["credits"] == 4


def test_delete_requires_confirmation_and_post(client, database_path):
    course_id = create_course(database_path, "数据库原理", "赵老师", 2)

    response = client.get(f"/courses/{course_id}/delete")
    assert response.status_code == 200
    assert "确认删除" in response.text
    assert get_course(course_id, database_path) is not None

    response = client.post(f"/courses/{course_id}/delete", follow_redirects=False)
    assert response.status_code == 303
    assert get_course(course_id, database_path) is None


def test_missing_courses_and_unsupported_method_return_errors(client):
    assert client.get("/courses/999/edit").status_code == 404
    assert client.get("/courses/999/delete").status_code == 404
    assert client.post(
        "/courses/999",
        data={"name": "课程", "teacher": "教师", "credits": "2"},
    ).status_code == 404
    assert client.post("/courses/999/delete").status_code == 404
    assert client.get("/courses/1").status_code == 405
    assert client.get("/courses/not-an-id/edit").status_code == 422


def test_course_content_is_html_escaped(client, database_path):
    name = '<script>alert("x")</script>'
    create_course(database_path, name, "<b>张老师</b>", 3)

    response = client.get("/courses")

    assert name not in response.text
    assert "&lt;script&gt;" in response.text
    assert "&lt;b&gt;张老师&lt;/b&gt;" in response.text
