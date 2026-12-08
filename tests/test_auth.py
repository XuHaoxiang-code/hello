import pytest
from fastapi.testclient import TestClient

from hello.db import (
    create_course,
    get_course,
    get_user_by_username,
    list_courses,
)
from hello.web import create_app


@pytest.fixture
def database_path(tmp_path):
    return tmp_path / "courses.db"


@pytest.fixture
def client(database_path):
    with TestClient(create_app(database_path)) as test_client:
        yield test_client


def register(client, username="user_a", password="password123"):
    return client.post(
        "/register",
        data={
            "username": username,
            "password": password,
            "password_confirm": password,
        },
        follow_redirects=False,
    )


def login(client, username="user_a", password="password123"):
    return client.post(
        "/login",
        data={"username": username, "password": password},
        follow_redirects=False,
    )


def course_data(**overrides):
    data = {
        "name": "课程",
        "teacher": "张老师",
        "credits": "3",
        "hours": "32",
        "remark": "备注",
    }
    data.update(overrides)
    return data


@pytest.mark.parametrize(
    ("data", "error"),
    [
        (
            {
                "username": "ab",
                "password": "password123",
                "password_confirm": "password123",
            },
            "用户名长度",
        ),
        (
            {
                "username": "a" * 31,
                "password": "password123",
                "password_confirm": "password123",
            },
            "用户名长度",
        ),
        (
            {"username": "valid_user", "password": "short", "password_confirm": "short"},
            "密码至少需要 8 个字符",
        ),
        (
            {
                "username": "valid_user",
                "password": "password123",
                "password_confirm": "different123",
            },
            "两次输入的密码不一致",
        ),
    ],
)
def test_registration_validation(client, data, error):
    response = client.post("/register", data=data)

    assert response.status_code == 400
    assert error in response.text
    assert data["password"] not in response.text


def test_registration_hashes_password_and_enforces_unique_username(
    client, database_path
):
    assert register(client, "Alice").status_code == 303
    assert register(client, "alice2").status_code == 303

    first = get_user_by_username("ALICE", database_path)
    second = get_user_by_username("alice2", database_path)
    assert first is not None
    assert second is not None
    assert "password123" not in first["password_hash"]
    assert first["password_hash"].startswith("pbkdf2_sha256$600000$")
    assert first["password_hash"] != second["password_hash"]
    assert first["created_at"]

    response = register(client, "alice")
    assert response.status_code == 400
    assert "该用户名已被注册" in response.text


def test_login_logout_and_session_cookie(client):
    assert register(client).status_code == 303
    assert login(client, password="wrong-password").status_code == 400
    assert login(client, username="missing").status_code == 400

    response = login(client)
    assert response.status_code == 303
    assert response.headers["location"] == "/courses"
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=lax" in cookie
    assert "user_a" in client.get("/courses").text
    assert client.get("/register", follow_redirects=False).status_code == 303

    assert client.get("/logout").status_code == 405
    assert client.post("/logout", follow_redirects=False).status_code == 303
    response = client.get("/courses/new", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/login?required=1"


def test_anonymous_access_is_read_only(client, database_path):
    course_id = create_course(database_path, "公开课程", "张老师", 3, 32, "公开备注")

    response = client.get("/courses")
    assert response.status_code == 200
    assert "公开课程" in response.text
    assert "新建课程" not in response.text
    assert "编辑" not in response.text
    assert "删除" not in response.text
    assert "公开课程" in client.get("/courses", params={"q": "公开备注"}).text

    for path in (
        "/courses/new",
        f"/courses/{course_id}/edit",
        f"/courses/{course_id}/delete",
    ):
        response = client.get(path, follow_redirects=False)
        assert response.status_code == 303
        assert response.headers["location"] == "/login?required=1"

    assert client.post(
        "/courses", data=course_data(name="非法新增"), follow_redirects=False
    ).status_code == 303
    assert client.post(
        f"/courses/{course_id}",
        data=course_data(name="非法修改"),
        follow_redirects=False,
    ).status_code == 303
    assert client.post(
        f"/courses/{course_id}/delete", follow_redirects=False
    ).status_code == 303

    courses = list_courses(database_path)
    assert len(courses) == 1
    assert courses[0]["name"] == "公开课程"
    assert get_course(course_id, database_path) is not None
    response = client.get("/login", params={"required": "1"})
    assert "请先登录后再进行课程管理" in response.text


def test_any_logged_in_user_can_manage_all_courses(database_path):
    with TestClient(create_app(database_path)) as client_a:
        assert register(client_a, "user_a").status_code == 303
        assert login(client_a, "user_a").status_code == 303
        assert client_a.post(
            "/courses", data=course_data(name="共享课程"), follow_redirects=False
        ).status_code == 303
        assert client_a.post("/logout", follow_redirects=False).status_code == 303
        course_id = list_courses(database_path)[0]["id"]

    with TestClient(create_app(database_path)) as client_b:
        assert register(client_b, "user_b").status_code == 303
        assert login(client_b, "user_b").status_code == 303
        response = client_b.post(
            f"/courses/{course_id}",
            data=course_data(name="用户 B 已修改"),
            follow_redirects=False,
        )
        assert response.status_code == 303
        assert get_course(course_id, database_path)["name"] == "用户 B 已修改"
        assert client_b.post(
            f"/courses/{course_id}/delete", follow_redirects=False
        ).status_code == 303
        assert list_courses(database_path) == []
