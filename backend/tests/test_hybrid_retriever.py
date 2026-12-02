"""
混合检索器（hybrid_retriever）的单元测试
注意：向量库、BM25、重排全部用假数据替代（mock），绝不碰真实数据与百炼 API
覆盖：RRF 融合去重、重排结果生效、重排失败降级、知识库为空
"""
from backend.rag import hybrid_retriever
from backend.rag.bm25_index import bm25_index


def _fake_vector_hits():
    """假向量检索结果：两条命中"""
    return [
        {"id": "doc1_chunk0", "text": "保温杯 89.9 元", "metadata": {"doc_id": 1}, "score": 0.9},
        {"id": "doc1_chunk1", "text": "保温杯保温效果", "metadata": {"doc_id": 1}, "score": 0.8},
    ]


def _fake_bm_hits():
    """假 BM25 结果：其中一条与向量路重叠（doc1_chunk1）"""
    return [
        {"id": "doc1_chunk1", "text": "保温杯保温效果", "metadata": {"doc_id": 1}, "score": 5.0},
        {"id": "doc2_chunk0", "text": "包邮政策", "metadata": {"doc_id": 2}, "score": 3.0},
    ]


def test_rerank_result_ordering(monkeypatch):
    """重排成功后，输出应严格按重排分数排序
    候选按 RRF 融合分排列为 [doc1_chunk1, doc1_chunk0, doc2_chunk0]（doc1_chunk1 被两路命中、分最高），
    重排返回下标 2、0 → 输出应为候选第 3 条、第 1 条
    """
    monkeypatch.setattr(hybrid_retriever, "vector_query", lambda texts, k: _fake_vector_hits())
    monkeypatch.setattr(bm25_index, "search", lambda q, k: _fake_bm_hits())
    monkeypatch.setattr(hybrid_retriever, "rerank", lambda q, docs, top_n: [(2, 0.95), (0, 0.2)])
    hits = hybrid_retriever.retrieve("保温杯")
    assert [h["id"] for h in hits] == ["doc2_chunk0", "doc1_chunk1"]
    assert hits[0]["score"] == 0.95


def test_rrf_merge_dedup(monkeypatch):
    """两路命中同一分块时应合并去重，且融合分更高者排前面"""
    monkeypatch.setattr(hybrid_retriever, "vector_query", lambda texts, k: _fake_vector_hits())
    monkeypatch.setattr(bm25_index, "search", lambda q, k: _fake_bm_hits())
    monkeypatch.setattr(hybrid_retriever, "rerank", lambda q, docs, top_n: [(0, 0.9), (1, 0.8), (2, 0.7)])
    hits = hybrid_retriever.retrieve("保温杯")
    ids = [h["id"] for h in hits]
    assert len(ids) == len(set(ids))  # 没有重复条目
    assert ids[0] == "doc1_chunk1"    # 同时被两路命中，融合分最高


def test_rerank_failure_fallback(monkeypatch):
    """重排出错时降级用 RRF 融合分，整个检索不能崩掉"""
    monkeypatch.setattr(hybrid_retriever, "vector_query", lambda texts, k: _fake_vector_hits())
    monkeypatch.setattr(bm25_index, "search", lambda q, k: _fake_bm_hits())

    def broken_rerank(q, docs, top_n):
        raise RuntimeError("网络挂了")

    monkeypatch.setattr(hybrid_retriever, "rerank", broken_rerank)
    hits = hybrid_retriever.retrieve("保温杯")
    assert hits
    assert hits[0]["id"] == "doc1_chunk1"  # 融合分最高者仍在第一位


def test_empty_knowledge_base(monkeypatch):
    """知识库为空时返回空列表，不报错"""
    monkeypatch.setattr(hybrid_retriever, "vector_query", lambda texts, k: [])
    monkeypatch.setattr(bm25_index, "search", lambda q, k: [])
    assert hybrid_retriever.retrieve("任何问题") == []
