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
        credentials = {
            "username": "course_admin",
            "password": "password123",
            "password_confirm": "password123",
        }
        assert test_client.post(
            "/register", data=credentials, follow_redirects=False
        ).status_code == 303
        assert test_client.post(
            "/login", data=credentials, follow_redirects=False
        ).status_code == 303
        yield test_client


def course_data(**overrides):
    data = {
        "name": "课程",
        "teacher": "张老师",
        "credits": "3",
        "hours": "32",
        "remark": "课程备注",
    }
    data.update(overrides)
    return data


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
        data=course_data(
            name=" 操作系统 ",
            teacher=" 张老师 ",
            credits="3.5",
            hours="64",
            remark=" 核心课程 ",
        ),
        follow_redirects=False,
    )

    assert response.status_code == 303
    courses = list_courses(database_path)
    assert len(courses) == 1
    assert courses[0]["name"] == "操作系统"
    assert courses[0]["teacher"] == "张老师"
    assert courses[0]["credits"] == 3.5
    assert courses[0]["hours"] == 64
    assert courses[0]["remark"] == "核心课程"
    assert courses[0]["created_at"]
    page = client.get("/courses").text
    assert "操作系统" in page
    assert "核心课程" in page
    assert courses[0]["created_at"] in page


@pytest.mark.parametrize(
    ("data", "error"),
    [
        (course_data(name=""), "请输入课程名称"),
        (course_data(teacher=" "), "请输入授课教师"),
        (course_data(credits="abc"), "学分必须是数字"),
        (course_data(credits="0"), "有效数字"),
        (course_data(credits="-1"), "有效数字"),
        (course_data(credits="nan"), "有效数字"),
        (course_data(credits="inf"), "有效数字"),
        (course_data(hours=""), "学时必须是正整数"),
        (course_data(hours="0"), "学时必须是正整数"),
        (course_data(hours="-1"), "学时必须是正整数"),
        (course_data(hours="1.5"), "学时必须是正整数"),
        (course_data(hours="abc"), "学时必须是正整数"),
    ],
)
def test_invalid_course_is_rejected(client, database_path, data, error):
    response = client.post("/courses", data=data)

    assert response.status_code == 400
    assert error in response.text
    assert list_courses(database_path) == []


def test_invalid_hours_preserves_form_input(client):
    response = client.post(
        "/courses", data=course_data(hours="1.5", remark="保留备注")
    )

    assert response.status_code == 400
    assert 'value="1.5"' in response.text
    assert "保留备注" in response.text


def test_edit_course_and_keep_database_on_invalid_input(client, database_path):
    course_id = create_course(database_path, "数据结构", "李老师", 3, 48, "旧备注")
    created_at = get_course(course_id, database_path)["created_at"]

    assert client.get(f"/courses/{course_id}/edit").status_code == 200
    response = client.post(
        f"/courses/{course_id}",
        data=course_data(
            name="数据结构", teacher="王老师", credits="4", hours="64", remark=""
        ),
        follow_redirects=False,
    )
    assert response.status_code == 303
    course = get_course(course_id, database_path)
    assert course["teacher"] == "王老师"
    assert course["credits"] == 4
    assert course["hours"] == 64
    assert course["remark"] == ""
    assert course["created_at"] == created_at

    response = client.post(
        f"/courses/{course_id}",
        data=course_data(name="被修改的名称", teacher="王老师", credits="-2"),
    )
    assert response.status_code == 400
    assert 'value="被修改的名称"' in response.text
    assert get_course(course_id, database_path)["name"] == "数据结构"
    assert get_course(course_id, database_path)["credits"] == 4


def test_search_courses(client, database_path):
    create_course(database_path, "操作系统", "张老师", 3.5, 64, "进程管理")
    create_course(database_path, "数据结构", "李老师", 3, 48, "算法基础")

    for keyword, expected, excluded in [
        ("操作", "操作系统", "数据结构"),
        ("李老师", "数据结构", "操作系统"),
        ("算法", "数据结构", "操作系统"),
    ]:
        response = client.get("/courses", params={"q": keyword})
        assert response.status_code == 200
        assert expected in response.text
        assert excluded not in response.text

    response = client.get("/courses", params={"q": " 不存在 "})
    assert "未找到匹配" in response.text
    assert 'value="不存在"' in response.text
    assert "清除搜索" in response.text


def test_delete_requires_confirmation_and_post(client, database_path):
    course_id = create_course(database_path, "数据库原理", "赵老师", 2, 32)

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
    assert client.post("/courses/999", data=course_data()).status_code == 404
    assert client.post("/courses/999/delete").status_code == 404
    assert client.get("/courses/1").status_code == 405
    assert client.get("/courses/not-an-id/edit").status_code == 422


def test_course_content_is_html_escaped(client, database_path):
    name = '<script>alert("x")</script>'
    create_course(database_path, name, "<b>张老师</b>", 3, 32, "<i>备注</i>")

    response = client.get("/courses")

    assert name not in response.text
    assert "&lt;script&gt;" in response.text
    assert "&lt;b&gt;张老师&lt;/b&gt;" in response.text
    assert "&lt;i&gt;备注&lt;/i&gt;" in response.text
