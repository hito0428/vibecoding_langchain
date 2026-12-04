"""
请求/响应模型：每个接口的"入参出参说明书"（Pydantic 自动校验）

作用：像门卫一样检查传进来的数据——格式不对、缺字段、密码太短，都在进门时拦下，
后面的业务代码就可以放心使用干净的数据。
"""
from typing import Literal, Optional

from pydantic import BaseModel, Field


# ---------- 认证 ----------
class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=20, description="用户名（3~20 字符）")
    password: str = Field(min_length=6, max_length=64, description="密码（至少 6 位）")


class LoginRequest(BaseModel):
    username: str
    password: str


class ChangePasswordRequest(BaseModel):
    old_password: str = Field(description="旧密码（用于验证身份）")
    new_password: str = Field(min_length=6, max_length=64, description="新密码（至少 6 位）")


class UserOut(BaseModel):
    id: int
    username: str
    role: str
    created_at: str


class TokenOut(BaseModel):
    token: str
    user: UserOut


# ---------- 会话 ----------
class SessionCreate(BaseModel):
    title: str = Field(default="新会话", max_length=50)


class SessionUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=50)


class SessionOut(BaseModel):
    id: int
    title: str
    created_at: str
    updated_at: str


class Citation(BaseModel):
    """一条引用片段：来自哪篇文档的第几块，内容是什么"""
    doc_id: int
    doc_name: str
    chunk_index: int
    snippet: str
    score: Optional[float] = None
    source_url: Optional[str] = None  # 来源网址（按链接抓取的网页才有）


class MessageOut(BaseModel):
    id: int
    session_id: int
    role: str
    content: str
    citations: Optional[list[Citation]] = None
    feedback: Optional[str] = None
    created_at: str


# ---------- 聊天 ----------
class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000, description="提问内容")
    session_id: Optional[int] = Field(default=None, description="会话 id；不传则自动新建会话")
    image: Optional[str] = Field(
        default=None,
        description="图片的 data URL（可选）：随问题一起发给大模型看图回答，仅当轮有效",
    )


class FeedbackRequest(BaseModel):
    message_id: int
    feedback: Literal["up", "down"]  # 只允许这两个值


# ---------- 知识库 ----------
class DocumentOut(BaseModel):
    id: int
    filename: str
    file_type: str
    file_size: int
    status: str
    progress: int
    chunk_count: int
    error_msg: Optional[str] = None
    source_url: Optional[str] = None
    created_at: str


class UrlIngestRequest(BaseModel):
    url: str = Field(min_length=5, max_length=2000, description="要抓取的网页链接")
