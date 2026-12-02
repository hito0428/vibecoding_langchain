"""
假模型（压测开关 MOCK_LLM）的单元测试
覆盖：假对话模型流式输出与引用标注、假向量化维度与确定性、假重排排序
"""
from backend import config
from backend.rag import embeddings, llm, reranker


def test_fake_chat_model_streams_chunks(monkeypatch):
    """假对话模型：流式逐块输出，内容带【1】【2】引用标注，不碰网络"""
    monkeypatch.setattr(config, "MOCK_LLM", True)
    monkeypatch.setattr(config, "MOCK_DELAY", 0.0)  # 测试不等待
    model = llm.get_chat_model()
    text = "".join(c.content for c in model.stream([]))
    assert "89.9" in text
    assert "【1】" in text and "【2】" in text
    assert "【1】" in model.invoke([]).content


def test_fake_embeddings_shape_and_deterministic(monkeypatch):
    """假向量化：1024 维（与真实模型一致）、同一文本结果恒定、支持批量"""
    monkeypatch.setattr(config, "MOCK_LLM", True)
    monkeypatch.setattr(embeddings, "_embedder", None)  # 清掉可能缓存的真实实例
    emb = embeddings.get_embeddings()
    v = emb.embed_query("保温杯")
    assert len(v) == 1024
    assert emb.embed_query("保温杯") == v  # 确定性：同文本同向量
    assert len(emb.embed_documents(["a", "b"])) == 2


def test_fake_rerank_ordering(monkeypatch):
    """假重排：按原顺序取前 top_n，分数递减"""
    monkeypatch.setattr(config, "MOCK_LLM", True)
    pairs = reranker.rerank("q", ["a", "b", "c"], 2)
    assert pairs == [(0, 0.95), (1, 0.9)]
    assert reranker.rerank("q", [], 2) == []  # 空候选不报错
