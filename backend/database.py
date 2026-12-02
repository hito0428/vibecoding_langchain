"""
数据库模块：负责建表、连接管理、预置管理员账号

名词解释：
- SQLite：一种"文件型"数据库（用户已拍板选定）。整个数据库就是 data/app.db 一个文件，
  零安装零配置，把项目文件夹拷到别的电脑就能直接用，非常省心。
- 表（table）：像 Excel 的工作表，一张表存一类数据（用户一张表、会话一张表……）
"""
import sqlite3
from contextlib import contextmanager

import bcrypt

from backend.config import DB_PATH

# ============================================================
# 建表 SQL（全部表结构集中在这里，方便查阅和修改）
# ============================================================
SCHEMA_SQL = """
-- 用户表：存账号、加密后的密码、角色（user 普通用户 / admin 管理员）
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL DEFAULT 'user',
    created_at    TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- 会话表：每个用户可以有多个会话（多会话管理）
CREATE TABLE IF NOT EXISTS sessions (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title      TEXT NOT NULL DEFAULT '新会话',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);

-- 消息表：每条聊天记录（一问一答各一行），带引用片段和点赞点踩
CREATE TABLE IF NOT EXISTS messages (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    role       TEXT NOT NULL,               -- user 提问 / assistant 回答
    content    TEXT NOT NULL,
    citations  TEXT,                        -- 回答引用的知识库片段（JSON 字符串）
    feedback   TEXT,                        -- up 点赞 / down 点踩 / NULL 未评价
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, id);

-- 文档表：上传的知识库文件及其处理状态
CREATE TABLE IF NOT EXISTS documents (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    filename    TEXT NOT NULL,              -- 原始文件名（展示用）
    file_type   TEXT NOT NULL,              -- pdf/docx/xlsx/txt/md
    file_path   TEXT NOT NULL,              -- 服务器上实际保存路径
    file_size   INTEGER NOT NULL DEFAULT 0, -- 字节数
    status      TEXT NOT NULL DEFAULT 'processing', -- processing 处理中 / ready 就绪 / failed 失败
    progress    INTEGER NOT NULL DEFAULT 0, -- 0~100 处理进度
    chunk_count INTEGER NOT NULL DEFAULT 0, -- 切出的分块数量
    error_msg   TEXT,                       -- 失败原因
    source_url  TEXT,                       -- 来源网址（按链接抓取的网页才有）
    uploaded_by INTEGER REFERENCES users(id),
    created_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- 分块表：文档切出的每个小片段（引用溯源的关键桥梁）
CREATE TABLE IF NOT EXISTS chunks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,           -- 在文档内的序号
    content     TEXT NOT NULL,              -- 分块原文
    meta_json   TEXT,                       -- 页码/工作表名等附加信息（JSON）
    vector_id   TEXT NOT NULL               -- 向量库中的编号：doc{文档id}_chunk{序号}
);
CREATE INDEX IF NOT EXISTS idx_chunks_doc ON chunks(document_id);

-- 操作日志表：记录登录/上传/删除等动作（管理员可在概览页查看）
CREATE TABLE IF NOT EXISTS operation_logs (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER,
    username   TEXT NOT NULL,
    action     TEXT NOT NULL,               -- login/register/upload/delete_document/...
    detail     TEXT,
    ip         TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- 杂项表：存全局小信息（如知识库版本号，文档增删时 +1）
CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT
);

-- 语义缓存表（可选增强阶段启用）：存相似问题的缓存答案
CREATE TABLE IF NOT EXISTS cache_entries (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    kb_version   INTEGER NOT NULL,          -- 存入时的知识库版本，版本变了缓存作废
    question     TEXT NOT NULL,
    question_vec BLOB NOT NULL,             -- 问题向量（用于相似度比对）
    answer       TEXT NOT NULL,
    citations    TEXT,
    hit_count    INTEGER NOT NULL DEFAULT 0,
    created_at   TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
"""


@contextmanager
def get_conn():
    """
    打开一个数据库连接（用完自动关闭、出错自动回滚）。
    每次操作各用一个连接，天然避免多线程互相干扰的问题。
    """
    # timeout=5：数据库被别的写操作占用时等待最多 5 秒，而不是立刻报"database is locked"
    # （100 人压测发现并修复：并发写冲突曾导致请求 500）
    conn = sqlite3.connect(str(DB_PATH), timeout=5)
    conn.row_factory = sqlite3.Row  # 让查询结果可以用字段名取值（row["username"]）
    conn.execute("PRAGMA foreign_keys = ON")  # 开启外键约束（级联删除生效）
    conn.execute("PRAGMA busy_timeout = 5000")  # 双保险：锁等待 5 秒
    conn.execute("PRAGMA journal_mode = WAL")   # WAL：读不阻塞写，并发性能好
    # synchronous=NORMAL 是 SQLite 官方推荐的 WAL 模式性能配置：
    # 大幅减少每次提交的磁盘同步开销（极端断电时最多丢失最后一次提交，数据不会损坏）
    conn.execute("PRAGMA synchronous = NORMAL")
    try:
        yield conn
        conn.commit()    # 正常结束自动保存
    except Exception:
        conn.rollback()  # 出错自动撤销本次修改
        raise
    finally:
        conn.close()


def init_db():
    """建表 + 预置管理员账号（可重复执行，已存在则跳过）"""
    with get_conn() as conn:
        conn.executescript(SCHEMA_SQL)
        # 轻量迁移：老数据库没有 source_url 列则补上（网址抓取功能新增）
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(documents)")}
        if "source_url" not in cols:
            conn.execute("ALTER TABLE documents ADD COLUMN source_url TEXT")
        # 预置管理员 admin / 123456（用户需求：只有管理员能管理知识库）
        exists = conn.execute("SELECT id FROM users WHERE username = 'admin'").fetchone()
        if exists is None:
            # 密码存库前先用 bcrypt 搅碎，数据库里看不到明文
            password_hash = bcrypt.hashpw(b"123456", bcrypt.gensalt()).decode("utf-8")
            conn.execute(
                "INSERT INTO users (username, password_hash, role) VALUES ('admin', ?, 'admin')",
                (password_hash,),
            )


def bump_kb_version():
    """知识库内容增删时调用：版本号 +1（用于让语义缓存失效）"""
    with get_conn() as conn:
        row = conn.execute("SELECT value FROM meta WHERE key = 'kb_version'").fetchone()
        new_version = (int(row["value"]) + 1) if row else 1
        conn.execute(
            "INSERT INTO meta (key, value) VALUES ('kb_version', ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (str(new_version),),
        )
        return new_version


def get_kb_version() -> int:
    """查询当前知识库版本号"""
    with get_conn() as conn:
        row = conn.execute("SELECT value FROM meta WHERE key = 'kb_version'").fetchone()
        return int(row["value"]) if row else 0
