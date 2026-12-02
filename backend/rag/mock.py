"""
压测/演示用的"假模型"模块（由 config.MOCK_LLM 开关控制）

原理：让大模型的三个环节（对话 / 向量化 / 重排序）全部本地瞬间返回，
不调用百炼 API——压测时不花钱、不撞限流，专门考验系统自身的性能。
假对话模型按小块慢速输出，模拟真实大模型逐字生成的节奏（MOCK_DELAY 可调）。

使用方式（压测专用启动命令）：
    MOCK_LLM=true RAG_DATA_DIR=backend/data_stress \\
        .venv\\Scripts\\python.exe -m uvicorn backend.main:app --port 8001

注意：假模型模式下接口会拒绝上传文档（防止假向量混入真实知识库）。
"""
import hashlib
import time

import numpy as np

from backend import config

# 假回答内容（带【1】【2】引用标注，让引用溯源环节也完整走一遍）
FAKE_ANSWER = (
    "（压测假模型回答）这款商品的价格是 89.9 元【1】，"
    "支持七天无理由退货，保修期一年【2】。如需更多信息请查看引用来源。"
)


class FakeChunk:
    """模拟流式输出的一个片段"""

    def __init__(self, text):
        self.content = text


class FakeResponse:
    """模拟一次性调用的返回"""

    def __init__(self, text):
        self.content = text


class FakeChatModel:
    """假对话模型：本地返回固定回答，按块慢速输出模拟真实生成节奏"""

    def invoke(self, messages):
        time.sleep(config.MOCK_DELAY * 10)
        return FakeResponse(FAKE_ANSWER)

    def stream(self, messages):
        # 把回答切成小块、每块停顿 MOCK_DELAY 秒（模拟大模型逐字生成的耗时）
        for i in range(0, len(FAKE_ANSWER), 6):
            time.sleep(config.MOCK_DELAY)
            yield FakeChunk(FAKE_ANSWER[i:i + 6])


class FakeEmbeddings:
    """
    假向量化：用文本哈希生成 1024 维伪向量（与 text-embedding-v4 维度一致，
    保证压测环境下 ChromaDB 集合结构不变）
    """

    DIM = 1024

    def _vec(self, text: str) -> list[float]:
        h = hashlib.md5(text.encode("utf-8")).digest()
        blob = (h * (self.DIM // len(h) + 1))[: self.DIM]
        arr = np.frombuffer(blob, dtype=np.uint8).astype(np.float32) / 255.0
        return (arr - 0.5).tolist()

    def embed_documents(self, texts):
        return [self._vec(t) for t in texts]

    def embed_query(self, text):
        return self._vec(text)


def fake_rerank(query, documents, top_n):
    """假重排序：按原顺序取前 top_n（压测不调用云端）"""
    n = min(top_n, len(documents))
    return [(i, round(0.95 - i * 0.05, 4)) for i in range(n)]
