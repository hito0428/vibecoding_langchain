---
name: git-commit
description: 提交前质量门禁工作流：并行派出 Tester 和 quality-engineer 检查，两个通过标记都拿到后才执行 git-save 存档。当用户说"提交"、"commit"、"提交存档"时使用（优先于 git-save）。
---

# 提交工作流（带质量门禁）

## 执行步骤

1. 检查是否有改动：`git status --short` 为空 → 告诉用户"没有需要提交的改动"并结束
2. **并行**派出两个子代理（用 Agent 工具在一条消息里同时发出）：
   - subagent_type: `Tester` —— 任务：对当前项目执行单元测试（岗位说明书要求：全部通过后写 `.quality/tests.ok` 标记）
   - subagent_type: `quality-engineer` —— 任务：对当前项目做质检（岗位说明书要求：无高危问题则写 `.quality/quality.ok` 标记）
   - 两个任务的简报里都注明项目目录和"检查当前代码并写通过标记"
3. 等两个代理都完成后：
   - 单元测试未全绿 或 质检存在高危 → 向用户如实报告问题，**不提交**
   - 两边都通过 → 在项目根目录验证标记：

     ```bash
     fp=$( ( git diff HEAD 2>/dev/null; git status --porcelain ) | sha256sum | awk '{print $1}' )
     cat .quality/tests.ok; echo; cat .quality/quality.ok
     ```

     两个文件内容都等于 fp 才继续；不一致说明检查后代码又变了，重新走第 2 步
4. 调用 git-save 技能提交存档（本项目默认只本地提交、不推远程；pre-commit 门卫会再次校验标记，作为最后一道保险）
5. **提交成功后立刻删除旧标记**（2026-11-30 用户拍板）：

   ```bash
   rm -f .quality/tests.ok .quality/quality.ok
   ```

   —— 提交后代码指纹已变，旧"通行证"已经过期失效，删掉保持干净，避免误以为检查仍有效

## 代码指纹公式（写标记与校验必须完全一致）

```bash
( git diff HEAD 2>/dev/null; git status --porcelain ) | sha256sum | awk '{print $1}'
```

## 注意事项

- 门卫放行标准（2026-11-29 用户拍板 1A）：单元测试全绿 + 质检无高危
- 严格模式（2026-11-29 用户拍板 3A）：检查后代码再有任何改动，指纹对不上，提交会被门卫拒绝，需重新检查
- 标记文件在 .quality/ 目录（已加入 .gitignore，不入存档）
- 被门卫拒绝时不要用 --no-verify 绕过，走正规流程重新检查
- 本技能与 git-save 的关系：git-save 只负责存档；git-commit 负责"先体检再存档"的完整流程
