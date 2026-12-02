"""
网址抓取入库（ingest_from_url）的单元测试
网络请求全部用假响应替代（mock），不发真实请求
"""
import pytest

from backend import config, database
from backend.services import document_service


class FakeResponse:
    """假的网页响应：模拟 requests 返回的对象"""

    def __init__(self, text, status_code=200, encoding="utf-8"):
        self._bytes = text.encode(encoding)
        self.status_code = status_code
        self.encoding = encoding

    @property
    def content(self):
        return self._bytes


@pytest.fixture
def isolated_env(tmp_path, monkeypatch):
    """隔离环境：上传目录、数据库路径全部指到临时位置，不碰真实数据"""
    monkeypatch.setattr(config, "UPLOAD_DIR", tmp_path / "uploads")
    config.UPLOAD_DIR.mkdir(exist_ok=True)
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "test.db")
    database.init_db()


def test_ingest_from_url_ok(tmp_path, monkeypatch, isolated_env):
    """正常抓取：网页保存为本地 html，登记入库带来源网址，标题做展示名，内容可被解析"""
    html = ("<html><head><title>保温杯商品页</title></head>"
            "<body><p>价格：89.9 元</p><p>库存：320 件</p></body></html>")
    monkeypatch.setattr(
        document_service.http, "get",
        lambda url, **kw: FakeResponse(html),
    )
    doc_id = document_service.ingest_from_url("https://example.com/goods/1.html", uploaded_by=1)

    with database.get_conn() as conn:
        row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
    assert row["file_type"] == "html"
    assert row["source_url"] == "https://example.com/goods/1.html"
    assert row["filename"] == "保温杯商品页.html"  # 标题自动成为展示名
    assert row["file_path"].endswith(".html")

    # 保存下来的网页能被现有解析器正常分块（复用 HTML 解析链路）
    from pathlib import Path

    from backend.rag.chunker import parse_and_chunk

    chunks = parse_and_chunk(Path(row["file_path"]), "html")
    assert any("89.9" in c["text"] for c in chunks)


def test_ingest_from_url_invalid_scheme(tmp_path, monkeypatch, isolated_env):
    """非法链接（非 http/https、乱写的）必须被拒绝"""
    with pytest.raises(ValueError):
        document_service.ingest_from_url("ftp://example.com/x", uploaded_by=1)
    with pytest.raises(ValueError):
        document_service.ingest_from_url("随便写的东西", uploaded_by=1)


def test_ingest_from_url_http_error(tmp_path, monkeypatch, isolated_env):
    """网页返回非 200（如 404）时报出可读错误"""
    monkeypatch.setattr(
        document_service.http, "get",
        lambda url, **kw: FakeResponse("", status_code=404),
    )
    with pytest.raises(ValueError, match="状态码"):
        document_service.ingest_from_url("https://example.com/not-exist.html", uploaded_by=1)


def test_ingest_from_url_no_title_uses_domain(tmp_path, monkeypatch, isolated_env):
    """网页没有标题时，用域名做展示名"""
    monkeypatch.setattr(
        document_service.http, "get",
        lambda url, **kw: FakeResponse("<html><body><p>内容</p></body></html>"),
    )
    doc_id = document_service.ingest_from_url("https://shop.example.com/page", uploaded_by=1)
    with database.get_conn() as conn:
        row = conn.execute("SELECT filename FROM documents WHERE id = ?", (doc_id,)).fetchone()
    assert row["filename"] == "shop.example.com.html"
