"""
推荐问题生成器：新会话欢迎页展示"知识库里大家可能会问的问题"

用户拍板方案：大模型根据知识库内容生成 + 按知识库版本缓存——
知识库不变就一直用缓存（不重复花钱），内容一变化（版本号 +1）自动重新生成一次。
缓存存在 meta 表里（key = suggestions_v{版本号}），与知识库同库同生命周期。
"""
import json

from langchain_core.messages import HumanMessage

from backend import config
from backend.database import get_conn, get_kb_version
from backend.rag.llm import get_chat_model

# 知识库为空 / 生成失败时的兜底问题（保证欢迎页永远有内容可点）
DEFAULT_QUESTIONS = [
    "这个商品多少钱？",
    "有哪些商品参加包邮？",
    "商品的保修政策是什么？",
    "支持七天无理由退货吗？",
]

# 压测模式（假模型）用的固定问题：与压测剧本里的提问一致，不调 API
MOCK_QUESTIONS = ["保温杯多少钱？", "蓝牙耳机保修多久？", "哪些商品参加包邮？", "台灯支持调色温吗？"]


def get_suggestions() -> list[str]:
    """返回 4 条推荐问题：优先缓存，其次现场生成并缓存"""
    version = get_kb_version()
    key = f"suggestions_v{version}"

    # 1. 先查缓存（知识库版本没变就直接用，零 API 花费）
    with get_conn() as conn:
        row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
    if row:
        try:
            cached = json.loads(row["value"])
            if isinstance(cached, list) and cached:
                return cached
        except Exception:
            pass  # 缓存内容损坏：当作没有缓存，重新生成

    # 2. 现场生成并写入缓存
    questions = _generate()
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO meta (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, json.dumps(questions, ensure_ascii=False)),
        )
    return questions


def _generate() -> list[str]:
    """让大模型结合知识库实际内容生成推荐问题"""
    with get_conn() as conn:
        docs = conn.execute(
            "SELECT filename FROM documents WHERE status = 'ready' LIMIT 8"
        ).fetchall()
        samples = conn.execute(
            "SELECT content FROM chunks ORDER BY id DESC LIMIT 3"
        ).fetchall()
    if not docs:
        return DEFAULT_QUESTIONS  # 知识库为空：用固定示例
    if config.MOCK_LLM:
        return MOCK_QUESTIONS  # 压测模式：不调 API

    doc_names = "、".join(r["filename"] for r in docs)
    sample_text = "\n".join(r["content"][:200] for r in samples)
    model = get_chat_model(streaming=False, temperature=0.7)
    try:
        resp = model.invoke([HumanMessage(content=(
            "你是一个电商知识库问答系统的引导助手。知识库里现有这些文档："
            f"{doc_names}\n部分内容节选：\n{sample_text}\n"
            "请生成 5 个用户最可能问的问题（要结合知识库实际内容），"
            "每行一个问题，不要编号、不要引号、不要任何解释。"
        ))])
        lines = [ln.strip(" -·\t0123456789.、") for ln in str(resp.content).splitlines()]
        questions = [ln for ln in lines if 2 < len(ln) <= 40][:4]
        return questions if len(questions) >= 3 else DEFAULT_QUESTIONS
    except Exception as exc:
        print(f"[警告] 推荐问题生成失败，使用固定示例：{exc}")
        return DEFAULT_QUESTIONS
