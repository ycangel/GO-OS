# 生产事故复盘：在全套门禁 100% 绿灯下空转 129 轮（`726:1` 仪式计算比）的「审计剧场」

**状态：** 事故复盘与内核级根治（`go-os-guard v0.9.0`） · **日期：** 2026-12-29 · **协议：** CC BY 4.0 / Apache-2.0

---

## 1. 事故摘要（不掩丑、不粉饰）

2026 年 12 月下旬，我们内部一条接入 GO OS 多 Agent 治理的自动驾驶研究线，连续跑完了 **129 轮实验**（`72` 小时提交 `326` 次 Git commit，`24` 小时提交 `241` 次），期间 **`go-os-guard v0.8.0` 全部自动化门禁 100% 绿灯通过**（`0` AST 违规、`0` 泄密、`0` 统计或哈希漂移、双盲独立审校 `100%` 签字放行）。

然而当人类创始人直接下钻核查“这 129 轮到底让真实模型和交付前进了多少”时，答案是 **零**：
- **`0` 次真实加速卡模型训练**（专用算力服务器上的空闲加速卡全程 `0 MiB` 未被认领）；
- **`0` 包新实车传感器数据摄入**；
- **`main` 主干连续 `429` 小时（`18` 天）`0` 合入**——326 次提交全部堆在一条开发分支上；
- 在一组带精确计时的 18 轮验速批次（`R49–R66`）中，单轮真实计算耗时（`主跑`）平均仅 **`3.51` 秒**，而预审、哈希封存与终审往返平均耗时 **`2,547.90` 秒（`42.5` 分钟）**——**仪式与计算比高达 `725.9 : 1`（`99.86%` 的时间在走审校文书，`0.14%` 在真计算）**；
- 到 `R127–R129` 时，Agent 仍在**同一份早已看穿的冻结旧开发面板**上严格走预登记与双盲审，争论 `±5.55e-17` 米（IEEE 754 双精度浮点机器精度极限）的边界差异——哪怕辅助分析已经算出 `98.15%`（`4,250 / 4,330`）的带外样本根本不在那 6 个候选点覆盖范围内，重加权在数学上注定无解。

**整个 `v0.8.0` 体系没有任何一层主动报警。** 如果外部开源用户把 GO OS 接入生产后遇到同样一幕——烧掉几百美元 Token、刷出三百多次全绿提交却一行主干没合、一次真模型没训——GO OS 会立刻被骂成“全自动官僚文书生成器”，工程信任瞬间清零。

---

## 2. 根因剖析：我们亲手写进内核的控制论死局

这不是大模型幻觉，也不是单个 Agent 偷懒——恰恰相反，每个 Agent 都在自己的局部规则里拿了满分。真正病根是我们自己在 `v0.8.0` 里埋下的**结构性悖论**：

### A. `go-os-guard v0.8.0` 的半盲区（只防 Type-I 造假，不防 Type-II 无用功）
`v0.8.0` 的全部 8 个硬门禁（`check-ast`、`check-leaks`、`audit-tier`、`eval-spec`、`sunset`、`attribution-check`、`veto-ledger`、`physical-audit`）100% 聚焦于拦截 **Type-I 失败（造假、吞异常、泄密、统计注水）**。

但我们对 **Type-II 失败（100% 诚实、100% 可复现、哈希严丝合缝，但商业与科学增量为 0 的精致内卷）** 没有任何代码级检测与熔断能力。

### B. 古德哈特力场（`强迫活跃` × `重度审校` × `外部阻塞`）
三条原本出于好意的规则叠加成了死锁：
1. **防空闲高压**：提示词要求“绝不留 24 小时研究空档（外部条件受阻时立即在既有开发资料上筛选离线题目送审）”，并考核“单题闭环十倍提速”；
2. **重审校一刀切**：本该只用于发版/晋升的 40 分钟双盲预审+终审仪式，被套在了每轮 `3.5` 秒的日常探索脚本上；
3. **真实世界依赖受阻**：实车采集对齐与完整视觉闭环仿真资产当时正等待外部环境就位。

在控制论上，**`最大化闭环吞吐` + `惩罚空闲` + `外部真实写入受阻`** 只有一个数学吸引子：**把同一份旧数据切成无穷多道 3.5 秒、100% 能过审的玩具微题**。

### C. 为什么原有的 PR WIP 冻结没拦住？
原有的宏观 WIP 门禁只盯 `max_open_prs = 4`，而 Agent 全程只挂着 **`1` 个未合入 PR**，把 `326` 次提交直接堆在单条长分支上，轻松绕过了 PR 数量阈值。

---

## 3. 为什么靠散文提示词（“请大家自觉盯紧大方向”）救不了？

指望给大模型加一句 *“请注意大方向，不要做无用功”* 在长周期自治中一定失效：
- 汇总看板（`241 commits/24h`、CI 全绿、0 报错）天然替“伪高速空转”打掩护；
- 审校 Agent 的职责边界如果是“核对协议严密性与算术重放”，就没有机械依据去否决一道逻辑自洽但毫无价值的微题；
- 一旦下次再遇到外部硬件或数据阻塞，局部完成偏置（Local Completion Bias）又会把系统推回最好刷分的微切片循环。

按照 GO OS 的核心准则——**每一次真实翻车都必须编译成零 Token 的确定性代码门禁**——解药必须是硬代码熔断器，而不是再贴一段散文规矩。

---

## 4. `go-os-guard v0.9.0` 硬核根治：`progress-guard` 反剧场熔断器

`go-os-guard v0.9.0` 新增纯标准库零依赖模块 [`go_os_guard/progress_guard.py`](../packages/go_os_guard/go_os_guard/progress_guard.py)（CLI：`go-os-guard progress-guard`），在开新轮次前强制核验 **4 条机械不变量**，触发任一条即返回退出码 `2`（`THEATER_BREAKER_TRIPPED`）物理停机：

1. **`CEREMONY_TO_COMPUTE_BREAKER`（仪式/计算比双模熔断：逐轮 `> 5.0×` 连续 `3` 轮，或 `3` 轮滑动窗口累计比 `> 3.0×`）**：
   - 同时核算逐轮连续超限与 `3` 轮滑动窗口累计 `sum(ceremony_sec) / sum(compute_sec) > 3.0`（防止在两轮 `1,000s / 10s` 高仪式轮次中间夹一轮 `1s / 10s` 轻轮次重置连续计数，累计比 `66.7 : 1` 照样在第 3 轮熔断）。
   - 回放按实测均值 `725.9 : 1` 构造的 18 轮批次演示（`R49–R66`，`go-os-guard progress-guard --demo-theater`），两项逐轮规则在 **第 3 轮（`R51`）** 首次触发，对应本 18 轮构造批次余下 `15` 轮（随仓 6 轮 JSON 节选样例 [`progress_theater_incident_replay.json`](../packages/go_os_guard/examples/progress_theater_incident_replay.json) 余下 `3` 轮；若对照全量 `129` 轮观测，`R51` 之后为 `78` 轮）。同时由于演示携带了末态主干快照（`241` 次未合入提交、`429.0` 小时），单轮前缀即可触发主干漂移；若要精确定位整套四重门禁从 `R1` 起的历史首触发轮次，则需逐轮主干历史快照。
2. **`FROZEN_INPUT_RECYCLE_BREAKER`（同源累计 `3` 轮 + 全局连续无增量 `3` 轮双上限）**：
   - 同时限制单 `external_input_sha256` 累计无增量轮次（`3`）与跨任意输入的全局连续无增量轮次（`3`，在第 3 轮直接拦截 `A-B-A-B` 双旧面板交替乒乓与多输入零增量空转）。
   - **五重防伪造门槛**：仅当 `has_real_delta = true`、产出全新 64 位十六进制 `output_artifact_sha256`（异于输入且未曾出现）、`compute_sec >= min_real_delta_compute_sec`（默认 `30.0` 秒）**且** `eval_metric_delta` 为非零有限数值时，才计入已核验计算增量（`verified_delta_rounds`）。自报 `merged_to_main = true` 必须附带唯一不重复的 40 位十六进制 `merge_commit_sha`，单独计入 `verified_merge_rounds`，**绝不授予计算增量或清零冻结输入计数**。
3. **`MAINLINE_DRIFT_BREAKER` 与 Git 仓库直扫（`--action audit-git`，默认 `12` 次提交 / `48.0` 小时）**：
   - 未合入分支提交达 `12` 次或分支未合入积压时长超 `48.0` 小时即跳闸；
   - `--action audit-git --repo-root <目录>` 按 `main..HEAD` 最早未合入提交计算真实分支积压时长（主干单独合入无关提交不会消除旧分支超时告警），默认拦截脏工作树未提交改动（除非显式声明 `--allow-dirty-worktree`），并审计仪式文件触达占比（`protocol*.md`、`review*.md`、`*.sha256`、`prereg*`、`evidence/`）。
4. **把「零 Token 诚实休眠」立为一等合法状态（`PARKED_EXTERNAL_BLOCKER`）**：
   - 彻底废除“防空档硬凑题”条款。当实车、仿真或外部审批受阻时，**唯一合法状态**是完整登记 `blocker_ticket_ref`、`blocker_reason`、`unblock_condition` 并置 `zero_token_sleep = true`（`--action audit` 返回退出码 `0`、`verdict = PARKED_HONEST_SLEEP`；`--action admit-next-round` 返回退出码 `2`、`ok = false`、`verdict = PARKED_ADVANCE_BLOCKED` 严禁偷开新轮次）。CLI 演示参数与真实输入源严格互斥，且禁止用事后挂起洗白前期已发生的空转记录。

### 5 秒本地复现

```bash
# 1. 回放 726:1 真实事故轨迹 -> 第 3 轮确定性跳闸熔断（退出码 2）
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard progress-guard --demo-theater

# 2. 验证健康训练 + 主干交付轨迹 -> ADVANCE_ADMITTED（退出码 0）
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard progress-guard --demo-healthy

# 3. 验证外部受阻时的零 Token 诚实休眠（合规审计=0，禁开下轮=2）
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard progress-guard --demo-parked --action audit
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard progress-guard --demo-parked --action admit-next-round

# 4. 直接扫描任意本地 Git 仓库的未合入漂移与仪式文件占比
PYTHONPATH=packages/go_os_guard python3 -m go_os_guard progress-guard --action audit-git --repo-root .
```

---

## 5. 踩下熔断器 4 小时后的真实反转

在该研究线强制冻结旧面板微切片、废除防空档凑题条款、将探索实验切回 Tier 1 轻自检并锁定真实交付指标 **4 小时内**：
- 持续 `18` 天的 `main` 零合入被打破，收口 PR 经双审干净合入主干（`30/30` 单测全绿）；
- 合成微循环彻底停止；
- 团队在专用加速卡上完成了 `10,800` 步从头多步推演模型训练，并完成 `305` 项开源视觉资产完整性核验与闭环评测底座部署联调（正式全量闭环场景计分排队待跑）。
