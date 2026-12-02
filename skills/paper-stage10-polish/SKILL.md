---
name: paper-stage10-polish
description: Stage 10 of ResearchFlow Paper Synthesis. Integrates optional Sivia method-overview illustration from draft PDF, runs multi-source anti-chimeric .bib verification and Claim-Citation entailment extraction, dispatches an isolated Peer-Review & Fact Blind Auditor, inspects rendered PDF page PNGs via pdftoppm, and delivers camera-ready LaTeX + PDF.
---

# Stage 10 — 架构图回填、引用/事实双盲审、PDF 视觉巡检与定稿交付 (`paper-stage10-polish`)

本技能对已跑通初编的 `paper/` 工程执行最后一公里打磨：**衔接 `Sivia` 方法架构图制作、多库防“缝合怪”引用复核、正文引用句与真实摘要的一致性盲审、模拟顶会去 AI 味局部精修，以及基于真实渲染页面图像的版面巡检**，交付可直接投稿或上传 Overleaf / arXiv 的高质量源码与 PDF。

---

## 一、Step 1（推荐交互环节）：基于初稿 `paper/main.pdf` 联动 `Sivia` 制作方法架构图

1. **优先推荐搭配外部 [Sivia](https://github.com/exsinger-hub/Sivia) Skill（`design-scientific-figure`）**：
   - 若宿主环境已安装 `Sivia`（或用户明确希望生成出版级 Overview 架构图），引导或调用 `Sivia` 直接读取 Stage 9 编译出的完整初稿 **`workspaces/<project>/paper/main.pdf`**（以及 `experiments/methods/*.py`），生成 Overview 视觉预览供用户审阅；
   - 经用户确认（及按需导出可编辑 `.pptx` / `.drawio` 源文件存档至 `workspaces/<project>/figures/`）后，将最终高清矢量 `.pdf` 或 300+ DPI `.png` 放入 `workspaces/<project>/paper/figures/`，回填替换 `sections/*.tex` 中的 Figure 1 占位框，并核对图中全部数学符号与 `03_method.tex` 完全一致。
2. **无外部生图插件时的无阻断回退**：
   - 若宿主未安装 `Sivia` 且用户暂不需要外部制图，可按用户意愿编写清爽干净的原生 TikZ / 矢量结构图或保留用户自备插图，绝不阻塞后续核验与定稿。

---

## 二、Step 2：运行在线防“缝合怪”文献核验与引用-摘要配对抽取

执行多源不短路文献真实性核验（联查 CrossRef + Semantic Scholar + OpenAlex + arXiv，联合比对**标题相似度 + 作者姓氏重合度 + 年份**），并自动导出全文每一处 `\cite` 所在原句与被引文献真实摘要的对照包：

```bash
python scripts/bib_tool.py verify \
  --bib workspaces/<project>/paper/references.bib \
  --tex-dir workspaces/<project>/paper \
  --workspace workspaces/<project> \
  --out workspaces/<project>/search_logs/bib_verify_report.md \
  --extract-claims workspaces/<project>/search_logs/citation_claims_extract.md
```

- 若检出任何 `METADATA_MISMATCH`（如“真作者 + 假标题 / 错年份 / 错绑 DOI”缝合怪引用）或 `UNVERIFIED_PHANTOM`（幽灵文献），必须通过 `bib_tool.py add` 重新查证真实文献替换，或删除不实引用，直至 `bib_tool.py verify` 返回 `PASS`。

---

## 三、Step 3：派发隔离 `Claim, Citation & Peer-Review Blind Auditor` Subagent

派生**零历史包袱的独立审查子智能体**（严禁由刚写完初稿的主窗口自己给自己打分走过场！），令其读取 `paper/main.tex`、`paper/sections/*.tex`、`paper/tables/*.tex`、`07_exp_results.md` 以及刚生成的 `search_logs/citation_claims_extract.md`，输出 **`workspaces/<project>/search_logs/stage10_paper_review.md`**：

1. **Citation-to-Claim 语义蕴含逐条核查（杜绝虚假乱引与张冠李戴）**：
   - 逐项核对 `citation_claims_extract.md` 中每处 `\cite*{key}` 所在的英文原句与该文献的真实摘要（及本地 `papers/<slug>/notes.md`）：判断被引文献是否**真实研究了该问题、提出了该机制或得出了正文所声称的结论**；凡属“乱贴金”或曲解前人原意的，逐条列出精确 `文件:行号` 与修正建议（改准表述或换引真正对口的已核实文献）。
2. **Claim-to-Evidence 防过度吹牛审查（Anti-Overclaiming）**：
   - 交叉比对 Abstract、Introduction 贡献点、Experiments 结论与 `07_exp_results.md`：严抓“把特定设定下的涨点吹成无条件普适领先”、“隐瞒混杂前提或负面边界（`07_exp_results.md` §5）”等夸大表述。
3. **模拟顶会严苛审稿与文稿级可操作诊断**：
   - 站在目标顶会资深审稿人视角，区分结构性硬伤与文稿表达缺陷，重点揪出：论证逻辑断层、数学符号未定义先使用、段落间生硬过渡、重复啰嗦句式及残留 AI 腔调，给出具体到章节段落的改写指南。

---

## 四、Step 4：按章节局部精修、真实 PDF 逐页视觉巡检与最终交付

1. **受控局部精修四不准（严防整篇重写坍缩）**：
   - 根据 `stage10_paper_review.md` 使用局部编辑工具针对性修改 `paper/sections/*.tex` 具体段落：
     ① **严禁整篇全文件推倒重写**导致细节丢失或篇幅缩水；
     ② **严禁篡改任何实验数值**；
     ③ **严禁手敲未经 `bib_tool.py` 核实的 `.bib` 条目**；
     ④ **严禁触碰官方 `.sty/.cls/.bst` 或添加 `\vspace{-...}` 等违规缩版宏**（若正文超页，通过精炼冗余词句或将次要扩展内容移入 `sections/99_appendix.tex` 解决）。
2. **真实 PDF 逐页光栅化与隔离式多模态视觉版面巡检（告别“只读 `.tex` 伪审稿”与主窗口图片堆积！）**：
   - 先运行带页面渲染的终态确定性审计，将编译后的 `main.pdf` 导出为 `paper/page_previews/page-*.png`：
     ```bash
     python scripts/audit_paper.py audit \
       --paper-dir workspaces/<project>/paper \
       --workspace workspaces/<project> \
       --render-pages --dpi 150 \
       --out workspaces/<project>/09_paper_audit.md
     ```
   - **主窗口零大图堆积原则（Subagent-Isolated Visual Layout Check）**：**严禁在主对话窗口直接连续读取十几张 `page-*.png` 高清大图撑爆多模态上下文**！当 `paper/page_previews/page-*.png` 生成后，派生一次性隔离的 **`Visual Layout Inspector Subagent`**（如 `invoke_subagent(TypeName="self")` 或 `Task`；也可与 Step 3 盲审子智能体合并），在子窗口内逐页查看渲染图像（重点核查正文 `1..rf:body_end` 页及图表所在页）：
     - 标题、长公式、三线表或图片是否冲出单/双栏边距；
     - 浮动体（`figure` / `figure*` / `table` / `table*`）是否漂移错页、挤压正文留出半页空白，或缩至栏宽后图例/坐标轴字号模糊难辨；
     - 正文末页（`rf:body_end` 所在页）是否既符合会议页数上限，又无“整页仅挂两行孤立文字”的失衡留白；
   - 子智能体将具体页码与问题元素写入精简的 **`workspaces/<project>/search_logs/stage10_layout_audit.md`**（仅 15–30 行文字诊断单），主窗口**仅读取该文字清单**定位修改 `.tex` 或 `plots/*.py`（仅在对单个疑难图表复核时至多按需单看那 1–2 页图像）。
3. **终审全绿交付**：
   - 若视觉巡检后做了局部版面微调，重跑一遍 `bib_tool.py verify` 与 `audit_paper.py audit` 确认双 `PASS`；
   - 按 `templates/09_paper_audit.md` 完善 **`workspaces/<project>/09_paper_audit.md`**，向人类研究者交付最终编译好的 `paper/main.pdf`、干净完整的 `paper/` LaTeX 源码目录及审计摘要。
   - *后续迭代衔接*：若用户将 `paper/main.pdf` 送交外部多源 AI 或同行审稿并汇总意见至 `workspaces/<project>/external_reviews.md`，建议执行 `/compact` 或新开清爽会话进入 **Stage 11（`skills/paper-stage11-revision/SKILL.md`）** 完成去幻觉核查与分档修订。
