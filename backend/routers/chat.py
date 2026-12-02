"""
聊天路由：流式问答（SSE）+ 点赞点踩反馈

SSE（Server-Sent Events，服务器推送事件）：一种让服务器把数据"像水流一样"
持续推给浏览器的技术，正是"打字机效果"的实现方式。
事件序列：session → meta → citations → delta... → done（出错则发 error）
"""
import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from backend import config
from backend.database import get_conn
from backend.rag import rag_pipeline, semantic_cache
from backend.schemas import ChatRequest, FeedbackRequest
from backend.security import get_current_user
from backend.services.log_service import add_log

router = APIRouter(prefix="/chat", tags=["聊天"])


def _sse(name: str, data) -> str:
    """拼一条 SSE 事件消息"""
    return f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post("/stream", summary="流式问答（SSE 打字机）")
def chat_stream(body: ChatRequest, user: dict = Depends(get_current_user)):
    question = body.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="问题不能为空")

    # ---- 1. 会话处理：没传会话就新建，传了则校验归属 ----
    session_id = body.session_id
    is_new_session = False
    with get_conn() as conn:
        if session_id is None:
            cur = conn.execute(
                "INSERT INTO sessions (user_id, title) VALUES (?, ?)",
                (user["id"], question[:20] + ("…" if len(question) > 20 else "")),
            )
            session_id = cur.lastrowid
            is_new_session = True
        else:
            row = conn.execute(
                "SELECT id FROM sessions WHERE id = ? AND user_id = ?",
                (session_id, user["id"]),
            ).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="会话不存在")

        # ---- 2. 消息落库：用户消息 + 占位的助手消息 ----
        cur = conn.execute(
            "INSERT INTO messages (session_id, role, content) VALUES (?, 'user', ?)",
            (session_id, question),
        )
        user_msg_id = cur.lastrowid
        cur = conn.execute(
            "INSERT INTO messages (session_id, role, content, citations) VALUES (?, 'assistant', '', '[]')",
            (session_id,),
        )
        assistant_msg_id = cur.lastrowid
        conn.execute(
            "UPDATE sessions SET updated_at = datetime('now', 'localtime') WHERE id = ?",
            (session_id,),
        )
        # ---- 3. 组装对话历史（供查询改写和大模型理解指代） ----
        hist_rows = conn.execute(
            "SELECT role, content FROM messages WHERE session_id = ? AND id < ? "
            "ORDER BY id DESC LIMIT ?",
            (session_id, user_msg_id, config.HISTORY_WINDOW),
        ).fetchall()
    history_text = "\n".join(
        f"{'用户' if r['role'] == 'user' else '助手'}：{r['content']}" for r in reversed(hist_rows)
    )

    def save_assistant(content: str, citations: list):
        """回答结束后把完整内容写回助手消息"""
        with get_conn() as conn:
            conn.execute(
                "UPDATE messages SET content = ?, citations = ? WHERE id = ?",
                (content, json.dumps(citations, ensure_ascii=False), assistant_msg_id),
            )

    def generate():
        try:
            if is_new_session:
                yield _sse("session", {"session_id": session_id, "title": question[:20]})
            yield _sse("meta", {
                "session_id": session_id,
                "user_message_id": user_msg_id,
                "assistant_message_id": assistant_msg_id,
            })

            # ---- 语义缓存命中（可选增强）：直接返回缓存答案，省一次大模型调用 ----
            cached = semantic_cache.lookup(question)
            if cached is not None:
                answer, citations = cached
                save_assistant(answer, citations)
                yield _sse("citations", citations)
                yield _sse("delta", {"text": answer})
                yield _sse("done", {"full_text": answer, "cached": True})
                return

            # ---- 正常流水线：检索 → 生成（逐段推送） ----
            try:
                for kind, data in rag_pipeline.ask_stream(question, history_text):
                    if kind == "citations":
                        yield _sse("citations", data)
                    elif kind == "delta":
                        yield _sse("delta", {"text": data})
                    elif kind == "done":
                        save_assistant(data["full_text"], data["citations"])
                        semantic_cache.store(question, data["full_text"], data["citations"])
                        yield _sse("done", {"full_text": data["full_text"], "cached": False})
            except Exception as exc:
                # 模型/网络出错：给用户友好提示，而不是白屏
                msg = "抱歉，回答时出现错误，请稍后重试。"
                save_assistant(msg, [])
                print(f"[警告] 问答流水线出错：{exc}")
                yield _sse("error", {"message": msg})
        except Exception as exc:
            yield _sse("error", {"message": f"系统错误：{exc}"})

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/feedback", summary="对回答点赞/点踩")
def feedback(body: FeedbackRequest, user: dict = Depends(get_current_user)):
    """校验消息归属（只能评价自己会话里的回答）"""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT m.id FROM messages m JOIN sessions s ON m.session_id = s.id "
            "WHERE m.id = ? AND s.user_id = ? AND m.role = 'assistant'",
            (body.message_id, user["id"]),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="消息不存在")
        conn.execute("UPDATE messages SET feedback = ? WHERE id = ?", (body.feedback, body.message_id))
    add_log(user["id"], user["username"], "feedback", f"消息 #{body.message_id} 收到{body.feedback}")
    return {"detail": "反馈已记录"}
