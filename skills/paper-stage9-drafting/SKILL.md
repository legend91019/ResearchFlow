---
name: paper-stage9-drafting
description: Stage 9 of ResearchFlow Paper Synthesis. Initializes SHA-256 style-locked conference LaTeX templates, builds a single derived-number JSON registry (banning LLM mental arithmetic across plots, tables, and prose), writes coherent modular sections/*.tex in a lean 4-file context with anti-self-sabotage writing guardrails and a realistic Figure 1 placeholder, and compiles a verified draft paper/main.pdf (v0).
---

# Stage 9 — 模板锁定、单一数值源构建、模块化 `.tex` 撰写与初稿编译 (`paper-stage9-drafting`)

本技能承接经用户拍板的 `08_paper_outline.md`、`search_logs/stage8_writing_conventions.md` 与已核实的 `paper/references.bib`，从源头建立**图表与正文共用的唯一数值账本**，在**同一个精简统一上下文**中完成模块化多文件 LaTeX 撰写，并通过确定性编译自检产出完整可读的首版 `paper/main.pdf`（`v0`，供 Stage 10 `Sivia` 读文生成架构图提示词）。

---

## 一、Step 1：初始化目标会议模板与官方样式防篡改锁

1. **初始化内置模板或自定义会议/期刊模板**：
   - 使用内置模板（`neurips` / `iclr` / `icml` / `cvpr` / `acl` / `arxiv`）：
     ```bash
     python scripts/audit_paper.py init-template --workspace workspaces/<project> --venue <venue>
     ```
   - 若用户指定其他期刊/会议模板（如 AAAI、KDD、IEEE TPAMI、ACM）：引导或确认官方模板包已放入 `workspaces/<project>/paper/custom_template/`，运行 `--venue custom --max-body-pages <N>`，参照其官方样例 `.tex` 配置 `paper/main.tex` 导言区，正文统一通过 `\input{sections/...}` 组织。
2. **严守 `paper/AGENTS.md` 防 Desk-Reject 排版红线**：
   - **绝对禁止修改任何 `.sty`、`.cls`、`.bst` 文件**（受 `.template_lock.json` SHA-256 硬校验保护）；
   - **绝对禁止使用 `\vspace{-...}`、篡改 `\baselinestretch` / `\linespread`、在会议模板中私加 `geometry` 等违规缩版手段**；
   - **保留 `main.tex` 中参考文献之前的 `\label{rf:body_end}` 锚点**，用于精确核定正文页数。

---

## 二、Step 2：构建唯一派生数值账本（`paper_numbers.json`）、`% @evidence` 三线表与实验图适配

**绝对禁止 LLM 在撰写正文或图注时凭心算编造涨点差值、加速比、单位换算或混用不同聚合切片！**

1. **前置生成图表与文稿共用的唯一数值事实源（`experiments/results/paper_numbers.json`）**：
   - 编写并运行确定性汇总脚本（如 `experiments/build_paper_numbers.py`），从原始 `experiments/results/` 一次性计算并导出：
     ① 全部主表与附表的均值/标准差单元格数值；
     ② **正文与摘要拟引用的全部派生指标**（涨点差值 `pp`、端到端/单步加速比 `×`、基础能力留存率 `%`、统一二进制 `MiB/GiB` 状态开销、逐题配对 McNemar / Bootstrap 显著性 $p$ 值）；
   - **键名强制显式编码基准与聚合切片（防切片错配）**：例如严格区分多序均值 `long15_o456.down_loss_start` 与单序 `long15_o4_only.down_loss_start`，区分 `trace.dW_fro` 与 `long15.dW_fro`；
   - **同源绑定**：`experiments/plots/plot_*.py` 绘图脚本与 `.tex` 中的 `% @evidence:` 标签**必须同源读取这份 JSON**（后续 Stage 11 一旦更新实验或切换口径，重跑 `build_paper_numbers.py` + `plots/*.py` 即可让 `audit_paper.py` 自动揪出全书所有未同步的旧数字！）。
2. **生成零抄写错误的 `paper/tables/*.tex`**：
   - 严格对齐 `stage8_writing_conventions.md` 中同方向锚点论文的 `booktabs` 表风（列分组 `\cmidrule(lr)`、均值 $\pm$ 标准差、最优 `\textbf` / 次优 `\underline`，内部未恢复消融行与外部已发表基线用 `\midrule` 清晰分隔）；
   - **强制数值溯源与列口径一致**：表格数据单元格及正文核心经验数字行尾统一附上 `% @evidence:<相对工作区路径>#<json_key>`（注意换行括号后紧贴写 `(%` 防多余前导空格）；同一列若某行特殊基线仅跑单序（如 `o4_only` 混入 `o456` 列），**必须显式标注 `†` 脚注**（`audit_paper.py` Gate 2B 会自动拦截无角标的列内切片混用）。
3. **实验数据图单/双栏版式微调（零硬编码）**：
   - 将 `workspaces/<project>/figures/*.pdf` 同步至 `paper/figures/`（优先矢量 `.pdf`）；若图例仍为内部工程代号（如 `vr_sketch_mlora_qr`），在 `plots/*.py` 中统一替换为与正文/表格 100% 一致的学术命名（`Blast Radius = NONE`）。

---

## 三、Step 3：精简 4 文件常驻上下文撰写 `paper/sections/*.tex`（内嵌反“自爆”文风护栏）

1. **上下文分层控制（严禁整本 `.bib` 或早期废案污染主窗口）**：
   - **默认常驻核心输入（仅 4 份轻量文件）**：`08_paper_outline.md`（含统一符号表与事实映射）、`07_exp_results.md`、`search_logs/stage8_writing_conventions.md` 与单行文献索引 `paper/cite_keys.md`；
   - **按需局部查阅（JIT On-Demand）**：`04 / 05 / 06`、`experiments/methods/*.py` 及 `papers/<slug>/index.md` 仅在核对具体公式推导或代码超参时按行号局部读取，严禁把早期已砍除的废案名称带回正文。
2. **推荐内部落笔次序与 Figure 1 真实占位**：
   - **① `sections/03_method.tex` → ② `sections/04_experiments.tex` → ③ `sections/02_related_work.tex` → ④ `sections/01_intro.tex` → `05_conclusion.tex` → `00_abstract.tex`（及 `99_appendix.tex`）**，先定公式、图表 `\label` 与精确 `% @evidence` 数字，再写引言贡献点与摘要，根绝“引言乱立 Flag、后文接不住”；
   - **Figure 1（方法架构图）真实尺寸占位**：在对应章节先放置高度逼近真实架构图的清爽 `fbox`/TikZ 占位框与完整学术 Caption，既保证初稿正文页数（`rf:body_end`）预估真实可靠，又让编译出的 `paper/main.pdf`（`v0`）直接成为 Stage 10 `Sivia` 读文出图的完整输入稿。
3. **硬性学术文风与反“防御性自爆（Self-Own）”红线**：
   - **严禁手敲未入库引用 & 清零内部黑话/AI 套话**：新引文献必先走 `bib_tool.py add`；严禁残留 `Gate 0`、`Stage 7B`、`Baseline-Clean` 等内部代号与 `delve / pivotal / tapestry / realm` 等 AI 八股词；
   - **黄金区禁负向收尾 & 正向界定范围**：严禁在 `Abstract` 或 `Introduction` 结尾挂道歉尾巴，禁用 `"rather than an isolated causal proof"` 等自我拆台免责句（改用正向确立的实证边界陈述）；
   - **`Limitations` 禁列未跑实验清单**：写成 1 段 3–4 句连贯的方法论假设边界与理论扩展方向，严禁列成 `(1)(2)(3)(4)` 未跑数据集自爆清单喂给审稿人扣分；
   - **底层工程旋钮与种子号下沉附录 & 抗 12 页 PDF 截断**：流式缓冲行数、子采样上限与确定性种子说明统一归口附录复现节（勿堆进 `Method` 正文，更勿在正文每张图注重复刷 `(seed=42)`）；正文引用附录推论或复杂度时，必须行内带 1 句核心定义或闭式算式摘要，严禁丢出指向 12 页后的孤立未定义符号（如 `1+ε`）。

---

## 四、Step 4：运行初编确定性六门禁 + 四向数值自检，交付初稿 `main.pdf` (v0) 并提示清窗

依次运行文献离线校验与六门禁（含 Gate 2B 四向数值与切片一致性）体检：
```bash
python scripts/bib_tool.py verify --bib workspaces/<project>/paper/references.bib --tex-dir workspaces/<project>/paper --offline
python scripts/audit_paper.py audit --paper-dir workspaces/<project>/paper --workspace workspaces/<project>
```
- 清零编译错误、未定义引用 `[?]` / `??`、`% @evidence` 数值偏差、裸经验数字漏标、列内切片混用、`\cref{tab:...}` 错指及严重 `Overfull \hbox`；
- 确认 `paper/main.pdf`（`v0`）完整生成且门禁 `PASS` 后汇报初稿就绪，**主动建议用户执行 `/compact` 或开启新会话进入 Stage 10（`skills/paper-stage10-polish/SKILL.md`）** 完成人机接力 `Sivia` 架构图制作、引用蕴含盲审与视觉排版定稿。
