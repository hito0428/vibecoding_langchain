"""
RAG 流水线总编排：整个问答的"生产线"

流程：查询改写 → 混合检索 → 重排序 → 拼提示词 → 流式生成 → 引用溯源

对外提供 ask_stream() 生成器，逐段产出：
    ("citations", [引用列表])  —— 检索完成后、回答开始前（前端先展示引用）
    ("delta", 文本片段)        —— 回答逐段输出（打字机效果）
    ("done", {"full_text", "citations"}) —— 回答结束，带最终引用
"""
import re

from langchain_core.messages import HumanMessage, SystemMessage

from backend import config
from backend.rag.hybrid_retriever import retrieve
from backend.rag.llm import chunk_text, get_chat_model
from backend.rag.prompts import IMAGE_SYSTEM_PROMPT, QA_PROMPT, SYSTEM_PROMPT
from backend.rag.query_rewriter import rewrite_query

# 匹配回答中的引用标注，如【1】、【2】
CITATION_PATTERN = re.compile(r"【(\d+)】")

# 知识库为空/检索不到时的固定答复
NO_ANSWER_TEXT = "知识库中没有相关信息，暂时无法回答这个问题。管理员可先在「知识库管理」中上传相关文档。"


def build_context(question: str, history_text: str) -> tuple[str, list[dict], str]:
    """
    检索环节：改写问题 → 混合检索+重排 → 组装编号上下文
    返回：(上下文文本, 引用列表, 改写后的问题)
    """
    standalone = rewrite_query(question, history_text)
    hits = retrieve(standalone)

    context_parts, citations = [], []
    for i, hit in enumerate(hits, start=1):
        context_parts.append(f"【{i}】{hit['text']}")
        meta = hit.get("metadata") or {}
        citations.append({
            "doc_id": meta.get("doc_id"),
            "doc_name": meta.get("doc_name", "未知文档"),
            "chunk_index": meta.get("chunk_index"),
            "source_url": meta.get("source_url"),
            "snippet": hit["text"][:200] + ("……" if len(hit["text"]) > 200 else ""),
            "score": hit.get("score"),
        })
    return "\n\n".join(context_parts), citations, standalone


def finalize_citations(full_text: str, citations: list[dict]) -> list[dict]:
    """
    引用溯源（纯逻辑，可独立测试）：从回答文本中提取【n】标注，映射回对应引用片段。
    - 只保留编号真实存在的标注（防止模型乱编编号）
    - 同一编号出现多次只算一条
    - 一个标注都没有时，用最相关的前 3 条兜底（保证界面始终有引用可看）
    """
    used = {int(n) for n in CITATION_PATTERN.findall(full_text)}
    picked = [c for i, c in enumerate(citations, start=1) if i in used]
    return picked if picked else citations[:3]


def build_messages(context: str, question: str, history_text: str, image_url: str | None = None):
    """
    组装发给大模型的消息（独立函数，方便测试）。

    图片模式：用户消息变成"文字 + 图片"两段式内容（qwen-plus 具备看图能力，
    用户拍板：图片仅当轮有效、不参与检索），并换用"看图模式"系统提示词——
    图片问题通常与知识库无关，规则比纯文字模式宽松。
    """
    # 对话历史用于大模型理解指代（如"红色的那款"），有才带上
    history_block = history_text if history_text.strip() else "（无，这是本会话的第一条消息）"
    if not context:
        context = "（知识库中没有检索到相关资料）"
    text = QA_PROMPT.format(context=context, history=history_block, question=question)
    if image_url:
        text += "\n（用户上传了一张图片，请结合图片内容回答上述问题）"
        content = [
            {"type": "text", "text": text},
            {"type": "image_url", "image_url": {"url": image_url}},
        ]
        system = IMAGE_SYSTEM_PROMPT
    else:
        content = text
        system = SYSTEM_PROMPT
    return [
        SystemMessage(content=system),
        HumanMessage(content=content),
    ]


def ask_stream(question: str, history_text: str = "", image_url: str | None = None):
    """
    流式问答生成器（SSE 接口和命令行调试都走这里）
    产出 (事件名, 数据) 元组，见模块顶部说明。
    """
    context, citations, _ = build_context(question, history_text)
    yield ("citations", citations)

    # 纯文字且检索不到内容：直接给固定答复（不浪费大模型调用）。
    # 带图片的提问例外：图片问题本就与知识库无关，照样发给模型看图回答。
    if not context and not image_url:
        yield ("delta", NO_ANSWER_TEXT)
        yield ("done", {"full_text": NO_ANSWER_TEXT, "citations": []})
        return

    model = get_chat_model(streaming=True, vision=bool(image_url))
    messages = build_messages(context, question, history_text, image_url)

    parts: list[str] = []
    for chunk in model.stream(messages):
        piece = chunk_text(chunk)
        if piece:
            parts.append(piece)
            yield ("delta", piece)

    full_text = "".join(parts).strip()
    final_citations = finalize_citations(full_text, citations)

    yield ("done", {"full_text": full_text, "citations": final_citations})
