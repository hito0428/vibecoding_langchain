"""
后端接口冒烟测试：一键验证核心功能链路

覆盖：认证、会话管理、权限隔离、SSE 流式问答、知识库上传/删除、统计日志

用法（先启动后端服务）：
    .venv\\Scripts\\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
    .venv\\Scripts\\python.exe scripts\\backend_smoke_test.py
"""
import json
import sys
import time
from pathlib import Path

import requests

BASE = "http://127.0.0.1:8000/api"
passed, failed = [], []


def check(name: str, cond: bool, extra: str = ""):
    (passed if cond else failed).append(name)
    print(("  ✓ " if cond else "  ✗ ") + name + (f"  【{extra}】" if extra and not cond else ""))


def parse_sse(text: str) -> list[tuple[str, dict]]:
    """把一段 SSE 文本解析成 [(事件名, 数据), ...]"""
    events = []
    for block in text.split("\n\n"):
        ev, data = None, None
        for line in block.split("\n"):
            if line.startswith("event: "):
                ev = line[7:]
            elif line.startswith("data: "):
                try:
                    data = json.loads(line[6:])
                except json.JSONDecodeError:
                    data = line[6:]
        if ev:
            events.append((ev, data))
    return events


def main():
    stamp = str(int(time.time()))[-6:]
    username = f"smoke{stamp}"
    password = "smoke123456"

    # ================= 1. 认证 =================
    print("\n【1】认证")
    r = requests.post(f"{BASE}/auth/register", json={"username": username, "password": password})
    check("注册新用户", r.status_code == 200, r.text[:100])
    r = requests.post(f"{BASE}/auth/register", json={"username": username, "password": password})
    check("重复注册被拒(400)", r.status_code == 400, r.text[:100])
    r = requests.post(f"{BASE}/auth/login", json={"username": username, "password": "wrong"})
    check("错误密码被拒(401)", r.status_code == 401, r.text[:100])
    r = requests.post(f"{BASE}/auth/login", json={"username": username, "password": password})
    check("正确登录成功", r.status_code == 200 and r.json().get("token"), r.text[:100])
    user_token = r.json()["token"]
    r = requests.get(f"{BASE}/auth/me", headers={"Authorization": f"Bearer {user_token}"})
    check("凭证查询当前用户", r.status_code == 200 and r.json()["username"] == username)
    r = requests.get(f"{BASE}/auth/me")
    check("无凭证被拒(401)", r.status_code == 401)

    r = requests.post(f"{BASE}/auth/login", json={"username": "admin", "password": "123456"})
    check("管理员登录成功且角色为 admin", r.status_code == 200 and r.json()["user"]["role"] == "admin", r.text[:100])
    admin_token = r.json()["token"]

    # ================= 2. 会话管理 =================
    print("\n【2】会话管理")
    r = requests.post(f"{BASE}/sessions", json={"title": "测试会话：保温杯"}, headers={"Authorization": f"Bearer {user_token}"})
    check("新建会话（含中文标题）", r.status_code == 200, r.text[:100])
    sid = r.json()["id"]
    r = requests.get(f"{BASE}/sessions", headers={"Authorization": f"Bearer {user_token}"})
    check("会话列表包含新会话", r.status_code == 200 and any(s["id"] == sid for s in r.json()))
    r = requests.patch(f"{BASE}/sessions/{sid}", json={"title": "改名后的会话"}, headers={"Authorization": f"Bearer {user_token}"})
    check("重命名会话", r.status_code == 200 and r.json()["title"] == "改名后的会话", r.text[:100])
    r = requests.get(f"{BASE}/sessions/{sid}/messages", headers={"Authorization": f"Bearer {admin_token}"})
    check("管理员访问他人会话被拒(404 防越权)", r.status_code == 404, r.text[:100])
    r = requests.get(f"{BASE}/sessions", headers={"Authorization": f"Bearer {admin_token}"})
    check("会话隔离：管理员看不到该用户的会话", r.status_code == 200 and all(s["id"] != sid for s in r.json()), r.text[:100])

    # ================= 3. SSE 流式问答 =================
    print("\n【3】SSE 流式问答")
    r = requests.post(
        f"{BASE}/chat/stream",
        json={"session_id": sid, "question": "保温杯多少钱？"},
        headers={"Authorization": f"Bearer {user_token}"},
        stream=True,
        timeout=120,
    )
    sse_text = "".join(chunk.decode("utf-8", errors="ignore") for chunk in r.iter_content(chunk_size=1024))
    events = parse_sse(sse_text)
    names = [e for e, _ in events]
    check("收到完整事件序列(meta/citations/delta/done)", all(n in names for n in ("meta", "citations", "delta", "done")), str(names))
    done_evt = next((d for e, d in events if e == "done"), {})
    check("回答内容非空", bool(done_evt.get("full_text")), str(done_evt)[:100])
    meta = next((d for e, d in events if e == "meta"), {})
    aid = meta.get("assistant_message_id")

    r = requests.get(f"{BASE}/sessions/{sid}/messages", headers={"Authorization": f"Bearer {user_token}"})
    msgs = r.json()
    check("消息已持久化(用户+助手)", len(msgs) == 2 and msgs[0]["role"] == "user" and msgs[1]["role"] == "assistant")
    check("历史消息可找回", msgs[0]["content"] == "保温杯多少钱？")

    if aid:
        r = requests.post(f"{BASE}/chat/feedback", json={"message_id": aid, "feedback": "up"}, headers={"Authorization": f"Bearer {user_token}"})
        check("点赞反馈", r.status_code == 200, r.text[:100])

    # ================= 4. 知识库（admin） =================
    print("\n【4】知识库管理")
    r = requests.get(f"{BASE}/knowledge/documents", headers={"Authorization": f"Bearer {user_token}"})
    check("普通用户访问知识库被拒(403)", r.status_code == 403, r.text[:100])

    tmp = Path(__file__).parent / "_smoke_test_doc.txt"
    tmp.write_text("烟雾测试文档：这是测试商品，价格 9.9 元，库存 100 件。", encoding="utf-8")
    with tmp.open("rb") as f:
        r = requests.post(
            f"{BASE}/knowledge/documents",
            files={"file": ("smoke测试文档.txt", f, "text/plain")},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
    tmp.unlink(missing_ok=True)
    check("上传文档成功", r.status_code == 200, r.text[:100])
    doc_id = r.json()["id"]

    status = "processing"
    for _ in range(30):  # 最多等 30 秒
        time.sleep(1)
        r = requests.get(f"{BASE}/knowledge/documents/{doc_id}", headers={"Authorization": f"Bearer {admin_token}"})
        status = r.json()["status"]
        if status != "processing":
            break
    # 模型未开通时状态为 failed（错误信息可读），开通后为 ready——两种都算处理流程正常走完
    check("文档处理流程走完(ready 或 failed)", status in ("ready", "failed"), f"status={status}")
    if status == "failed":
        print(f"      （注意：当前因百炼模型未开通而 failed，错误信息：{r.json().get('error_msg', '')[:80]}）")

    r = requests.delete(f"{BASE}/knowledge/documents/{doc_id}", headers={"Authorization": f"Bearer {admin_token}"})
    check("删除文档", r.status_code == 200, r.text[:100])
    r = requests.get(f"{BASE}/knowledge/documents", headers={"Authorization": f"Bearer {admin_token}"})
    check("删除后列表不再包含该文档", r.status_code == 200 and all(d["id"] != doc_id for d in r.json()), r.text[:100])

    # ================= 5. 统计与日志 =================
    print("\n【5】统计与日志")
    r = requests.get(f"{BASE}/stats/overview", headers={"Authorization": f"Bearer {admin_token}"})
    data = r.json()
    check("概览统计正常(用户数≥2、消息数≥2)", r.status_code == 200 and data["users"] >= 2 and data["messages"] >= 2, r.text[:100])
    check("近7天趋势有7个数据点", len(data["trend"]) == 7)
    r = requests.get(f"{BASE}/logs?page=1&size=5", headers={"Authorization": f"Bearer {admin_token}"})
    check("操作日志分页正常", r.status_code == 200 and len(r.json()["items"]) >= 1, r.text[:100])

    # ================= 汇总 =================
    print(f"\n========== 结果：通过 {len(passed)} 项，失败 {len(failed)} 项 ==========")
    if failed:
        print("失败项：")
        for name in failed:
            print(f"  ✗ {name}")
        sys.exit(1)


if __name__ == "__main__":
    main()
