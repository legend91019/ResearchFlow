# LaTeX 论文模板与防 Desk-Reject 排版红线 (templates/latex/AGENTS.md)

当你在 `templates/latex/` 或课题工作区 `workspaces/<project>/paper/` 下初始化、撰写或修改 LaTeX 论文时，**必须无条件遵守以下红线**（由 `scripts/audit_paper.py` 强制校验）：

---

## 一、官方样式完整性与防 Desk-Reject 铁律

1. **绝对禁止修改任何 `.sty`、`.cls`、`.bst` 官方宏包文件**
   - `audit_paper.py init-template` 会在 `paper/.template_lock.json` 中记录所有官方样式文件的 SHA-256 哈希。任何对样式文件哪怕 1 个字节的篡改（如偷改页边距、删行号尺、改段间距宏）都会被直接阻断。
2. **绝对禁止使用触发顶会 Desk-Reject 的缩版黑魔法**
   - **禁止负间距**：严禁在正文、标题、图表、公式前后写 `\vspace{-...}` 或 `\vspace*{-...}`；
   - **禁止压行距与页边距**：严禁写 `\renewcommand{\baselinestretch}{<0.98}`、`\linespread{<0.98}`，在固定会议模板（`neurips`、`iclr`、`icml`、`cvpr`、`acl`）中严禁私自加载 `geometry` 宏包或使用负值 `\addtolength` / `\setlength` 偷扩版心；
   - **禁止违规缩小字号**：严禁缩小正文基准字号或将参考文献缩到会议允许的最小字号以下（如普通表格可用 `\small`，过宽多列表格优先精简列头或使用 `\resizebox{\linewidth}{!}{...}`，同时确保缩放后文字依然清晰可读）。
3. **合法控页原则与 `\label{rf:body_end}` 锚点**
   - 保留 `main.tex` 中紧靠参考文献之前的 `\label{rf:body_end}` 锚点（不得删除或移到参考文献之后），供 `audit_paper.py` 从 `.aux` 中精确核定**正文页数**（不含 References 与 Appendix）。
   - 若正文超出目标会议页数上限（如 ICML/CVPR/ACL 8 页、NeurIPS 9 页、ICLR 10 页），**唯一合法的做法是删减啰嗦套话、精炼段落表述，或将完整定理证明、次要消融扩展表、超参细节移入文末 `\appendix`**。

---

## 二、内置模板年度换届更新与自定义会议/期刊适配

1. **内置模板清单（`templates/latex/<venue>/`）**
   - `neurips`（单栏，默认正文上限 9 页）、`iclr`（单栏，默认正文上限 10 页）、`icml`（双栏，默认正文上限 8 页）、`cvpr`（双栏，默认正文上限 8 页）、`acl`（双栏，默认正文上限 8 页）、`arxiv`（清爽单栏预印本，无硬页数限制）。
   - **投稿模式切换**：内置 `main.tex` 默认开启便于本地审阅排版的 `preprint` / `pagenumbers` 选项；正式盲审投稿前，按注释切换回匿名盲审选项（如 `\usepackage{neurips_2026}`、`\usepackage{icml2026}`、`\usepackage[review]{acl}`、`\usepackage[review]{cvpr}`、注释掉 `\iclrfinalcopy`）。
   - **年度更新**：当会议发布新一年样式（如 `icml2027.sty`）时，直接替换对应子目录下的 `.sty/.bst` 并更新 `main.tex` 中的宏包名即可，无需改动任何 Python 工具脚本。
2. **自定义会议/期刊模板接入（`--venue custom`）**
   - 若投稿其他会议或期刊（如 AAAI、KDD、IEEE TPAMI、ACM、Elsevier），将用户下载的官方模板文件放入 `workspaces/<project>/paper/custom_template/`，运行：
     ```bash
     python scripts/audit_paper.py init-template --workspace workspaces/<project> --venue custom --max-body-pages <N>
     ```
   - 阅读 `custom_template/` 中的官方样例 `.tex`，将其 `\documentclass`、必需宏包、作者块与 `\bibliographystyle` 整理为 `paper/main.tex` 入口，正文继续通过 `\input{sections/...}` 模块化组织，严禁改动原 `.cls/.sty/.bst`。
