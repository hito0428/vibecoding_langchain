"""
百炼 API 连通性检查：依次测试对话 / 向量化 / 重排序三个服务

用途：换电脑、换 Key 后排查配置问题，一眼看出哪个环节不通。

用法：在项目根目录执行
    .venv\\Scripts\\python.exe scripts\\check_api.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import config  # noqa: E402


def main():
    print("百炼配置：")
    print(f"  接口地址：{config.DASHSCOPE_BASE_URL}")
    print(f"  API Key ：{'已填写' if config.DASHSCOPE_API_KEY else '❌ 未填写（请在 .env 中配置）'}")
    if not config.DASHSCOPE_API_KEY:
        return
    print(f"  对话模型：{config.LLM_MODEL}")
    print(f"  向量模型：{config.EMBEDDING_MODEL}")
    print(f"  重排模型：{config.RERANK_MODEL}")

    # 1. 对话
    print("\n[1/3] 测试对话模型……")
    try:
        from backend.rag.llm import get_chat_model
        resp = get_chat_model(streaming=False).invoke("用一句话介绍你自己")
        text = resp.content if isinstance(resp.content, str) else str(resp.content)
        print(f"  ✓ 对话成功：{text[:60]}")
    except Exception as exc:
        print(f"  ✗ 对话失败：{exc}")

    # 2. 向量化
    print("\n[2/3] 测试向量化模型……")
    try:
        from backend.rag.embeddings import embed_query
        vec = embed_query("保温杯多少钱")
        print(f"  ✓ 向量化成功：向量维度 {len(vec)}")
    except Exception as exc:
        print(f"  ✗ 向量化失败：{exc}")

    # 3. 重排序
    print("\n[3/3] 测试重排序模型……")
    try:
        from backend.rag.reranker import rerank
        pairs = rerank("保温杯多少钱", ["真空保温杯 89.9 元", "无线耳机 199 元", "台灯 159 元"], 2)
        print(f"  ✓ 重排序成功：{pairs}")
    except Exception as exc:
        print(f"  ✗ 重排序失败：{exc}")

    print("\n检查完毕。")


if __name__ == "__main__":
    main()
