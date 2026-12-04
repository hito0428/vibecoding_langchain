"""
向量化（Embedding）模块的单元测试

背景：百炼 text-embedding-v4 规定一次请求最多 10 条文本，
超过会报 400 "batch size is invalid, it should not be larger than 10"。
修复方式：OpenAIEmbeddings 设 chunk_size=10，多批自动切分。
"""
from backend import config
from backend.rag import embeddings


class _FakeClient:
    """假 API 客户端：记录每批请求的条数，返回假向量（不碰网络）"""

    def __init__(self):
        self.batches = []

    def create(self, input, **kwargs):
        self.batches.append(len(input))
        return {"data": [{"embedding": [0.1] * 8} for _ in input]}


def test_real_embedder_chunk_size_10(monkeypatch):
    """真实向量化对象的 chunk_size 必须是 10（百炼批量上限）"""
    monkeypatch.setattr(config, "MOCK_LLM", False)
    monkeypatch.setattr(config, "DASHSCOPE_API_KEY", "test-key")
    monkeypatch.setattr(embeddings, "_embedder", None)  # 清掉缓存的实例
    emb = embeddings.get_embeddings()
    assert emb.chunk_size == 10


def test_embed_documents_splits_into_small_batches(monkeypatch):
    """25 条文本应自动切成 10/10/5 三批请求，杜绝 batch too large 错误"""
    monkeypatch.setattr(config, "MOCK_LLM", False)
    monkeypatch.setattr(config, "DASHSCOPE_API_KEY", "test-key")
    monkeypatch.setattr(embeddings, "_embedder", None)
    emb = embeddings.get_embeddings()
    fake = _FakeClient()
    monkeypatch.setattr(emb, "client", fake)
    out = emb.embed_documents([f"text{i}" for i in range(25)])
    assert len(out) == 25
    assert fake.batches == [10, 10, 5]
