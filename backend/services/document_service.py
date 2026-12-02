"""
文档处理服务：上传 → 排队 → 解析 → 分块 → 向量化 → 建索引

设计要点：
- 单 worker 线程 + 队列：上传接口只负责"收件+排队"，马上返回（不卡界面），
  后台线程按顺序慢慢处理。
- 刻意只用单线程：ChromaDB 并发写入容易出问题，串行处理天然规避。
- 进度分阶段更新到数据库（10% 解析 → 30% 分块 → 50~95% 向量化 → 100% 完成），
  前端轮询显示进度条。
"""
import json
import queue
import re
import threading
from pathlib import Path
from urllib.parse import urlparse
from uuid import uuid4

import requests as http

from backend import config
from backend.database import bump_kb_version, get_conn
from backend.rag.bm25_index import bm25_index
from backend.rag.chunker import parse_and_chunk
from backend.rag.vector_store import add_chunks

# 待处理队列与后台线程
_task_queue: queue.Queue = queue.Queue()
_worker_thread: threading.Thread | None = None
_running = False

# 向量化每批条数（分批写入，既能更新进度，也避免单次请求过大）
_BATCH_SIZE = 20


def start_worker():
    """启动后台处理线程（服务启动时调用一次）"""
    global _worker_thread, _running
    if _worker_thread is not None:
        return
    _running = True
    _worker_thread = threading.Thread(target=_worker_loop, name="doc-worker", daemon=True)
    _worker_thread.start()


def stop_worker():
    """停止后台线程（服务关闭时调用）"""
    global _running
    _running = False


def enqueue_document(doc_id: int):
    """把文档放进处理队列（上传接口调用，立即返回）"""
    _task_queue.put(doc_id)


def ingest_from_url(url: str, uploaded_by: int) -> int:
    """
    抓取网页入库：下载 URL 内容 → 保存为本地 .html 文件 → 走与文件上传完全相同的流水线。
    返回文档 id（解析/分块/向量化在后台队列进行）。
    """
    # 1. 校验链接格式（只允许 http/https，防止误传文件路径等奇怪内容）
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("链接格式不正确，需要以 http:// 或 https:// 开头")
    if len(url) > 2000:
        raise ValueError("链接过长")

    # 2. 下载网页（模拟浏览器访问，最多等 30 秒，自动跟随跳转）
    resp = http.get(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
        },
        timeout=30,
        allow_redirects=True,
    )
    if resp.status_code != 200:
        raise ValueError(f"网页返回状态码 {resp.status_code}，无法抓取")
    raw = resp.content
    if len(raw) > config.UPLOAD_MAX_MB * 1024 * 1024:
        raise ValueError(f"网页内容超过 {config.UPLOAD_MAX_MB}MB 限制")

    # 3. 统一转成 UTF-8 文本（requests 会按响应头/网页 meta 猜测编码，失败再兜底）
    text = None
    for enc in (resp.encoding, "utf-8", "gb18030"):
        if not enc:
            continue
        try:
            text = raw.decode(enc)
            break
        except (UnicodeDecodeError, LookupError):
            continue
    if text is None:
        text = raw.decode("utf-8", errors="ignore")

    # 4. 提取网页标题做展示名（抓不到就用域名）；文件名去掉非法字符
    title = ""
    m = re.search(r"<title[^>]*>(.*?)</title>", text, re.I | re.S)
    if m:
        title = m.group(1).strip()
    title = re.sub(r'[\\/:*?"<>|\r\n\t]', "", title)[:60]
    filename = f"{title}.html" if title else f"{parsed.netloc}.html"
    # 磁盘上存随机前缀名（防重名、防中文文件名坑），展示名用标题
    dest = config.UPLOAD_DIR / f"web_{uuid4().hex[:8]}_{filename}"
    dest.write_text(text, encoding="utf-8")

    # 5. 登记入库并排队（与文件上传相同的处理流水线）
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO documents (filename, file_type, file_path, file_size, status, uploaded_by, source_url) "
            "VALUES (?, 'html', ?, ?, 'processing', ?, ?)",
            (filename, str(dest), dest.stat().st_size, uploaded_by, url),
        )
        doc_id = cur.lastrowid
    enqueue_document(doc_id)
    return doc_id


def ingest_and_process(filename: str, path: Path, file_type: str, uploaded_by: int) -> int:
    """
    程序内直接入库并【同步】处理（供演示数据脚本使用，不走队列）
    返回文档 id。
    """
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO documents (filename, file_type, file_path, file_size, status, uploaded_by) "
            "VALUES (?, ?, ?, ?, 'processing', ?)",
            (filename, file_type, str(path), path.stat().st_size, uploaded_by),
        )
        doc_id = cur.lastrowid
    _process_document(doc_id)
    return doc_id


def _worker_loop():
    """后台线程主循环：从队列取任务逐个处理"""
    while _running:
        try:
            doc_id = _task_queue.get(timeout=1)
        except queue.Empty:
            continue
        try:
            _process_document(doc_id)
        except Exception as exc:
            print(f"[警告] 文档 {doc_id} 处理失败：{exc}")
            _set_failed(doc_id, str(exc))


# ---------- 内部工具 ----------
def _set_progress(doc_id: int, progress: int, status: str = "processing"):
    with get_conn() as conn:
        conn.execute(
            "UPDATE documents SET progress = ?, status = ? WHERE id = ?",
            (progress, status, doc_id),
        )


def _set_failed(doc_id: int, msg: str):
    with get_conn() as conn:
        conn.execute(
            "UPDATE documents SET status = 'failed', error_msg = ? WHERE id = ?",
            (msg[:500], doc_id),
        )


def _doc_exists(doc_id: int) -> bool:
    """检查文档是否还在（处理中途被删除时及时收手）"""
    with get_conn() as conn:
        return conn.execute("SELECT id FROM documents WHERE id = ?", (doc_id,)).fetchone() is not None


# ---------- 核心处理流程 ----------
def _process_document(doc_id: int):
    """单个文档的完整入库流水线"""
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
    if row is None:
        return

    path = Path(row["file_path"])
    if not path.exists():
        _set_failed(doc_id, "文件不存在，可能已被移动或删除")
        return

    # 第一步：解析 + 分块（10% → 30%）
    _set_progress(doc_id, 10)
    chunks = parse_and_chunk(path, row["file_type"])
    if not _doc_exists(doc_id):
        return  # 处理中途被删除，收手
    _set_progress(doc_id, 30)
    if not chunks:
        _set_failed(doc_id, "未能从文件中解析出任何文本内容")
        return

    # 第二步：分块写入业务库，准备向量化条目
    items = []
    with get_conn() as conn:
        for i, ch in enumerate(chunks):
            vector_id = f"doc{doc_id}_chunk{i}"  # 溯源约定：doc{文档id}_chunk{序号}
            conn.execute(
                "INSERT INTO chunks (document_id, chunk_index, content, meta_json, vector_id) "
                "VALUES (?, ?, ?, ?, ?)",
                (doc_id, i, ch["text"], json.dumps(ch["meta"], ensure_ascii=False), vector_id),
            )
            items.append({
                "id": vector_id,
                "text": ch["text"],
                "metadata": {
                    "doc_id": doc_id,
                    "doc_name": row["filename"],
                    "chunk_index": i,
                    # 抓取的网页带上来源网址（引用面板可跳回原文）
                    **({"source_url": row["source_url"]} if row["source_url"] else {}),
                    **ch["meta"],
                },
            })
        conn.execute("UPDATE documents SET chunk_count = ? WHERE id = ?", (len(chunks), doc_id))
    _set_progress(doc_id, 50)

    # 第三步：分批向量化入库（50% → 95%）
    for start in range(0, len(items), _BATCH_SIZE):
        if not _doc_exists(doc_id):
            return
        batch = items[start:start + _BATCH_SIZE]
        add_chunks(batch)
        done = min(start + _BATCH_SIZE, len(items))
        pct = 50 + int(45 * done / len(items))
        _set_progress(doc_id, pct)

    # 第四步：BM25 关键词索引
    bm25_index.add(items)

    # 第五步：完成收尾
    _set_progress(doc_id, 100, "ready")
    bump_kb_version()  # 知识库版本 +1（语义缓存作废用）
