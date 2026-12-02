"""
手动初始化数据库：建表 + 预置管理员 admin/123456

（后端服务每次启动也会自动执行初始化，此脚本供需要手动刷新时使用）

用法：在项目根目录执行
    .venv\\Scripts\\python.exe scripts\\init_db.py
"""
import sys
from pathlib import Path

# 把项目根目录加入模块搜索路径，确保能 import backend 包
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.database import init_db  # noqa: E402

if __name__ == "__main__":
    init_db()
    print("数据库初始化完成")
    print("管理员账号：admin / 123456")
