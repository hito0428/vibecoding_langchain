"""
操作日志服务：记录"谁在什么时候做了什么"（登录/注册/上传/删除等）
管理员可在系统概览页查看这些记录。
"""
from backend.database import get_conn


def add_log(user_id, username: str, action: str, detail: str = "", ip: str = ""):
    """
    写一条操作日志。
    日志写失败不能拖垮主业务，所以出错只打印警告、不往外抛。
    """
    try:
        with get_conn() as conn:
            conn.execute(
                "INSERT INTO operation_logs (user_id, username, action, detail, ip) "
                "VALUES (?, ?, ?, ?, ?)",
                (user_id, username, action, detail, ip),
            )
    except Exception as exc:
        print(f"[警告] 写操作日志失败：{exc}")
