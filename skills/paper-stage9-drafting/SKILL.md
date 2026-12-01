---
name: paper-stage9-drafting
description: Stage 9 of ResearchFlow Paper Synthesis. Initializes SHA-256 style-locked conference LaTeX templates, generates % @evidence-bound booktabs tables and layout-adapted vector figures, writes coherent modular sections/*.tex in a unified context, and compiles a verified draft paper/main.pdf.
---

# Stage 9 — 模板保护初始化、统一上下文模块化 `.tex` 撰写与初稿编译 (`paper-stage9-drafting`)

本技能承接经用户拍板的 `08_paper_outline.md`、`search_logs/stage8_writing_conventions.md` 与已核实的 `paper/references.bib`，在**同一个共享统一上下文**中完成模块化多文件 LaTeX 撰写，并通过确定性编译自检产出完整可读的首版 `paper/main.pdf`。

---

## 一、Step 1：初始化目标会议模板与官方样式防篡改锁

1. **初始化内置模板或自定义会议/期刊模板**：
   - 使用内置模板（`neurips` / `iclr` / `icml` / `cvpr` / `acl` / `arxiv`）：
     ```bash
     python scripts/audit_paper.py init-template --workspace workspaces/<project> --venue <venue>
     ```
   - 若用户指定其他期刊/会议模板（如 AAAI、KDD、IEEE TPAMI、ACM）：引导或确认官方模板包已放入 `workspaces/<project>/paper/custom_template/`，运行 `--venue custom --max-body-pages <N>`，并参照其官方样例 `.tex` 配置 `paper/main.tex` 导言区，正文统一通过 `\input{sections/...}` 组织。
2. **严守 `paper/AGENTS.md` 防 Desk-Reject 排版红线**：
   - **绝对禁止修改任何 `.sty`、`.cls`、`.bst` 文件**（受 `.template_lock.json` SHA-256 硬校验保护）；
   - **绝对禁止使用 `\vspace{-...}`、篡改 `\baselinestretch` / `\linespread`、在会议模板中私加 `geometry` 等违规缩版手段**；
   - **保留 `main.tex` 中参考文献之前的 `\label{rf:body_end}` 锚点**，用于精确统计正文页数。

---

## 二、Step 2：确定性三线表构建（`% @evidence` 绑定）与实验图版式适配

1. **生成零抄写错误的 `paper/tables/*.tex`**：
   - 严格对齐 `stage8_writing_conventions.md` 中同方向锚点论文的 `booktabs` 表风（列分组 `\cmidrule(lr)`、均值 $\pm$ 标准差格式、最优 `\textbf` / 次优 `\underline` 标注）；
   - **强制数值溯源注释**：在表格关键汇总行及正文核心实验数字行尾附上 `% @evidence:<相对工作区路径>#<json_key>` 注释（支持 `mean \pm std` 单元格自动解析主值或标准差），例如：
     ```latex
     \textsc{Ours} & 75.12 $\pm$ 0.40 & \textbf{78.46} $\pm$ 0.31 % @evidence:experiments/results/summary.json#ours.b1_acc
     \\
     ```
2. **实验数据图单/双栏版式微调（按需零算力重渲）**：
   - 将 `workspaces/<project>/figures/*.pdf` 链接或拷入 `paper/figures/`（优先引用矢量 `.pdf` 而非光栅 `.png`）；
   - 若 Stage 7B 生成的实验图在当前单/双栏模板中字号偏小、宽高比不协调或图例仍为内部代码代号，允许**仅微调 `experiments/plots/plot_*.py` 的排版样式与学术图例名**，基于冻结的 `experiments/results/` 重新导出矢量 `.pdf`（对应 `Blast Radius = NONE`，严禁硬编码实验常数）。

---

## 三、Step 3：精简常驻上下文 + 按需 JIT 查阅，连贯撰写模块化 `paper/sections/*.tex`

1. **上下文分层控制（严禁强制全量重塞 `04 / 05 / 06` 或整本 `.bib`）**：
   - **默认常驻核心输入（仅 4 份轻量文件）**：在同一个会话上下文中保持已拍板的 **`08_paper_outline.md`（含统一符号表与事实映射）**、**`07_exp_results.md`**、**`search_logs/stage8_writing_conventions.md`** 与单行文献索引 **`paper/cite_keys.md`** 全局可见，保证跨章节术语与伏笔连贯且免读数百行 `.bib` 源码；
   - **按需局部查阅（JIT On-Demand，绝不强制预塞全文）**：`04_handoff.md`、`05_pilot_report.md`、`06_exp_plan.md`、`figures/figure_plan.md`、`02_paper_map.md`、`experiments/methods/*.py` 及 `papers/<slug>/index.md` 均保存在工作区磁盘——**仅当撰写某段具体公式推导、核对代码细节或补充特定基线设置需要查证时，再去按需局部读取对应片段**，不要在开局一股脑全塞进上下文（同时避免将 `04_handoff.md` 中已被先导阶段砍除的早期废案名称带回正文）。
2. **推荐内部落笔次序（先定内核事实与标签，再收束高层立论）**：
   - **① `sections/03_method.tex`**：逐公式核对 `05_pilot_report.md` 最终锁定规格与 `experiments/methods/*.py` 真实代码实现，做到“先形式化定义问题与符号 → 阐述核心模块设计动机 + 数学方程 + 物理/几何直觉解释 → 复杂度或性质简析”，锁定所有 `\label{eq:...}` 与算法框；
   - **② `sections/04_experiments.tex`**：依据 `06_exp_plan.md` 与 `07_exp_results.md` 展开实验设置、主表对比、去混杂消融、内部机制探针与计算/显存开销对账，诚实交代适用边界与负面发现，锁定所有 `\label{tab:...}` 与 `\label{fig:...}`；
   - **③ `sections/02_related_work.tex`**（按 `stage8_writing_conventions.md` 决定置于 Intro 后或 Experiments 后）：按子主题连贯成段，每小节收尾清晰点明本文与最近邻方法在假设前提或机制上的本质差异；正确区分行内主语引用 `\citet{key}` 与括号引用 `\citep{key}`；
   - **④ `sections/01_intro.tex` → `05_conclusion.tex` → `00_abstract.tex`（及可选 `99_appendix.tex`）**：直接锚定前面已写实的公式、表格与实验数字撰写引言漏斗、贡献点与摘要，从根源上杜绝“引言乱立 Flag、后文接不住”；
   - **Figure 1（方法架构图）预留**：若用户计划在初稿 PDF 产出后使用外部 `Sivia` 技能生成高清方法架构图，可在对应章节先放置尺寸得体的纯 LaTeX `fbox`/TikZ 结构占位框与完整学术 Caption（或暂不插空图），确保初稿版面预估真实准确。
3. **硬性学术文风红线**：
   - **严禁手敲任何不在 `paper/cite_keys.md`（即 `paper/references.bib`）中的 `\cite` 键名**（若写作中发现确需补引某篇关键文献，必须先调 `python scripts/bib_tool.py add` 验证入库后再引用）；
   - **拒绝碎片化列表堆砌**：除 Introduction 末尾贡献点汇总外，正文分析一律采用逻辑连贯的学术自然段；
   - **清零内部流程黑话与 AI 八股词**：严禁出现 `Gate 0`、`Stage 7B`、`07_exp_results.md`、`ledger.jsonl`、`Baseline-Clean` 等内部词汇；严禁滥用 `delve`、`pivotal`、`testament`、`tapestry`、`paradigm shift`、`realm` 等 AI 套话。

---

## 四、Step 4：运行初编确定性自检，交付首版 `paper/main.pdf` 并提示清窗

依次运行文献离线校验与 6 门禁编译体检：
```bash
python scripts/bib_tool.py verify --bib workspaces/<project>/paper/references.bib --tex-dir workspaces/<project>/paper --offline
python scripts/audit_paper.py audit --paper-dir workspaces/<project>/paper --workspace workspaces/<project>
```
- 逐项清零编译语法错、未定义引用 `[?]` / `??`、`% @evidence` 数值偏差与严重超宽 `Overfull \hbox`（如宽表超宽可改用 `\small`、精简表头缩写或合理使用 `\resizebox{\linewidth}{!}{...}`）；
- 确认 `paper/main.pdf` 完整生成且门禁 `PASS` 后，向用户汇报初稿就绪，**主动建议用户执行 `/compact` 或开启新会话窗口进入 Stage 10（`skills/paper-stage10-polish/SKILL.md`）** 执行可选 `Sivia` 架构图制作、引用蕴含盲审与视觉排版终修。
