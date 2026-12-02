"""
请求模型校验（schemas）的单元测试——验证"门卫"是否尽责：
格式不对、缺字段、密码太短、非法取值，都要在进门时拦下
"""
import pytest
from pydantic import ValidationError

from backend.schemas import (
    ChatRequest,
    FeedbackRequest,
    RegisterRequest,
    SessionCreate,
)


def test_register_ok():
    r = RegisterRequest(username="alice", password="123456")
    assert r.username == "alice"


def test_register_password_too_short():
    with pytest.raises(ValidationError):
        RegisterRequest(username="alice", password="123")  # 少于 6 位


def test_register_username_too_short():
    with pytest.raises(ValidationError):
        RegisterRequest(username="ab", password="123456")  # 少于 3 位


def test_chat_question_required_and_nonempty():
    with pytest.raises(ValidationError):
        ChatRequest(question="")  # 空问题


def test_chat_session_optional():
    """不传会话时自动新建（session_id 允许为空）"""
    c = ChatRequest(question="你好")
    assert c.session_id is None
    c2 = ChatRequest(question="你好", session_id=3)
    assert c2.session_id == 3


def test_feedback_only_up_or_down():
    FeedbackRequest(message_id=1, feedback="up")
    FeedbackRequest(message_id=1, feedback="down")
    with pytest.raises(ValidationError):
        FeedbackRequest(message_id=1, feedback="whatever")  # 非法值


def test_session_title_too_long():
    with pytest.raises(ValidationError):
        SessionCreate(title="长" * 51)  # 超过 50 字
