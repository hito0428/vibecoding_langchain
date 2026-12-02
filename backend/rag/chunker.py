"""
文档解析与分块模块

两步工作：
1. 解析：把 PDF/Word/Excel/txt/Markdown 文件"翻译"成纯文本（每种格式一个翻译器）
2. 分块：把长文本切成小块（默认 500 字符、前后重叠 80 字符）
   为什么分块？检索时按块匹配——块太大检索不精确，块太小意思不完整；
   重叠是为了防止一句话刚好被拦腰截断。
"""
from pathlib import Path

from langchain_text_splitters import RecursiveCharacterTextSplitter

from backend import config


def parse_file(path: Path, file_type: str) -> list[dict]:
    """
    解析一个文件，返回 [{"text": 文本段落, "meta": 附加信息}, ...]
    （如 PDF 每页一段，meta 里记页码；Excel 每个工作表一段）
    """
    if file_type == "pdf":
        return _parse_pdf(path)
    if file_type == "docx":
        return _parse_docx(path)
    if file_type == "xlsx":
        return _parse_xlsx(path)
    if file_type in ("html", "htm"):
        return _parse_html(path)
    return _parse_text(path)


def parse_and_chunk(path: Path, file_type: str) -> list[dict]:
    """
    解析 + 分块一步到位：返回 [{"text": 分块文本, "meta": {...}}, ...]
    文档入库流水线直接调用它。
    """
    splitter = RecursiveCharacterTextSplitter(
        # 分隔符优先级：尽量在段落/句末断开，最后兜底按单字符切
        separators=["\n\n", "\n", "。", "！", "？", "；", " ", ""],
        chunk_size=config.CHUNK_SIZE,
        chunk_overlap=config.CHUNK_OVERLAP,
        keep_separator=True,  # 保留句末标点，块更完整
    )
    chunks = []
    for section in parse_file(path, file_type):
        for piece in splitter.split_text(section["text"]):
            piece = piece.strip()
            if piece:
                chunks.append({"text": piece, "meta": section["meta"]})
    return chunks


def _parse_pdf(path: Path) -> list[dict]:
    """PDF：按页提取文本，页码记进 meta"""
    from pypdf import PdfReader

    sections = []
    reader = PdfReader(str(path))
    for i, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if text:
            sections.append({"text": text, "meta": {"page": i}})
    return sections


def _parse_docx(path: Path) -> list[dict]:
    """Word：按段落提取"""
    from docx import Document

    doc = Document(str(path))
    paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    # 表格里的内容也要（商品参数常放在表格里）
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                paragraphs.append("；".join(cells))
    if not paragraphs:
        return []
    return [{"text": "\n".join(paragraphs), "meta": {}}]


def _parse_xlsx(path: Path) -> list[dict]:
    """Excel：每个工作表一个段落；每行摊平成"列名：值；列名：值"（适合商品表格）"""
    from openpyxl import load_workbook

    sections = []
    wb = load_workbook(str(path), read_only=True, data_only=True)
    for ws in wb.worksheets:
        lines = []
        headers = None
        for row in ws.iter_rows(values_only=True):
            cells = [str(c).strip() for c in row if c is not None and str(c).strip()]
            if not cells:
                continue
            if headers is None:  # 第一行当作表头
                headers = cells
                lines.append("表格标题：" + " / ".join(cells))
            else:
                # 表头列数可能多于本行，按位置配对
                pairs = [
                    f"{headers[i]}：{cells[i]}"
                    for i in range(min(len(headers), len(cells)))
                ]
                lines.append("；".join(pairs))
        if len(lines) > 1:
            sections.append({"text": "\n".join(lines), "meta": {"sheet": ws.title}})
    wb.close()
    return sections


def _parse_html(path: Path) -> list[dict]:
    """
    网页文件：剥掉 HTML 标签、脚本和样式，只留正文文字。
    用 Python 自带的 html.parser 实现，无需额外依赖。
    """
    from html.parser import HTMLParser

    class TextExtractor(HTMLParser):
        """边解析边收集正文：跳过 script/style 里的代码，块级标签换行"""

        def __init__(self):
            super().__init__()
            self.parts = []
            self.skip_depth = 0  # >0 表示正在 script/style 内部

        def handle_starttag(self, tag, attrs):
            if tag in ("script", "style"):
                self.skip_depth += 1
            elif tag in ("p", "div", "li", "tr", "h1", "h2", "h3", "br"):
                self.parts.append("\n")

        def handle_endtag(self, tag):
            if tag in ("script", "style"):
                self.skip_depth = max(0, self.skip_depth - 1)
            elif tag in ("p", "div", "li", "tr", "h1", "h2", "h3"):
                self.parts.append("\n")

        def handle_data(self, data):
            if self.skip_depth == 0 and data.strip():
                self.parts.append(data.strip() + " ")

    # 先探测编码再解析（网页可能是 utf-8 或 GBK）
    raw = path.read_bytes()
    for encoding in ("utf-8", "gb18030"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        text = raw.decode("utf-8", errors="ignore")

    parser = TextExtractor()
    parser.feed(text)
    body = "\n".join(line.strip() for line in "".join(parser.parts).splitlines() if line.strip())
    if not body.strip():
        return []
    return [{"text": body.strip(), "meta": {}}]


def _parse_text(path: Path) -> list[dict]:
    """txt / Markdown：直接读文本（先试 utf-8，失败用 gb18030 兜底——Windows 中文文本常是 GBK 编码）"""
    raw = path.read_bytes()
    for encoding in ("utf-8", "gb18030"):
        try:
            text = raw.decode(encoding).strip()
            break
        except UnicodeDecodeError:
            continue
    else:
        text = raw.decode("utf-8", errors="ignore").strip()
    if not text:
        return []
    return [{"text": text, "meta": {}}]
