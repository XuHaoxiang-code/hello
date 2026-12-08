import hashlib
import hmac
import math
import os
import secrets
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from . import db

BASE_DIR = Path(__file__).resolve().parent
PASSWORD_ITERATIONS = 600_000


class LoginRequired(Exception):
    pass


def _hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS
    )
    return f"pbkdf2_sha256${PASSWORD_ITERATIONS}${salt.hex()}${digest.hex()}"


def _verify_password(password: str, password_hash: str) -> bool:
    try:
        algorithm, iterations, salt_hex, digest_hex = password_hash.split("$")
        if algorithm != "pbkdf2_sha256" or int(iterations) <= 0:
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, int(iterations)
        )
    except (TypeError, ValueError):
        return False
    return hmac.compare_digest(digest, expected)


def _validate_course(
    name: str, teacher: str, credits: str, hours: str, remark: str
) -> tuple[str, str, float | None, int | None, str, dict[str, str]]:
    name = name.strip()
    teacher = teacher.strip()
    credits = credits.strip()
    hours = hours.strip()
    remark = remark.strip()
    errors: dict[str, str] = {}

    if not name:
        errors["name"] = "请输入课程名称"
    elif len(name) > 100:
        errors["name"] = "课程名称不能超过 100 个字符"

    if not teacher:
        errors["teacher"] = "请输入授课教师"
    elif len(teacher) > 50:
        errors["teacher"] = "授课教师不能超过 50 个字符"

    credit_value: float | None = None
    try:
        credit_value = float(credits)
    except ValueError:
        errors["credits"] = "学分必须是数字"
    else:
        if not math.isfinite(credit_value) or credit_value <= 0:
            errors["credits"] = "学分必须是大于 0 的有效数字"
            credit_value = None

    hour_value: int | None = None
    if not hours.isascii() or not hours.isdecimal():
        errors["hours"] = "学时必须是正整数"
    else:
        hour_value = int(hours)
        if hour_value <= 0:
            errors["hours"] = "学时必须是正整数"
            hour_value = None

    return name, teacher, credit_value, hour_value, remark, errors


def create_app(database_path: str | Path | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_: FastAPI):
        db.init_db(database_path)
        yield

    app = FastAPI(title="课程管理", lifespan=lifespan)
    app.add_middleware(
        SessionMiddleware,
        secret_key=os.environ.get(
            "SESSION_SECRET_KEY", "hello-local-development-secret-key"
        ),
        session_cookie="hello_session",
        max_age=60 * 60 * 24 * 7,
        same_site="lax",
        https_only=False,
    )
    templates = Jinja2Templates(directory=BASE_DIR / "templates")
    app.mount(
        "/static",
        StaticFiles(directory=BASE_DIR / "static"),
        name="static",
    )

    def get_current_user(request: Request):
        if hasattr(request.state, "current_user"):
            return request.state.current_user

        user = None
        user_id = request.session.get("user_id")
        if type(user_id) is int:
            user = db.get_user_by_id(user_id, database_path)
        request.state.current_user = user
        return user

    def render(
        request: Request,
        name: str,
        context: dict | None = None,
        status_code: int = 200,
    ):
        template_context = dict(context or {})
        template_context["current_user"] = get_current_user(request)
        return templates.TemplateResponse(
            request=request,
            name=name,
            context=template_context,
            status_code=status_code,
        )

    def require_user(request: Request):
        user = get_current_user(request)
        if user is None:
            raise LoginRequired
        return user

    @app.exception_handler(LoginRequired)
    def handle_login_required(_: Request, __: LoginRequired):
        return RedirectResponse("/login?required=1", status_code=303)

    def render_form(
        request: Request,
        title: str,
        action: str,
        course,
        errors: dict[str, str] | None = None,
        status_code: int = 200,
    ):
        return render(
            request,
            "course_form.html",
            {
                "title": title,
                "action": action,
                "course": course,
                "errors": errors or {},
            },
            status_code,
        )

    @app.get("/register", response_class=HTMLResponse)
    def register_page(request: Request):
        if get_current_user(request) is not None:
            return RedirectResponse("/courses", status_code=303)
        return render(request, "register.html", {"username": "", "errors": {}})

    @app.post("/register")
    def register(
        request: Request,
        username: str = Form(""),
        password: str = Form(""),
        password_confirm: str = Form(""),
    ):
        username = username.strip()
        errors: dict[str, str] = {}
        if len(username) < 3 or len(username) > 30:
            errors["username"] = "用户名长度必须为 3 到 30 个字符"
        if len(password) < 8:
            errors["password"] = "密码至少需要 8 个字符"
        if password_confirm != password:
            errors["password_confirm"] = "两次输入的密码不一致"

        if not errors:
            try:
                db.create_user(database_path, username, _hash_password(password))
            except sqlite3.IntegrityError:
                errors["username"] = "该用户名已被注册"
            else:
                return RedirectResponse("/login?registered=1", status_code=303)

        return render(
            request,
            "register.html",
            {"username": username, "errors": errors},
            status_code=400,
        )

    @app.get("/login", response_class=HTMLResponse)
    def login_page(request: Request, registered: bool = False, required: bool = False):
        if get_current_user(request) is not None:
            return RedirectResponse("/courses", status_code=303)
        notice = ""
        if registered:
            notice = "注册成功，请登录"
        elif required:
            notice = "请先登录后再进行课程管理"
        return render(
            request,
            "login.html",
            {"username": "", "errors": {}, "notice": notice},
        )

    @app.post("/login")
    def login(
        request: Request,
        username: str = Form(""),
        password: str = Form(""),
    ):
        username = username.strip()
        user = db.get_user_by_username(username, database_path)
        if user is None or not _verify_password(password, user["password_hash"]):
            return render(
                request,
                "login.html",
                {
                    "username": username,
                    "errors": {"login": "用户名或密码错误"},
                    "notice": "",
                },
                status_code=400,
            )

        request.session.clear()
        request.session["user_id"] = user["id"]
        return RedirectResponse("/courses", status_code=303)

    @app.post("/logout")
    def logout(request: Request):
        request.session.clear()
        return RedirectResponse("/courses", status_code=303)

    @app.get("/", include_in_schema=False)
    def index():
        return RedirectResponse("/courses", status_code=303)

    @app.get("/courses", response_class=HTMLResponse)
    def course_list(request: Request, q: str = ""):
        keyword = q.strip()
        return render(
            request,
            "course_list.html",
            {
                "courses": db.list_courses(database_path, keyword),
                "keyword": keyword,
            },
        )

    @app.get(
        "/courses/new",
        response_class=HTMLResponse,
        dependencies=[Depends(require_user)],
    )
    def new_course(request: Request):
        return render_form(
            request,
            "新建课程",
            "/courses",
            {"name": "", "teacher": "", "credits": "", "hours": "", "remark": ""},
        )

    @app.post("/courses", dependencies=[Depends(require_user)])
    def create_course(
        request: Request,
        name: str = Form(""),
        teacher: str = Form(""),
        credits: str = Form(""),
        hours: str = Form(""),
        remark: str = Form(""),
    ):
        form = {
            "name": name,
            "teacher": teacher,
            "credits": credits,
            "hours": hours,
            "remark": remark,
        }
        name, teacher, credit_value, hour_value, remark, errors = _validate_course(
            name, teacher, credits, hours, remark
        )
        if errors:
            return render_form(
                request,
                "新建课程",
                "/courses",
                form,
                errors,
                status_code=400,
            )

        assert credit_value is not None
        assert hour_value is not None
        db.create_course(
            database_path, name, teacher, credit_value, hour_value, remark
        )
        return RedirectResponse("/courses", status_code=303)

    @app.get(
        "/courses/{course_id}/edit",
        response_class=HTMLResponse,
        dependencies=[Depends(require_user)],
    )
    def edit_course(request: Request, course_id: int):
        course = db.get_course(course_id, database_path)
        if course is None:
            raise HTTPException(status_code=404, detail="课程不存在")
        return render_form(
            request,
            "编辑课程",
            f"/courses/{course_id}",
            course,
        )

    @app.post("/courses/{course_id}", dependencies=[Depends(require_user)])
    def update_course(
        request: Request,
        course_id: int,
        name: str = Form(""),
        teacher: str = Form(""),
        credits: str = Form(""),
        hours: str = Form(""),
        remark: str = Form(""),
    ):
        form = {
            "name": name,
            "teacher": teacher,
            "credits": credits,
            "hours": hours,
            "remark": remark,
        }
        name, teacher, credit_value, hour_value, remark, errors = _validate_course(
            name, teacher, credits, hours, remark
        )
        if errors:
            return render_form(
                request,
                "编辑课程",
                f"/courses/{course_id}",
                form,
                errors,
                status_code=400,
            )

        assert credit_value is not None
        assert hour_value is not None
        if not db.update_course(
            course_id,
            database_path,
            name,
            teacher,
            credit_value,
            hour_value,
            remark,
        ):
            raise HTTPException(status_code=404, detail="课程不存在")
        return RedirectResponse("/courses", status_code=303)

    @app.get(
        "/courses/{course_id}/delete",
        response_class=HTMLResponse,
        dependencies=[Depends(require_user)],
    )
    def confirm_delete_course(request: Request, course_id: int):
        course = db.get_course(course_id, database_path)
        if course is None:
            raise HTTPException(status_code=404, detail="课程不存在")
        return render(request, "course_delete.html", {"course": course})

    @app.post("/courses/{course_id}/delete", dependencies=[Depends(require_user)])
    def remove_course(course_id: int):
        if not db.delete_course(course_id, database_path):
            raise HTTPException(status_code=404, detail="课程不存在")
        return RedirectResponse("/courses", status_code=303)

    return app


app = create_app()
