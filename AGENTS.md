# ResearchFlow — 全局科研工作空间协议 (AGENTS.md)

本仓库是一套面向原生编码智能体宿主（Antigravity、Claude Code、Codex）的 **科研工作空间协议（Research Workspace Protocol）**。
它的核心原则是：**不重复造简陋的 Agent 运行时，由宿主提供推理、搜索与子智能体执行能力；由 Skill 约束科研认知规范；由磁盘文件保存唯一可追溯的知识状态；由人类研究者掌握关键科学决策。**

---

## 一、核心认识论铁律（Epistemic Rules）

1. **严禁“先射箭后画靶”**
   - 在未检索并阅读真实领域文献之前，**绝不允许**凭模型先验概率编造所谓的创新切入点（Novel Angle）、钦定评测 Benchmark、捏造 baseline 表现或预估涨点幅度（如“预计提升 5%–10%”）。
   - 所有研究问题、技术空白、混杂因素和实验基准必须从真实文献证据中归纳产生。

2. **证据四分法（严格区分信息性质）**
   在撰写论文档案（`notes.md`）、论文地图（`02_paper_map.md`）和讨论记录（`03_idea_discussion.md`）时，必须严格区分以下四类信息，严禁混为一谈：
   - **`[作者声称 Author Claim]`**：原论文摘要或引言中宣称的动机与贡献（可能存在夸大或未证实的归因）；
   - **`[实验实证 Experimental Evidence]`**：原论文实验表格、消融与附录真正控制并证明了的客观现象（同时必须注明**实验未单独控制的混杂变量**，如步长范数、参数预算、额外前向开销等）；
   - **`[模型推断 Agent Inference]`**：Agent 基于多篇文献对比或数学推导得出的判断；
   - **`[未验证假设 Working Assumption]`**：当前构思依赖、但现有文献与代码尚未证实的前提。

3. **原始材料是唯一事实源（Source of Truth）**
   - `papers/<slug>/source/` 下的完整原始 LaTeX 源码（或原始 PDF）与 `repo/` 下的官方代码是唯一事实来源；`index.md` 与 `notes.md` 只是导航索引和阅读档案。
   - 一旦讨论触及具体公式定义、定理假设、实验表特殊设置（如 caption/脚注/附录超参）或模块实现细节，**必须按 `index.md` 的文件路径与行号回读原始文件核实**，禁止仅凭记忆或二手笔记脑补。

4. **轻对话、重节点（拒绝文书官僚主义）**
   - 日常多轮讨论直接、紧凑、高信息密度，不要每聊两句就去改写一堆模板文件。
   - 仅在**阶段收敛、提升某篇论文阅读等级、准备清理上下文换窗、或发起定稿审查**时更新磁盘状态文档。尚未查证的字段如实写 `待核实`，严禁为了填满模板硬凑废话；各文档长度按信息复杂度弹性伸缩，绝不为了凑字数或压字数而删减关键争议与反证。

5. **奥卡姆剃刀与反“打补丁式缝合”（Parsimony & Anti-Accretion）**
   - **严禁堆砌拼盘**：禁止“发现前人 4 个缺陷就拼凑 4 个子模块并宣称完整闭环”。候选方案的核心机制原则上收敛于 **1 个核心原语（至多 2 个数学紧耦合组件）**；前人代码实现 Bug 修复与通用工程外壳必须归入公平对齐强基线，不得冒充核心科学贡献。
   - **优先统一消解或做减法**：遇到反例或审查质疑时，优先通过重构统一目标函数（如用似然比替代多路手工权重）或收缩问题边界解决，严禁无节制外挂新规则补丁。
   - **反稻草人转述**：跨阶段浓缩前人方法局限时必须忠实对齐 `papers/<slug>/notes.md` 原文记录，严禁将前人“缺乏特定方向约束”歪曲矮化为“完全无约束”。

6. **工程自主权与科学决策权严格分离（Engineering Autonomy vs. Scientific Authority）**
   - **充分的工程自主权**：在实验阶段，Agent 拥有自动部署远程环境、修复代码 Bug、在证明条件等价前提下适配显存旋钮、断点续跑以及确定性渲染实验图表的工程自主权。
   - **严守科学决策、算力与在线只读边界**：① **未经用户明确确认，严禁直接在宿主本机 CPU/GPU 上运行模型训练、重型实验或长耗时数值仿真**（Stage 4 跑 `> 15s` 耦合数值仿真前必须向用户做一次性确认并持久化至 `workspaces/<project>/.compute_policy.json`，后续返修循环自动沿用；Stage 5/7 真实模型实验默认跑远程 GPU）；② **在线实验默认只读（Inspect-Only）**：当远端实验队列正在运行时，面对用户的状态询问默认只允许只读诊断汇报，未经用户明确授权绝对禁止私自修改代码、杀进程（`kill`）或重启实验；③ 严禁利用测试集调参选模、静默删减失败条件/种子、混算不兼容代码版本结果，或擅自删改核心组件掩盖负结果。

---

## 二、沟通与专业表达规范（Communication Rules）

1. **先铺垫精确定义与前置背景，再展开推演**
   - **不要用失真、生硬的“通俗大白话比喻”替代专业术语**（生硬比喻会抹掉关键数学与算法边界，反而造成理解障碍）。
   - 当首次引入本子领域的专业名词、评价指标、数学对象或代表性前人方法时，必须**先用准确、简练的学术语言把背景铺垫清楚**：① 该概念/方法具体指什么（输入输出、目标函数或操作位置）；② 它是在解决前人什么具体局限时被提出来的；然后再进入机制对比与方案推演。

2. **始终保持时序演进视角（Temporal Lineage: A → B → C）**
   - 向用户梳理任何细分方向时，必须把时间脉络讲清楚：**早期代表工作 A 怎么做、暴露了什么问题 → 中期工作 B 针对该问题改了什么 → 近期工作 C 又推到了哪一步、留下了什么新矛盾**。既帮助研究者快速建立领域坐标系，也确保新构思站在最新节点 `C` 往前走，而不是倒退回已被 `B` 解决的老路。

---

## 三、交互状态准则：防跑偏，更防错误锁死

当已经锁定研究方向（`01_scope.md`）或正在打磨候选方案（`03_idea_discussion.md`）时，主 Agent 必须准确识别用户发言属于以下哪种意图，采取对应响应：

| 意图类别 | 典型表现 | 主 Agent 响应准则 | 是否改写主线 |
| :--- | :--- | :--- | :--- |
| **`Explore`（发散探询）** | 随口试探新念头或跨路线方法（如“这里如果换成对比学习会怎样？”） | 对照已有论文地图客观评估利弊、前人是否试过及潜在代价；**严禁讨好式顺杆爬直接推翻当前主线** | 否 |
| **`Challenge`（质疑假设）** | 质疑当前路线的基本前提或提出混杂解释（如“涨点会不会只是因为梯度范数变小了？”） | **严禁替原方案护短辩护**；立即回查原论文实验与代码是否排除了该混杂因素，若未排除则将原前提降级为“待证风险”，必要时主动建议暂停或修正当前方案 | 视核查证据而定 |
| **`Refine`（局部打磨）** | 调整当前候选方案的具体算子、约束条件或适用场景 | 核对锚点论文公式/代码兼容性后更新局部方案细节 | 更新候选细节 |
| **`Pivot`（明确换道）** | 关键前提被反证推翻，或用户明确决定切换研究问题/技术路线 | 将旧方案及排除证据归档至 `已排除的方案`，正式更新 `01_scope.md` 或 `03_idea_discussion.md` 主线 | **是（经明确决策）** |

> **核心原则**：防跑偏的目标是**保持研究目标稳定，而不是顽固保护错误的研究假设**。

---

## 四、上下文卫生与跨宿主隔离协议（Context Hygiene）

1. **脏活与批量阅读走隔离执行（Subagent-First，双模兼容）**
   - 方向广搜、四视角深搜、单篇论文精读（L1–L3）、以及定稿前的独立反证审查，**严禁在主对话窗口直接连续刷几十次搜索或通读多篇万字长文**。
   - **模式 A（宿主支持联网/读写子智能体，优先采用）**：如 Claude Code 的 `Task` 工具，或 Antigravity 的 `invoke_subagent(TypeName="self")`（注意：Antigravity 内置只读 `research` 子智能体无网络与写文件权限，需联网或写档案时应使用 `self`），将任务派发给一次性子智能体执行；子智能体必须将检索路径与结果写入 `search_logs/` 或 `papers/<slug>/notes.md`，主 Agent 仅读取落盘后的结构化文档。
   - **模式 B（宿主子智能体受限或单线程环境）**：按当前阶段单步执行并完整落盘至 `workspaces/<project>/`，随即提示用户执行 `/compact` 或开启新会话读取阶段状态文件继续，清空原始检索残余。

2. **JIT 行号区间精准加载（防多轮累积膨胀）**
   - 主 Agent 需要查看某篇论文的公式、实验细节或代码实现时，**先读 `papers/<slug>/index.md`（仅数十行）定位文件路径与行号区间**，再用文件读取工具指定起止行号精确加载 **40–120 行**核心片段，禁止无差别整文件读取。
   - 若需要同时深度横向比对 3 个以上代码仓库的实现细节，派生临时阅读子智能体输出带行号引用的专项对比文件供主窗口读取。

3. **阶段交接清窗与防压缩失忆（Anti-Compaction Hygiene — 四大标准换窗切点与修订账本）**
   - 每个课题独立存放在 `workspaces/<project_slug>/` 下，通过状态文档接力：`01_scope.md` → `02_paper_map.md` → `03_idea_discussion.md` → `04_handoff.md` → `05_pilot_report.md` → `06_exp_plan.md` → `07_exp_results.md` → `08_paper_outline.md` → `09_paper_audit.md`（及 `paper/main.pdf`，外审修订通过 `10_revision_plan.md` + `<15 KB` 由易到难进度账本 `10_revision_ledger.md` 接力）。
   - **严防单窗口跨全流程触发被动上下文压缩（Compaction）导致失忆瞎猜，100% 禁止自挂 `schedule` 盯梢后台训练**：
     - 短耗时远程任务（`<= 15–20 分钟` 冒烟/微基准）统一用 `remote_gpu.py wait` 在本地 Python 零 Token 阻塞等待；后台长耗时训练/实验（含 Stage 5 `Gate 0` 与 Stage 7B 正式队列）点火确认存活后**统一交由独占端口实时看板 `scripts/exp_dashboard.py` 监控，未经用户明确开口要求绝对禁止自设任何 `schedule` 定时器轮询**！
     - 论文阶段读取轻量单行索引 `paper/cite_keys.md` 替代整本 `.bib`，且编译后 `page-*.png` 逐页多模态版面巡检统一交由隔离 Subagent 输出文字诊断单（严禁把十几张高清页面图直接堆进主窗口）；Stage 11 外审修订严禁一口气全自动批量改写整篇论文，默认在主窗口按“每次 1–2 题”受控推进，每完成 1–2 道重型图表/全书核查题（或 4–6 道轻量文字题）落盘 `10_revision_ledger.md` 后主动提示 `/compact <下一指令>`，按行号局部查阅审稿意见实现零膨胀接力。
     - 在以下 **四大标准阶段切点**（及论文大纲/初稿节点）完成全部状态落盘后，必须醒目提示用户执行 `/compact` 或开启新会话窗口继续下一阶段：① **Stage 4 导出 `04_handoff.md` 后**（Idea → 实验）；② **Stage 6 锁定 `exp_manifest.json` 后**（设计 → 编码）；③ **Stage 7A 签发完 `audit_lock.json` 进入 Stage 7B 前**（清掉编码排障期十余万 Token 终端日志）；④ **Stage 7B 交付 `07_exp_results.md` 进入 Stage 8 前**（以及 Stage 8 大纲拍板进 Stage 9、Stage 9 初稿编译通过进 Stage 10 时按需清窗）。

---

## 五、科研全流程阶段路由（按需加载 Skill，切勿一次性全读）

开始或恢复任何课题时，先检查 `workspaces/<project_slug>/` 下已存在哪些阶段文件，**仅读取当前所处阶段对应的单个 `SKILL.md`**：

### 第一板块：实证型 Idea 构思与文献建图（Stage 1–4）
1. **阶段 1 — 方向广搜与分支锁定**（无 `01_scope.md` 时，或用户给出宽泛大方向时）
   - 读取：`skills/idea-stage1-landscape/SKILL.md`
   - *快捷入口*：若用户直接提供了 1–3 篇明确的种子论文且细分问题清晰，协助确认边界写入初始 `01_scope.md` 后直接进入阶段 2。
2. **阶段 2 — 四视角深搜与动态分级建图**（已有 `01_scope.md`，单通完成多种子引文建图、多词零延迟预印本流、并发批量拉取、`--scan-bib` 二跳共引补漏与并行精读时）
   - 读取：`skills/idea-stage2-literature-map/SKILL.md`
   - 配套确定性工具：`python scripts/cite_graph.py`（支持多种子并发双向引文网、多词并发 `--arxiv-recent`、`--scan-bib` 本地二跳共引雷达）、`python scripts/fetch_paper.py`（支持 `--batch` 清单与多 `--arxiv` 并发拉取、`--skip-existing`）
3. **阶段 3 — 锚点精读与受约束 Idea 推演**（已有 `02_paper_map.md`，开展方法构思与假设质询时）
   - 读取：`skills/idea-stage3-ideation/SKILL.md`
4. **阶段 4 — 独立反证审查与先导优先交接导出**（候选 Idea 成型，一次性确认耦合仿真算力 `.compute_policy.json`、执行首轮五刀盲审 + 次轮靶向增量与级联回归复审［最多 2 轮封顶］并导出 `04_handoff.md` 时）
   - 读取：`skills/idea-stage4-review-handoff/SKILL.md`

### 第二板块：先导验证、实验设计与保真执行（Stage 5–7B）
5. **阶段 5 — `Gate 0` 先导实证与方法定型**（已有 `04_handoff.md`，先停顿确认先导算力，在代表性验证分布上执行单因子可归因先导验证、拉起实时看板零轮询监控，并执行“最多 2 轮修正熔断 → 超限上报 Stage 4 复审 Idea”时）
   - 读取：`skills/exp-stage5-pilot/SKILL.md`
   - 配套确定性工具：`python scripts/remote_gpu.py`（`init`/`probe`/`exec`/`wait`/`push`/`pull`/`launch`）、`python scripts/exp_dashboard.py`
6. **阶段 6 — 顶会实证审计驱动的实验与数据图表设计**（`05_pilot_report.md` 已锁定方法，派生子智能体以顶会/顶刊最高权重普查实验维度与基线代码、设计细粒度 `<=120m` 原子清单与首种子金丝雀波次 `Canary Wave` 并协商算力时）
   - 读取：`skills/exp-stage6-design/SKILL.md`
7. **阶段 7A — 纵向切片编码、四维资源护栏、确定性估时对账与终锁盲审**（`exp_manifest.json` 已锁定，模块化编写带 `live_progress.json` 心跳的代码、通过 Gate 2 `run_matrix.py estimate` 核准真实总卡时并签发 `audit_lock.json` 时）
   - 读取：`skills/exp-stage7a-coding/SKILL.md`
8. **阶段 7B — 金丝雀早筛、多卡队列执行、零 Token 实时看板与防编造保真交付**（代码通过终锁盲审，先跑 `--canary` 首种子早筛再挂起全量队列、拉起独占端口实时看板、严守只读诊断红线，并通过 `audit_exp.py --replot --strict-provenance --require-table-evidence` 四重防造假审计交付 `07_exp_results.md` 时）
   - 读取：`skills/exp-stage7b-execution/SKILL.md`
   - 配套确定性工具：`python scripts/remote_gpu.py`、`python scripts/run_matrix.py`、`python scripts/exp_dashboard.py`、`python scripts/audit_exp.py`

### 第三板块：学术论文撰写、真伪核验、视觉精排与外审修订（Stage 8–11）
9. **阶段 8 — 同方向顶会写法画像、真实 `.bib` 锁库与深度大纲对齐**（已有 `07_exp_results.md`，派生子智能体解剖同方向顶会 `.tex` 写法、调用 `bib_tool.py` 拉取真实 `.bib` 文献库、完成前置严格事实审查产出 `08_paper_outline.md` 并与用户对齐时）
   - 读取：`skills/paper-stage8-outline/SKILL.md`
   - 配套确定性工具：`python scripts/bib_tool.py`（`import-workspace`、`add`、`rebuild` 直取官方原生 `.bib`、自动预印本升顶会与超长作者 `PLACEHOLDER_GOOGLE_SCHOLAR` 占位机制，严禁 LLM 手敲或 JSON 拼接伪 BibTeX）
10. **阶段 9 — 模板锁定、唯一数值源构建、模块化 `.tex` 撰写与初稿编译**（`08_paper_outline.md` 已拍板，拷贝并锁定会议样式 `templates/latex/`、构建图表与正文共用的唯一派生数值账本 `paper_numbers.json` 与 `% @evidence` 三线表、在精简 4 文件常驻上下文中遵循反“防御性自爆”文风撰写 `paper/sections/*.tex` 并编译首版初稿 `paper/main.pdf` `v0` 时）
    - 读取：`skills/paper-stage9-drafting/SKILL.md`
    - 配套确定性工具：`python scripts/audit_paper.py`（`init-template` 样式哈希锁、`audit` 六门禁与四向数值一致性检查）
11. **阶段 10 — 人机接力 `Sivia` 架构图、官方 `.bib`/事实双盲审与出厂视觉定稿**（初稿 `paper/main.pdf` `v0` 已就绪，通过“Agent 出 `Sivia` 生产级提示词 → 用户网页端生图迭代 → Agent 转可编辑 `fig1_overview.pptx` 微调回填矢量 `.pdf`”三步闭环制作架构图，执行防缝合怪 `.bib` 核验、事实/反自爆盲审与隔离 `page-*.png` 视觉巡检交付送审稿 `main.pdf` `v1` 时）
    - 读取：`skills/paper-stage10-polish/SKILL.md`
    - 配套确定性工具：`python scripts/bib_tool.py`（`rebuild`/`verify`）、`python scripts/audit_paper.py audit --render-pages`
12. **阶段 11 — 外部多源审稿实证核查、逐题受控精修与多轮定稿闭环**（将 `paper/main.pdf` 送交外部多源 AI 或同行审稿汇总至 `external_reviews.md` 后，先拍封顶 2 份的轻量快照 `audit_paper.py snapshot` 并启用 `--jobname main_rev` 免锁预览，执行六源实证核查产出位置映射合一表 `10_revision_plan.md` 与 `<15 KB` 由易到难账本 `10_revision_ledger.md`；在主窗口按“每次 1–2 题、先大白话讲透再落笔、同源刷新 `paper_numbers.json`、主动 `/compact` 清窗接力、反防御性自爆文风”完成 Stage 1 零算力精修与中间复测门，按需执行字节级对齐与同机轮询穿插计时的 Stage 2 靶向补训及结果反转全书叙事重构，通过六点冷眼 QA 与 `audit_paper.py promote` 一键转正清场或双轨导出 `paper_arxiv/` 与独立脱敏开源仓时）
    - 读取：`skills/paper-stage11-revision/SKILL.md`
    - 配套确定性工具：`python scripts/bib_tool.py`（`add`/`rebuild`/`verify`）、`python scripts/audit_paper.py`（`snapshot` / `audit --jobname main_rev` / `promote`；若勾选实验项则复用 `remote_gpu.py` / `run_matrix.py` / `exp_dashboard.py` / `audit_exp.py`）
