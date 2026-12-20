# GO OS — 面向自进化组织的工程验证与持续认知操作系统

[![CI](https://github.com/ycangel/GO-OS/actions/workflows/ci.yml/badge.svg)](https://github.com/ycangel/GO-OS/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Python 3.10+ · 零依赖](https://img.shields.io/badge/go--os--guard-Python_3.10%2B_%C2%B7_0_deps-brightgreen.svg)](packages/go_os_guard/README.md)
[![由 PIX Moving 发起](https://img.shields.io/badge/Originated_by-PIX_Moving_(pixmoving.com)-111827.svg)](https://www.pixmoving.com)

> **Human Sovereignty × Machine Agency × Reality as Final Arbiter**  
> **人的主权 × 机器的行动权 × 现实拥有最终仲裁权**  
> **CI（持续集成）→ CD（持续交付）→ CC（持续认知 · Continuous Cognition）**  
> **由 [PIX Moving](https://www.pixmoving.com) 发起并在内部工程实践中使用** · **规范基线：** `v0.5.0`（**奠基版本**） · **可执行验证工具包：** [`packages/go_os_guard`](packages/go_os_guard/README.md)（`v0.6.0b1 · Beta`）

[English](README.md) · [60 秒可复现演示](#60-秒可复现演示真抓-bug--拦住统计注水) · [工程架构](#架构持续认知工程栈) · [认知体（CC）](#从-cicd-到-cc持续认知与认知体) · [真实实证](#真实工程实证含诚实淘汰与自我修正) · [源于 PIX Moving](#源于-pix-moving-的真实工程实战) · [文档与规范](#仓库导航与-v05-权威文档)

**GO OS（Godel Organization Operating System / 哥德尔组织操作系统）** 是一套面向 AI 原生工程团队的开放 **工程验证护栏、防作弊评测工具链与组织操作系统**。

市面大多数多 Agent 框架只解决“怎么让模型聊天与编排”；GO OS 聚焦真正决定自主 Agent 是持续复利还是悄悄腐化代码库的那一半硬工程：**0-Token 确定性 CI 门禁、反 Goodhart 统计与 4 层防作弊物理评测，以及把真实失败与人类否决沉淀为可复用 CI 护栏的可迁移「认知体（Cognitive Twin）」**。

---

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
```

**本机安装 CLI（兼容 Ubuntu 24.04 / Debian 12 / macOS 的 `PEP 668` 规范）：**

```bash
pipx install ./packages/go_os_guard
# 或使用虚拟环境：python3 -m venv .venv && .venv/bin/pip install -e packages/go_os_guard
```

---

## 架构：持续认知工程栈

GO OS 不把大模型塞进旧层级，而是将 **执行现场**、**确定性验证反射**、**认知体与账本** 以及 **宪法级组织内核** 拆分为四层可审计、可替换的工程栈：

```mermaid
flowchart TB
    subgraph L1["1. 执行与现实界面（可随时替换）"]
        H["人（定义目的、授权边界与关键架构否决）"]
        A["异构 Agent 群（编码、机器人、仿真、运营、科研）"]
        R["物理世界与生产系统（代码仓、CI、真机硬件、遥测）"]
    end

    subgraph L2["2. 确定性反射与验真层（packages/go_os_guard）"]
        AST["GO-AST-000..010（0-Token 静态 CI 安检）"]
        STAT["GO-EVAL-SPEC v1.0（McNemar p ≤ 0.05、Bootstrap CI、Pareto 成本）"]
        PHYS["physical_oracle.py（4 层防作弊与严格 N0 负对照）"]
        EXEC["exec_verifier.py（零 .git 沙盒探针 · 实验性）"]
    end

    subgraph L3["3. 认知体与认知账本层（持续认知 · CC）"]
        SPARK["认知火花 Cognitive Spark（人类否决台账 veto_ledger.py）"]
        ORE["认知矿石 → 认知结晶（全球开源缺陷挖掘与验证提纯）"]
        LEDGER["认知账本 Cognition Ledger（零隐私只追加记忆与 48h 对账）"]
        LENS["认知透镜 Cognitive Lens（跨项目复用的审视视角）"]
    end

    subgraph L4["4. Headless 宪法级组织内核（v0.5.0 可迁移 Schema 与 Runtime）"]
        CORE["Mission · AuthorityGrant · Evidence · CognitiveEvent · DeliberationSession · LearningRecord · EvolutionProposal · CognitiveVersion"]
    end

    H --> L4
    A --> L2
    R --> L2
    H --> SPARK
    R --> ORE
    SPARK --> LEDGER
    ORE --> LEDGER
    LEDGER --> LENS
    LENS --> L2
    L2 -->|"经核验的证据与硬门禁"| L4
    L4 -->|"有边界授权与升级后的能力"| A
```

### 持续认知（CC）如何跑通真实闭环

每一条人类否决、真实故障或开源经验，都必须先过 **沙盒复现与防作弊统计闸门** 才能固化进生产下限；无效或退步的进化会被诚实淘汰，杜绝规则越积越臃肿：

```mermaid
flowchart LR
    S["人类高手否决（认知火花）"] --> L["认知账本（零隐私 JSONL）"]
    O["全球开源挖掘（认知矿石）"] --> L
    L --> V["沙盒复现与防作弊统计闸门（N0 ∈ 0.97..1.03, McNemar p ≤ 0.05）"]
    V -->|"不显著 / 误报高 / 退步"| REJ["诚实淘汰与剪枝（拒绝规则膨胀）"]
    V -->|"未见留出集统计学证实有效"| D["沉淀注入认知体（Cognitive Twin）"]
    D --> C1["认知结晶（可迁移工程先验）"]
    D --> C2["认知透镜（软直觉审视视角）"]
    D --> C3["认知反射（0-Token CI 硬门禁）"]
    C3 -->|"每次 PR 自动拦截同类回归"| L
```

---

## 从 CI/CD 到 CC：持续认知与认知体

软件工程靠 **CI（持续集成）** 与 **CD（持续交付）** 解决了代码规模化；AI 原生工程补上第三条闭环——**CC（持续认知 · Continuous Cognition）**，把真实故障和人类架构否决沉淀为可迁移、零隐私的仓库资产（组织的 **认知体 · Cognitive Twin**）：

1. **捕获真实判断**：用 `veto_ledger.py` 结构化记录工程师否决“测试全绿但设计埋坑”PR 的原因，并结合开源仓库的真实缺陷样本。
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
| **微调审阅 LoRA vs. 裸基座模型** *(诚实淘汰)* | 微调 LoRA 误报率高达 **62.2%**，在 `0.5× / 1× / 3×` 成本权重下全面败给裸基座 | `eval_spec.py`（强制正对照、双极闸门、McNemar `p <= 0.05` 与 Pareto 成本核算） |
| **可执行沙箱裁判：完整仓库快照 vs. 截断 Diff** *(诚实边界)* | 在完整零 `.git` 仓库快照上将清洁误报率从 **33.3% → 0.0%**，**但在无完整源码/测试的截断 Diff 片段上召回率接近 0（`0/14–1/14`）** | `exec_verifier.py` 明确标为 **实验性** 并强制配套 `export_zero_git_snapshot` |
| **多实例对抗 PR 互审** | 合并前实锤拦截 `NaN`/`bool` 穿透、`AF_UNIX` 逃逸、`git archive` 选项注入与嵌套子包漏测 | 全部固化为 `go-os-guard` 源码与 `-W error` 回归测试 |
| **24 小时“认知到行动”生产实录** *（[完整案例](docs/CASE_STUDY_24H_COGNITION_TO_ACTION_2026-12-16.zh-CN.md)）* | 一条 `09:57` 入账的人类 **认知火花**，4.5 小时后被独立验收 Agent 激活，拉停补丁惯性、净瘦老单体 **-3,164 行**，黑匣子上线 90 分钟后 **1 秒定位**静默兜底幽灵 Bug | `veto_ledger.py` + `GO-AST` 门禁与零盲区兜底遥测 |

### 诚实成熟度矩阵（哪些开箱即用，哪些处于实验/基线阶段）

| 模块范围 | 当前成熟度 | 开箱可执行说明 |
| --- | --- | --- |
| **`go-os-guard` 核心（`ast_guard`、`eval_spec`、`physical_oracle`、`veto_ledger`、`public_leak_guard`）** | **Beta（`0.6.0b1`，可立即使用）** | 纯 Python 标准库 CLI（`check-ast`、`eval-spec`、`physical-audit`、`veto-ledger`、`check-leaks`），零依赖、全量 CI 绿 |
| **`go-os-guard` `exec_verifier.py`** | **实验性** | 两级级联 + 零 `.git` 隔离沙盒探针（必须输入完整可运行仓库快照；勿用于截断 diff） |
| **宪法模型、`v0.5.0` Schema、9 个 Skills 与 GO Society Web（`/web`）** | **奠基版本基线（`v0.5.0`）** | 8 个冻结 JSON Schema、1 入口 + 8 专业 Skills、参考 Web 应用（不声称全自动组织治理已生产完备） |

---

## 核心思想：为什么自进化组织需要 GO OS

> **愿景：重新发明组织。**  
> **使命：让组织自我进化。**

大多数企业 AI 止步于 `旧组织 + AI 工具`。GO OS 从另一条公式出发：

```text
人的目的 + 机器行动权 + 现实反馈 → 自我进化组织
```

### 三条宪法原则（[`GO_OS_CONSTITUTION_v0.2.2.md`](docs/GO_OS_CONSTITUTION_v0.2.2.md)）
1. **人的主权（Human Sovereignty）**：人最终对目的、价值判断、资源承诺、宪法边界与不可逆后果负责；智能本身不自动带来主权。
2. **机器的行动权（Machine Agency）**：在明确、有边界、可撤销、可审计的 `AuthorityGrant` 内，Agent 可以规划、执行、验证、学习并提出改进，绝不能静默扩权。
3. **现实拥有最终仲裁权（Reality as Final Arbiter）**：层级、资历、话术与模型置信度都不能决定真假——**来自现实的 Evidence 决定**。

### 认知可迁移性与组织智能的 Git
> **组织智能应该属于组织，而不是属于某个 AI 供应商或聊天记录。**

界面与前沿模型每季度都在更替。通过把信念、证据、架构否决与学习历史结构化存进 **Cognitive Repository（认知仓库）**，组织保存的不仅是 **知道什么**，更是 **如何学会的**：

| Git（代码版本控制） | GO 认知仓库（组织智能版本控制） |
| --- | --- |
| Source Repository | 认知仓库与认知账本（Cognition Ledger） |
| Commit / Diff | Cognitive Commit / Diff（什么理解变了、为什么变、依据哪份证据） |
| Branch / Merge | 竞争假设分支 / 基于实证的认知收敛 |

### 为什么叫“哥德尔组织（GO）”？
取意于 [Kurt Gödel（库尔特·哥德尔）](https://en.wikipedia.org/wiki/Kurt_G%C3%B6del) 的不完备思想隐喻：任何固定不变的层级、流程或规则集，都不可能穷尽未来的全部现实异常。有生命力的组织必须持续观测矛盾、用现实证伪假设，并在安全边界内改写自身护栏。**GO = Go. Test. Learn. Evolve（出发 · 验证 · 学习 · 进化）。**

### GO OS 不是什么
- **不是**套壳 Prompt 或多 Agent 闲聊编排框架；
- **不是**项目管理 SaaS 或数字化组织架构图；
- **不是**对人类责任的替代，也不主张让 AI 自主统治企业。

---

## 源于 [PIX Moving](https://www.pixmoving.com) 的真实工程实战

GO OS 不是书斋里的概念框架，而是诞生并持续淬炼于 **[PIX Moving（www.pixmoving.com）](https://www.pixmoving.com)** 的一线工程实践——一家聚焦 AI 原生移动空间、自动驾驶机器人、数字制造与具身智能的科技公司。

在跨软件系统、机器人仿真、真机集成与全球运营的真实多 Agent 协同中，我们直面了静默吞异常、基准注水、Agent 假绿签收与跨会话失忆等一线顽疾，并将验证过的解法沉淀为今天开源的 `go-os-guard` 与 GO OS 架构。我们以 **Apache-2.0 / CC BY 4.0** 协议开放，欢迎全球工程团队直接拿去跑、挑刺证伪，共同建设面向自进化组织的开放验证工具与工程实践。

- **发起与工业级实践方：** **[PIX Moving — www.pixmoving.com](https://www.pixmoving.com)**
- **公开参考应用（GO Society Alpha）：** [`https://go.pixmoving.net`](https://go.pixmoving.net) · [`/web`](web)（[Web README](web/README.md)）
- **部署现状与治理边界透明披露：** [`docs/DEPLOYMENT_STATUS.md`](docs/DEPLOYMENT_STATUS.md) · [`docs/ECOSYSTEM_AND_GOVERNANCE_BOUNDARY.md`](docs/ECOSYSTEM_AND_GOVERNANCE_BOUNDARY.md) · [`docs/GO_SOCIETY_OPERATING_CHARTER_v0.1.md`](docs/GO_SOCIETY_OPERATING_CHARTER_v0.1.md)

---

## 仓库导航与 `v0.5` 权威文档

| 路径 / 文档 | 用途 |
| --- | --- |
| [`packages/go_os_guard/`](packages/go_os_guard/README.md) | **零依赖可执行 Python 验证工具包**（AST CI 门禁、反作弊统计与物理评测、认知账本、防泄露扫描） |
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
- **`v0.8`** — 独立多 Agent 隔离合并队列（`jj` + 无网容器沙盒）、4 驱动基础设施契约与多组织 Runtime
- **`v1.0`** — 生产级自我进化组织 Runtime

> **一个组织不仅应该改进自己做什么，还应该改进自己如何实现改进。**

---

## 参与贡献

最有价值的贡献未必是更多代码，而可能是一条击穿假绿的证伪测试、一个真实生产反例，或一条被蒸馏进 CI 的人类否决经验。详见 [`CONTRIBUTING.md`](CONTRIBUTING.md) 与 [`docs/EVALUATION_AND_RED_TEAM_v0.5.0.md`](docs/EVALUATION_AND_RED_TEAM_v0.5.0.md)。

---

## 作者与协作者

- **Angelo Yu**  
  **[PIX Moving](https://www.pixmoving.com)**（`www.pixmoving.com`）创始人兼 CEO · GO OS 发起人与维护者 · `angelo@pixmoving.com`
- **灌木丛（Guanmucong · GPT）**  
  AI Collaborator — 奠基期组织理论、宪法本体、Skill 体系协同设计与 `v0.5` 规范协作
- **反重力（Antigravity · Gemini）**  
  AI Collaborator — 工程验证护栏（`go-os-guard`）、持续认知（CC）与认知体架构设计、防作弊评测与 CI 硬门禁建设

关于人类最终责任与 AI 协作者署名原则，见 [`AUTHORS.md`](AUTHORS.md)。

---

## 许可证

软件与机器可执行支持文件采用 **Apache License 2.0**（[`LICENSE`](LICENSE)）；文档与 Skill 文本采用 **CC BY 4.0**（[`LICENSE-CONTENT.md`](LICENSE-CONTENT.md)）。

---

**Reinvent Organizations · 重新发明组织**  
**GO — Enable organizations to evolve themselves.** · 由 **[PIX Moving](https://www.pixmoving.com)** 发起
