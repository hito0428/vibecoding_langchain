"""
对话模型工厂：创建阿里云百炼 qwen-plus 模型的接入对象

原理：百炼提供"OpenAI 兼容模式"接口，LangChain 的 ChatOpenAI 类把请求地址
指向百炼、API Key 用百炼的，就能直接调用通义千问系列模型。
"""
from langchain_openai import ChatOpenAI

from backend import config


def get_chat_model(streaming: bool = False, temperature: float = 0.3) -> ChatOpenAI:
    """
    创建一个对话模型对象。
    streaming=True 时支持逐字流式输出（聊天打字机效果用它）。
    """
    if config.MOCK_LLM:
        # 压测模式：本地假模型（不调用百炼 API）
        from backend.rag.mock import FakeChatModel

        return FakeChatModel()
    if not config.DASHSCOPE_API_KEY:
        raise RuntimeError("未配置 DASHSCOPE_API_KEY，请在项目根目录 .env 文件中填写百炼 API Key")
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
