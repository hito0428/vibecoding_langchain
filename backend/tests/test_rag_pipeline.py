"""
RAG 流水线纯逻辑（rag_pipeline）的单元测试
引用溯源（finalize_citations）不碰模型与检索；上下文组装 mock 掉检索
覆盖：引用编号映射、重复标注、无标注兜底、越界编号忽略、上下文编号组装
"""
from backend.rag import rag_pipeline


def _citations():
    """4 条假引用（对应编号 1~4）"""
    return [
        {"doc_id": 1, "doc_name": "商品目录.md", "chunk_index": 0, "snippet": "片段1", "score": 0.9},
        {"doc_id": 2, "doc_name": "售后政策.txt", "chunk_index": 1, "snippet": "片段2", "score": 0.8},
        {"doc_id": 3, "doc_name": "商品清单.xlsx", "chunk_index": 0, "snippet": "片段3", "score": 0.7},
        {"doc_id": 4, "doc_name": "使用说明.docx", "chunk_index": 0, "snippet": "片段4", "score": 0.6},
    ]


def test_citation_markers_mapped():
    """回答标了【1】【3】，就只返回对应引用"""
    result = rag_pipeline.finalize_citations("价格是 89.9 元【1】。保修一年【3】。", _citations())
    assert [c["doc_id"] for c in result] == [1, 3]


def test_duplicate_marker_counted_once():
    """同一编号出现多次只算一条"""
    result = rag_pipeline.finalize_citations("【1】……另外【1】", _citations())
    assert [c["doc_id"] for c in result] == [1]


def test_no_marker_fallback_top3():
    """模型没按要求标注时，用最相关的前 3 条兜底"""
    result = rag_pipeline.finalize_citations("回答里没有任何标注", _citations())
    assert [c["doc_id"] for c in result] == [1, 2, 3]


def test_out_of_range_marker_ignored():
    """模型乱编编号（如【9】）时忽略它并走兜底"""
    result = rag_pipeline.finalize_citations("答案是【9】", _citations())
    assert [c["doc_id"] for c in result] == [1, 2, 3]


def test_empty_citations_ok():
    """引用列表为空时不报错"""
    assert rag_pipeline.finalize_citations("随便【1】", []) == []


def test_build_context_numbering(monkeypatch):
    """检索到的片段应编号为【1】【2】并组装成上下文，引用信息齐全"""
    monkeypatch.setattr(rag_pipeline, "retrieve", lambda q: [
        {"id": "doc1_chunk0", "text": "保温杯 89.9 元",
         "metadata": {"doc_id": 1, "doc_name": "商品目录.md", "chunk_index": 0}, "score": 0.9},
        {"id": "doc2_chunk0", "text": "满99包邮",
         "metadata": {"doc_id": 2, "doc_name": "售后政策.txt", "chunk_index": 0}, "score": 0.8},
    ])
    context, citations, standalone = rag_pipeline.build_context("保温杯包邮吗", "")
    assert "【1】保温杯 89.9 元" in context
    assert "【2】满99包邮" in context
    assert citations[0]["doc_name"] == "商品目录.md"
    assert citations[1]["chunk_index"] == 0
    assert standalone == "保温杯包邮吗"  # 无历史时原样返回，不调模型
