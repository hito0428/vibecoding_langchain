"""
数据库模块（database）的单元测试
关键纪律：把 DB_PATH 指到临时文件（tmp_path），绝不碰真实 data/app.db
覆盖：建表、预置管理员、重复初始化幂等、知识库版本号、事务提交与回滚
"""
import sqlite3

import pytest

from backend import database
from backend.security import verify_password


def _use_temp_db(tmp_path, monkeypatch):
    """把数据库路径指到临时文件，隔离真实数据"""
    test_db = tmp_path / "test.db"
    monkeypatch.setattr(database, "DB_PATH", test_db)
    return test_db


def test_init_db_creates_tables_and_admin(tmp_path, monkeypatch):
    """初始化后 8 张表齐备，管理员 admin/123456 预置成功"""
    db_path = _use_temp_db(tmp_path, monkeypatch)
    database.init_db()
    conn = sqlite3.connect(db_path)
    names = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"users", "sessions", "messages", "documents", "chunks",
            "operation_logs", "meta", "cache_entries"} <= names
    row = conn.execute("SELECT * FROM users WHERE username='admin'").fetchone()
    assert row is not None
    assert row[3] == "admin"  # role 字段
    assert verify_password("123456", row[2])  # 预置密码可验证
    conn.close()


def test_init_db_idempotent(tmp_path, monkeypatch):
    """重复初始化不会造出第二个管理员"""
    _use_temp_db(tmp_path, monkeypatch)
    database.init_db()
    database.init_db()
    with database.get_conn() as conn:
        n = conn.execute("SELECT COUNT(*) c FROM users WHERE username='admin'").fetchone()["c"]
    assert n == 1


def test_kb_version_bump(tmp_path, monkeypatch):
    """知识库版本号从 0 开始，每次增删 +1（供语义缓存失效用）"""
    _use_temp_db(tmp_path, monkeypatch)
    database.init_db()
    assert database.get_kb_version() == 0
    assert database.bump_kb_version() == 1
    assert database.bump_kb_version() == 2
    assert database.get_kb_version() == 2


def test_get_conn_commit_and_rollback(tmp_path, monkeypatch):
    """正常操作自动保存；出错自动回滚（数据不会写一半）"""
    _use_temp_db(tmp_path, monkeypatch)
    database.init_db()
    # 正常写入
    with database.get_conn() as conn:
        conn.execute("INSERT INTO users (username, password_hash, role) VALUES ('a', 'h', 'user')")
    with database.get_conn() as conn:
        n = conn.execute("SELECT COUNT(*) c FROM users WHERE username='a'").fetchone()["c"]
    assert n == 1
    # 故意触发唯一约束冲突 → 应回滚，不留下半截数据
    with pytest.raises(sqlite3.IntegrityError):
        with database.get_conn() as conn:
            conn.execute("INSERT INTO users (username, password_hash) VALUES ('a', 'h')")
    with database.get_conn() as conn:
        n = conn.execute("SELECT COUNT(*) c FROM users WHERE username='a'").fetchone()["c"]
    assert n == 1
