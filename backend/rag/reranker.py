"""
重排序（Rerank）模块：对候选片段精细打分，挑出与问题最相关的片段

原理：第一轮混合检索是"海选"（捞回十几条候选），重排序是"复试"——
用一个专门的模型把每条候选和问题放在一起精细比对打分，只留下最相关的几条。
这里使用百炼 qwen3-rerank（原 gte-rerank 已下线，此为官方替代）。
"""
import requests

from backend import config


def rerank(query: str, documents: list[str], top_n: int) -> list[tuple[int, float]]:
    """
    输入：问题 + 候选片段列表
    输出：[(候选片段下标, 相关度分数), ...]，按分数从高到低排序，最多 top_n 条
    """
    if not documents:
        return []
    if config.MOCK_LLM:
        # 压测模式：本地假重排（不调用百炼 API）
        from backend.rag.mock import fake_rerank

        return fake_rerank(query, documents, top_n)
    top_n = min(top_n, len(documents))
    headers = {"Authorization": f"Bearer {config.DASHSCOPE_API_KEY}"}
    # 优先尝试 OpenAI 兼容模式端点（与对话/向量化同一地址体系）
    url = config.DASHSCOPE_BASE_URL.rstrip("/") + "/rerank"
    payload = {
        "model": config.RERANK_MODEL,
        "query": query,
        "documents": documents,
        "top_n": top_n,
    }
    try:
        resp = requests.post(url, json=payload, headers=headers, timeout=60)
        if resp.status_code == 200:
            data = resp.json()
            results = data.get("results") or data.get("output", {}).get("results") or []
            pairs = [
                (int(r["index"]), float(r.get("relevance_score", 0.0)))
                for r in results
                if "index" in r
            ]
            pairs.sort(key=lambda p: -p[1])
            return pairs[:top_n]
        # 兼容模式不通则尝试百炼原生端点（两套接口格式都兼容）
        if resp.status_code in (404, 405):
            return _rerank_native(query, documents, top_n, headers)
    except requests.RequestException:
        # 网络异常时兜底尝试原生端点一次，再失败就交给调用方降级
        try:
            return _rerank_native(query, documents, top_n, headers)
        except requests.RequestException:
            pass
    return []


def _rerank_native(query: str, documents: list[str], top_n: int, headers: dict) -> list[tuple[int, float]]:
    """百炼原生 DashScope 重排端点（兼容模式的兜底方案）"""
    url = "https://dashscope.aliyuncs.com/api/v1/services/rerank/text-rerank/text-rerank"
    payload = {
        "model": config.RERANK_MODEL,
        "input": {"query": query, "documents": documents},
        "parameters": {"top_n": top_n, "return_documents": False},
    }
    resp = requests.post(url, json=payload, headers=headers, timeout=60)
    resp.raise_for_status()
    results = resp.json().get("output", {}).get("results", [])
    pairs = [
        (int(r["index"]), float(r.get("relevance_score", 0.0)))
        for r in results
        if "index" in r
    ]
    pairs.sort(key=lambda p: -p[1])
    return pairs[:top_n]
