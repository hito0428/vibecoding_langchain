"""
认证路由：注册、登录、修改密码、查询当前用户

这是系统的大门：每个用户先在这里注册、登录拿到"电子票"，
之后所有接口都靠这张票识别身份。
"""
from fastapi import APIRouter, Depends, HTTPException, Request

from backend.database import get_conn
from backend.schemas import (
    ChangePasswordRequest,
    LoginRequest,
    RegisterRequest,
    TokenOut,
    UserOut,
)
from backend.security import (
    create_token,
    get_current_user,
    hash_password,
    verify_password,
)
from backend.services.log_service import add_log

router = APIRouter(prefix="/auth", tags=["认证"])


def _row_to_user(row) -> dict:
    """把数据库查询行转成接口返回的用户信息"""
    return {
        "id": row["id"],
        "username": row["username"],
        "role": row["role"],
        "created_at": row["created_at"],
    }


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else ""


@router.post("/register", response_model=UserOut, summary="注册新账号")
def register(body: RegisterRequest, request: Request):
    username = body.username.strip()
    # 用户名只允许字母、数字、下划线、中文
    if len(username) < 3 or len(username) > 20 or any(
        not (ch.isalnum() or ch == "_" or "一" <= ch <= "鿿") for ch in username
    ):
        raise HTTPException(status_code=400, detail="用户名需为 3~20 位的字母、数字、下划线或中文")
    if username == "admin":
        raise HTTPException(status_code=400, detail="该用户名不可注册")
    with get_conn() as conn:
        exists = conn.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
        if exists:
            raise HTTPException(status_code=400, detail="用户名已被注册")
        cur = conn.execute(
            "INSERT INTO users (username, password_hash, role) VALUES (?, ?, 'user')",
            (username, hash_password(body.password)),
        )
        row = conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
    add_log(row["id"], username, "register", f"新用户注册：{username}", _client_ip(request))
    return _row_to_user(row)


@router.post("/login", response_model=TokenOut, summary="登录")
def login(body: LoginRequest, request: Request):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE username = ?", (body.username.strip(),)).fetchone()
    # 统一报"用户名或密码错误"，不泄露"用户是否存在"的信息
    if row is None or not verify_password(body.password, row["password_hash"]):
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    add_log(row["id"], row["username"], "login", "登录系统", _client_ip(request))
    return {
        "token": create_token(row["id"], row["username"], row["role"]),
        "user": _row_to_user(row),
    }


@router.post("/change-password", summary="修改密码")
def change_password(
    body: ChangePasswordRequest,
    request: Request,
    user: dict = Depends(get_current_user),
):
    if body.old_password == body.new_password:
        raise HTTPException(status_code=400, detail="新密码不能与旧密码相同")
    with get_conn() as conn:
        row = conn.execute(
            "SELECT password_hash FROM users WHERE id = ?", (user["id"],)
        ).fetchone()
        # 改密码前必须先验证旧密码（防止别人捡到手机/电脑直接改密）
        if not verify_password(body.old_password, row["password_hash"]):
            raise HTTPException(status_code=400, detail="旧密码错误")
        conn.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (hash_password(body.new_password), user["id"]),
        )
    add_log(user["id"], user["username"], "change_password", "修改了密码", _client_ip(request))
    return {"detail": "密码修改成功，请重新登录"}


@router.get("/me", response_model=UserOut, summary="查询当前登录用户")
def me(user: dict = Depends(get_current_user)):
    """前端刷新页面时用它恢复登录状态"""
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
    return _row_to_user(row)
