"""
向量库模块：ChromaDB 的封装（增/查/删）

原理：ChromaDB 是"向量数据库"（用户已拍板选定）——它把每段文字翻译成指纹向量存起来，
查询时自动找最相似的。数据存在本地 backend/data/chroma 文件夹，重启不丢。
"""
import chromadb
from chromadb.config import Settings

from backend import config
from backend.rag.embeddings import get_embeddings

COLLECTION_NAME = "ecom_kb"  # 集合名：一个"集合"就像一个 Excel 表，存全部知识分块

_client = None


def get_client() -> chromadb.PersistentClient:
    """获取 ChromaDB 客户端（单例）"""
    global _client
    if _client is None:
        _client = chromadb.PersistentClient(
            path=str(config.CHROMA_DIR),
            # 关闭匿名遥测：数据完全留在本地（隐私承诺）
            settings=Settings(anonymized_telemetry=False),
        )
    return _client


class _LangChainEmbeddingFunction:
    """
    适配器：把 LangChain 的向量化对象包装成 ChromaDB 认识的嵌入函数。
    新版 ChromaDB 的嵌入函数协议要求同时具备：
    name() / __call__() / embed_query() / embed_documents()
    而 LangChain 的对象只有后两个方法，所以需要这层"转接头"。
    """

    def __init__(self, lc_embeddings):
        self._embeddings = lc_embeddings

    def name(self) -> str:
        return "langchain-embedding"

    def __call__(self, input):
        # 批量调用：input 是文本列表，返回对应的向量列表（交给百炼 API 计算）
        return self._embeddings.embed_documents(list(input))

    def embed_query(self, input):
        # ChromaDB 查询时传的是【列表】（如 [问题文本]）并要求返回向量列表，
        # 而 LangChain 的 embed_query 只收单个字符串——这里做双向兼容。
        if isinstance(input, str):
            return [self._embeddings.embed_query(input)]
        if isinstance(input, list):
            if input and isinstance(input[0], str):
                return self._embeddings.embed_documents(input)
            return input  # 传入的已经是向量，原样返回
        return self._embeddings.embed_documents(list(input))

    def embed_documents(self, input):
        return self._embeddings.embed_documents(list(input))


def get_collection():
    """获取/创建集合：HNSW 索引（检索加速）+ 余弦相似度；向量化交给百炼 API"""
    return get_client().get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=_LangChainEmbeddingFunction(get_embeddings()),
        metadata={"hnsw:space": "cosine"},
    )


def add_chunks(items: list[dict]):
    """
    批量写入分块。items = [{"id": 唯一编号, "text": 文本, "metadata": {...}}, ...]
    id 采用约定格式 doc{文档id}_chunk{序号}，是引用溯源的关键桥梁。
    """
    if not items:
        return
    get_collection().add(
        ids=[it["id"] for it in items],
        documents=[it["text"] for it in items],
        metadatas=[it["metadata"] for it in items],
    )


def query(texts: list[str], top_k: int) -> list[dict]:
    """
    语义检索：返回 [{"id", "text", "metadata", "score"}, ...]
    score 由余弦距离换算（越大越相似）
    """
    if not texts:
        return []
    result = get_collection().query(query_texts=texts, n_results=top_k)
    hits = []
    for ids, docs, metas, dists in zip(
        result.get("ids", [[]]), result.get("documents", [[]]),
        result.get("metadatas", [[]]), result.get("distances", [[]]),
    ):
        for i in range(len(ids)):
            hits.append({
                "id": ids[i],
                "text": docs[i],
                "metadata": metas[i] or {},
                "score": round(1.0 - float(dists[i]), 4),
            })
    return hits


def delete_by_ids(ids: list[str]):
    """按编号删除向量（删除文档时调用）"""
    if not ids:
        return
    get_collection().delete(ids=ids)


def count() -> int:
    """当前向量总数"""
    return get_collection().count()
