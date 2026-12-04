"""
全局配置模块：所有可调参数都集中在这里（"总控制台"）

好处：以后想换模型、改参数、调路径，只改这一个文件，不用满项目找。
环境变量（.env 文件里的值）可以覆盖这里的默认值。
"""
import os
from pathlib import Path

from dotenv import load_dotenv

# ---------- 读取 .env 配置文件 ----------
# .env 里存放 API Key、密钥等敏感信息，已被 git 忽略，不会上传
# 注意：必须放在读取其他配置之前加载
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

# ---------- 路径常量 ----------
# 项目根目录 = backend 目录的上一级
# 全部使用绝对路径：无论从哪个目录启动程序，路径都不会错（Windows 下尤其重要）
BASE_DIR = Path(__file__).resolve().parent.parent   # 项目根目录
BACKEND_DIR = BASE_DIR / "backend"                  # 后端目录
# 运行时数据总目录：默认 backend/data；可用环境变量 RAG_DATA_DIR 指向别的目录
# （压力测试用它启动"隔离环境"，不碰真实数据）
DATA_DIR = Path(os.getenv("RAG_DATA_DIR", str(BACKEND_DIR / "data")))
UPLOAD_DIR = DATA_DIR / "uploads"                   # 上传的原始文档
CHROMA_DIR = DATA_DIR / "chroma"                    # 向量数据库持久化目录
DB_PATH = DATA_DIR / "app.db"                       # SQLite 业务数据库文件
BM25_SNAPSHOT_PATH = DATA_DIR / "bm25.json"         # BM25 关键词索引快照
STATIC_DIR = BACKEND_DIR / "static"                 # 前端构建产物（npm run build 后生成）

# 首次运行时自动创建数据目录
DATA_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# ---------- 阿里云百炼（大模型服务）配置 ----------
DASHSCOPE_API_KEY = os.getenv("DASHSCOPE_API_KEY", "")
# 百炼的 OpenAI 兼容模式地址（以百炼控制台 API-KEY 页面显示的地址为准）
DASHSCOPE_BASE_URL = os.getenv(
    "DASHSCOPE_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"
)
LLM_MODEL = os.getenv("LLM_MODEL", "qwen-plus")                       # 对话模型
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-v4")   # 向量化模型
RERANK_MODEL = os.getenv("RERANK_MODEL", "qwen3-rerank")              # 重排序模型
# 视觉模型（用户拍板 2026-12-04）：带图片的提问用它看图回答。
# qwen-plus 本身是纯文字模型不支持图片，必须搭配视觉模型（VL 系列）。
# 原计划 qwen-vl-plus 已从百炼下线（账号模型列表查无此模型），
# 按 gte-rerank 先例改用官方替代品 qwen3-vl-plus
VISION_MODEL = os.getenv("VISION_MODEL", "qwen3-vl-plus")

# ---------- 认证配置 ----------
JWT_SECRET = os.getenv("JWT_SECRET", "dev-secret-change-me")  # JWT 签名密钥
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_HOURS = int(os.getenv("JWT_EXPIRE_HOURS", "72"))   # 登录有效期（小时）

# ---------- RAG 流水线参数 ----------
CHUNK_SIZE = 500        # 分块大小（字符数）
CHUNK_OVERLAP = 80      # 相邻块重叠字符数，防止句子被拦腰截断
VECTOR_TOP_K = 15       # 向量（语义）检索候选数
BM25_TOP_K = 15         # BM25（关键词）检索候选数
RERANK_TOP_K = 5        # 重排序后最终保留给大模型的片段数
HISTORY_WINDOW = 10     # 多轮对话时携带最近多少条历史消息

# ---------- 功能开关 ----------
# 语义缓存：相似问题直接返回缓存答案（可选增强，默认关闭）
SEMANTIC_CACHE_ENABLED = os.getenv("SEMANTIC_CACHE_ENABLED", "false").lower() == "true"
# 多查询改写：一个问题生成多个变体分别检索，提升召回（可选增强，默认关闭）
ENABLE_MULTI_QUERY = os.getenv("ENABLE_MULTI_QUERY", "false").lower() == "true"
# 压测开关：MOCK_LLM=true 时对话/向量化/重排序全部本地假数据返回（不调用百炼 API）
MOCK_LLM = os.getenv("MOCK_LLM", "false").lower() == "true"
# 假模型模拟真实大模型的生成节奏：每块停顿秒数（让压测耗时接近真实场景）
MOCK_DELAY = float(os.getenv("MOCK_DELAY", "0.05"))

# ---------- 上传限制 ----------
UPLOAD_MAX_MB = 50                                     # 单文件最大 50MB
# 允许的文档格式白名单（含网页文件 .html/.htm）
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".xlsx", ".txt", ".md", ".html", ".htm"}
# 聊天图片（data URL 的 base64 文本长度上限）：约 5MB 图片；base64 比原图大 1/3，
# 7,000,000 字符 ≈ 5.2MB 原图，够日常截图使用，防止超大头像级图片拖慢接口
MAX_IMAGE_BASE64 = 7_000_000
