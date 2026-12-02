---
name: unit-test
description: 为本项目（电商 RAG 知识库问答系统）创建单元测试、执行测试并给出测试报告。当用户说"写测试"、"单元测试"、"跑一下测试"、"测试报告"或输入 /unit-test 时使用。测试平台：后端 Python 用 pytest、前端用 Vitest（2026-12-01 用户拍板：复制全局技能到项目内单独定制，全局技能不改动）。
---

# 单元测试（本项目定制版）

> 本技能是全局 unit-test 技能的项目内复制版（2026-12-01 用户拍板），
> 只在本项目内生效，全局技能不受影响。

## 执行步骤

1. 确认环境：
   - 后端：确认 .venv 已装 pytest（`.venv\Scripts\python.exe -m pip show pytest`），没有则执行
     `.venv\Scripts\python.exe -m pip install pytest -i https://pypi.tuna.tsinghua.edu.cn/simple`
   - 前端：确认 frontend/package.json 有 vitest 依赖和 `"test": "vitest run"` 脚本，没有则执行
     `npm install -D vitest --prefix frontend --registry=https://registry.npmmirror.com` 并补上脚本
   - 根目录已有 `pytest.ini`（pythonpath = .，testpaths = backend/tests）和 `frontend/vitest.config.js`（pool: vmForks），不要删

2. 分析代码，找出可测逻辑（本项目清单）：
   - 后端纯逻辑优先：chunker（多格式解析/编码探测/分块）、bm25_index（增删查/快照恢复）、
     hybrid_retriever（RRF 融合/重排降级）、rag_pipeline 的引用溯源 finalize_citations、
     security（bcrypt 哈希/JWT）、schemas（输入校验）、database（建表/预置 admin/版本号）
   - 必须 mock 的：百炼 API（llm/embeddings/reranker 一律 monkeypatch，绝不发真实请求花钱）、
     向量库查询（vector_query 用假数据）；数据库测试用 monkeypatch 把 DB_PATH 指到 tmp_path，
     绝不碰真实 data/app.db
   - 不测路由接口（已有 scripts/backend_smoke_test.py 覆盖端到端）
   - 前端：utils/markdown.js（XSS 消毒）、utils/sse.js（事件分发）
   - 不测 Vue 界面组件
   - 如果逻辑和外壳混在一个文件里，先把逻辑拆成独立模块再测；拆分后必须运行应用确认没有拆坏

3. 编写测试文件：
   - 后端放 backend/tests/test_xxx.py，前端放 frontend/tests/xxx.test.js
   - 每个函数都要覆盖：正常情况、边界情况、错误输入（负数、格式错、空值等）
   - 用中文写测试名称，方便用户阅读

4. 执行测试：
   ```bash
   # 后端
   .venv\Scripts\python.exe -m pytest backend/tests -v
   # 前端
   npm test --prefix frontend
   ```

5. 生成测试报告（用通俗中文向用户汇报）：
   - 一共几套考题、几道题、通过多少、失败多少
   - 失败的题：哪道题、期望什么、实际得到什么、可能的原因
   - 修复失败后重新执行，直到全部通过

## 注意事项（本项目实测经验）

- 前端 vitest 必须在 frontend/vitest.config.js 里用 include 指定 tests/ 目录，否则会误用
  vite.config.js（打包配置）找不到测试文件；pool 必须设 'vmForks'（本机 2026-11-29 实测：
  forks/threads 模式必现 worker 内部状态未初始化错误，vmForks 正常）
- 后端测试导入 backend 包靠根目录 pytest.ini 的 pythonpath = .，别删
- hybrid_retriever 测试 monkeypatch 对象方法时，注意 bm25_index 是模块级单例，patch 单例对象的方法
- 测试报告要翻译成大白话，不要直接把英文输出甩给用户
- 测试代码也要随 git 存档（backend/tests、frontend/tests 应随项目提交）
