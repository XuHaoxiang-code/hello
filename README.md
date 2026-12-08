# 课程管理

一个基于 FastAPI、Jinja2 和 SQLite 的课程单表增删改查应用。数据库操作直接使用 Python 标准库 `sqlite3`，不依赖 ORM。

## 功能

- 查看课程列表
- 新建课程，填写课程名称、授课教师和学分
- 编辑已有课程
- 删除前确认课程内容
- 服务端表单验证、错误提示和输入回显

## 安装与启动

需要 Python 3.10 或更高版本，以及 [uv](https://docs.astral.sh/uv/)。

```powershell
uv sync --dev
uv run hello
```

启动后访问 <http://127.0.0.1:8000/courses>。

默认数据库文件为当前运行目录下的 `courses.db`，首次启动时自动建表。可通过环境变量 `HELLO_DB_PATH` 指定其他 SQLite 文件路径：

```powershell
$env:HELLO_DB_PATH = "courses.db"
uv run hello
```

## 运行测试

```powershell
uv sync --dev
uv run pytest -q
```

测试使用独立临时数据库，不会修改本地 `courses.db`。
