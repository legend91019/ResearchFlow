# 09 Paper Fidelity, Citation & Layout Audit Summary — <论文标题>

- **审计日期**：YYYY-MM-DD
- **目标会议模板**：`<venue>` | **主入口**：`paper/main.tex` | **编译产物**：`paper/main.pdf`
- **正文页数 / 会议上限**：`<body_pages> / <max_body_pages>` 页（总页数含参考文献与附录：`<total_pages>` 页）
- **确定性工具门禁状态**：
  - `bib_tool.py verify`：**`PASS`**（已核实 `.bib` 条目 `<M>` 篇，零未定义引用，零缝合怪/幽灵条目）
  - `audit_paper.py audit`：**`PASS`**（官方 `.sty/.cls/.bst` SHA-256 锁完好，零违规缩版宏，`% @evidence` 数值核验通过，零严重超宽 `Overfull \hbox`）
- **独立盲审与去 AI 味精修报告**：`search_logs/stage10_paper_review.md`

---

## 1. 四维真实性与合规性核验清单

1. **文献真实性与 Claim-Citation 语义蕴含核查**：
   - 跨库元数据校验结果：`<M>/<M>` 条通过（CrossRef / Semantic Scholar / OpenAlex / arXiv）；
   - 正文引用句与被引文献真实摘要一致性盲审（基于 `search_logs/citation_claims_extract.md`）：`<已审查 N 处引用，修正 K 处措辞或替换更贴切文献>`。
2. **实验数值溯源与 Claim-Evidence 边界审查**：
   - 主表、消融表及正文关键数值 `% @evidence` 核验：`<已核验 X 处数值标签，误差均在容差内>`；
   - 防夸大（Anti-Overclaiming）审查：`<已确认摘要、引言贡献点与实验实证范围严格一致，负面结果与适用前提已在正文/Limitations 如实交代>`。
3. **官方样式锁与真实 PDF 逐页视觉巡检**：
   - `.template_lock.json` 样式文件哈希状态：`完好未改动`；
   - `page_previews/page-*.png` 隔离式多模态逐页版面检查结论（详见 `search_logs/stage10_layout_audit.md`）：`<已由 Visual Layout Inspector Subagent 逐页核查标题、双栏浮动体、三线表边距、图例可读性与末页留白分布>`。
4. **方法架构图（Figure 1）与交付资产状态**：
   - 架构图状态：`<已通过 Sivia 生成并回填 paper/figures/...（可编辑源文件存档于 ...） | 保留矢量图 / 待人工微调>`；
   - 可直投源码目录：`workspaces/<project>/paper/`（含 `main.tex`、`sections/`、`tables/`、`figures/`、`references.bib`）。

---

## 2. 模拟顶会审稿评价与本轮局部打磨记录

- **独立审稿综合评估摘要**：...
- **已完成的分章节局部修订项（未触碰实验数据与官方样式）**：
  1. ...
  2. ...
- **留交人类作者最终把关的微调建议**：
  1. ...
