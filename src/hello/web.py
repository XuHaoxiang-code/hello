import math
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from . import db

BASE_DIR = Path(__file__).resolve().parent


def _validate_course(
    name: str, teacher: str, credits: str
) -> tuple[str, str, float | None, dict[str, str]]:
    name = name.strip()
    teacher = teacher.strip()
    credits = credits.strip()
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

    return name, teacher, credit_value, errors


def create_app(database_path: str | Path | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_: FastAPI):
        db.init_db(database_path)
        yield

    app = FastAPI(title="课程管理", lifespan=lifespan)
    templates = Jinja2Templates(directory=BASE_DIR / "templates")
    app.mount(
        "/static",
        StaticFiles(directory=BASE_DIR / "static"),
        name="static",
    )

    def render_form(
        request: Request,
        title: str,
        action: str,
        course,
        errors: dict[str, str] | None = None,
        status_code: int = 200,
    ):
        return templates.TemplateResponse(
            request=request,
            name="course_form.html",
            context={
                "title": title,
                "action": action,
                "course": course,
                "errors": errors or {},
            },
            status_code=status_code,
        )

    @app.get("/", include_in_schema=False)
    def index():
        return RedirectResponse("/courses", status_code=303)

    @app.get("/courses", response_class=HTMLResponse)
    def course_list(request: Request):
        return templates.TemplateResponse(
            request=request,
            name="course_list.html",
            context={"courses": db.list_courses(database_path)},
        )

    @app.get("/courses/new", response_class=HTMLResponse)
    def new_course(request: Request):
        return render_form(
            request,
            "新建课程",
            "/courses",
            {"name": "", "teacher": "", "credits": ""},
        )

    @app.post("/courses")
    def create_course(
        request: Request,
        name: str = Form(""),
        teacher: str = Form(""),
        credits: str = Form(""),
    ):
        form = {"name": name, "teacher": teacher, "credits": credits}
        name, teacher, credit_value, errors = _validate_course(
            name, teacher, credits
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
        db.create_course(database_path, name, teacher, credit_value)
        return RedirectResponse("/courses", status_code=303)

    @app.get("/courses/{course_id}/edit", response_class=HTMLResponse)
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

    @app.post("/courses/{course_id}")
    def update_course(
        request: Request,
        course_id: int,
        name: str = Form(""),
        teacher: str = Form(""),
        credits: str = Form(""),
    ):
        form = {"name": name, "teacher": teacher, "credits": credits}
        name, teacher, credit_value, errors = _validate_course(
            name, teacher, credits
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
        if not db.update_course(
            course_id, database_path, name, teacher, credit_value
        ):
            raise HTTPException(status_code=404, detail="课程不存在")
        return RedirectResponse("/courses", status_code=303)

    @app.get("/courses/{course_id}/delete", response_class=HTMLResponse)
    def confirm_delete_course(request: Request, course_id: int):
        course = db.get_course(course_id, database_path)
        if course is None:
            raise HTTPException(status_code=404, detail="课程不存在")
        return templates.TemplateResponse(
            request=request,
            name="course_delete.html",
            context={"course": course},
        )

    @app.post("/courses/{course_id}/delete")
    def remove_course(course_id: int):
        if not db.delete_course(course_id, database_path):
            raise HTTPException(status_code=404, detail="课程不存在")
        return RedirectResponse("/courses", status_code=303)

    return app


app = create_app()
