"""
BM25 关键词索引（bm25_index）的单元测试
覆盖：增/查、删除、快照恢复（模拟重启）、空索引

注意：rank_bm25 库使用 ATIRE 变体的 IDF 公式——某词出现在一半文档中时权重恰好为 0，
语料太少（≤2 篇）会导致所有词权重归零。因此测试语料用真实规模（4 篇）。
"""
import pytest

from backend import config
from backend.rag.bm25_index import BM25Index

# 真实规模的测试语料（4 篇，模拟 4 个知识分块）
FOUR_DOCS = [
    {"id": "doc1_chunk0", "text": "真空保温杯 89.9 元，24 小时保温", "metadata": {}},
    {"id": "doc2_chunk0", "text": "无线蓝牙耳机 199 元，主动降噪", "metadata": {}},
    {"id": "doc3_chunk0", "text": "智能护眼台灯 159 元，无频闪", "metadata": {}},
    {"id": "doc4_chunk0", "text": "便携榨汁杯 129 元，USB 充电", "metadata": {}},
]


@pytest.fixture
def index(tmp_path, monkeypatch):
    """每个测试用独立的快照文件，互不干扰"""
    monkeypatch.setattr(config, "BM25_SNAPSHOT_PATH", tmp_path / "bm25_test.json")
    return BM25Index()


def test_add_and_search(index):
    """加入内容后，按关键词能搜到对应条目"""
    index.add(FOUR_DOCS)
    hits = index.search("保温杯", 5)
    assert [h["id"] for h in hits] == ["doc1_chunk0"]
    assert hits[0]["score"] > 0
    # 无关词搜不到任何东西
    assert index.search("不存在的商品词xyz", 5) == []


def test_remove(index):
    """删除后不再被召回，其他条目不受影响"""
    index.add(FOUR_DOCS)
    index.remove_by_ids({"doc1_chunk0"})
    assert index.search("保温杯", 5) == []
    assert [h["id"] for h in index.search("耳机", 5)] == ["doc2_chunk0"]


def test_snapshot_restore(tmp_path, monkeypatch):
    """模拟重启：新建索引对象后，能从快照文件恢复检索能力"""
    monkeypatch.setattr(config, "BM25_SNAPSHOT_PATH", tmp_path / "bm25_snap.json")
    idx1 = BM25Index()
    idx1.add(FOUR_DOCS)
    idx2 = BM25Index()  # 模拟重启后新对象
    assert [h["id"] for h in idx2.search("保温杯", 5)] == ["doc1_chunk0"]


def test_empty_index(index):
    """空索引查询返回空列表，不报错"""
    assert index.search("任何词", 5) == []
