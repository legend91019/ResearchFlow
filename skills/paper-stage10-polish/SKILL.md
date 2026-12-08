---
name: paper-stage10-polish
description: Stage 10 of ResearchFlow Paper Synthesis. Orchestrates the practical 3-step human-in-the-loop Sivia architecture figure workflow (Agent generates Sivia production prompt from draft PDF -> User generates raster image in web UI with iterative prompt tuning -> Agent reconstructs editable fig1_overview.pptx via Sivia for fine-tuning and vector PDF backfill), verifies official native .bib authenticity and Claim-Citation entailment, runs isolated blind & visual layout subagent audits, and delivers review-ready paper/main.pdf (v1).
---

# Stage 10 — 人机接力 `Sivia` 架构图、官方 `.bib`/事实双盲审与出厂视觉定稿 (`paper-stage10-polish`)

本技能对 Stage 9 初编通过的 `paper/main.pdf`（`v0`）执行送审前的最后一公里打磨：**落地高成功率的“Agent 出 `Sivia` 提示词 → 用户网页端生图调优 → Agent 转可编辑 `.pptx` 微调回填”三步架构图闭环、官方原生 `.bib` 防缝合怪复核、引用原句与真实摘要蕴含盲审，以及隔离子智能体逐页视觉巡检**，交付可直接送交外部多渠道 AI / 同行审稿的定稿 **`paper/main.pdf`（`v1`）**。

---

## 一、Step 1：人机协同三步接力制作 `Sivia` 方法架构图（Figure 1）

编码智能体终端直接调生图接口往往效果不稳定且难控细节，而网页端多模态生图质量显著更高。因此，当搭配外部 **[Sivia](https://github.com/exsinger-hub/Sivia)** 制作方法原理图 / 模型架构图时，标准采用以下 **三步人机接力闭环**：

1. **Step 1A — Agent 读初稿按 `Sivia` 规范生成生产级长提示词（`design-scientific-figure` `prompt-only`）**：
   - Agent 读取 Stage 9 编译出的完整初稿 **`workspaces/<project>/paper/main.pdf`**（以及 `sections/03_method.tex`、`experiments/results/paper_numbers.json`）；
   - 严格遵循 `Sivia` 的 `design-scientific-figure` 模板规范：选定匹配论点的完整 Overview 模板，逐区域精确定义数学符号（与 `03_method.tex` 100% 一致）、数据/梯度流向、内嵌定量指标（必须取自 `paper_numbers.json` 已核实口径）及禁画负路径（`negative_paths`，如禁画伪实验热力图或未实现的稠密矩阵）；通过模板非空白字符长度校验后，落盘 **`workspaces/<project>/figures/sivia_design_spec.json`** 与 **`workspaces/<project>/figures/sivia_production_prompt.txt`**；
   - 向用户呈现提示词文件与简明构图分区说明，**停顿请用户复制提示词到生图效果最佳的网页端（如 ChatGPT / Gemini 网页版）生成架构图位图**。
2. **Step 1B — 用户网页端生图发回 ↔ Agent 迭代调词闭环（`⏸️` 视觉构图锁定节点）**：
   - 用户将网页端生成的图片发回对话窗口：
     - **若构图或科学细节不满意**：用户直接指出不满意点（如局部拥挤、箭头回路绕乱、符号写错、配色失衡），Agent 在保持已认可区域不变的前提下定向修订 `sivia_production_prompt.txt`（再次校验完整长度，绝不偷懒改成三行简短增量指令）供用户重新生图；
     - **若整体构图满意**：明确锁定视觉构图，经用户确认后进入下一步可编辑 PPTX 重建。
3. **Step 1C — Agent 调 `Sivia` 重建可编辑 `.pptx` → 人机微调 → 导出矢量 `fig1_overview.pdf` 回填**：
   - Agent 调用 `Sivia` 的 `recreate-scientific-figure`（配合 PowerPoint / WPS `edit-powerpoint-live` 或 `draw.io` 后端）将获批位图逐面板重建为**原生可编辑形状、连接线与独立数学文本框**；
   - **永久归档可编辑源文件**：将生成的 **`workspaces/<project>/figures/fig1_overview.pptx`**（或 `.drawio`）保存在工作区 `figures/` 下（后续 Stage 11 万一调整核心统计口径或符号，可直接打开源文件秒改重导，告别“死图没法改字”！）；
   - 由人类作者在 PowerPoint 中（或协同 Agent）做最后的公式上下标字号、对齐微调后，导出高清矢量 **`workspaces/<project>/paper/figures/fig1_overview.pdf`**，替换 `sections/*.tex` 中的 Figure 1 占位框。
   - *（无 `Sivia` 时的无阻断回退：若环境未装 `Sivia` 且用户无需外部制图，可编写清爽原生 TikZ / 矢量结构图或放入用户自备插图，绝不阻塞后续核验。）*

---

## 二、Step 2：官方原生 `.bib` 清洗核验与引用-摘要配对抽取

1. **确保 `.bib` 100% 源自官方原生条目（必要时执行 `rebuild`）**：
   - 若 `references.bib` 中存在早期混入的非规范条目，可运行 `python scripts/bib_tool.py rebuild --bib workspaces/<project>/paper/references.bib` 直取官方原生 `.bib`（遇百人团队报告生成的 `PLACEHOLDER_GOOGLE_SCHOLAR` 占位符，请用户贴入 Google Scholar `.bib` 并标 `% [manual_bib]`，切勿在条目外写含 `@` 的 `% @...` 注释，并核对模型代际防聚类串版）。
2. **执行多源不短路防“缝合怪”校验与引用原句抽取**：
   ```bash
   python scripts/bib_tool.py verify \
     --bib workspaces/<project>/paper/references.bib \
     --tex-dir workspaces/<project>/paper \
     --workspace workspaces/<project> \
     --out workspaces/<project>/search_logs/bib_verify_report.md \
     --extract-claims workspaces/<project>/search_logs/citation_claims_extract.md
   ```
   - 凡检出 `METADATA_MISMATCH`（真作者+假标题/错年份缝合怪）或未替换占位符，必须查证修正直至 `PASS`。

---

## 三、Step 3：派发隔离 `Claim, Citation & Anti-Self-Own Blind Auditor` Subagent

派生**零历史包袱的独立审查子智能体**（严禁主窗口自己给自己走过场打分），读取 `paper/main.tex`、`paper/sections/*.tex`、`paper/tables/*.tex`、`07_exp_results.md` 与 `search_logs/citation_claims_extract.md`，输出 **`workspaces/<project>/search_logs/stage10_paper_review.md`**：

1. **Citation-to-Claim 语义蕴含逐条核查**：逐句比对正文 `\cite*{key}` 声称的内容与该文献真实摘要（及本地 `notes.md`），揪出“乱贴金”、曲解前人机制或对强邻竞品仅丢裸 `\citep` 未写 1 句机制边界对比的段落。
2. **Claim-to-Evidence 事实边界 & 反“防御性自爆（Self-Own）”双向审查**：
   - 既抓“把局部优势吹成无条件普适突破”的过度吹牛（Overclaiming）；
   - 也抓拉低审稿印象分的**防御性自爆（Self-Own）**——排查 `Abstract / Intro` 结尾是否有道歉尾巴、正文是否有 `"rather than a causal proof"` 自残免责句、`Limitations` 是否写成了 `(1)–(4)` 未跑实验扣分清单、`Method` 是否堆砌了底层缓冲常数、图注是否刷满多余 `(seed=42)`，以及正文是否丢出了指向 12 页截断线后的未定义符号。
3. **文稿逻辑与可操作精修清单**：定位数学符号未定义先使用、分号前后多基线并列主语归属不清、生硬过渡与残留 AI 套话，给出精确到文件行号的改写建议。

---

## 四、Step 4：局部精修、隔离子智能体 `page-*.png` 视觉巡检与送审稿交付

1. **受控局部精修四不准**：
   - 依据 `stage10_paper_review.md` 局部修改 `paper/sections/*.tex`：① 严禁整文件重写导致篇幅坍缩；② 严禁脱离 `paper_numbers.json` 心算篡改实验数值；③ 严禁手敲未核实 `.bib`；④ 严禁触碰 `.sty/.cls/.bst` 或写 `\vspace{-...}`（控页一律靠精炼套话、消除段末 1–3 词孤行或次要细节下沉附录）。
2. **四向数值一致性 + `pdftoppm` 逐页光栅化与隔离式视觉版面巡检（主窗口零大图堆积！）**：
   - 运行六门禁（含 Gate 2B 裸数字漏标、同列切片混用、`\cref{tab:...}` 数值反查与 **`fig1_overview.pdf` 内嵌数字核对**）及页面渲染：
     ```bash
     python scripts/audit_paper.py audit \
       --paper-dir workspaces/<project>/paper \
       --workspace workspaces/<project> \
       --render-pages --dpi 150 \
       --out workspaces/<project>/09_paper_audit.md
     ```
   - **主窗口零大图堆积原则**：派生一次性隔离 **`Visual Layout Inspector Subagent`** 在子窗口内逐页查看 `paper/page_previews/page-*.png`（重点核查 `Figure 1` 清晰度与字号、长公式掉号、宽表/图例文字重叠碰撞、浮动体漂移留白，以及 `rf:body_end` 末页双栏收尾平衡），输出 15–30 行精简文字诊断单 **`search_logs/stage10_layout_audit.md`** 供主窗口定点微调。
3. **出厂全绿交付（`main.pdf` v1）与 Stage 11 衔接**：
   - 微调后重跑 `bib_tool.py verify --offline` 与 `audit_paper.py audit` 确认双 `PASS` 且 0 关键数值错位告警；
   - 更新 **`workspaces/<project>/09_paper_audit.md`**，向用户交付可直接送审的 `paper/main.pdf`（`v1`）。
   - *后续多源外审衔接*：用户将 `paper/main.pdf` 发往各外部 AI 审稿渠道或同行评审并汇总为 `workspaces/<project>/external_reviews.md` 后，建议执行 `/compact` 或新开干净会话进入 **Stage 11（`skills/paper-stage11-revision/SKILL.md`）** 启动轻量快照保护与“每次 1–2 题”受控精修闭环。
