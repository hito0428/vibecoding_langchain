# Locust 本地运行指导手册

> 本手册教你：在自己的电脑上亲手跑一遍"100 人同时使用"压力测试，并看到实时图表。
> 配套文档：《压测方案.md》（为什么这么测）、《压测报告.md》（测出来的结果与优化）。
> 所有工具已装在项目自带的 `.venv` 虚拟环境中，无需额外安装。

## 一、先搞清楚：Locust 是什么

跑一次压测需要**两个程序同时运行**，缺一不可：

| 角色 | 程序 | 通俗解释 |
| --- | --- | --- |
| 靶子 | 我们的问答系统（8001 端口，假模型版） | 被机器人军团进攻的"网站" |
| 指挥官 | Locust（8089 端口） | 指挥 100 个机器人注册、登录、提问、追问的总导演 |

Locust 本身不是网站，它是**向靶子疯狂发请求的工具**。所以"跑压测" = 先立靶子（窗口 1），再开指挥官（窗口 2）。

## 二、跑之前必懂的 3 件事

### 1. 假模型版 vs 真实版（关系到花不花钱）

| 版本 | 端口 | 回答从哪来 | 花钱吗 |
| --- | --- | --- | --- |
| 假模型版（压测专用） | 8001 | 本地假数据瞬间返回 | 一分钱不花 |
| 真实版（正式系统） | 8000 | 真调阿里云百炼 API | 每个问题都扣余额 |

**⚠️ 压测只对 8001 假模型版做**。假模型版连"向量化、重排序"都本地模拟，专门考验系统自身性能。
如果对 8000 真实版跑大量用户，会从你的百炼余额里扣钱。想对真实版小试身手，网页模式填 5 个机器人以内、点到即止。

### 2. 压测环境与真实环境完全隔离

假模型版的数据放在 `backend/data_stress` 文件夹，与正式数据 `backend/data` 互不干扰。
删掉 `data_stress` 文件夹 = 压测环境一键重置（下次启动会自动重建）。

### 3. 需要开两个终端窗口

一个窗口跑"靶子"，一个窗口跑"指挥官"。在 VSCode 顶部菜单点「终端」→「新建终端」（或点终端区的 **+** 号）即可多开窗口。

## 三、方式一：网页模式（推荐新手，能看实时图表）

### 第 1 步：窗口 1 启动"靶子"（假模型版系统）

```bash
MOCK_LLM=true RAG_DATA_DIR=backend/data_stress .venv/Scripts/python.exe -m uvicorn backend.main:app --port 8001
```

看到 `Application startup complete` 就说明靶子立好了。**这个窗口别关，一直挂着。**

> 命令里 `MOCK_LLM=true` 就是"开假模型"的开关；`RAG_DATA_DIR` 指定压测专用数据文件夹（隔离）。

### 第 2 步：灌入演示知识库（只有第一次需要）

另开一个窗口执行：

```bash
MOCK_LLM=true RAG_DATA_DIR=backend/data_stress .venv/Scripts/python.exe scripts/seed_knowledge.py
```

它会往压测环境里放 4 份演示文档（商品目录、售后政策等），这样机器人的提问才有"料"可查。

### 第 3 步：窗口 2 启动"指挥官"（Locust 网页）

```bash
.venv/Scripts/python.exe -m locust -f scripts/stress/locustfile.py --host http://127.0.0.1:8001
```

`-f` 指定压测剧本（`locustfile.py`，已写好）；`--host` 指定靶子地址（指向 8001 假模型版）。

### 第 4 步：浏览器打开 http://localhost:8089

会出现 Locust 的网页控制台，填两个数：

| 网页上的输入框 | 填什么 | 通俗解释 |
| --- | --- | --- |
| Number of users | 如 `10` | 一共放几个机器人（总数） |
| Spawn rate | 如 `5` | 每秒进场几个机器人（慢慢放，更像真人） |

（Host 输入框已由启动命令自动填好，不用动。）

### 第 5 步：点 Start swarming 开打！

- **Statistics 页**：表格，看每个接口的总请求数、平均响应时间、失败数
- **Charts 页**：实时曲线图，最直观（绿线=响应时间、紫线=请求数）
- 玩够了点 **Stop** 收兵，想再来就再点 Start

### 剧本在干什么？

每个机器人循环做这些事（权重不同，提问最多）：

1. 注册一个唯一账号并登录
2. 提问（如"保温杯多少钱？"）——走完检索→生成→引用的完整链路
3. 追问（如"那它包邮吗？"）——考验多轮对话理解
4. 查看会话列表和历史消息
5. 心跳检查（探测服务是否活着）

## 四、方式二：命令行模式（自动跑完直接出报告）

不想看网页、想要一份可存档的报告，就用一条命令：

```bash
.venv/Scripts/python.exe -m locust -f scripts/stress/locustfile.py --host http://127.0.0.1:8001 --users 100 --spawn-rate 10 --run-time 180s --headless --html scripts/stress/reports/demo.html
```

参数解释：

| 参数 | 含义 |
| --- | --- |
| `--users 100` | 共 100 个机器人 |
| `--spawn-rate 10` | 每秒进场 10 个 |
| `--run-time 180s` | 打 3 分钟自动收兵 |
| `--headless` | 不弹网页，跑完直接出结果 |
| `--html 文件路径` | 把图表报告存成 HTML（浏览器打开即可看） |

> 注意：用命令行模式时，靶子（8001）照样要先在另一个窗口启动并灌好知识库。

## 五、如何收兵（关掉一切）

1. 网页模式：先点 Stop，再到两个终端窗口按 `Ctrl+C` 关闭
2. 命令行模式：跑完自动收兵，只需 `Ctrl+C` 关掉靶子窗口
3. 确认是否关干净：浏览器打开 http://127.0.0.1:8001/api/health 显示"无法访问"即已关闭

## 六、常见问题排查

| 现象 | 原因 | 怎么办 |
| --- | --- | --- |
| 8089 网页打不开 | 指挥官（窗口 2）没在跑或已关闭 | 重新执行第 3 步的命令 |
| 压测结果大量失败 | 靶子（8001）挂了 | 浏览器打开 http://127.0.0.1:8001/api/health，应显示 `{"status":"ok"}`；不通就重开窗口 1 |
| 报错 `address already in use` | 端口被占用（旧程序没关） | 把旧窗口关掉再重跑，或换个端口（如 `--port 8002`） |
| 终端里中文显示乱码 | Windows 终端编码问题，仅显示乱 | 不影响压测运行，无需处理 |
| 想彻底重来 | 压测环境数据脏了 | 关掉 8001 后删除 `backend/data_stress` 文件夹，按本手册从头执行 |

## 七、命令速查表

```bash
# 1. 立靶子（窗口 1，假模型版）
MOCK_LLM=true RAG_DATA_DIR=backend/data_stress .venv/Scripts/python.exe -m uvicorn backend.main:app --port 8001

# 2. 灌知识库（第一次才需要）
MOCK_LLM=true RAG_DATA_DIR=backend/data_stress .venv/Scripts/python.exe scripts/seed_knowledge.py

# 3. 网页模式（窗口 2，然后浏览器开 8089）
.venv/Scripts/python.exe -m locust -f scripts/stress/locustfile.py --host http://127.0.0.1:8001

# 3'. 或命令行模式（一条命令自动出报告）
.venv/Scripts/python.exe -m locust -f scripts/stress/locustfile.py --host http://127.0.0.1:8001 --users 100 --spawn-rate 10 --run-time 180s --headless --html scripts/stress/reports/demo.html
```
