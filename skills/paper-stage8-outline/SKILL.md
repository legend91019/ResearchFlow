---
name: paper-stage8-outline
description: Stage 8 of ResearchFlow Paper Synthesis. Dispatches an isolated Writing Conventions Subagent to profile peer top-venue .tex papers, builds a 100% API-verified references.bib via bib_tool.py (banning LLM-memorized BibTeX), performs strict pre-writing Claim-Evidence grounding in 08_paper_outline.md, and pauses for user sign-off.
---

# Stage 8 — 同方向顶会写法画像、真实 `.bib` 锁库与深度大纲对齐 (`paper-stage8-outline`)

论文阶段的核心不是“无中生有”，而是把前期已验证的文献演进脉络、最终锁定的方法实现与受控实验结果组装成逻辑严密、符合本细分方向顶会审美的学术论文。本技能将**子领域文风调研、真实文献锁库与严格的事实对齐审查**全部前置到可读性极强的 `08_paper_outline.md` 阶段完成。

---

## 一、统一上下文注入与唯一实证基准原则（防章节割裂 & 防早期废案“诈尸”）

1. **注入精简终态交接链（跳过早期发散草稿）**：
   - 统一读取：`04_handoff.md`、`05_pilot_report.md`、`06_exp_plan.md`、`07_exp_results.md` 与 `figures/figure_plan.md`（**不再注入早期的 `01_scope.md` 与 `03_idea_discussion.md` 过程讨论稿**）；
   - **实证终态覆盖优先级**：凡 `05_pilot_report.md`（先导奥卡姆减法）或 `07_exp_results.md` 对 `04_handoff.md` 做过组件简化、超参修订或结论收缩的，**一律以 `05 / 07` 实证终态及实际运行代码 `experiments/methods/*.py` 为唯一准绳**，严禁把已被淘汰的早期设想写回论文。
2. **文献地图按需精准查阅**：
   - 保留 `02_paper_map.md` 作为全局文献导航；需核对某篇参考论文的具体公式、对比维度或实验细节时，通过 `papers/<slug>/index.md` 定位行号区间后按需读取 `notes.md` 或 `source/*.tex` 局部切片。

---

## 二、Step 1：派发 `Writing Conventions Subagent` 产出同方向顶会写法画像

**严禁套用僵死八股教条（如硬性规定所有领域固定章节顺序或固定引文篇数）**！派生隔离的 **`Writing Conventions Subagent`**（如 `invoke_subagent(TypeName="self")` 或 `Task`），精读工作区 `papers/<slug>/source/*.tex` 中 **3–5 篇本细分方向最新顶会锚点论文源码**（必要时可联网补充检索同目标会议 Oral/Spotlight 标杆论文与成熟顶会写作建议），输出 **`workspaces/<project>/search_logs/stage8_writing_conventions.md`**：

1. **宏观章节顺序与篇幅配比**：核查本方向同行真实的章节划分与各节页数占比（例如 `Related Work` 惯例是紧接 `Introduction` 置于第 2 节，还是置于 `Experiments` 之后；是否单列 `Preliminaries / Problem Formulation`）。
2. **`Introduction` 推进架构与引文节奏**：拆解锚点论文 Intro 各自然段的功能分工（背景痛点 → 前人演进与结构性矛盾 → 本文核心洞察与机制 → 实证结果与贡献点）、首图（Teaser / Overview）摆放位置与常规引文规模。
3. **`Related Work` 分流派逻辑与差异化定位写法**：总结同行是如何切分子主题的（按技术路线、问题设定或机制演进），以及如何在每小节收尾处自然划清与最相近工作的假设/机制边界（避免写成 `A did X; B did Y` 的文献报菜名）。
4. **`Method` 与 `Experiments` 呈现规范**：提炼本方向通用的数学符号记法（矩阵/向量/集合习惯）、公式与物理直觉解释的衔接节奏、是否配 `Algorithm` 伪代码或 `Proposition/Theorem`，以及主表/消融表的 `booktabs` 列排布、最优/次优高亮写法（`\textbf` / `\underline`）与实验分析段首小结（如 `\noindent\textbf{...}`）风格。

---

## 三、Step 2：调用 `scripts/bib_tool.py` 构建 100% 真实 `.bib` 文献库

**绝对禁止 Agent 凭训练记忆手敲任何一条 `@article` / `@inproceedings`！** 所有拟引用文献必须通过零依赖工具 `scripts/bib_tool.py` 从权威数据库拉取并登记溯源摘要：

1. **一键导入并升级工作区已读文献**（自动将已在顶会正式发表的 arXiv 预印本升级为正式会议条目）：
   ```bash
   python scripts/bib_tool.py import-workspace --workspace workspaces/<project>
   ```
2. **补齐 Intro、Related Work 与全部对比 Baselines 所需文献**：
   - 对照 `02_paper_map.md` 与 `06_exp_plan.md` 中的基线清单，将尚未入库的文献按 DOI、arXiv ID 或精确标题批量解析入库：
     ```bash
     python scripts/bib_tool.py add \
       --bib workspaces/<project>/paper/references.bib \
       --id "<arxiv_id_or_doi_or_exact_title>"
     ```
   - 确认所有拟用文献均已写入 `paper/references.bib`、`paper/bib_provenance.json` 以及自动生成的**单行极简速查表 `paper/cite_keys.md`**（`bib_tool.py` 优先直取 ACL / NeurIPS / PMLR / DOI / OpenReview / arXiv 官方原生 `.bib` 且拒绝误升 Workshop；若个别百人作者团队报告或超时条目生成 `PLACEHOLDER_GOOGLE_SCHOLAR` 占位符，提示用户贴入 Google Scholar `.bib` 并用 `% [manual_bib]` 标记［勿在 `.bib` 条目外写 `% @...`］。后续排大纲与 Stage 9 写正文时直接查阅轻量的 `paper/cite_keys.md`，**无需把数百行 `references.bib` 原始块整文件塞入上下文**）。

---

## 四、Step 3：撰写 `08_paper_outline.md`（前置严格事实审查）并停顿确认（⏸️ 强制停顿节点）

参照 `templates/08_paper_outline.md` 撰写详尽、易读的 **`workspaces/<project>/08_paper_outline.md`**：

1. **前置严格事实与边界自查**：
   - 逐条建立 **Claim-Evidence 映射表**：每一条核心主张必须精确绑定 `07_exp_results.md` 的具体表格/指标或源码实现，并同步写明适用前提与负面/失效边界（严禁把局部提升夸大为普适规律）；
   - 建立 **全文统一数学符号与学术命名表**：将内部工程代号（如 `Baseline-Clean`、`Gate 0`）全部映射为地道规范的学术命名，确保后续 Stage 9 全篇各节共用同一套符号体系。
2. **段落级论点与分层真实 `cite_key` 规划**：
   - 依据 `stage8_writing_conventions.md` 排定各节每段的核心论点（Topic Sentence）、拟嵌入的真实 `\citet{...}` / `\citep{...}` 键名、三线表与数据图位置，以及 Figure 1（方法原理/架构图）的图意构想。
3. **停顿与拍板确认**：
   - 向用户清晰汇报拟选用的目标会议模板（内置 `neurips` / `iclr` / `icml` / `cvpr` / `acl` / `arxiv`，或用户放入 `paper/custom_template/` 的自定义模板）与 `08_paper_outline.md` 核心故事线；
   - **等待用户拍板确认后**，建议用户执行 `/compact` 或开启新会话窗口进入 **Stage 9（`skills/paper-stage9-drafting/SKILL.md`）**，让 LaTeX 成文阶段满血起步。
