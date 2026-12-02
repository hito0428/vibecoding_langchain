"""
分块解析模块（chunker）的单元测试
覆盖：txt/Markdown 解析、GBK 编码兜底、Excel 表格摊平、Word 段落解析、
分块大小限制、分块重叠、空文件
"""
from backend import config
from backend.rag.chunker import parse_and_chunk


def test_txt_utf8(tmp_path):
    """普通 UTF-8 文本文件能正常解析"""
    f = tmp_path / "a.txt"
    f.write_text("保温杯 89.9 元，24 小时保温。", encoding="utf-8")
    chunks = parse_and_chunk(f, "txt")
    assert len(chunks) == 1
    assert "89.9" in chunks[0]["text"]


def test_txt_gbk_fallback(tmp_path):
    """Windows 中文文本常是 GBK 编码，必须能兜底解析"""
    f = tmp_path / "gbk.txt"
    f.write_bytes("售后政策：七天无理由退货。".encode("gb18030"))
    chunks = parse_and_chunk(f, "txt")
    assert len(chunks) == 1
    assert "七天无理由" in chunks[0]["text"]


def test_markdown(tmp_path):
    f = tmp_path / "a.md"
    f.write_text("# 标题\n- 价格：89.9 元\n- 卖点：防漏设计", encoding="utf-8")
    chunks = parse_and_chunk(f, "md")
    assert len(chunks) == 1
    assert "防漏设计" in chunks[0]["text"]


def test_xlsx_rows_flattened(tmp_path):
    """Excel 每行应摊平成「列名：值；列名：值」的文本（适合商品表格）"""
    from openpyxl import Workbook

    f = tmp_path / "b.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.append(("商品名称", "价格(元)"))
    ws.append(("保温杯", 89.9))
    wb.save(str(f))
    chunks = parse_and_chunk(f, "xlsx")
    assert len(chunks) == 1
    assert "商品名称：保温杯" in chunks[0]["text"]
    assert "价格(元)：89.9" in chunks[0]["text"]


def test_docx_paragraphs(tmp_path):
    from docx import Document

    f = tmp_path / "c.docx"
    doc = Document()
    doc.add_paragraph("蓝牙耳机使用说明。")
    doc.add_paragraph("首次使用请放入充电仓。")
    doc.save(str(f))
    chunks = parse_and_chunk(f, "docx")
    assert len(chunks) == 1
    assert "蓝牙耳机" in chunks[0]["text"]


def test_long_text_split_and_size_limit(tmp_path):
    """超长文本必须切成多块，且每块不超过 CHUNK_SIZE"""
    f = tmp_path / "long.txt"
    f.write_text("甲" * 1200, encoding="utf-8")
    chunks = parse_and_chunk(f, "txt")
    assert len(chunks) > 1
    for c in chunks:
        assert len(c["text"]) <= config.CHUNK_SIZE


def test_chunk_overlap(tmp_path):
    """相邻分块应共享重叠区（防止句子被拦腰截断）"""
    f = tmp_path / "overlap.txt"
    f.write_text("甲" * 1200, encoding="utf-8")
    chunks = parse_and_chunk(f, "txt")
    assert len(chunks) > 1
    for a, b in zip(chunks, chunks[1:]):
        assert a["text"][-config.CHUNK_OVERLAP:] == b["text"][:config.CHUNK_OVERLAP]


def test_html_tags_stripped(tmp_path):
    """网页文件：剥掉标签/脚本/样式，只留正文文字"""
    f = tmp_path / "page.html"
    f.write_text(
        "<html><head><title>商品页</title><style>.a{color:red}</style></head>"
        "<body><h1>保温杯</h1><p>价格：89.9 元</p>"
        "<script>alert('xss')</script><div>库存：320 件</div></body></html>",
        encoding="utf-8",
    )
    chunks = parse_and_chunk(f, "html")
    assert len(chunks) == 1
    text = chunks[0]["text"]
    assert "保温杯" in text and "价格：89.9 元" in text and "库存：320 件" in text
    assert "alert" not in text and "color:red" not in text  # 脚本和样式被剔除


def test_html_gbk_fallback(tmp_path):
    """GBK 编码的网页也要能解析"""
    f = tmp_path / "gbk.html"
    f.write_bytes("<html><body><p>售后政策：七天无理由退货。</p></body></html>".encode("gb18030"))
    chunks = parse_and_chunk(f, "html")
    assert len(chunks) == 1
    assert "七天无理由" in chunks[0]["text"]


def test_empty_file(tmp_path):
    """空文件解析出空结果，不报错"""
    f = tmp_path / "empty.txt"
    f.write_text("", encoding="utf-8")
    assert parse_and_chunk(f, "txt") == []
