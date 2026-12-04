"""
聊天增强功能的单元测试（2026-12-04 用户拍板的三项新功能）
覆盖：大模型自动提炼会话标题（含压测模式兜底）、欢迎页推荐问题（缓存机制）、
      图片问答的消息组装（多模态）
"""
from backend import config, database
from backend.rag import llm, rag_pipeline, suggestions


def _use_temp_db(tmp_path, monkeypatch):
    """把数据库路径指到临时文件，隔离真实数据"""
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "test.db")


# ---------- 1. 会话标题 ----------
def test_generate_title_mock_mode(monkeypatch):
    """压测模式：不调 API，直接截取问题前 20 字"""
    monkeypatch.setattr(config, "MOCK_LLM", True)
    assert llm.generate_title("保温杯多少钱", "89.9 元") == "保温杯多少钱"
    long_q = "这是一个特别特别长的问题呀" * 5
    title = llm.generate_title(long_q, "回答")
    assert title.startswith("这是一个特别特别长的问题呀")
    assert len(title) <= 21  # 20 字 + 省略号


# ---------- 2. 推荐问题 ----------
def test_suggestions_empty_kb_returns_defaults(tmp_path, monkeypatch):
    """知识库为空：返回固定示例问题（不调 API）"""
    _use_temp_db(tmp_path, monkeypatch)
    database.init_db()
    assert suggestions.get_suggestions() == suggestions.DEFAULT_QUESTIONS


def test_suggestions_mock_mode_with_docs(tmp_path, monkeypatch):
    """压测模式 + 知识库有内容：返回与压测剧本一致的固定问题"""
    _use_temp_db(tmp_path, monkeypatch)
    monkeypatch.setattr(config, "MOCK_LLM", True)
    database.init_db()
    with database.get_conn() as conn:
        conn.execute(
            "INSERT INTO documents (filename, file_type, file_path, file_size, status) "
            "VALUES ('测试.md', 'md', 'x', 0, 'ready')"
        )
    database.bump_kb_version()
    assert suggestions.get_suggestions() == suggestions.MOCK_QUESTIONS


def test_suggestions_cached_by_kb_version(tmp_path, monkeypatch):
    """缓存机制：知识库版本不变时只生成一次，版本变化后重新生成"""
    _use_temp_db(tmp_path, monkeypatch)
    monkeypatch.setattr(config, "MOCK_LLM", True)
    database.init_db()
    calls = []

    def fake_generate():
        calls.append(1)
        return suggestions.DEFAULT_QUESTIONS

    monkeypatch.setattr(suggestions, "_generate", fake_generate)
    suggestions.get_suggestions()
    suggestions.get_suggestions()
    assert len(calls) == 1  # 第二次走缓存，没有重复生成

    database.bump_kb_version()  # 知识库变化 → 版本号 +1 → 缓存作废
    suggestions.get_suggestions()
    assert len(calls) == 2  # 版本变了才重新生成


# ---------- 3. 图片问答 ----------
def test_build_messages_with_image():
    """带图片：用户消息是「文字 + 图片」两段式；不带图片：纯文本"""
    with_img = rag_pipeline.build_messages("上下文", "这张图里是什么", "", "data:image/png;base64,AAA")
    content = with_img[-1].content
    assert isinstance(content, list)
    assert content[0]["type"] == "text"
    assert "图片" in content[0]["text"]
    assert content[1]["type"] == "image_url"
    assert content[1]["image_url"]["url"] == "data:image/png;base64,AAA"

    without_img = rag_pipeline.build_messages("上下文", "普通问题", "", None)
    assert isinstance(without_img[-1].content, str)
    assert "图片" not in without_img[-1].content
