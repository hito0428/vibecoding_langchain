"""
BM25 关键词检索：像搜索引擎一样按"关键词命中"打分

为什么要它？向量检索懂意思（"实惠"≈"便宜"），但精确词容易漏（商品型号"SKU-123"）；
BM25 恰好相反——一字不差的关键词一搜一个准。两条腿走路 = 混合检索，召回更全。

实现：jieba 中文分词 + rank_bm25 算法；索引快照存本地文件，重启秒级恢复。
"""
import json
import threading

import jieba
from rank_bm25 import BM25Okapi

from backend import config

# 电商领域常用词加入分词词典，防止被错误切开（如"包邮""七天无理由"）
for _word in ("包邮", "七天无理由", "满减", "券后", "保修期", "限时购"):
    jieba.add_word(_word)


class BM25Index:
    """自建 BM25 关键词索引（进程内单例）"""

    def __init__(self):
        self._lock = threading.Lock()  # 锁：防止多线程同时改索引
        self.docs = []                 # [{"id", "text", "metadata"}]
        self.tokens = []               # 每条文档的分词结果（与 docs 对齐）
        self.bm25 = None               # rank_bm25 的检索器对象
        self._load_snapshot()

    # ---------- 持久化 ----------
    def _load_snapshot(self):
        """启动时从快照文件恢复索引"""
        if config.BM25_SNAPSHOT_PATH.exists():
            try:
                data = json.loads(config.BM25_SNAPSHOT_PATH.read_text(encoding="utf-8"))
                self.docs = data.get("docs", [])
                self.tokens = [jieba.lcut(d["text"]) for d in self.docs]
                if self.tokens:
                    self.bm25 = BM25Okapi(self.tokens)
            except Exception as exc:
                print(f"[警告] BM25 快照加载失败（将重建）：{exc}")

    def _save_snapshot(self):
        """改完索引后立刻落盘（数据量小时开销可忽略）"""
        try:
            config.BM25_SNAPSHOT_PATH.write_text(
                json.dumps({"docs": self.docs}, ensure_ascii=False), encoding="utf-8"
            )
        except Exception as exc:
            print(f"[警告] BM25 快照保存失败：{exc}")

    # ---------- 增删查 ----------
    def add(self, items: list[dict]):
        """批量加入（items 与向量库同一格式）"""
        if not items:
            return
        with self._lock:
            self.docs.extend(items)
            self.tokens.extend(jieba.lcut(it["text"]) for it in items)
            self.bm25 = BM25Okapi(self.tokens)
            self._save_snapshot()

    def remove_by_ids(self, ids: set[str]):
        """按编号删除（删除文档时调用）"""
        if not ids:
            return
        with self._lock:
            kept_docs, kept_tokens = [], []
            for doc, tok in zip(self.docs, self.tokens):
                if doc["id"] not in ids:
                    kept_docs.append(doc)
                    kept_tokens.append(tok)
            self.docs, self.tokens = kept_docs, kept_tokens
            self.bm25 = BM25Okapi(self.tokens) if self.tokens else None
            self._save_snapshot()

    def search(self, query: str, top_k: int) -> list[dict]:
        """返回 [{"id", "text", "metadata", "score"}, ...]，分数为 0 的（毫无关键词命中）不返回"""
        with self._lock:
            if self.bm25 is None:
                return []
            scores = self.bm25.get_scores(jieba.lcut(query))
            order = sorted(range(len(scores)), key=lambda i: -scores[i])[:top_k]
            return [
                {"id": self.docs[i]["id"], "text": self.docs[i]["text"],
                 "metadata": self.docs[i].get("metadata", {}), "score": round(float(scores[i]), 4)}
                for i in order
                if scores[i] > 0
            ]


# 全局单例：整个后端共用这一个索引
bm25_index = BM25Index()
