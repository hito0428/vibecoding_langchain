"""
一键重置：清空全部运行数据（数据库/向量库/上传文件/BM25 索引）
用于换电脑演示前清理、或开发中想恢复"出厂状态"时。

用法：在项目根目录执行
    .venv\\Scripts\\python.exe scripts\\reset_data.py
（需要输入 yes 二次确认才会执行）
"""
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.config import DATA_DIR  # noqa: E402

if __name__ == "__main__":
    answer = input(f"将清空目录 {DATA_DIR} 下的全部数据（数据库/向量库/上传文件），输入 yes 确认：")
    if answer.strip().lower() != "yes":
        print("已取消")
        sys.exit(0)
    if DATA_DIR.exists():
        shutil.rmtree(DATA_DIR)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    print("数据已清空。下次启动服务时会自动重建数据库并预置管理员 admin/123456。")
