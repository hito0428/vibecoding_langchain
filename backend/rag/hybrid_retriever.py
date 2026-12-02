"""
混合检索器：向量检索 + BM25 关键词检索 → RRF 融合 → 重排序

流程（像招聘：海选 → 初筛 → 复试）：
1. 向量检索捞 top-15（懂"意思"）+ BM25 捞 top-15（懂"精确词"）
2. RRF 融合：两路结果按名次加权合并去重（互不认识的评委各投一票，按排名折算）
3. 重排序：百炼 rerank 模型对候选精细打分，只留最相关的 top-5
对外实现 LangChain 标准的 BaseRetriever 接口（符合"用 LangChain"的要求）。
"""
from typing import List

from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever

from backend import config
from backend.rag.bm25_index import bm25_index
from backend.rag.reranker import rerank
from backend.rag.vector_store import query as vector_query

RRF_K = 60  # RRF 融合常数（业界常用值：名次越靠前权重越高）


def retrieve(query: str) -> list[dict]:
    """核心检索：返回 [{"id", "text", "metadata", "score"}, ...]（重排序后的 top-N）"""
    # ---- 第一步：两路各自捞候选 ----
    vec_hits = vector_query([query], config.VECTOR_TOP_K)
    bm_hits = bm25_index.search(query, config.BM25_TOP_K)

    # ---- 第二步：RRF 融合（按名次折算分数后合并去重） ----
    merged: dict[str, dict] = {}
    for rank, hit in enumerate(vec_hits):
        entry = merged.setdefault(hit["id"], {**hit, "rrf": 0.0})
        entry["rrf"] = entry.get("rrf", 0.0) + 1.0 / (RRF_K + rank + 1)
    for rank, hit in enumerate(bm_hits):
        entry = merged.setdefault(hit["id"], {**hit, "rrf": 0.0})
        entry["rrf"] = entry.get("rrf", 0.0) + 1.0 / (RRF_K + rank + 1)
    ranked = sorted(merged.values(), key=lambda h: -h["rrf"])
    if not ranked:
        return []

    # ---- 第三步：重排序精选 ----
    # 给重排模型留足候选（至少 3 倍余量），它挑出最相关的 top-K
    candidates = ranked[: max(config.RERANK_TOP_K * 3, 5)]
    try:
        pairs = rerank(query, [c["text"] for c in candidates], top_n=config.RERANK_TOP_K)
    except Exception as exc:
        print(f"[警告] 重排序失败，降级使用融合分数：{exc}")
        pairs = []
    if pairs:
        return [{**candidates[idx], "score": round(score, 4)} for idx, score in pairs]
    # 降级：重排不可用时直接用 RRF 排名结果
    return [{**c, "score": round(c["rrf"], 4)} for c in candidates[: config.RERANK_TOP_K]]


class HybridRetriever(BaseRetriever):
    """LangChain 标准检索器包装（供 LangChain 链路调用，也方便论文引用标准用法）"""

    def _get_relevant_documents(
        self,
        query: str,
        *,
        run_manager: CallbackManagerForRetrieverRun | None = None,
    ) -> List[Document]:
        hits = retrieve(query)
        return [
            Document(page_content=h["text"], metadata={**h["metadata"], "score": h["score"]})
            for h in hits
        ]
