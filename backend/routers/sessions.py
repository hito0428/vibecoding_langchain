"""
会话路由：每个用户独立的会话列表（多会话管理）

所有操作都会校验"这个会话是不是你的"（防越权——不能操作别人的会话）。
"""
import json

from fastapi import APIRouter, Depends, HTTPException

from backend.database import get_conn
from backend.schemas import MessageOut, SessionCreate, SessionOut, SessionUpdate
from backend.security import get_current_user
from backend.services.log_service import add_log

router = APIRouter(prefix="/sessions", tags=["会话"])


def _own_session(conn, session_id: int, user_id: int):
    """确认会话属于当前用户，不属于则报 404（不泄露别人会话的存在）"""
    row = conn.execute(
        "SELECT id FROM sessions WHERE id = ? AND user_id = ?", (session_id, user_id)
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    return row


@router.get("", response_model=list[SessionOut], summary="当前用户的会话列表")
def list_sessions(user: dict = Depends(get_current_user)):
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, title, created_at, updated_at FROM sessions "
            "WHERE user_id = ? ORDER BY updated_at DESC, id DESC",
            (user["id"],),
        ).fetchall()
    return [dict(r) for r in rows]


@router.post("", response_model=SessionOut, summary="新建会话")
def create_session(body: SessionCreate, user: dict = Depends(get_current_user)):
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO sessions (user_id, title) VALUES (?, ?)", (user["id"], body.title.strip())
        )
        row = conn.execute(
            "SELECT id, title, created_at, updated_at FROM sessions WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
    return dict(row)


@router.patch("/{session_id}", response_model=SessionOut, summary="重命名会话")
def rename_session(
    session_id: int, body: SessionUpdate, user: dict = Depends(get_current_user)
):
    with get_conn() as conn:
        _own_session(conn, session_id, user["id"])
        conn.execute("UPDATE sessions SET title = ? WHERE id = ?", (body.title.strip(), session_id))
        row = conn.execute(
            "SELECT id, title, created_at, updated_at FROM sessions WHERE id = ?", (session_id,)
        ).fetchone()
    return dict(row)


@router.delete("/{session_id}", summary="删除会话（连同其中所有消息）")
def delete_session(session_id: int, user: dict = Depends(get_current_user)):
    with get_conn() as conn:
        _own_session(conn, session_id, user["id"])
        conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
    add_log(user["id"], user["username"], "delete_session", f"删除会话 #{session_id}")
    return {"detail": "会话已删除"}


@router.get("/{session_id}/messages", response_model=list[MessageOut], summary="会话的历史消息")
def session_messages(session_id: int, user: dict = Depends(get_current_user)):
    """前端切换会话时用它恢复完整聊天记录"""
    with get_conn() as conn:
        _own_session(conn, session_id, user["id"])
        rows = conn.execute(
            "SELECT id, session_id, role, content, citations, feedback, created_at "
            "FROM messages WHERE session_id = ? ORDER BY id ASC",
            (session_id,),
        ).fetchall()
    out = []
    for r in rows:
        item = dict(r)
        item["citations"] = json.loads(item["citations"]) if item["citations"] else None
        out.append(item)
    return out
