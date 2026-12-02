---
name: run-app
description: 启动并运行「电商 RAG 知识库问答系统」，查看代码改动的实际效果。当用户说"运行一下"、"启动应用"、"打开看看"、"跑起来"或输入 /run-app 时使用。
---

# 启动本项目（网页应用）

## 启动方式

### 方式一：一键启动（推荐给用户演示用）

双击项目根目录的 `启动.bat`（自动检查虚拟环境与 API Key、自动打开浏览器）。

### 方式二：命令行启动（开发调试用）

1. 先检查后台有没有旧服务占用 8000 端口；有则先停掉：

   ```bash
   PID=$(netstat -ano | grep ':8000' | grep LISTENING | head -1 | awk '{print $NF}'); taskkill //F //PID $PID
   ```

2. 后台启动后端（建议后台方式运行，窗口打开后还能继续干活）：

   ```bash
   .venv/Scripts/python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
   ```

3. 需要开发前端界面时，另开一条命令启动前端开发服务器（改界面即时生效）：

   ```bash
   npm run dev --prefix frontend
   ```

   （5173 端口，/api 请求自动代理到后端 8000）

## 启动成功的表现

- `curl http://127.0.0.1:8000/api/health` 返回 {"status":"ok"}
- 浏览器打开 http://127.0.0.1:8000 出现登录页（演示账号 admin / 123456）
- 后端终端出现 "Application startup complete" 字样

## 验证要点

- 后端终端日志里出现"警告"字样要报告给用户
- 提问得到"知识库中没有相关信息"是正常的（知识库为空或问题超范围）
- 提问报"抱歉，回答时出现错误"需排查：先跑 `scripts/check_api.py` 查百炼连通性

## 重要提醒

- 后端**没有热更新**：改动 backend/ 代码后必须重启服务；改动前端界面后需重新 build（或走 dev 模式热更新）
- 数据全在本地 backend/data（数据库/向量库/上传文件），启动不会上传任何数据；唯一出网是调用百炼 API
- 停止服务：终端 Ctrl+C；后台进程用 `taskkill //F //PID <占用 8000 端口的进程号>`
