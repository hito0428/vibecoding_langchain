---
name: rebuild-app
description: 把「电商 RAG 知识库问答系统」的前端页面重新打包，并重启服务加载最新代码。当用户说"重新打包"、"重新构建"、"打一个新的包"或输入 /rebuild-app 时使用。
---

# 重新打包并重启（本项目）

本项目不是桌面安装包，而是网页应用：前端打包成静态文件、由后端托管（单端口 8000）。

## 打包步骤

1. 重新打包前端界面代码（产出到 backend/static，由后端直接托管）：

   ```bash
   npm run build --prefix frontend
   ```

   通常几十秒完成；报错说明界面代码有语法问题，先修再打包。

2. 重启后端服务，让新代码生效（改过后端代码时也必须做）：
   - 找到占用 8000 端口的旧进程并停止：

     ```bash
     PID=$(netstat -ano | grep ':8000' | grep LISTENING | head -1 | awk '{print $NF}'); taskkill //F //PID $PID
     ```

   - 后台启动新服务：

     ```bash
     .venv/Scripts/python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
     ```

3. 验证产物：
   - `curl http://127.0.0.1:8000/api/health` 应返回 {"status":"ok"}
   - 浏览器打开 http://127.0.0.1:8000 能看到登录页
   - 检查 backend/static/assets/ 里有新的 js/css 文件

4. 打包成功要告诉用户：
   - 已重新打包并重启，浏览器刷新即可看到最新界面
   - （可选）要做"整包交付"时，把整个项目目录拷走即可：目标电脑装 Python → 装依赖 → 填 .env → 双击 启动.bat

## 注意事项

- 前端产物 backend/static 已在 .gitignore 中（可随时重建，不占存档空间）
- 后端启动方式只有 uvicorn 单进程（不设 --workers/--reload），勿改动
- 重新打包不会自动做 git 存档；如需存档点，单独执行
