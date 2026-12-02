@echo off
rem ============================================
rem 一键启动脚本：双击本文件即可启动系统
rem ============================================
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
title 电商 RAG 知识库问答系统
cd /d "%~dp0"

rem 检查虚拟环境（.venv 文件夹）是否存在
if not exist ".venv\Scripts\python.exe" (
    echo [错误] 未找到虚拟环境 .venv
    echo 请先安装依赖：python -m venv .venv 后执行 pip install -r requirements.txt
    echo 详见 README.md 的"快速启动"章节
    pause
    exit /b 1
)

rem 检查 API Key 是否已配置
findstr /c:"DASHSCOPE_API_KEY=sk-" ".env" >nul 2>&1
if errorlevel 1 (
    echo [警告] 未检测到百炼 API Key，问答功能将不可用
    echo 请在项目根目录的 .env 文件中填写 DASHSCOPE_API_KEY（详见 README.md）
    echo.
)

echo 正在启动服务，浏览器将自动打开 http://127.0.0.1:8000
echo 关闭本窗口即停止服务
echo.
start "" http://127.0.0.1:8000
.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
pause
