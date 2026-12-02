"""
安全模块：密码加密、登录凭证（JWT）签发与校验、权限控制

大白话解释：
- bcrypt：密码存库前先"搅碎"成一串乱码（单向不可逆）。即使有人拿到数据库文件，
  也看不出原始密码；登录时把输入的密码同样搅碎，和库里的比对是否一致。
- JWT：登录成功后服务器签发一张"电子票"（token），之后每次请求带上它，
  服务器验票通过就知道你是谁、是什么角色。票有有效期，过期要重新登录。
"""
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend import config
from backend.database import get_conn

# 要求请求头带 "Authorization: Bearer <token>"；缺失时我们手动报 401
bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(plain: str) -> str:
    """把明文密码搅碎成哈希串（用于存库）"""
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    """检查输入的明文密码与库中哈希是否匹配"""
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except ValueError:
        return False


def create_token(user_id: int, username: str, role: str) -> str:
    """登录成功后签发电子票（JWT），默认 72 小时有效"""
    payload = {
        "sub": str(user_id),  # sub = subject（主题），这里放用户 id
        "username": username,
        "role": role,
        "exp": datetime.now(timezone.utc) + timedelta(hours=config.JWT_EXPIRE_HOURS),
    }
    return jwt.encode(payload, config.JWT_SECRET, algorithm=config.JWT_ALGORITHM)


def decode_token(token: str) -> dict:
    """验票：合法则返回票内信息，非法/过期则抛出异常"""
    return jwt.decode(token, config.JWT_SECRET, algorithms=[config.JWT_ALGORITHM])


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict:
    """
    接口依赖项：访问受保护接口前先在这里验票。
    返回当前用户信息（id/username/role），验不过直接 401。
    """
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="未登录，请先登录")
    try:
        payload = decode_token(credentials.credentials)
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="登录凭证无效或已过期，请重新登录",
        )
    user_id = int(payload["sub"])
    # 每次从数据库取最新用户信息（改密码、删号等操作能立即反映）
    with get_conn() as conn:
        row = conn.execute("SELECT id, username, role FROM users WHERE id = ?", (user_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="账号不存在")
    return {"id": row["id"], "username": row["username"], "role": row["role"]}


def require_admin(user: dict = Depends(get_current_user)) -> dict:
    """接口依赖项：要求当前用户是管理员，否则 403（把普通用户挡在门外）"""
    if user["role"] != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="只有管理员才能执行此操作"
        )
    return user
