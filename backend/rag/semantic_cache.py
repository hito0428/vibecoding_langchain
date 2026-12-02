"""
语义缓存（可选增强功能，默认关闭，可在 .env 中开启）

原理：用户问过的问题，把答案缓存起来；以后再有人问"意思几乎一样"的问题，
直接返回缓存答案，省一次大模型调用（省钱 + 秒回）。

两个保险：
1. 相似度阈值 0.95——只有意思几乎相同的问题才算命中（防止答非所问）
2. 知识库版本号——文档有增删时版本 +1，旧缓存立即作废（防止答到旧知识）
"""
import json

import numpy as np

from backend import config
from backend.database import get_conn, get_kb_version
from backend.rag.embeddings import embed_query

SIMILARITY_THRESHOLD = 0.95


def lookup(question: str):
    """
    查缓存：命中返回 (answer, citations)，未命中/功能关闭返回 None
    """
    if not config.SEMANTIC_CACHE_ENABLED:
        return None
    try:
        qvec = np.array(embed_query(question), dtype=np.float32)
        kb_version = get_kb_version()
        with get_conn() as conn:
            rows = conn.execute(
                "SELECT id, question, question_vec, answer, citations FROM cache_entries WHERE kb_version = ?",
                (kb_version,),
            ).fetchall()
        best, best_sim = None, 0.0
        for row in rows:
            stored = np.frombuffer(row["question_vec"], dtype=np.float32)
            # 余弦相似度（向量都已归一化，点积即为余弦值）
            sim = float(np.dot(qvec / (np.linalg.norm(qvec) + 1e-9), stored / (np.linalg.norm(stored) + 1e-9)))
            if sim > best_sim:
                best, best_sim = row, sim
        if best is not None and best_sim >= SIMILARITY_THRESHOLD:
            with get_conn() as conn:
                conn.execute("UPDATE cache_entries SET hit_count = hit_count + 1 WHERE id = ?", (best["id"],))
            return best["answer"], json.loads(best["citations"] or "[]")
    except Exception as exc:
        print(f"[警告] 语义缓存查询失败（跳过缓存）：{exc}")
    return None


def store(question: str, answer: str, citations: list[dict]):
    """回答完成后把结果存入缓存（存失败不报错，缓存是锦上添花）"""
    if not config.SEMANTIC_CACHE_ENABLED:
        return
    try:
        qvec = np.array(embed_query(question), dtype=np.float32)
        with get_conn() as conn:
            conn.execute(
                "INSERT INTO cache_entries (kb_version, question, question_vec, answer, citations) "
                "VALUES (?, ?, ?, ?, ?)",
                (get_kb_version(), question, qvec.tobytes(), answer, json.dumps(citations, ensure_ascii=False)),
            )
    except Exception as exc:
        print(f"[警告] 语义缓存写入失败：{exc}")
