"""
安全模块（security）的单元测试：bcrypt 密码哈希 + JWT 登录凭证
"""
import jwt
import pytest

from backend import config
from backend.security import (
    create_token,
    decode_token,
    hash_password,
    verify_password,
)


def test_password_roundtrip():
    """密码哈希后库里存的是乱码，验证时能对上原密码"""
    h = hash_password("secret123")
    assert h != "secret123"  # 绝不存明文
    assert verify_password("secret123", h) is True


def test_wrong_password_rejected():
    h = hash_password("secret123")
    assert verify_password("wrong", h) is False


def test_broken_hash_returns_false():
    """库里哈希损坏时不报错，直接判定密码错误"""
    assert verify_password("anything", "not-a-valid-hash") is False


def test_token_roundtrip():
    """签发与验票：票内信息完整可读"""
    t = create_token(7, "alice", "user")
    payload = decode_token(t)
    assert payload["sub"] == "7"
    assert payload["username"] == "alice"
    assert payload["role"] == "user"


def test_tampered_token_raises():
    """篡改过的票必须验不过"""
    t = create_token(7, "alice", "user")
    with pytest.raises(jwt.PyJWTError):
        decode_token(t + "x")


def test_expired_token_raises(monkeypatch):
    """过期票必须验不过（有效期设成负数模拟"刚签发就过期"）"""
    monkeypatch.setattr(config, "JWT_EXPIRE_HOURS", -1)
    t = create_token(7, "alice", "user")
    with pytest.raises(jwt.PyJWTError):
        decode_token(t)
