---
name: idea-stage4-review-handoff
description: Stage 4 of ResearchFlow Ideation. Launches a history-isolated Critical Reviewer subagent for minimum-novel-core peeling, L2 theorem/appendix scoop checks, elementary dominance tests, and coupled state-machine numerical simulations, then exports a Pilot-First (Gate 0 + Main Table) 04_handoff.md.
---

# Stage 4 — 独立反证审查与先导优先交接导出 (`idea-stage4-review-handoff`)

参与多轮讨论的主 Agent 不可避免带有确认偏误（Confirmation Bias）与“补丁叠床架屋”倾向。在正式投入算力进入“实验设计”阶段前，本技能通过**历史隔离的 `Critical Reviewer Subagent`** 执行严苛的**最小创新核剥离、源码级查重、初等占优检验与跨模块级联数值反证**，通过后导出包含 **`Gate 0` 最小生死先导实验** 与 **文献共识主实验** 的 `04_handoff.md`。

> **核心原则**：不做虚头巴脑的“7.2/10 算命打分”，也不堆砌多个审稿 Agent 制造官僚噪音；只做能揪出真实硬伤的**减法剥离、原文附录核对与受控时间预算内的向量化级联验算**。

---

## 零、Step 0：耦合仿真小实验前置确认与算力策略持久化（⏸️ 仅首次询问，后续返修自动复用）

Stage 4 审查中的代码验算严格区分为两档：
1. **零开销纯代数 / 极小闭式恒等式快检（`<= 10 秒`）**：仅验证矩阵恒等式、边界非 `NaN` 或极小组合真值表，无模型权重、无训练循环、无大规模蒙特卡洛——允许直接运行。
2. **跨模块耦合状态机数值仿真 / 玩具压力实验（预计 `> 15 秒`）**：涉及多步状态演化、合成数据采样或小型网络优化，若不加约束在宿主 CPU 上硬跑上千行纯 Python 慢循环，极易卡死宿主 30–60 分钟！

因此，在首次派发 `Critical Reviewer Subagent` 之前，主 Agent 必须先检查 `workspaces/<project>/.compute_policy.json` 是否存在：
- **若尚未存在（本课题首次进入 Stage 4）**：**必须先暂停（`⏸️`）向用户做一次性确认**，简明告知：
  1. **实验用途与规模**：本次 Stage 4 拟对候选方案的哪些耦合环节（如门控漂移、竞争分支、统计校准）做合成数值压力验证，向量化后预计耗时（严格控制在 **`1–3 分钟`** 内）；
  2. **是否开启及运行位置（请用户四选一）**：
     - `skip_heavy_sim`：不跑 `> 15 秒` 的数值模拟（Stage 4 仅做 `<= 10 秒` 纯公式/代数边界快检，经验行为统一留到 Stage 5 `Gate 0` 真机验证）；
     - `local_cpu`：允许在本机 CPU 运行轻量向量化仿真（硬超时 `<= 180 秒`）；
     - `local_gpu`：允许在本机 GPU 运行轻量向量化仿真（硬超时 `<= 180 秒`）；
     - `remote_gpu`：连接远程 GPU 机器运行（通过 `scripts/remote_gpu.py init/exec/wait` 执行，后续 Stage 5 可直接沿用该连接）。
  3. 用户拍板后，立即将策略写入 `workspaces/<project>/.compute_policy.json`：
     ```json
     {
       "stage4_sim_mode": "local_cpu",
       "max_sim_seconds": 180,
       "approved_at": "2026-12-02T00:00:00Z",
       "notes": "User-approved Stage 4 coupled simulation target; reused automatically across Stage 4 revision loops."
     }
     ```
- **若 `.compute_policy.json` 已存在（例如退回 Stage 3 修改 Idea 后第 2 次进入 Stage 4 复审）**：**直接读取并沿用已批准的运行策略与设备，绝对不要在循环返修中反复弹窗打扰用户！**

---

## 一、Step 1：启动 `Critical Reviewer Subagent`（首轮全量盲审 vs. 次轮靶向增量与级联复审，最多 2 轮封顶）

派生一个**全新的 Subagent**（如 Antigravity 的 `invoke_subagent(TypeName="self")` 或 Claude Code 的 `Task`），严格按当前所处轮次传入对应上下文并执行审查：

### 轮次协议（彻底根除“每轮从零重搜全网 + 重读 20 篇旧文”的无谓空转，同时守住耦合严谨性）

1. **第 1 轮（Round 1 — 零历史全量五刀盲审，输出 `search_logs/critical_review.md`）**
   - **只允许传入**：① `01_scope.md`（含时间截断约束 `--before-date`）与 `.compute_policy.json`；② `03_idea_discussion.md` 中“当前研究问题”、“已验证事实”、“当前工作假设”与“当前候选 Idea”四段（严禁传入主对话妥协话术）；③ `02_paper_map.md` 及 `papers/<slug>/` 索引与源码路径。
   - **执行要求**：完整执行下方全部五把手术刀核查。

2. **第 2 轮（Round 2 — 靶向增量查重 + 全链路耦合回归复审，输出 `search_logs/critical_review_r2.md`）**
   - 当第 1 轮返回 `NEEDS_SIMPLIFICATION` 或 `NEEDS_EVIDENCE`、主 Agent 协助修正方案后启动复审时，**传入材料改为**：
     ① 首轮报告 `search_logs/critical_review.md`；
     ② 主 Agent 整理的 **《本轮变更与删减对照表（Delta Summary）》**（明确写清：砍掉了哪个模块、改写了哪条公式、哪些背景与基线定义完全未变）；
     ③ 更新后的 `03_idea_discussion.md`、`.compute_policy.json` 及本轮实际涉及的 `1–3` 篇核心对照论文路径。
   - **明确禁止的无谓返工**：首轮已经核实无误的领域背景、未变动的竞争论文 `notes.md / source/` 以及未变动方向的宽泛网页检索**直接继承首轮结论，严禁重新刷十几轮全网搜索或把 `papers/` 下十几二十篇旧论文从头重读一遍！**
   - **第 2 轮强制聚焦的三项硬核查**：
     - **核查 A — 反打补丁瘦身核查（Anti-Patchwork Check）**：重点检查首轮暴露的漏洞究竟是通过**砍掉冗余组件 / 升级单一统一目标函数**干净解决的，还是靠外挂新门控、新超参补丁强行糊住的？凡属“叠补丁应付审稿”，一律严词打回！
     - **核查 B — 增量算子靶向查重（Delta Scoop Check Only）**：若本轮修改属于**纯减法瘦身或已有公式内部闭合化简（未引入任何新外部算子）**，则文献查重 **0 次额外搜索**直接通过；仅当本轮**新增或替换了具体数学算子/正则项**时，才针对该新算子单独执行去包装检索与 `L2` 核查。
     - **核查 C — 全链路耦合状态机回归验算（Full Coupled Regression Check）**：局部改公式极易引发跨模块连锁失效（修好 A 却搞崩 B）。必须严格按 `.compute_policy.json` 批准的模式，将更新后的完整上下游公式重新串成端到端向量化脚本（`<= 180 秒`）回归验算一次，确认未引入新漂移、死锁或统计前提违背。

3. **最多 2 轮收敛上限（2-Round Convergence Cap — 严禁开启第 3 轮合成仿真内卷！）**
   - Stage 4 审稿严格限制在 **最多 2 轮（Round 1 + Round 2）**。
   - 第 2 轮结束时：
     - 若数学逻辑已自洽、核心机制极简且无撞车，仅剩**真实复杂分布下的经验涨点强弱或超参敏感度**无法靠玩具数学完全定论 → **果断裁决 `READY_FOR_PILOT`**，将该经验风险明确列为 `04_handoff.md` 中 Stage 5 `Gate 0` 的头号生死检验指标，交给真机真实数据裁决，**绝对禁止为了靠合成随机数猜真实数据表现而开启第 3 轮审稿**！
     - 若历经 2 轮重构后，核心数学机制仍然自相矛盾、被初等闭式方法完全占优或与前人正面撞车 → 直接裁决 **`FATAL_FLAW`**，交由研究者决策 `Pivot`。

### Reviewer 五把手术刀核查标准

1. **最小创新核剥离与 `L2` 源码级撞车核查（Minimum Novel Core & L2 Scoop Check）**
   - **多路并发去包装检索**：抛开候选方案的自创缩写名（**严禁把业务词与自创算子名绑死在同一条高约束查询里**），分别执行：① 单次多词并行 `python scripts/cite_graph.py --arxiv-recent "<核心任务词>" --arxiv-recent "<底层机制词>" --days 30` 扫最近零延迟预印本；② `python scripts/cite_graph.py --scan-bib workspaces/<project>` 扫本地二跳共引；③ 针对方案中每个核心算子在 arXiv 与 **`OpenReview`（含 Workshop）** 独立检索（控制在 **6–10 次**精准查询，避免重复词海战术）。
   - **高危近邻并发升 `L2`**：凡搜到问题或机制高度相近的论文，**严禁仅读 `L0` 摘要就轻率下结论“不撞车”**！直接用 `python scripts/fetch_paper.py --workspace workspaces/<project> --arxiv <id1> --arxiv <id2> --workers 4 --skip-existing` 解包查看其正文定理/命题与 **Appendix 中的推导和受控实验表**（严禁手搓串行下载脚本）。
   - **最小创新核五问（防组合唯一性陷阱）**：不能因为“没有单篇论文同时包含模块 A+B+C+D”就判新颖！必须先剥掉借用的统计外壳（如 `LTT / Pareto Testing`）、通用预处理和前人代码修复，明确回答：**“剩下的单一核心机制或科学发现是什么？能否由已有 2–3 篇论文平凡组合替代？是否患上了‘4 个缺陷拼 4 个补丁’的缝合症？”**

2. **核心前提真伪与反稻草人核查（Premise & Anti-Strawman Audit）**
   - 核查 `Direct Baseline` 及关键近邻的 `source/`、`repo/` 与 `notes.md`（优先按 `index.md` 行号区间读取，避免盲目整库全读）：① 声称要修的前人缺陷是否真实存在？② `03_idea_discussion.md` 对竞争方法是否存在“稻草人化矮化表述”？③ 代理指标与真实目标之间是否存在致命断层（如“动作改变 $\neq$ 错误修复”、“单步提示去记忆 $\neq$ 历史环境状态未污染”、“中心值守恒 $\neq$ 二维面积积分守恒”）？

3. **奥卡姆初等基线占优与平庸替代解释（Elementary Dominance & Simpler Alternative）**
   - **锤子找钉子检验**：对于方案引入的任何复杂数学形式（如赌博超鞅、高阶矩阵范数、多超参分段公式），检查在相同停时/约束条件下，**是否存在 1–2 行初等闭式方法（如精确超几何零失败检验、单步逻辑回归对数似然比、常数阻尼、等范数缩放）在数学上等价甚至统计功效更高**？若是，必须要求砍掉复杂包装！
   - **混杂控制检验**：若指标上涨，是否可能仅源于更新步长缩小、保护维数变大、牺牲新任务可塑性（未控 `Iso-Plasticity`）或探测预算不同？

4. **受控时间预算内的向量化级联状态机仿真（Vectorized Coupled Simulation — 严守 `.compute_policy.json`）**
   - 严格按照 `workspaces/<project>/.compute_policy.json` 执行：若为 `skip_heavy_sim`，仅编写 `<= 10 秒` 纯闭式/矩阵恒等与极限边界快检；若批准了 `local_cpu` / `local_gpu` / `remote_gpu`，编写并运行**张量向量化（NumPy / PyTorch 批矩阵运算，严禁慢速纯 Python 双层循环，总运行时间硬上限 `<= 180 秒`）**的完整级联验证脚本（**严禁将各子模块拆成孤岛分别喂理想 i.i.d. 随机数**）：
     - *条件分布偏移*：上游门控/筛选放行后，下游统计量的条件期望性质（如 $\mathbb{E}[\text{drift} \mid \text{Healthy}, \text{Gate}=1] < 0$）是否依然成立？
     - *部分可观测与缺失反馈*：稀疏抽检未观测步（如 `80%` 未回读步）的赋值是否导致累积器产生负漂移死锁？
     - *多分支竞争与存活耦合*：上下界检测器在极端输入（如高置信错解复读）下是否发生抢跑冲突？全局 Top-$K$ 截断是否会误删供体所绑定的接收器根？
     - *解析极限与穷举真值表*：对小规模组合逻辑（如 3 规则全部单调布尔函数）或双图元重合积分做精确数值验算，排查漏项（如协方差偏移外积缺失）与 `NaN`/梯度退化。

5. **统计协议严谨性与先导实验可证伪性（Statistical Rigor & Pilot Falsifiability）**
   - 检查训练/校准/测试集划分是否真正满足统计检验前提（严格区分**真同分布可交换 `IID` 划分**与**无重叠但异构混合的 `OOD` 划分**；检查同题多采样非独立性及低准确率基率对总体风险分母的稀释，必要时要求同步约束条件风险）；
   - 检查是否能在用户的算力边界内设计出 **常规单卡 1–6 小时内即可证伪核心假设的最小先导实验（`Gate 0`）**。

### 审查定性裁决（四选一，拒绝虚假“100% 完美 PASS”）
- **`READY_FOR_PILOT`**：单一核心机制清晰、无直接撞车、通过初等占优与端到端级联数值验证，准予移交先导实验（但仍须如实列出尚未经真实数据证实的核心经验假设）；
- **`NEEDS_SIMPLIFICATION`**：科学问题有价值，但存在多模块拼盘堆砌、复杂数学包装被初等方法占优或手工魔数过多，**必须退回 Stage 3 做减法瘦身后再审**（严禁靠继续加补丁应付！）；
- **`NEEDS_EVIDENCE`**：存在未升档至 `L2` 核清的近邻工作、跨模块级联耦合漏洞或公式缺项，需补查/修正后再审；
- **`FATAL_FLAW`**：核心科学贡献已被既有论文正面覆盖，或核心前提在原代码/数学反例下根本不成立，建议退回 Stage 3 执行 `Pivot`。

---

## 二、Step 2：与研究者诚实复盘并执行反向补丁校验

1. 主 Agent 读取 `search_logs/critical_review.md`，不加粉饰地向用户同步审查发现：
   - 若为 `NEEDS_SIMPLIFICATION`：必须**砍掉外围冗余模块与花哨包装**，聚焦单一核心机制，绝不允许再叠新模块；
   - 若为 `FATAL_FLAW` 或 `NEEDS_EVIDENCE`：按 `Challenge / Pivot` 流程回退 Stage 3 补证或重构。
2. **尾轮修改反向自检铁律**：在将 Reviewer 的任何实验或公式修改建议合入最终 `04_handoff.md` 之前，主 Agent 必须核验该修改本身是否满足统计前提（如真 `IID` 可交换性）与跨模块兼容性，严禁不经核查盲目照抄审稿人顺手写的规避补丁。

---

## 三、Step 3：导出“先导优先”两级实验接力包（`04_handoff.md`）

参照 `templates/04_handoff.md`，结合 `02_paper_map.md`、`03_idea_discussion.md` 与 `critical_review.md` 生成 `workspaces/<project>/04_handoff.md`：

1. **多维就绪度诚实声明（Readiness Matrix）**：分别标明 `数学与级联数值自洽性`、`文献新颖性边界`、`工程与算力准备度` 及 **`核心经验假设状态（待 Gate 0 先导实证）`**，严禁在跑真实实验前宣称“全部风险 100% 根除”。
2. **方法规格与基线分离**：清晰区分“公平对齐基线纠偏（Clean Baseline Fixes）”与“本文核心机制改动”，附精确 `papers/<slug>/repo/`（含 commit SHA）文件与行号坐标。
3. **两级实验漏斗（先 `Gate 0` 生死验证，后 `Main Table` 全面铺开）**：
   - **第一级：`Gate 0` — 最小可行证伪先导实验（Pilot Falsification Test，单卡 1–3 小时可完结）**：在不开发重型底层算子、不跑十几个基线的前提下，用最小代表性模型/合成基准直接检验整篇方案最核心的 1–2 个未验证假设（如代理损失与真值负迁移的 AUROC、级联门控下的真实漂移方向、0 步微调积分误差），并给出明确的 **Go / No-Go 量化决策阈值**；
   - **第二级：主实验（Main Table）文献共识设置（仅在 `Gate 0` 通过后启动）**：严格依据 `02_paper_map.md` 中近期论文主表给出公认 Benchmarks、主指标（含条件风险/等可塑性/全口径成本指标）与必比 Baseline 阵容（经典奠基 + 1–3 篇同底座公平靶子 + 近 1 年最新前沿）。
