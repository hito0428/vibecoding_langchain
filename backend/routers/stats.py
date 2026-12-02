"""
统计路由（仅管理员）：系统概览数据 + 操作日志

概览页的数字全部来自实时统计，答辩演示时可以看到：
用户数、会话数、消息数、文档数、分块数、近 7 天问答趋势、点赞点踩统计。
"""
from fastapi import APIRouter, Depends

from backend.database import get_conn
from backend.security import require_admin

router = APIRouter(tags=["统计"])


@router.get("/stats/overview", summary="系统概览统计")
def overview(admin: dict = Depends(require_admin)):
    with get_conn() as conn:
        def _count(sql: str):
            return conn.execute(sql).fetchone()["c"]

        data = {
            "users": _count("SELECT COUNT(*) c FROM users"),
            "sessions": _count("SELECT COUNT(*) c FROM sessions"),
            "messages": _count("SELECT COUNT(*) c FROM messages"),
            "documents": _count("SELECT COUNT(*) c FROM documents"),
            "chunks": _count("SELECT COUNT(*) c FROM chunks"),
            "feedback_up": _count("SELECT COUNT(*) c FROM messages WHERE feedback = 'up'"),
            "feedback_down": _count("SELECT COUNT(*) c FROM messages WHERE feedback = 'down'"),
        }
        # 近 7 天问答趋势：按天统计消息数，缺的天补 0
        rows = conn.execute(
            "SELECT date(created_at) d, COUNT(*) c FROM messages "
            "WHERE date(created_at) >= date('now', '-6 day', 'localtime') GROUP BY d"
        ).fetchall()
    by_day = {r["d"]: r["c"] for r in rows}
    from datetime import date, timedelta

    today = date.today()
    data["trend"] = [
        {"date": (today - timedelta(days=i)).isoformat(), "count": by_day.get((today - timedelta(days=i)).isoformat(), 0)}
        for i in range(6, -1, -1)
    ]
    return data


@router.get("/logs", summary="操作日志（分页）")
def logs(page: int = 1, size: int = 20, admin: dict = Depends(require_admin)):
    page = max(1, page)
    size = min(max(1, size), 100)
    offset = (page - 1) * size
    with get_conn() as conn:
        total = conn.execute("SELECT COUNT(*) c FROM operation_logs").fetchone()["c"]
        rows = conn.execute(
            "SELECT * FROM operation_logs ORDER BY id DESC LIMIT ? OFFSET ?", (size, offset)
        ).fetchall()
    return {"items": [dict(r) for r in rows], "total": total, "page": page, "size": size}
