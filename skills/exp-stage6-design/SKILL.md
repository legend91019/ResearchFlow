---
name: exp-stage6-design
description: Stage 6 of ResearchFlow Experimentation. Dispatches an Experiment Setup Auditor Subagent with strict top-venue/journal priority over preprints, designs a clear Log-Once-Slice-Many experiment and data-figure plan, enforces <=90-120m atomic manifest granularity plus a breadth-first Canary Wave, and pauses to align compute & scope with the user.
---

# Stage 6 — 顶会实证审计驱动的实验与数据图表设计 (`exp-stage6-design`)

实验设计是整篇论文成败的分水岭。前序 `02_paper_map.md` 第 5 节与 `04_handoff.md` 第 4 节留下的只是高层摘要——若只挑几篇未审稿的短平快 arXiv 预印本拍脑袋排矩阵，极易漏掉**正式顶会/顶刊审稿人公认的标配实验维度**，或排出单任务跑十几个小时的粗粒度巨石清单。

因此，本技能先通过**独立的 `Experiment Setup Auditor Subagent` 执行“广度扫全部已录用顶会/顶刊 + 深度抠直接竞争基线代码”的双层核查**，再由主 Agent 设计高可读性、细粒度原子化、带**首种子金丝雀早筛（Canary Wave）**的实验与数据图表蓝图（`06_exp_plan.md` + `figures/figure_plan.md`），经人类研究者拍板后锁定 `experiments/exp_manifest.json`。

---

## 一、Step 1：派发 `Experiment Setup Auditor Subagent`（双层核查 + 顶会/顶刊最高权重）

主 Agent **严禁在主窗口直接通读十几篇长文或凭记忆猜参数**！读取 `02_paper_map.md`、`04_handoff.md` 与 `05_pilot_report.md` 后，派生隔离的 **`Experiment Setup Auditor Subagent`**（如 `invoke_subagent(TypeName="self")` 或 `Task`），输出 **`workspaces/<project>/search_logs/stage6_exp_conventions.md`**。

### 🚨 文献权威权重铁律（Top-Venue / Top-Journal Priority over Preprints）
核查样本绝不能只看 3–5 篇近邻或被未审稿预印本主导，必须执行**双层核查并赋予已发表顶会/顶刊最高权重**：

1. **第一层（广度基准层 — 顶会/顶刊高权重主导实验维度与图表审美）**：
   - **全量扫描 `workspaces/<project>/papers/` 中所有已正式录用的本领域顶会/顶刊论文源码**（如 ML/AI 的 NeurIPS / ICML / ICLR，CV 的 CVPR / ICCV / ECCV / TPAMI，NLP 的 ACL / EMNLP / NAACL 等；若本地已发表顶会/顶刊少于 **8 篇**，子智能体应先用 `cite_graph.py` + `fetch_paper.py` 补抓同方向近 2–3 年代表性顶会源码）；
   - 提取并统计顶会/顶刊的真实硬标准：① 正文与附录的实验表、定量实验图数量中位数；② 主表除主指标外**必报的权衡/效率对偶指标**（如多步交互的 `Average Steps ↓`、遗忘率、端到端秒级墙钟延迟、显存/Token 开销）；③ 顶会标配的辅助实证维度（如细粒度任务子族拆解、跨模型规模扩展曲线、超参敏感度高原、内部状态寿命/分布可视化、真实正反案例表）；
   - **防“预印本偏食症”**：近 6–12 个月未审稿的 arXiv 预印本仅用于补充最新直接竞争对手与专属机制探针，**严禁以简陋预印本的实验体量或指标口径替代顶会/顶刊标准**。
2. **第二层（深度代码层 — 3–6 篇直接对比 Baseline 的 `.tex + repo/` 逐行核实）**：
   - **精确数据集与本地现成路径**：核实同行跑的是全量还是官方标准子集，各任务轮数/步数上限、提示模板及**已在 `papers/<slug>/repo/` 本地存在的真实数据文件与评测脚本**（标明评测器潜在暗坑如零容差浮点比较、特殊答案提取正则；严禁凭记忆瞎编 HuggingFace 路径）；
   - **同行真实算力与主/副底座二八分工**：核实同行主表硬件规模，以及主模型（承担 80%+ 全套主表+消融+敏感度）与副模型（仅跑 1 张跨架构/跨规模验证表，不做死板笛卡尔积）的真实分工；
   - **种子惯例与超参公平协议**：核实单种子 vs. 多种子统计检验惯例，以及采用 `Paper-Native`、`Equal-Tuning` 还是 `Common Protocol`。

---

## 二、Step 2：按图索骥设计实验蓝图（白话导读 + 一跑多切 + 金丝雀波次）

主 Agent 仅读取落盘后的 `stage6_exp_conventions.md` 与 `05_pilot_report.md`，参照 `templates/06_exp_plan.md` 撰写 `06_exp_plan.md`：

1. **面向研究者的清晰白话导读（拒绝堆砌晦涩内部代号）**：
   - 在列批次表前，用简练准确的语言讲清：**每个选定 Benchmark 具体考什么任务机制（含轮数、留出泛化测试或附加评测的物理意义）**，以及**每个波次/批次各自回答审稿人什么核心质疑**。
2. **显式拆分“跑卡表 A”与“零算力派生表 B”（Log Once, Slice Many）**：
   - **表 A — 实际需跑卡的独立运行批次（`Execution Runs`）**：真正消耗 GPU 的运行组；
   - **表 B — 零额外算力的派生分析与图表切片（`Derived Views`）**：明确要求跑表 A 时顺手落盘细粒度结构化日志（如逐题子族、步数、分模块毫秒耗时、特征向量与规则生命周期），事后零 GPU 成本直接切出多张顶会标配分析图与附表（派生文件清单同步写入 `exp_manifest.json` 的 `"derived_artifacts"` 供 `audit_exp.py` 溯源）。
3. **原子化条件粒度与“首种子金丝雀波次（Canary Wave）”强制设计**：
   - **严禁粗粒度巨石打包**：规划 `exp_manifest.json` 时，单个 `condition_id` 的目标单次时长应控制在 **`15–90 分钟`（硬上限 `<= 120 分钟`）**！严禁把“9 个方法 × 8 个种子 + 几百题留出集”捆进单个跑十几小时的黑盒命令（若有跨方法共享前置计算如 `Zero-Shot Base` 缓存，拆为独立 `tier: "prep"` 先跑落盘，后续按 `benchmark × seed` 或 `benchmark × method × seed` 原子拆分，确保多卡并行、细粒度断点续跑与单方法增量 `invalidate` 全部生效）；
   - **默认规划 `Canary Wave`（首种子横向早筛）**：对多基准多方法矩阵，优先将各主基准的第 1 个种子设为金丝雀探路波次（Stage 7B 先用 `run_matrix.py run --canary` 花 `<10%` 预算横扫全部主基准首种子，确认主方法在真实全流上无超参水土不服后再放行剩余种子与消融）。
4. **三层参数公平架构**：
   - **① 全局公平协议**（全方法共享划分、物理隔离测试集真值的只读评测器、严格同口径指标公式与预算）；
   - **② 方法级科学配置**（按选定公平协议声明各方法超参来源，严禁在测试集上调参）；
   - **③ 物理执行旋钮**（允许在满足条件等价前提下适配显存）。

---

## 三、Step 3：只规划“实验数据图表”，输出 `figures/figure_plan.md` 双轨说明书

1. **职责边界**：本阶段与 Stage 7B **仅负责定量/定性实验数据相关的表格与图表**；论文整体概念图与模型架构框图一律留到后续“论文撰写阶段（Stage 8–10）”制作。
2. **必交说明书 `workspaces/<project>/figures/figure_plan.md`**（参照 `templates/figure_plan.md`）：
   - 对齐顶会图表基准，逐张写明建议位置、核心论证目的、**精确绑定的 `results/` 账本数据文件路径与字段名（严禁手填数字）**、横纵轴/分组定义与单双栏尺寸。

---

## 四、Step 4：机制触发断言、粗估预算对齐与清窗换阶段（⏸️ 强制停顿节点）

1. **前置声明 3–5 条“机制感知最小触发断言”**（供 Stage 7A 编写 `tests/test_claims.py`）。
2. **算力与粗估时长沟通（精确乘算留待 Stage 7A Gate 2 真机实测核准！）**：
   - **切勿靠心算低估长文本、后期状态膨胀、多步环境步数与留出集（Holdout）双重循环的乘积**！在未跑完目标卡全分支真数据微基准前，先基于 `Gate 0` 实测给出分波次粗估区间（含 `Canary Wave` 探路耗时），并记录用户的心理时间/资金上限（`budget_hours`），交由 Stage 7A Gate 2 用 `run_matrix.py estimate` 做确定性公式核准。
3. **强制停顿锁定 + 标准清窗切点（Anti-Compaction Boundary）**：
   - 向用户清晰汇报 `06_exp_plan.md` 与 `figures/figure_plan.md`，协商确认机器算力、种子数与基准范围；
   - **经用户拍板后**，固化生成细粒度 `workspaces/<project>/experiments/exp_manifest.json`（完整落盘所有阶段状态），**醒目提示用户执行 `/compact` 或开启新会话窗口进入 Stage 7A（`skills/exp-stage7a-coding/SKILL.md`）**，防止带着前六阶段数十万 Token 历史进入高密度编码阶段触发中途被动压缩失忆。
