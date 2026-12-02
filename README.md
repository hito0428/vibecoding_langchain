# 电商 RAG 知识库问答系统

基于 **LangChain** 框架开发的企业级知识库问答系统，面向电商平台商品信息问答。

## 功能一览

- 🔐 用户注册 / 登录 / 修改密码（多用户）
- 💬 知识库智能问答：回答引用知识库片段，可点击查看引用来源
- 🗂 多用户多会话管理：每个用户独立会话，历史对话永久保存，重新登录可找回
- 📚 知识库管理（仅管理员）：上传 PDF/Word/Excel/txt/Markdown 文档，自动解析、分块、建立索引
- 👑 权限隔离：管理员（admin）才能进入知识库管理页，普通用户只能问答
- 📊 系统概览：用户数/文档数/问答趋势/操作日志
- ⚡ 企业级优化：混合检索、重排序、查询改写、流式输出、语义缓存等

## 技术栈

| 层 | 技术 |
| --- | --- |
| AI 框架 | LangChain |
| 大模型 | 阿里云百炼 qwen-plus（对话）、text-embedding-v4（向量化）、qwen3-rerank（重排序） |
| 后端 | Python + FastAPI |
| 向量数据库 | ChromaDB |
| 业务数据库 | SQLite |
| 前端 | Vue3 + Element Plus |

> 全部技术选型及理由见《技术决策记录.md》

## 快速启动

1. 准备 Python 3.12+（已装可跳过）
2. 安装依赖：`pip install -r requirements.txt`（或使用已有的 `.venv` 虚拟环境）
3. 复制 `.env.example` 为 `.env`，填入阿里云百炼 API Key
4. 双击 `启动.bat`（或执行 `.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000`）
5. 浏览器打开 <http://127.0.0.1:8000>

## 演示账号

- 管理员：`admin` / `123456`（可进入知识库管理）
- 普通用户：在注册页自行注册（只能问答）

## 项目结构

```text
backend/   后端服务（FastAPI + LangChain 的 RAG 核心）
frontend/  前端页面（Vue3 + Element Plus）
scripts/   辅助脚本（初始化数据库、生成演示知识库文档等）
```

## 常见问题

（开发完成后补充）
