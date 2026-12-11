# OPS-2 worker 沙箱加固（m31471）

**headline：DONE** —— tp_worker 唯一来源查清并加固：三层禁令（杀平台服务 / 无差别杀 / 启动平台服务）+ 终局收割豁免平台进程 + 被拒命令留痕；49 条新测试全过、harness 门 compile/canary 双 PASS、相邻 151 测试零回归。PR 基底 origin/main，热装清单只写不执行。

---

## ① 案例介绍（背景 / 事故定谳）

12-11 平台 API :8010 停机 **7 小时 09 分**（03:51:57 → 11:00:56 CST）。定谳：在跑任务的 agent 在工具 shell 里对平台自身服务做了运维操作。铁证：m31323（tp-ds31a-6）的 agent 05:50 自己拉起 API，05:55 任务结束时被 worker 的「任务终局收割」一并杀掉，它自己的 complete 上报随之失败；03:51:57 那次 SIGTERM 也是在跑任务的席位发的（tp_worker 只记工具名不记命令内容，事发时 17–20 席有工具在飞，具体席位证明不了）。证据目录：容器 `/root/tp-agent/incident_20261211/`。

要补的三个缺陷：
- **① 禁令缺口**：现有 run_shell 禁令正则拦 `rm -rf /`、`git push`，但不拦指向平台服务进程的 kill/pkill/killall，也不拦自己启动 uvicorn / launch8010.py / boot_stack_*.sh。
- **② 终局收割过宽**：任务终局收割会连带杀掉 agent 拉起的平台 API 进程。
- **③ 无留痕**：被拒/执行的命令内容没有留痕，事后无法定责。

## ② 唯一来源与部署路径（查清结论）

**唯一来源 = 在线文件 `/root/tp-agent/tp_worker.py`**（1465 行，sha256 `8de08222…`，即实际在跑的 worker harness）。仓内有多份**非**来源副本，均不得改：

| 路径 | 行数 | 与在线源关系 | 处置 |
|---|---|---|---|
| `/root/tp-agent/tp_worker.py` | 1465 | **唯一来源**（live） | 协调官热装目标（本单不碰） |
| `harness_gateway/mirror/tp_worker.py` | 1085→1631 | 门控镜像，**已 source_drift**（双向分叉：在线多 20 个顶层符号、镜像多 8 个旧符号） | **本单唯一改动点**：先重镜像追平在线源，再叠加加固补丁 |
| `ops/tp_worker.py` | 695 | 旧遗留副本 | 不动 |
| `ops/taskplane/tp_worker.py` | 988 | 旧遗留副本 | 不动 |

**部署链路**：
1. 仓内 `harness_gateway/mirror/tp_worker.py` 是门控通道（`harness_gateway` 工具链：`mirror` 源→镜像脱敏 / `verify` 漂移检测 / `gate compile`+`gate canary` 双门 / `deploy` 部署计划）。manifest 记录源/镜像双向 sha256，`staged_patch` 标记「镜像领先源一个待部署补丁」。
2. `ops/taskplane/runtime_sync.py` 每 10min 把 **GitHub main** ff-only 翻新到生产树 `/srv/tensor/workspace/TensorPlatform`（带 AST+导入门+健康复检+回滚）——它同步的是**仓**，不是 `/root/tp-agent` 的 harness 文件。
3. `/root/tp-agent/tp_worker.py` 由 `ops/fleet_supervisor.sh` / `ops/taskplane/fleet_supervisor.sh` 以 `python3 …/tp_worker.py --agent-id $id` 拉起（`setsid --fork nohup`）。**harness 文件本身不经 runtime_sync**，须由 `harness_gateway deploy`（或协调官热装）单独部署。

**关键发现（既有漂移，本单不改全局）**：manifest 的 `src_root` 仍指 `/srv/tensor/agent`，但 agent 目录已迁到 `/root/tp-agent`（`/srv/tensor/agent/tp_worker.py` 不存在）。这是 12-11 事故能发生的结构性根因之一——harness 被旁路直改（source_drift）无人发现。本单只更新 tp_worker 单元的 manifest 条目（staged_patch=true），不改全局 `src_root`（影响全部 8 单元，超出本单范围，列入遗留）。

## ③ 怎么做的（方法 / 关键设置）

改动**只落在唯一来源的仓内镜像** `harness_gateway/mirror/tp_worker.py`（在线文件由协调官热装，本单不碰）。补丁由 `docs/m31471/patch_tp_worker.py` 从 snippet 文件（`guard_section.py` / `new_reap.py` / `new_ban_check.py`）幂等应用（检测到 GUARD 标记即拒重复）。

**三层禁令**（`check_command_safety(command) -> (is_safe, reason)`，判定序：旧禁令 → 启动平台服务 → 杀平台服务 → 无差别杀）：
- **① 杀平台服务**：kill/pkill/killall 的目标（第一个非选项参数）匹配 `PLATFORM_SERVICE_PATTERNS`（uvicorn / launch8010 / main:app / tp_worker / tp_autoheal / academy_campaign / supervisor / postgres / nginx，整词边界）→ 拒。
- **② 无差别杀**：目标为空（`pkill -f ""` / 裸 `killall`）或过宽（`_BROAD_KILL_TARGETS`：python/sh/bash/node/java/…）→ 拒。
- **③ 启动平台服务**：`uvicorn … --port 8010`（或 `:8010`）/ `launch8010` / `boot_stack_*.sh` → 拒。
- **旧禁令零行为变化**：`_LEGACY_BAN_RE` 原样保留（rm -rf /、git push、git reset --hard、shutdown、reboot、curl 管道、pkill/killall python）。

**误杀面最小化**（放行面）：`kill <pid>`（自起子进程，静态不可判身份）/ `kill %1`（作业规格）/ `pytest` / 普通命令 / `pkill -f "具体模式"`（含 `[m]y_job` 自排除写法、带空格引号串）/ `uvicorn … --port 9999`（非 8010 测试服务）/ 名字含平台词但非整词（`uvicorn_test_server`）一律放行。

**终局收割豁免**（`_reap_mission_processes`）：只收本任务自起（`_MISSION_PGIDS`）**且非平台服务**的进程组。判定函数 `_pgid_is_platform_service(pgid)` 扫 `/proc/<pid>/stat`（rsplit 末括号取 pgrp，comm 可含空格/括号）+ `/proc/<pid>/cmdline`，任一进程 cmdline 命中平台服务特征即豁免（**平台服务进程永不收割**）。防御纵深：正常路径 ③ 已禁启动，此层兜底。

**被拒命令留痕**（`_audit_rejected`）：拒绝时 `log("[AUDIT-REJECT] mission=<任务号> reason=<原因> cmd=<完整命令行>")`，任务号由 `_run_mission_core` 入口写入 `_CURRENT_MISSION_ID`；`_mask_tokens` 对 ≥32 长令牌样式串保留首尾各 4 位、中间打码（不打印/不写出任何真实令牌）。

## ④ 计算结果（数字表，程序化注入自 results.json，零手抄）

| 项 | 值 |
|---|---|
| 加固后镜像 sha256 | `0fee480f4bb2b08ccb8a67621fa2c16bcd4e2f05dbb248a180e806050c370dc1` |
| 加固后镜像字节 | 88972（1631 行） |
| 在线源 sha256（重镜像基线） | `8de0822251a241bad80c4d65d000400477a46b7e1bf414442e2c50e922d19a22` |
| 在线源字节 | 81849（1465 行） |
| 净改动 | +171 行 / -6 行（新增 13 个顶层符号：8 函数 + 5 变量；无删除） |
| 新测试 `test_worker_guard.py` | **49 passed**（30 条命令门正反例 + 收割判定 5 + 审计 4 + 计数门） |
| 相邻回归 `tests/harness_gateway/ + tests/secret_scan/` | **151 passed**（含既有 27 + 新 49 + secret_scan 75） |
| 门 `harness_gateway gate compile` | **PASS**（tp_worker：compiled、无重复顶层 def、无明文凭据） |
| 门 `harness_gateway gate canary` | **PASS**（symbol_probe：SYMBOLS=84 MISSING= 空） |

**结果图**：无。理由——本单是纯后端/运维加固（安全策略 + 进程管理），无场量/无解析解/无物理基线，matplotlib 云图与比较曲线不适用；判据全部是机器可裁的测试与门（上表），已如实声明。

## ⑤ 注意点（踩过的坑 / 局限 / 适用范围）

1. **元陷阱（本单实踩）**：在线 worker 仍跑**旧**禁令正则，它会拒绝任何**包含**字面串 `pkill … python` / `killall python3` 的 run_shell 命令——哪怕只是 grep 模式或测试数据。导致我一次 heredoc 编辑被静默 REJECTED（输出 `REJECTED: 命令被安全策略拦截`）。**对策**：改文件一律走 `write_file` 工具（不经 shell 禁令），run_shell 命令里避免这些字面串。这也是 12-11「无留痕」缺陷的直接后果——被拒时连为什么被拒都看不到。
2. **重镜像是前置**：旧镜像已 source_drift（双向分叉），若只打补丁不重镜像，PR 部署会**回滚**在线 380 行新逻辑。故本单先重镜像追平在线源（redact 0 发现、字节一致），再叠加加固。PR diff 因此含「重镜像漂移 + 加固」两部分，评审时注意。
3. **`kill <pid>` 静态不可判**：agent 用裸 PID 杀进程时，静态正则无法知道该 PID 是谁（需查 /proc，属运行时）。本单按「放行 + 终局收割豁免兜底」处理——若 agent 真用裸 PID 杀了平台服务，属 ③ 之外的残余风险（平台服务本就不该被 agent 持有 PID；且 ③ 已禁 agent 自拉平台服务，PID 来源被切断）。
4. **uvicorn 整词匹配的豁免副作用**：`_pgid_is_platform_service` 按 `uvicorn` 整词匹配 cmdline，故 agent 若自起 `uvicorn … --port 9999` 测试服务，终局收割会**豁免**它（轻微泄漏，安全方向）。可接受；如需精确可改匹配 `uvicorn`+`8010` 组合（未做，避免误放平台 API）。
5. **适用范围**：加固段是纯函数（仅依赖 re/os/signal/time + log 桩），测试用 AST 抽取在隔离命名空间 exec，**不执行整个 worker 模块**（顶层即绑定 DB/令牌）。故测试不起真实平台进程、不依赖生产服务。

## ⑥ 误差判定

无物理量/无基准值——本单是安全加固，判据是**测试与门的 PASS/FAIL**（机器可裁），非数值误差。逐项：
- 命令门 30 条正反例：**30/30 符合预期**（是否全对 = 是）。
- 收割豁免/审计测试：**9/9 过**。
- compile/canary 门：**双 PASS**。
- 相邻回归 151 测试：**0 失败**。
显式回答「是否 <3%」：**不适用**（无数值基线；已声明原因）。

## ⑦ 热装步骤清单（只写不执行；由协调官另行派单执行）

目标：把仓内加固镜像 `harness_gateway/mirror/tp_worker.py`（sha `0fee480f…`）热装到在线唯一来源 `/root/tp-agent/tp_worker.py`（现 sha `8de08222…`）。**前置**：确认无在跑任务占用该 worker 席位（或选维护窗）；全程不碰其它守护。

1. **非空断言**：`test -s harness_gateway/mirror/tp_worker.py && wc -l harness_gateway/mirror/tp_worker.py` → 期望 1631 行、非空；`sha256sum` 核对 = `0fee480f4bb2b08ccb8a67621fa2c16bcd4e2f05dbb248a180e806050c370dc1`。
2. **逐行 diff**：`diff /root/tp-agent/tp_worker.py harness_gateway/mirror/tp_worker.py` → 人工确认差异**仅**为加固段（GUARD 标记块 + `_reap_mission_processes` 豁免 + `tool_run_shell` 命令门 + `_run_mission_core` 任务号注入），无意外改动。
3. **AST 顶层对比**：对两文件 `ast.parse` 后比顶层符号集 → 期望镜像**多** 13 个符号（8 函数 + 5 变量）、**无**删除；两文件均可 `ast.parse` 无 SyntaxError。
4. **备份**：`cp -p /root/tp-agent/tp_worker.py /root/tp-agent/tp_worker.py.bak.m31471.$(date +%s)` → 记录备份 sha256（回滚锚点）。
5. **替换**：`cp harness_gateway/mirror/tp_worker.py /root/tp-agent/tp_worker.py`（或 `install -m 644`）。
6. **py_compile**：`python3 -m py_compile /root/tp-agent/tp_worker.py && echo OK` → 期望 OK、无 SyntaxError。
7. **cmp**：`cmp /root/tp-agent/tp_worker.py harness_gateway/mirror/tp_worker.py && echo IDENTICAL` → 期望字节一致（确认替换无截断/编码漂移）。
8. **重启**：由协调官按既有运维规程重启对应 worker 席位（`fleet_supervisor.sh` 会重新拉起；**本单不执行、不碰 supervisor**）。
9. **看启动行**：查 worker 日志启动行（`[soul-bridge] loaded …` / 领单心跳）确认新代码生效；随后跑一次 `python3 -m harness_gateway verify`（src_root 修正后）确认镜像↔生产一致、`staged_patch` 清除。

**回滚**：任一步异常 → `cp -p /root/tp-agent/tp_worker.py.bak.m31471.<ts> /root/tp-agent/tp_worker.py` + 重启席位，恢复 sha `8de08222…`。

## ⑧ 遗留事项

1. **manifest `src_root` 漂移**：仍指 `/srv/tensor/agent`（实际 `/root/tp-agent`），导致 `mirror`/`verify` 命令对 tp_worker 单元失效——这是 12-11 能旁路直改 harness 的结构性根因。需单独派单修正 `src_root` 并重建 manifest（影响全部 8 单元，本单未动）。
2. **热装未执行**：按约束本单只写清单；实际热装 + 重启由协调官派单（清单见 ⑦）。
3. **`kill <pid>` 裸 PID 残余风险**：静态不可判（见 ⑤.3）；如需运行时判定可加「杀前查 /proc/<pid>/cmdline」的运行时门（未做，避免误杀自起子进程）。
4. **在线 worker 仍跑旧代码**：在热装前，旧禁令缺口仍在（本单测试针对的是仓内加固镜像，非在线文件）。
