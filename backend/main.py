"""
程序入口（后端）：启动 FastAPI 服务

启动命令（在项目根目录执行）：
    .venv\\Scripts\\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000

说明：
- 绑定 127.0.0.1 = 只允许本机浏览器访问，不给局域网/外网开门（隐私安全）
- 不设 --reload（开发热重载对中文路径偶发问题）、不设 --workers（文档处理
  队列要求单进程，多进程会让队列失效）
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.config import STATIC_DIR
from backend.database import init_db
from backend.routers import auth, chat, knowledge, sessions, stats


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """服务启动/关闭时执行：建表+预置管理员、扩容线程池、启动文档处理线程"""
    init_db()
    # 性能优化（100 人压测发现并修复）：FastAPI 同步接口的默认线程池只有 40 个工位，
    # 并发问答时会排队（P95 响应超过 5 秒）。放开到 200 个工位。
    try:
        import anyio.to_thread

        anyio.to_thread.current_default_thread_limiter().total_tokens = 200
    except Exception as exc:
        print(f"[警告] 线程池扩容失败：{exc}")
    try:
        from backend.services import document_service

        document_service.start_worker()
    except Exception as exc:
        # 文档处理起不来只影响知识库功能，不拖垮整个服务
        print(f"[警告] 文档处理服务启动失败（知识库功能不可用）：{exc}")
    yield


app = FastAPI(
    title="电商 RAG 知识库问答系统",
    description="基于 LangChain 的企业级 RAG 知识库问答系统",
    lifespan=lifespan,
)

# 开发模式下允许 Vite 前端（5173 端口）跨域调用本服务
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------- 挂载各功能模块（统一加 /api 前缀） ----------
app.include_router(auth.router, prefix="/api")
app.include_router(sessions.router, prefix="/api")
app.include_router(chat.router, prefix="/api")
app.include_router(knowledge.router, prefix="/api")
app.include_router(stats.router, prefix="/api")


@app.get("/api/health", summary="健康检查")
def health():
    """检查服务是否活着（排查问题时用）"""
    return {"status": "ok"}


# ---------- 前端静态托管（npm run build 后生效） ----------
# 生产模式：前端打包产物由本服务直接托管，用户只开一个端口。
# 前端是"单页应用"（SPA）：像 /login 这样的地址由前端路由管理，服务器上没有对应文件，
# 所以除了真实存在的静态文件（js/css 等）之外，一律回退到首页 index.html。
if STATIC_DIR.exists():
    from fastapi import HTTPException
    from fastapi.responses import FileResponse

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa_fallback(full_path: str):
        # 未知的 /api 路径仍应返回接口风格的 404，而不是网页
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="接口不存在")
        static_root = STATIC_DIR.resolve()
        target = (static_root / full_path).resolve()
        # 目标必须是 static 目录内的真实文件（防目录穿越攻击），否则回退到首页
        if target.is_file() and str(target).startswith(str(static_root)):
            return FileResponse(target)
        return FileResponse(static_root / "index.html")
