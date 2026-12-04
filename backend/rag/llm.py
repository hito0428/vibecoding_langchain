"""
对话模型工厂：创建阿里云百炼 qwen-plus 模型的接入对象

原理：百炼提供"OpenAI 兼容模式"接口，LangChain 的 ChatOpenAI 类把请求地址
指向百炼、API Key 用百炼的，就能直接调用通义千问系列模型。
"""
import re

from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI

from backend import config


def get_chat_model(streaming: bool = False, temperature: float = 0.3, vision: bool = False) -> ChatOpenAI:
    """
    创建一个对话模型对象。
    streaming=True 时支持逐字流式输出（聊天打字机效果用它）。
    vision=True 时使用视觉模型 qwen-vl-plus（带图片的提问用它看图，
    用户拍板 2026-12-04；qwen-plus 是纯文字模型，不支持图片）。
    """
    if config.MOCK_LLM:
        # 压测模式：本地假模型（不调用百炼 API）
        from backend.rag.mock import FakeChatModel

        return FakeChatModel()
    if not config.DASHSCOPE_API_KEY:
        raise RuntimeError("未配置 DASHSCOPE_API_KEY，请在项目根目录 .env 文件中填写百炼 API Key")
    if vision:
        # 视觉模型没有"思考模式"参数，不能带 enable_thinking
        return ChatOpenAI(
            model=config.VISION_MODEL,
            api_key=config.DASHSCOPE_API_KEY,
            base_url=config.DASHSCOPE_BASE_URL,
            temperature=temperature,
            streaming=streaming,
        )
    return ChatOpenAI(
        model=config.LLM_MODEL,
        api_key=config.DASHSCOPE_API_KEY,
        base_url=config.DASHSCOPE_BASE_URL,
        temperature=temperature,
        streaming=streaming,
        # 关闭通义千问的"思考模式"：思考会拖慢流式输出的首字速度，客服问答不需要
        # 注意：新版 langchain-openai 用 extra_body 把参数放进请求体（model_kwargs 会被当方法参数而报错）
        extra_body={"enable_thinking": False},
    )


def chunk_text(chunk) -> str:
    """把模型流式输出的一个片段转成纯文本（兼容不同数据格式）"""
    content = getattr(chunk, "content", "")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        # 有的版本 content 是 [{"type":"text","text":"..."}] 结构
        return "".join(
            part.get("text", "") if isinstance(part, dict) else str(part)
            for part in content
        )
    return ""


def generate_title(question: str, answer: str) -> str:
    """
    用大模型把一轮问答提炼成 15 字以内的会话标题（用户拍板：大模型提炼）。

    - 压测模式（MOCK_LLM）：不调 API，直接截取问题前 20 字
    - 生成失败兜底：截取问题前 15 字，标题失败绝不影响正常问答
    """
    if config.MOCK_LLM:
        return question[:20] + ("…" if len(question) > 20 else "")
    model = get_chat_model(streaming=False, temperature=0.5)
    try:
        resp = model.invoke([
            HumanMessage(content=(
                "请为下面的对话提炼一个会话标题：不超过15个字，直接输出标题本身，"
                "不要引号、不要句号、不要任何解释。\n"
                f"用户问题：{question[:100]}\n助手回答（节选）：{answer[:200]}"
            ))
        ])
        title = str(resp.content).strip()
        title = re.sub(r'["\'「」『』“”]', "", title).strip()[:15]
    except Exception as exc:
        print(f"[警告] 标题提炼失败，用问题截断兜底：{exc}")
        title = ""
    return title or question[:15] + ("…" if len(question) > 15 else "")
