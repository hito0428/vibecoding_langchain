"""
查询改写模块：把"话只说了一半"的问题补完整，再拿去检索

典型场景：用户先问"A 商品多少钱"，接着问"那它包邮吗？"——
"它"指的是什么，检索系统看不懂。这时让大模型结合对话历史，
把追问改写完整（"A 商品是否包邮"），检索命中率大幅提升。
"""
from backend.rag.llm import chunk_text, get_chat_model
from backend.rag.prompts import QUERY_REWRITE_PROMPT


def rewrite_query(question: str, history_text: str) -> str:
    """
    输入：当前问题 + 对话历史文本（可为空）
    输出：独立完整的检索用问题；没有历史或改写失败时原样返回（降级不报错）
    """
    if not history_text.strip():
        return question
    try:
        # 轻量调用：温度 0（回答稳定不发挥）+ 非流式
        model = get_chat_model(streaming=False, temperature=0.0)
        resp = model.invoke(QUERY_REWRITE_PROMPT.format(history=history_text, question=question))
        rewritten = chunk_text(resp).strip().strip("「」『』\"'")
        return rewritten if rewritten else question
    except Exception as exc:
        print(f"[警告] 查询改写失败，使用原问题：{exc}")
        return question
