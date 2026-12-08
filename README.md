# 课程管理

一个基于 FastAPI、Jinja2 和 SQLite 的课程单表增删改查应用。数据库操作直接使用 Python 标准库 `sqlite3`，不依赖 ORM。

## 功能

- 查看课程列表，按课程名称、授课教师或备注进行关键词搜索
- 新建课程，填写课程名称、授课教师、学分、正整数学时和可选备注
- 新建时自动记录创建时间，编辑课程时不改变创建时间
- 编辑已有课程，删除前确认课程内容
- 服务端表单验证、错误提示和输入回显
- 自动升级旧版课程表并保留已有数据；旧记录未知的学时和创建时间显示 `-`

## 用户与权限

- 用户名长度为 3–30 个字符且不区分大小写唯一，密码至少 8 位，注册时需要二次确认。
- 注册成功后前往登录页；登录状态通过签名 HttpOnly Cookie 保存，有效期为 7 天。
- 未登录用户可以查看和搜索课程，但不能访问或使用新增、编辑、删除功能。
- 所有已登录用户都可以管理全部课程，不区分课程所有者。
- 密码使用带随机 salt 的 PBKDF2-HMAC-SHA256 哈希保存，不保存明文密码。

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

本地开发使用默认会话密钥。部署到共享或生产环境时，必须设置强随机的 `SESSION_SECRET_KEY`；修改该密钥会使现有登录状态失效：

```powershell
$env:SESSION_SECRET_KEY = "请替换为强随机密钥"
uv run hello
```

## 运行测试

```powershell
uv sync --dev
uv run pytest -q
```

测试使用独立临时数据库，不会修改本地 `courses.db`。
