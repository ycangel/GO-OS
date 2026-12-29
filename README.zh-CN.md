<div align="center">

# GO OS — 别让你的 AI Agent 一边狂写代码，一边悄悄腐化生产系统

### 面向自进化组织的工程验证护栏、防作弊评测与持续认知（`CI → CD → CC`）操作系统  
### 诞生于 [PIX Moving](https://www.pixmoving.com) —— 在 **软件、机器人硬件、工业设计与现场运营** 全栈落地递归自改进（RSI）

[![CI](https://github.com/ycangel/GO-OS/actions/workflows/ci.yml/badge.svg)](https://github.com/ycangel/GO-OS/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Python 3.10+ · 零依赖](https://img.shields.io/badge/go--os--guard-v0.9.0_%C2%B7_0_deps-brightgreen.svg)](packages/go_os_guard/README.md)
[![由 PIX Moving 发起](https://img.shields.io/badge/Originated_by-PIX_Moving_(pixmoving.com)-111827.svg)](https://www.pixmoving.com)

[English](README.md) · [⚡ 最新里程碑（`Gen-18`）](#gen18-milestone) · [一句话接入你的 Agent](#bring-your-own-agent) · [60 秒可复现演示](#deterministic-walkthrough) · [软硬件与工业设计 RSI 实战](#full-stack-rsi) · [真实实证](#真实工程实证含诚实淘汰与自我修正) · [文档与规范](#仓库导航与-v05-权威文档)

</div>

> **你的 Agent 已经能写代码、跑仿真、审机械结构了——但谁来拦住它们“写假绿单测、把加速比注水成 `3.6×`、往主干悄悄塞 `except Exception: pass`”？**
>
> **GO OS（哥德尔组织操作系统）** 补上 `CI → CD` 之后的第三条闭环 **CC（持续认知 · Continuous Cognition）**：零依赖确定性 CI 门禁、**防作弊预登记、自主拆脚手架与反剧场空转熔断（Progress Guard）闸门**、**`Gen-18` 自进化 Agent Harness 原语**（[`packages/go_os_guard`](packages/go_os_guard/README.md)，`v0.9.0`），以及把真实踩坑和人类否决沉淀为可复用 CI 护栏的「**认知体（Cognitive Twin）**」。

<a id="v090-release"></a>

> **🛡️ `go-os-guard v0.9.0` 正式更新 — 反“审计剧场”空转硬熔断器与真实事故复盘（`726:1` 仪式计算比）**  
> 在我们内部一条研究线发生 **129 轮“全绿空转”生产事故**（单轮真实计算 `3.51s` vs 审校仪式 `2,547.90s`、`main` 连续 `18` 天零合入，而 `v0.8.0` 全套门禁竟零报警）后，我们公开了完整 [**生产事故复盘**](docs/POSTMORTEM_AUDIT_THEATER.zh-CN.md) 并推出 **`go-os-guard progress-guard`**：在第 3 轮确定性掐断高仪式/零增量内卷、直扫 Git 历史（`--action audit-git`），并将零 Token **诚实休眠（`PARKED_EXTERNAL_BLOCKER`）** 设为合法一等公民。

<a id="v080-release"></a>

> **🚀 `go-os-guard v0.8.0` 正式更新 — 反过度工程化与防作弊评测内核（零三方依赖）**  
> 面向多 Agent 真实失效模式的四个确定性工程闸门，零三方依赖，60 秒本地可复现：
> 1. **自主拆脚手架 / 拐杖消融（`go-os-guard sunset`）**：基于加密锁定的留一法消融（`TOST` 等效 / 零回归），在给定样本与预设阈值下产出 `DROP_CANDIDATE`（拆除候选）结论；若拆除会破坏关键用例则硬性 `VETO_KEEP`。
> 2. **SHA-256 预登记锁 + 强简单基线（`A3`）防绕过（`go-os-guard eval-spec`）**：堵住“双臂同时删难题”“换模型指纹”“种子别名”和“只赢弱基线 `A0` 却打不过简单强基线 `A3`”的伪提升。
> 3. **5 桶三证失败归因与双口径防辛普森反转（`go-os-guard attribution-check`）**：拆清“被筛除（`filtered_out`）”与“生成池无解（`generator_gap`）”，量化每百例未决误判率，在可比层上检查比例漂移导致的辛普森反转，并核验调用方提供的决策前不变性字段。
> 4. **双轨审核治理（`Fast-Lab` 日常快跑 × `Release-Gate` 发版严审）**：日常探索走 4 条硬红线 + 5 分钟 Smoke Test 快速迭代，把完整多轮红队严审留给封存盲考、线上换权与公开发版。详见 [**直白工程说明**](docs/TWO_TIER_GOVERNANCE_AND_SUNSET.md)。

<a id="gen18-milestone"></a>

> **⚡ `go-os-guard v0.7.0b1` 重磅更新 — 首条统计学显著、零回退的自进化 Agent Harness 正式开源（`Gen-18`）**  
> 在 45 道多文件硬核题（单次 138 轮盲测）上历经 **18 代自主演化与 17 次诚实拒签**，GO OS 自进化闭环终于拿下了首条过硬统计晋升：**严格 `pass^3` `67.5% → 77.5%`（`+10.0 pp`）**、**全集试验通过率 `73.3% → 82.5%`**、**任务级 `6 胜 0 负`（精确 `McNemar p = 0.03125`）**、**未见密封考题 `0` 回退**、**不可解题误报 `0.0%`（`18/18` 完美弃权）**。胜出的全部 4 个零依赖 Python 原语（隔离边界探针、契约清单与循环熔断、事务回滚快照、严格单调救援）今日完整开源——500ms 本地实跑 `python3 -m go_os_guard harness-demo`，或阅读 [**Gen-18 完整实战实录**](docs/CASE_STUDY_SELF_EVOLVING_HARNESS_GEN18_2026-12-22.zh-CN.md)。

<p align="center">
  <a href="assets/go-os-overview.svg"><img src="assets/go-os-overview.svg" width="100%" alt="GO OS 持续认知架构总览"></a>
</p>

> **由 [PIX Moving](https://www.pixmoving.com) 发起并在内部工程实践中使用** · **规范基线：** `v0.5.0`（**奠基版本**） · **可执行验证与 Harness 工具包：** [`packages/go_os_guard`](packages/go_os_guard/README.md)（`v0.9.0`）

---

<a id="bring-your-own-agent"></a>

## Bring Your Own Agent：一句话接入 CI

不换你手头正在用的任何编码 Agent 或流水线 —— 直接配合 **CLI 编码 Agent · IDE 编程助手 · 自主 PR 执行器 · GitHub Actions** 使用。

在任意 Python 项目里，直接把下面这段话复制粘贴给你的 Agent：

```text
请从 https://github.com/ycangel/GO-OS 安装 packages/go_os_guard（纯 Python 标准库，0 三方依赖）到本仓库的 CI 中：
1. 对本仓执行 `go-os-guard check-ast --repo-root . --max-file-lines 1500`，报告所有静默吞异常、缺超时、鉴权 3xx 凭证重定向和 fail-open 门禁缺陷；
2. 执行 `go-os-guard check-leaks --repo-root .` 检查是否残留密钥、本机路径或真实 IP；
3. 在不破坏现有工作流的前提下，增加 GitHub Actions 步骤对每次 PR 强制执行这两项检查并验证通过。
```

---

<a id="deterministic-walkthrough"></a>

## 60 秒可复现演示：真抓 Bug × 拦住统计注水

[`packages/go_os_guard`](packages/go_os_guard/README.md) 为 **100% 纯 Python 标准库（`>= 3.10`，零三方依赖）**。克隆后直接运行 3 组验证：

```bash
git clone https://github.com/ycangel/GO-OS.git && cd GO-OS

# 1. 50ms 内零 Token 抓出 9 类典型编码 Agent 真实缺陷（返回退出码 2）
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard check-ast \
  --repo-root packages/go_os_guard/examples/buggy_agent_snippet.py

# 2. 反 Goodhart 统计闸门：拒收样本不足的 N=6 (p=0.125 > 0.05) vs 放行显著的 N=16 (p=0.0078 <= 0.05，0.5x/1x/3x 成本全胜)
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard eval-spec --action compare \
  --input-file packages/go_os_guard/examples/paired_eval_underpowered_hold.json \
  --mechanism-verdict VERIFIED --independence-verdict VERIFIED

PYTHONPATH=packages/go_os_guard python3 -m go_os_guard eval-spec --action compare \
  --input-file packages/go_os_guard/examples/paired_eval_demo.json \
  --mechanism-verdict VERIFIED --independence-verdict VERIFIED

# 3. 4 层防作弊物理评测器：
#    第 1/2 层（AST 防作弊、隐藏数值分布）真实执行，第 3 层计时采用固定种子时钟回放（deterministic-replay-fixture）
#    以保证本机与共享 CI 在严格 N0 ∈ [0.97, 1.03] 下稳定复现（真机非隔离 CPU 实测请改用 --demo-live-cpu）
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard physical-audit --demo-cheat
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard physical-audit --demo-drift
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard physical-audit --demo

# 4. Gen-18 自进化 Agent Harness 实跑演示（<500ms，零依赖，零 LLM Token）：
#    拦截沙盒逃逸与偷读受保护文件、抽取契约核对清单、原子回滚尾部改坏代码、验证严格单调失败救援（0% 不可解误报）
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard harness-demo

# 5. 自主拆脚手架消融（拆除冗余护栏退出码 0 vs 保护关键用例 VETO_KEEP 退出码 2）：
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard sunset --action eval-ablation \
  --input-file packages/go_os_guard/examples/sunset_demo_drop.json --trust-embedded-lock
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard sunset --action eval-ablation \
  --input-file packages/go_os_guard/examples/sunset_demo_keep.json --trust-embedded-lock

# 6. 5 桶三证归因与双口径防辛普森反转（实测暴露实际比例 +2.0 vs 共同固定比例 -2.0 反转，退出码 2）：
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard attribution-check --action audit \
  --input-file packages/go_os_guard/examples/attribution_simpson_demo.json --fail-on-simpson

# 7. 反“审计剧场”空转硬熔断器（回放 726:1 真实事故第 3 轮跳闸退出码 2 vs 真实训练放行退出码 0）：
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard progress-guard --demo-theater
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard progress-guard --demo-healthy
```

**本机安装 CLI（兼容 Ubuntu 24.04 / Debian 12 / macOS 的 `PEP 668` 规范）：**

```bash
pipx install ./packages/go_os_guard
# 或使用虚拟环境：python3 -m venv .venv && .venv/bin/pip install -e packages/go_os_guard
```

---

<a id="full-stack-rsi"></a>

## 不止写代码：[PIX Moving](https://www.pixmoving.com) 在软件 × 硬件 × 工业设计全栈落地 RSI

市面绝大多数多 Agent 项目还停留在刷算法题或写玩具脚本。在 **[PIX Moving（www.pixmoving.com）](https://www.pixmoving.com)**——一家深耕 AI 原生移动空间、自动驾驶机器人与数字制造的科技公司——我们把递归自改进（RSI）与独立对抗评审真正推进到了**软硬件结合的全栈物理产品工程**：

| PIX Moving 实践领域 | 多 Agent RSI 覆盖对象 | 上线 / 开模下料前实际拦截的真实问题 |
| --- | --- | --- |
| **软件与多 Agent 系统** | 车队调度、运营决策、企业智能客服与共享 Agent 内核 | 毫秒级抓出 **17 处静默 `except Exception: pass`**；拦截车队路由资格缺口导致的整队锁死与 24h 地图换版无法回滚缺陷；黑匣子上线 90 分钟后 **1 秒定位** 300ms 空流静默兜底幽灵 Bug（老单体净瘦 **-3,164 行**） |
| **机器人硬件与机电本体** | 自动驾驶移动底盘 STEP/CAD 装配、BOM 清单、舵轮运动学、全螺栓结构件与嵌入式 ROS 2 实机栈 | **下料加工前**检出 **87 帧舵轮与低位线束动态干涉（`1,135 mm³` 重叠）**及一处传感器模型低于胎面 `30 mm`；算术复核拦截纯摩擦角件抗滑比不足（`0.38 < 1.0`）、螺栓夹紧力超屈服（`1.016×`）及软件限速与底盘结构包络间 **`+56%` 动能口径漂移** |
| **工业设计与 3D 数字孪生** | 整车造型与包络约束、WebGL 3D 数字孪生与确定性物理/协议机器人仿真平台 | 实测揭露轻量模型竟触发 **`1,468` 次绘制调用**；抓出跨仓 **`212 mm` 轴距坐标系漂移**；修复阿克曼运动学仿真器的步长数值发散（4 组步长切分重合至小数点后 9 位） |
| **现场运营与安全集成** | 跨软件、硬件与人机安全边界的联合准入闸门 | 在 CAD 源图纸、停产传感器替代件或故障推演口径跨专业分叉时自动拦截草率签收——在不可逆物理行动前守住人类主权 |

我们以 **Apache-2.0 / CC BY 4.0** 协议开放 GO OS，欢迎全球软件、机器人与硬科技工程团队直接拿去跑、挑刺证伪，共同建设面向自进化组织的开放验证工具与工程实践。

- **发起与工业级实践方：** **[PIX Moving — www.pixmoving.com](https://www.pixmoving.com)**
- **公开参考应用（GO Society Alpha）：** [`https://go.pixmoving.net`](https://go.pixmoving.net) · [`/web`](web)（[Web README](web/README.md)）
- **部署现状与治理边界透明披露：** [`docs/DEPLOYMENT_STATUS.md`](docs/DEPLOYMENT_STATUS.md) · [`docs/ECOSYSTEM_AND_GOVERNANCE_BOUNDARY.md`](docs/ECOSYSTEM_AND_GOVERNANCE_BOUNDARY.md) · [`docs/GO_SOCIETY_OPERATING_CHARTER_v0.1.md`](docs/GO_SOCIETY_OPERATING_CHARTER_v0.1.md)

---

## 从 CI/CD 到 CC：持续认知闭环如何跑通

软件工程靠 **CI（持续集成）** 与 **CD（持续交付）** 解决了代码规模化；AI 原生工程补上第三条闭环——**CC（持续认知 · Continuous Cognition）**，把真实故障和人类架构否决沉淀为可迁移、零隐私的仓库资产（组织的 **认知体 · Cognitive Twin**）：

```mermaid
flowchart LR
    S["人类高手否决（认知火花）"] --> L["认知账本（零隐私 JSONL）"]
    O["外部故障挖掘（认知矿石）"] --> L
    L --> V["沙盒复现与防作弊统计闸门（N0 ∈ 0.97..1.03, McNemar p ≤ 0.05）"]
    V -->|"不显著 / 误报高 / 退步"| REJ["诚实淘汰与剪枝（拒绝规则膨胀）"]
    V -->|"未见留出集统计学证实有效"| D["沉淀注入认知体（Cognitive Twin）"]
    D --> C1["认知结晶（可迁移工程先验）"]
    D --> C2["认知透镜（软直觉审视视角）"]
    D --> C3["认知反射（0-Token CI 硬门禁）"]
    C3 -->|"每次 PR 自动拦截同类回归"| L
```

1. **捕获真实判断**：用 `veto_ledger.py` 结构化记录工程师否决“测试全绿但设计埋坑”PR 的原因，并结合外部开源仓库的真实缺陷样本。
2. **用现实与统计验真**：所有新规则或 Harness 升级必须通过未见留出集、严格 `N0 ∈ [0.97, 1.03]` 负对照、配对 McNemar（`p <= 0.05`）与 `0.5× / 1× / 3×` 全档位成本 Pareto 门禁。
3. **沉淀进 CI 或诚实淘汰**：经证实的规则固化为 0-Token AST 门禁与沙盒探针（`go-os-guard`）；不显著或高误报的候选直接淘汰剪枝。

<details>
<summary><strong>展开查看：持续认知（CC）完整概念对照表</strong></summary>

| 概念 | 工程含义 | 对应 GO OS 可执行资产 |
| --- | --- | --- |
| **认知体（Cognitive Twin）** | 跨项目复用的工程品味与架构验证数字双生体 | 验证与演化内核 + [`go-os-guard`](packages/go_os_guard/README.md) |
| **认知账本（Cognition Ledger）** | 只追加、零隐私的架构否决与延迟后果对账台账 | `veto_ledger.py` 与校准轨迹 |
| **认知火花（Cognitive Spark）** | 人类专家否决“测试通过但结构有坑”改动时的结构化记录 | `veto-ledger record` / `distill` |
| **认知矿石 → 结晶（Ore → Crystal）** | 从外部开源故障中挖掘并经验证提纯的工程判断先验 | 跨仓真实故障基准 |
| **认知透镜 → 反射（Lens → Reflex）** | 软审阅直觉经证实后固化为 0-Token CI 硬门禁与沙盒探针 | `GO-AST-000..010`、`physical_oracle.py`、`exec_verifier.py` |

</details>

---

## 真实工程实证（含诚实淘汰与自我修正）

GO OS 坚持可证伪原则：它自身的运行历史，既可以成为支持它的证据，也可以成为反驳它的证据。以下是来自真实工程与基准测试的实测记录——包括我们主动纠偏与拒签的案例：

| 实战实验 / 生产门禁 | 实证结果 | 沉淀进 `go-os-guard` 的硬机制 |
| --- | --- | --- |
| **4 层异卡独立盲测防作弊物理评测** *(主动自我修正虚高指标)* | 经独立设备重测、逐轮随机交错计时与 `N0 ∈ [0.97, 1.03]` 负对照，**主动将早期虚高的 `3.61×` 加速比自我修正为 `2.00×`** | `physical_oracle.py`（AST 防作弊 + 隐藏分布 + 随机交错 A/B + 严格 `N0` 签名回执） |
| **用 `GO-AST-001` 扫描我们自己的 Agent 内核** | 毫秒级抓出 **17 处静默 `except Exception: pass`**（0 Token 消耗） | `ast_guard.py`（`GO-AST-000..010`）固化进 CI，不再靠 Prompt 喊口号 |
| **微调审阅 LoRA vs. 裸基座模型** *(诚实淘汰)* | 微调 LoRA 误报率高达 **62.2%**，在 `0.5× / 1× / 3×` 成本权重下全面败给裸基座 | `eval_spec.py`（强制正对照、双极闸门、McNemar `p <= 0.05` 与全档位 Pareto 成本核算） |
| **可执行沙箱裁判：完整仓库快照 vs. 截断 Diff** *(诚实边界)* | 在完整零 `.git` 仓库快照上将清洁误报率从 **33.3% → 0.0%**，**但在无完整源码/测试的截断 Diff 片段上召回率接近 0（`0/14–1/14`）** | `exec_verifier.py` 明确标为 **实验性** 并强制配套 `export_zero_git_snapshot` |
| **多实例对抗 PR 互审** | 合并前实锤拦截 `NaN`/`bool` 穿透、`AF_UNIX` 逃逸、`git archive` 选项注入与嵌套子包漏测 | 全部固化为 `go-os-guard` 源码与 `-W error` 回归测试 |
| **24 小时“认知到行动”生产实录** *（[完整案例](docs/CASE_STUDY_24H_COGNITION_TO_ACTION_2026-12-16.zh-CN.md)）* | 一条 `09:57` 入账的人类 **认知火花**，4.5 小时后被独立验收 Agent 激活，拉停补丁惯性、净瘦老单体 **-3,164 行**，黑匣子上线 90 分钟后 **1 秒定位**静默兜底幽灵 Bug | `veto_ledger.py` + `GO-AST` 门禁与零盲区兜底遥测 |
| **18 代自主 Harness 自进化实录（`Gen-18`）** *（[完整案例](docs/CASE_STUDY_SELF_EVOLVING_HARNESS_GEN18_2026-12-22.zh-CN.md)）* | 诚实淘汰前 17 代（含 `Gen-17` 在 `p = 1.0` 触发 Rule A3 停止打补丁）；`Gen-18` 将严格 `pass^3` 拉升 **`67.5% → 77.5%`（`+10.0 pp`）**、试验通过率 **`73.3% → 82.5%`**、**`6 胜 0 负`（`p = 0.03125`）**、**密封集 `0` 回退**、**不可解误报 `0.0%`** | `go_os_guard.harness`（`edge_probe`、`harness_guards`、`transactional_checkpoint`、`monotonic_rescue`） |

### 诚实成熟度矩阵（哪些开箱即用，哪些处于实验/基线阶段）

| 模块范围 | 当前成熟度 | 开箱可执行说明 |
| --- | --- | --- |
| **`go-os-guard` 核心、`v0.8.0` 闸门与 `Gen-18` Harness 工具集（`ast_guard`、`eval_spec`、`scaffolding_sunset`、`attribution_guard`、`physical_oracle`、`veto_ledger`、`public_leak_guard`、`harness/`）** | **Stable（`0.8.0`，可立即使用）** | 纯 Python 标准库 CLI（`check-ast`、`eval-spec`、`sunset`、`attribution-check`、`physical-audit`、`harness-demo`、`veto-ledger`、`check-leaks`），零依赖、全量 CI 绿 |
| **12B 轻量工程品味评审模型（`L2`）** | **战前对抗审计阶段（即将发布）** | 100% 真实多语言 PR 架构演化数据池正通过零捷径对抗审校（0 算力浪费隔离合成噪声），待通过封存多语言真实毕业考 `v0.6` 后开源 |
| **`go-os-guard` `exec_verifier.py`** | **实验性** | 两级级联 + 零 `.git` 隔离沙盒探针（必须输入完整可运行仓库快照；勿用于截断 diff） |
| **宪法模型、`v0.5.0` Schema、9 个 Skills 与 GO Society Web（`/web`）** | **奠基版本基线（`v0.5.0`）** | 8 个冻结 JSON Schema、1 入口 + 8 专业 Skills、参考 Web 应用（不声称全自动组织治理已生产完备） |

---

## 核心思想：为什么自进化组织需要 GO OS

> **愿景：重新发明组织。**  
> **使命：让组织自我进化。**

```text
人的目的 + 机器行动权 + 现实反馈 → 自我进化组织
```

1. **人的主权（Human Sovereignty）**（[`GO_OS_CONSTITUTION_v0.2.2.md`](docs/GO_OS_CONSTITUTION_v0.2.2.md)）：人最终对目的、价值判断、资源承诺、宪法边界与不可逆后果负责；智能本身不自动带来主权。
2. **机器的行动权（Machine Agency）**：在明确、有边界、可撤销、可审计的 `AuthorityGrant` 内，Agent 可以规划、执行、验证、学习并提出改进，绝不能静默扩权。
3. **现实拥有最终仲裁权（Reality as Final Arbiter）**：层级、资历、话术与模型置信度都不能决定真假——**来自现实的 Evidence 决定**。

### 认知可迁移性与组织智能的 Git
> **组织智能应该属于组织，而不是属于某个 AI 供应商或聊天记录。**

| Git（代码版本控制） | GO 认知仓库（组织智能版本控制） |
| --- | --- |
| Source Repository | 认知仓库与认知账本（Cognition Ledger） |
| Commit / Diff | Cognitive Commit / Diff（什么理解变了、为什么变、依据哪份证据） |
| Branch / Merge | 竞争假设分支 / 基于实证的认知收敛 |

**为什么叫“哥德尔组织（GO）”？** 取意于 [Kurt Gödel（库尔特·哥德尔）](https://en.wikipedia.org/wiki/Kurt_G%C3%B6del) 的不完备思想隐喻：任何固定不变的层级或规则集，都不可能穷尽未来的全部现实异常。**GO = Go. Test. Learn. Evolve（出发 · 验证 · 学习 · 进化）。**

**GO OS 不是什么：** 不是套壳 Prompt 或多 Agent 闲聊框架；不是项目管理 SaaS；不是对人类责任的替代。

---

## 仓库导航与 `v0.5` 权威文档

| 路径 / 文档 | 用途 |
| --- | --- |
| [`packages/go_os_guard/`](packages/go_os_guard/README.md) | **零依赖可执行 Python 验证与 Gen-18 Harness 工具包**（`v0.8.0` — AST CI 门禁、预登记锁与 A3 基线闸门、自主拆脚手架、防辛普森归因、Gen-18 自进化原语、4 层防作弊物理评测、认知账本、受控文件防泄露扫描） |
| [`docs/CASE_STUDY_SELF_EVOLVING_HARNESS_GEN18_2026-12-22.zh-CN.md`](docs/CASE_STUDY_SELF_EVOLVING_HARNESS_GEN18_2026-12-22.zh-CN.md) | **Gen-18 自进化 Harness 实战案例（中文 / [EN](docs/CASE_STUDY_SELF_EVOLVING_HARNESS_GEN18_2026-12-22.md)）**——18 代演化、17 次诚实拒签、`+10.0 pp pass^3`（`p = 0.03125`，密封集 0 回退） |
| [`docs/CASE_STUDY_24H_COGNITION_TO_ACTION_2026-12-16.zh-CN.md`](docs/CASE_STUDY_24H_COGNITION_TO_ACTION_2026-12-16.zh-CN.md) | **24 小时生产实战案例（中文 / [EN](docs/CASE_STUDY_24H_COGNITION_TO_ACTION_2026-12-16.md)）**——一条人类认知火花如何触发 `-3,164` 行重构与 1 秒抓出静默兜底 Bug |
| [`schemas/`](schemas/README.md) · [`v0.5 Manifest`](schemas/v0.5/manifest.json) | 8 个冻结核心 Runtime Objects 的 JSON Schema（`Mission`、`AuthorityGrant`、`Evidence`、`CognitiveEvent`、`DeliberationSession`、`LearningRecord`、`EvolutionProposal`、`CognitiveVersion`） |
| `skills/`（`go-os-core` + 8 个专业 Skills） | 可直接接入编码 Agent 的组织设计、授权边界与现实反馈闭环 Skills |
| [`docs/INDEX.md`](docs/INDEX.md) | `v0.5.0` **奠基版本**权威文档总入口 *（“奠基版本”为软件基线阶段名，不表示注册任何基金会或法律实体）* |
| [`docs/QUICK_START.md`](docs/QUICK_START.md) · [`docs/ARCHITECTURE_OVERVIEW.md`](docs/ARCHITECTURE_OVERVIEW.md) | 有边界 GO OS 闭环快速开始与完整架构分层参考 |
| [`docs/EVALUATION_AND_RED_TEAM_v0.5.0.md`](docs/EVALUATION_AND_RED_TEAM_v0.5.0.md) | 评测复现、反例提交与对抗红队指南 |
| [`docs/RELEASE_NOTES_v0.5.0.md`](docs/RELEASE_NOTES_v0.5.0.md) · [`docs/MIGRATION_AND_DEPRECATION_v0.5.0.md`](docs/MIGRATION_AND_DEPRECATION_v0.5.0.md) · [`docs/WHITEPAPER.md`](docs/WHITEPAPER.md) | `v0.5.0` 发布边界与不作声明项、迁移说明及白皮书编辑结构 |

### 路线图 *（除 `v0.5.0` 基线与 `go-os-guard` 外均为方向性规划，不构成承诺）*
- **`v0.5.0`** — 奠基版本（宪法模型、8 核心 Schema、9 个 Skills、GO Society 参考应用）*（已发布）*
- **`v0.6`** — 零依赖 `go-os-guard` 工程验证与持续认知工具包（`GO-AST`、`GO-EVAL-SPEC`、`physical_oracle`、认知账本）*（当前交付）*
- **`v0.8`** — 独立多 Agent 隔离合并队列（`jj` + `--network=none` 容器沙盒 + 自动二分毒丸隔离）与多组织 Runtime
- **`v1.0`** — 生产级自我进化组织 Runtime

---

## 参与贡献

最有价值的贡献未必是更多代码，而可能是一条击穿假绿的证伪测试、一个真实生产反例，或一条被蒸馏进 CI 的人类否决经验。详见 [`CONTRIBUTING.md`](CONTRIBUTING.md) 与 [`docs/EVALUATION_AND_RED_TEAM_v0.5.0.md`](docs/EVALUATION_AND_RED_TEAM_v0.5.0.md)。

## 作者与协作者

- **Angelo Yu**  
  **[PIX Moving](https://www.pixmoving.com)**（`www.pixmoving.com`）创始人兼 CEO · GO OS 发起人与维护者 · `angelo@pixmoving.com`
- **架构与本体协作者（AI）**  
  AI Collaborator — 奠基期组织理论、宪法本体、Skill 体系协同设计与 `v0.5` 规范协作
- **验证与护栏协作者（AI）**  
  AI Collaborator — 工程验证护栏（`go-os-guard`）、持续认知（CC）与认知体架构设计、防作弊评测与 CI 硬门禁建设

关于人类最终责任与 AI 协作者署名原则，见 [`AUTHORS.md`](AUTHORS.md)。

## 许可证

软件与机器可执行支持文件采用 **Apache License 2.0**（[`LICENSE`](LICENSE)）；文档与 Skill 文本采用 **CC BY 4.0**（[`LICENSE-CONTENT.md`](LICENSE-CONTENT.md)）。

---

**Reinvent Organizations · 重新发明组织**  
**GO — Enable organizations to evolve themselves.** · 由 **[PIX Moving](https://www.pixmoving.com)** 发起
