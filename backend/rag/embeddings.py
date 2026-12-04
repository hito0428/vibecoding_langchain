"""
向量化（Embedding）模块：把文字"翻译"成一串数字向量

原理：向量是内容的"指纹"——意思相近的两段文字，指纹也相近。
提问时把问题也翻译成指纹，和知识库里所有指纹比相似度，就能找到相关资料。
这里使用百炼的 text-embedding-v4 模型（云端 API，用户已拍板）。
"""
from langchain_openai import OpenAIEmbeddings

from backend import config

# 单例：向量化对象创建一次全局复用（ChromaDB 会长期持有它）
_embedder = None


def get_embeddings():
    global _embedder
    if _embedder is None:
        if config.MOCK_LLM:
            # 压测模式：本地假向量化（不调用百炼 API）
            from backend.rag.mock import FakeEmbeddings

            _embedder = FakeEmbeddings()
            return _embedder
        if not config.DASHSCOPE_API_KEY:
            raise RuntimeError("未配置 DASHSCOPE_API_KEY，请在项目根目录 .env 文件中填写百炼 API Key")
        _embedder = OpenAIEmbeddings(
            model=config.EMBEDDING_MODEL,
            api_key=config.DASHSCOPE_API_KEY,
            base_url=config.DASHSCOPE_BASE_URL,
            # 关键开关：新版 langchain-openai 默认先做 tiktoken 分词预处理，
            # 会把文本转成"数字编号"再发给百炼，而百炼兼容模式只认原始文本。
            # 关闭后直接发送原文（我们的分块仅 500 字，远低于模型 8192 长度限制，无需预处理）
            check_embedding_ctx_length=False,
            # 批量上限：百炼 text-embedding-v4 规定一次请求最多 10 条文本，
            # 超过会报 400（batch size ... larger than 10）。
            # 设置 chunk_size=10 后，多条文本会被自动切成每批 10 条分多次请求。
            chunk_size=10,
        )
    return _embedder


def embed_query(text: str) -> list[float]:
    """把一段文字翻译成向量（供检索、语义缓存使用）"""
    return get_embeddings().embed_query(text)
