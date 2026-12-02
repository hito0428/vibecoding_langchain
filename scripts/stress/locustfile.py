"""
压力测试剧本：模拟 100 名用户同时使用电商 RAG 知识库问答系统

每个虚拟用户循环：注册 → 登录 → 提问（流式）→ 追问（多轮理解）→ 查看历史 → 心跳
用法与完整说明见项目根目录《压测方案.md》
"""
import random
import time

from locust import HttpUser, between, task

# 商品知识库演示文档里的问题（压测环境已灌入演示知识库）
QUESTIONS = [
    "保温杯多少钱？",
    "蓝牙耳机保修多久？",
    "哪些商品参加包邮？",
    "台灯支持调色温吗？",
]
FOLLOWUPS = ["那它包邮吗？", "它的库存还有多少？"]


def _check_answer(r):
    """
    校验流式问答结果并记录耗时。
    注意：不用 stream=True + iter_lines——locust 对流式请求只计时到"响应头到达"，
    会漏掉整个回答的生成时间；直接用普通 post 完整接收响应体，计时才是真实的全过程耗时。
    """
    if "event: done" not in (r.text or ""):
        r.failure("回答未完成（缺少 done 事件）")
    else:
        r.success()


class ChatUser(HttpUser):
    wait_time = between(1, 3)  # 每个动作之间停 1~3 秒，模拟真人节奏

    def on_start(self):
        """每个虚拟用户注册唯一账号并登录"""
        stamp = f"{int(time.time() * 1000) % 1000000}{random.randint(0, 999)}"
        self.username = f"stress{stamp}"
        # 极小概率撞名：最多换 3 次名字
        for _ in range(3):
            r = self.client.post(
                "/api/auth/register",
                json={"username": self.username, "password": "stress123"},
            )
            if r.status_code == 200:
                break
            self.username += "x"
        r = self.client.post(
            "/api/auth/login",
            json={"username": self.username, "password": "stress123"},
        )
        self.token = r.json()["token"]
        self.headers = {"Authorization": f"Bearer {self.token}"}
        self.session_id = None

    def _ensure_session(self):
        """保证有会话可用（首次提问时新建）"""
        if self.session_id is None:
            r = self.client.post("/api/sessions", json={"title": "压测会话"}, headers=self.headers)
            self.session_id = r.json()["id"]
        return self.session_id

    @task(6)  # 权重最高：提问是主场景
    def ask_question(self):
        """流式问答（完整的检索→生成→引用链路）"""
        q = random.choice(QUESTIONS)
        sid = self._ensure_session()
        with self.client.post(
            "/api/chat/stream",
            json={"session_id": sid, "question": q},
            headers=self.headers,
            catch_response=True,
        ) as r:
            _check_answer(r)

    @task(3)  # 追问：触发多轮理解与查询改写
    def follow_up(self):
        if self.session_id is None:
            return
        with self.client.post(
            "/api/chat/stream",
            json={"session_id": self.session_id, "question": random.choice(FOLLOWUPS)},
            headers=self.headers,
            catch_response=True,
        ) as r:
            _check_answer(r)

    @task(2)  # 查看会话列表与历史消息
    def view_history(self):
        r = self.client.get("/api/sessions", headers=self.headers)
        if r.status_code == 200 and r.json():
            self.client.get(
                f"/api/sessions/{r.json()[0]['id']}/messages", headers=self.headers
            )

    @task(1)  # 心跳：探测服务存活
    def heartbeat(self):
        self.client.get("/api/health")
