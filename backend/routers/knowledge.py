"""
知识库路由（仅管理员可用，见 require_admin 依赖）

- POST /knowledge/documents        上传文档（立即返回，后台异步解析入库）
- GET  /knowledge/documents        文档列表
- GET  /knowledge/documents/{id}   单文档详情（前端轮询进度用）
- DELETE /knowledge/documents/{id} 删除文档（级联清理五处：记录/分块/向量/BM25/物理文件）
"""
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile

from backend import config
from backend.database import bump_kb_version, get_conn
from backend.rag.bm25_index import bm25_index
from backend.rag.vector_store import delete_by_ids
from backend.schemas import DocumentOut, UrlIngestRequest
from backend.security import require_admin
from backend.services import document_service
from backend.services.log_service import add_log

router = APIRouter(prefix="/knowledge", tags=["知识库"])


def _doc_row(doc_id: int):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="文档不存在")
    return dict(row)


@router.post("/documents", response_model=DocumentOut, summary="上传文档（后台自动解析入库）")
async def upload_document(
    file: UploadFile = File(...),
    request: Request = None,
    admin: dict = Depends(require_admin),
):
    # 压测模式禁止上传：假向量混入知识库会让真实检索失效
    if config.MOCK_LLM:
        raise HTTPException(status_code=400, detail="当前为压测模式（假模型），禁止上传文档")

    # ---- 格式白名单检查 ----
    original_name = file.filename or ""
    ext = Path(original_name).suffix.lower()
    if ext not in config.ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的文件格式「{ext}」，支持：pdf / docx / xlsx / txt / md",
        )
    # ---- 大小检查 ----
    content = await file.read()
    if len(content) > config.UPLOAD_MAX_MB * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"文件超过 {config.UPLOAD_MAX_MB}MB 限制")
    if not content:
        raise HTTPException(status_code=400, detail="文件内容为空")

    # ---- 保存文件（重命名为随机名：避开中文文件名和重名带来的各种坑） ----
    file_type = ext.lstrip(".")
    dest = config.UPLOAD_DIR / f"{uuid4().hex}.{ext}"
    dest.write_bytes(content)

    # ---- 登记入库并排队处理 ----
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO documents (filename, file_type, file_path, file_size, status, uploaded_by) "
            "VALUES (?, ?, ?, ?, 'processing', ?)",
            (original_name, file_type, str(dest), len(content), admin["id"]),
        )
        doc_id = cur.lastrowid
    document_service.enqueue_document(doc_id)
    add_log(admin["id"], admin["username"], "upload", f"上传文档 {original_name}",
            request.client.host if request and request.client else "")
    return _doc_row(doc_id)


@router.post("/documents/url", response_model=DocumentOut, summary="按链接抓取网页入库")
def ingest_url(
    body: UrlIngestRequest,
    request: Request = None,
    admin: dict = Depends(require_admin),
):
    if config.MOCK_LLM:
        raise HTTPException(status_code=400, detail="当前为压测模式（假模型），禁止抓取网页")
    try:
        doc_id = document_service.ingest_from_url(body.url.strip(), admin["id"])
    except ValueError as exc:
        # 链接格式错、下载失败、超限等：都属于"请求本身的问题"
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        print(f"[警告] 网页抓取失败：{exc}")
        raise HTTPException(status_code=502, detail=f"网页抓取失败：{exc}")
    add_log(admin["id"], admin["username"], "upload", f"抓取网页 {body.url.strip()}",
            request.client.host if request and request.client else "")
    return _doc_row(doc_id)


@router.get("/documents", response_model=list[DocumentOut], summary="文档列表")
def list_documents(admin: dict = Depends(require_admin)):
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM documents ORDER BY id DESC").fetchall()
    return [dict(r) for r in rows]


@router.get("/documents/{doc_id}", response_model=DocumentOut, summary="单文档详情（轮询进度）")
def get_document(doc_id: int, admin: dict = Depends(require_admin)):
    return _doc_row(doc_id)


@router.delete("/documents/{doc_id}", summary="删除文档")
def delete_document(
    doc_id: int,
    request: Request = None,
    admin: dict = Depends(require_admin),
):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="文档不存在")
        vector_ids = [
            r["vector_id"]
            for r in conn.execute("SELECT vector_id FROM chunks WHERE document_id = ?", (doc_id,))
        ]
        # 删除记录（chunks 表有外键级联，自动一并清除）
        conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))

    # ---- 级联清理：向量库 → BM25 索引 → 物理文件 ----
    try:
        delete_by_ids(vector_ids)
    except Exception as exc:
        print(f"[警告] 清理向量失败：{exc}")
    bm25_index.remove_by_ids(set(vector_ids))
    Path(row["file_path"]).unlink(missing_ok=True)
    bump_kb_version()

    add_log(admin["id"], admin["username"], "delete_document", f"删除文档 {row['filename']}",
            request.client.host if request and request.client else "")
    return {"detail": f"已删除文档「{row['filename']}」"}
