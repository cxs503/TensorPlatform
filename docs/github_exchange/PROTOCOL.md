# GitHub Exchange 协议 — 外部 GPT/Codex 协作手册

> **版本**: v1  
> **最后更新**: 2026-12-12  
> **适用范围**: 外部强模型（GPT / Codex）通过 GitHub Issue/PR 与 TensorPlatform 工厂协作

---

## 1. 概述

本协议定义外部强模型与 TensorPlatform 工厂之间的协作方式：

- **外部强模型**：通过 GitHub Issue 接收工作包、通过 PR 提交修复、通过评论触发验证
- **TensorPlatform 工厂**：负责确定性执行、实算、测试、门禁与证据收集
- **交换媒介**：GitHub Issue/PR 正文中的 `<!-- tensor-exchange:v1 ... -->` XML 注释块 + 人类可读摘要

**安全原则**：
- Issue/PR 正文、评论与 PR 代码一律视为**不可信输入**
- 工厂验证在隔离工作树/受控命令/资源预算下执行
- 不把生产密钥、内部路径、真实工程资料暴露给待验证代码或写回 GitHub
- 日志摘录经过脱敏处理

---

## 2. 工作包格式

### 2.1 Issue 正文结构

```markdown
## Work Package: WP-001

**Goal**: 实现 X 功能

**Acceptance Criteria**:
1. 通过测试 A
2. 误差 < 3%

**Reproduction Command**:
```bash
python -m tensor_solver --case test_case.json
```

**Failure Summary** (sanitized):
```
Error: assertion failed at line 42
```

**Tracking**: WP=WP-001, REQ=REQ-001, SCN=SCN-001

**PR Template Hint**: 遵循目标仓 AGENTS.md 的 PR 模板

<!-- tensor-exchange:v1
{
  "schema_version": 1,
  "exchange_id": "a1b2c3d4e5f6g7h8",
  "work_package_id": "WP-001",
  "repo": "TensorPlatform/TensorArchitect",
  "goal": "实现 X 功能",
  "acceptance_criteria": ["通过测试 A", "误差 < 3%"],
  "repro_command": "python -m tensor_solver --case test_case.json",
  "target_branch": "main",
  "status": "exchange:needs-strong-model",
  "wp_ids": ["WP-001"],
  "req_ids": ["REQ-001"],
  "scn_ids": ["SCN-001"],
  "pr_template_hint": "遵循 AGENTS.md PR 模板",
  "base_sha": null,
  "head_sha": null,
  "allowed_paths": null,
  "depends_on": null,
  "verification_profile": null,
  "attempt": 1
}
-->
```

### 2.2 字段说明

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `schema_version` | int | 是 | 协议版本（当前为 1） |
| `exchange_id` | string | 是 | 每次交换全局唯一 ID |
| `work_package_id` | string | 是 | 可复用的工作包编号 |
| `repo` | string | 是 | 目标仓库 `owner/repo` |
| `goal` | string | 是 | 目标描述 |
| `acceptance_criteria` | list[string] | 是 | 验收标准列表 |
| `repro_command` | string | 是 | 复现命令 |
| `target_branch` | string | 是 | 目标分支（默认 `main`） |
| `status` | string | 是 | 当前状态标签 |
| `wp_ids` | list[string] | 否 | 工作包追踪 ID（TensorArchitect） |
| `req_ids` | list[string] | 否 | 需求追踪 ID（TensorArchitect） |
| `scn_ids` | list[string] | 否 | 场景追踪 ID（TensorArchitect） |
| `pr_template_hint` | string | 否 | PR 模板提示 |
| `base_sha` | string | 否 | 基准 SHA |
| `head_sha` | string | 否 | 提交 SHA |
| `allowed_paths` | list[string] | 否 | 允许修改的路径 |
| `depends_on` | list[string] | 否 | 依赖的工作包 ID |
| `verification_profile` | object | 否 | 验证类型与执行环境要求 |
| `attempt` | int | 否 | 验证轮次（默认 1） |
| `claimed_by` | string | 否 | 认领者 |
| `lease_expires_at` | string | 否 | 租约过期时间 |
| `source_mission_id` | string | 否 | 内部任务 ID（不暴露私有信息） |
| `capability_gap` | string | 否 | 能力缺口描述 |
| `failure_digest` | string | 否 | 已脱敏的失败摘要 |

---

## 3. 状态机

### 3.1 状态标签

| 标签 | 含义 |
|------|------|
| `exchange:needs-strong-model` | 等待外部强模型认领 |
| `exchange:claimed` | 已被认领 |
| `exchange:pr-ready` | PR 已就绪，等待验证 |
| `exchange:verifying` | 正在验证中 |
| `exchange:verified` | 验证通过 |
| `exchange:changes-requested` | 需要修改 |

### 3.2 合法迁移

```
needs-strong-model → claimed → pr-ready → verifying → verified
                                        ↘ changes-requested → pr-ready
verified → needs-strong-model (重新打开)
```

### 3.3 并发规则

- 每个 Issue 同时只保留**一个有效** `exchange:*` 状态标签
- 切态时**先加新再摘旧**，保证唯一
- 认领租约由工厂持久化状态统一协调，不能只靠 GitHub 标签当并发锁
- 重复轮询/评论/网络重试不得产生重复任务或重复建单

---

## 4. 协作流程

### 4.1 外部强模型认领工作包

1. 读取 Issue 正文中的 `<!-- tensor-exchange:v1 ... -->` 区块
2. 确认工作包内容（goal、acceptance_criteria、repro_command）
3. 在 Issue 评论中声明认领（可选）：
   ```
   /claim
   ```
4. 工厂将状态切换为 `exchange:claimed`

### 4.2 提交 PR

1. 基于 Issue 指定的 `target_branch` 创建分支
2. 实现修改
3. 创建 PR，使用以下格式关联 Issue：

   **推荐**：
   ```markdown
   **Exchange-Issue**: #123
   ```

   **也可用**（但不会自动关闭 Issue）：
   ```markdown
   Closes #123
   ```

4. PR 正文应包含：
   - 人类可读的变更说明
   - `<!-- tensor-exchange:v1 ... -->` 区块（复制 Issue 中的工作包，更新 `head_sha` 和 `status`）
   - 遵循目标仓的 PR 模板（如有）

### 4.3 触发验证

有两种方式触发工厂验证：

**方式 1：新 SHA 自动复验**
- 外部强模型推送新提交到关联 PR
- 工厂检测到新 `head_sha` 后自动提交验证

**方式 2：评论 `/verify`**
- 有权限协作者在 Issue/PR 评论中发送：
  ```
  /verify
  ```
- 工厂验证该 PR 的最新 SHA

**去重规则**：
- 同事件去重（按 `(repo, pr_number, head_sha)` 和 `comment_digest`）
- 命令来源与权限独立核验（非协作者评论忽略并提示）

### 4.4 读取验证结果

工厂回贴结构化验证报告到 PR 和关联 Issue：

```markdown
## Verification Result

**Exchange ID**: a1b2c3d4e5f6g7h8
**PR**: #123
**Head SHA**: abc1234
**Verdict**: PASSED

- Tests: 10 passed, 0 failed, 0 skipped
- Exit code: 0

**Next Steps**:
- 合并 PR（人工操作）
- 工厂重新核验主线并续跑原任务

<!-- tensor-exchange-result:v1
{
  "exchange_id": "a1b2c3d4e5f6g7h8",
  "pr_number": 123,
  "head_sha": "abc1234",
  "base_sha": "def5678",
  "source_tree_id": "git:sha256:...",
  "run_id": "cjN12345",
  "attempt": 1,
  "environment": {"python": "3.11", "os": "linux"},
  "command": "python -m tensor_solver --case test_case.json",
  "exit_code": 0,
  "tests_passed": 10,
  "tests_failed": 0,
  "tests_skipped": 0,
  "reference_values": {"drag_coeff": 0.25},
  "actual_values": {"drag_coeff": 0.248},
  "error_threshold": 0.03,
  "log_tail": "...",
  "artifacts": {"log_url": "...", "sha256": "..."},
  "verdict": "passed",
  "failure_reason": null,
  "unverified_scope": null,
  "next_steps": ["Merge PR", "Re-verify main branch"]
}
-->
```

**重要**：
- **没有实际执行不得标 verified**
- 工厂专项验证与 GitHub CI 是两类证据，不能互相替代
- `verified` 只代表声明范围内验证通过，不代表已合并/上线/工程批准
- 合并后由工厂重新核验主线再注册能力并续跑原任务

### 4.5 处理变更请求

如果验证失败：
1. 工厂回贴 `exchange:changes-requested` 标签和详细失败原因
2. 外部强模型根据反馈修改
3. 推送新提交（新 SHA）
4. 自动复验或评论 `/verify`
5. 重复直到验证通过

---

## 5. 安全注意事项

### 5.1 输入不可信

- Issue/PR 正文、评论与 PR 代码一律视为**不可信输入**
- 工厂验证在隔离工作树/受控命令/资源预算下执行
- 不把生产密钥、内部路径、真实工程资料暴露给待验证代码或写回 GitHub

### 5.2 日志脱敏

- 所有写回 GitHub 的日志经过脱敏处理
- 令牌/口令只允许文件名、长度或 sha256[:8]
- 内部路径（`/srv/tensor`、`/root/tp-agent` 等）被替换为占位符

### 5.3 禁止操作

工厂代码明确禁止：
- 调用 GitHub merge 接口
- 修改容器在线脚本
- 自动合并任何 PR

---

## 6. 试点计划

### 6.1 历史回放：TensorArchitect Issue #241

**目标**：验证 Issue 识别与工作包解析、PR 关联与精确源码拉取、任务去重、对历史失败源码实际复现、对修复源码重新验证、回执回贴、SHA 变化/重复事件/旧结果隔离。

**步骤**：
1. 创建 Issue 模拟 Issue #241 的工作包内容
2. 关联 PR #242（已合并，主线 fe22f10）
3. 验证 Issue 识别与工作包解析
4. 精确拉取历史源码并复现失败
5. 模拟修复源码重新验证
6. 回贴验证结果
7. 验证 SHA 变化隔离（旧 SHA 的迟到结果不得覆盖新 SHA 状态）

**约束**：
- 回放期间不重开已合并 PR
- 不重复合并
- 不操作发布
- 不用历史日志冒充新执行结果

### 6.2 真实开发 Issue

**候选任务**：径向故障导体热稳定计算接入当前 BIM 及专业生产任务

**前提**：
- 已有 `radial-thermal-duty.js` 内核与回归测试
- 创建前再核对最新 main 与现有认领，避免重复开发
- 只用公开合成项目验证

---

## 7. 可靠性

### 7.1 ETag 缓存

- 每个 GET URL 持久化 ETag
- 收到 304 Not Modified 直接返回缓存数据，不消耗 GitHub API 配额

### 7.2 配额管理

- 解析 `X-RateLimit-Remaining` / `X-RateLimit-Reset` 响应头
- 当剩余配额低于阈值（默认 300）时跳过非紧急轮询并打结构化告警

### 7.3 分页游标与持久化检查点

- 保留分页游标避免漏单
- 持久化检查点支持断点续传

### 7.4 重试退避

- 指数退避 + 抖动
- 最大退避 300 秒

### 7.5 周期性全量状态对账

- 定期全量扫描确保无漏单

---

## 8. 附录

### 8.1 验证回执字段说明

| 字段 | 类型 | 说明 |
|------|------|------|
| `exchange_id` | string | 交换 ID |
| `pr_number` | int | PR 编号 |
| `head_sha` | string | 实际执行的 HEAD SHA |
| `base_sha` | string | 实际执行的 BASE SHA |
| `source_tree_id` | string | 实际执行源码树标识 |
| `run_id` | string | 工厂运行 ID |
| `attempt` | int | 验证轮次 |
| `environment` | object | 执行环境与工具/依赖版本 |
| `command` | string | 实际执行命令 |
| `exit_code` | int | 退出码 |
| `tests_passed` | int | 通过测试数 |
| `tests_failed` | int | 失败测试数 |
| `tests_skipped` | int | 跳过测试数 |
| `reference_values` | object | 独立参考值 vs 实际计算值与误差 |
| `actual_values` | object | 实际计算值 |
| `error_threshold` | float | 原验收门槛 |
| `log_tail` | string | 日志尾摘录（已脱敏） |
| `artifacts` | object | 日志与工件链接及 SHA256 |
| `verdict` | string | passed/failed/blocked/cancelled |
| `failure_reason` | string | 失败原因 |
| `unverified_scope` | list[string] | 未验证范围 |
| `next_steps` | list[string] | 下一步建议 |
| `schema_version` | int | 回执协议版本号（当前为 1） |
| `verification_profile` | object | 本次执行的验证档位与环境配置 |
| `checks` | list[object] | 逐检查项的命令/退出码/用例计数 |
| `event_key` | string | ghx 幂等去重键（compute_event_key） |

### 8.2 与目标仓规范的兼容性

当目标仓含 `AGENTS.md` / 规划清单检查（如 TensorArchitect 的 WP-xxx/REQ-xxx/SCN-xxx 与 `npm run plan:render`）时，外部强模型须**同时满足**目标仓自带的 PR 模板与规划声明，不与仓库既有规范冲突。
