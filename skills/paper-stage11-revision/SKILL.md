---
name: paper-stage11-revision
description: Stage 11 of ResearchFlow Paper Synthesis. Cross-checks multi-source external AI or peer reviews against local .tex, targeted rendered page PNGs, experiment .py code, raw telemetry JSONs, and verified literature, synthesizes a 4-bucket triage table and 3-tier ROI revision plan (10_revision_plan.md) for user sign-off, and executes experiment-first / style-locked LaTeX revisions.
---

# Stage 11 — 外部多源审稿实证核查与分档论文修订 (`paper-stage11-revision`)

当 Stage 10 交付 `paper/main.pdf` 后，用户常将 PDF 发给多个外部强模型或审稿工具（如 Gemini、GPT、Grok、Stanford Paper Review，或真实会议审稿人）汇总为 `workspaces/<project>/external_reviews.md`。本技能充分发挥宿主 LLM 的跨文件推理能力，**先对多源审稿意见做“去幻觉客观核查 + 四类归并 + 三档高性价比规划”，经用户一句话拍板后，再复用现成确定性工具链闭环落地**。

> **上下文卫生建议**：推荐在**新会话窗口或执行 `/compact` 清空长历史后**启动本阶段（只有当当前窗口已堆积大量历史日志且未清窗时，才派发一次性 `self` 子智能体代为执行 Step 1 核查落盘）。

---

## 一、Step 1：五源事实交叉核查、四类归并表单与停顿拍板（⏸️ 强制停顿节点）

**绝对禁止对外部 AI 审稿意见照单全收或仅按提及票数盲目排优！** 读取 `external_reviews.md`（或用户指定的审稿文件）后，并行对照本工作区 **5 类真实材料** 逐条验真：

1. **五源本地实证交叉质证**：
   - **① 查文稿与表格源码（`paper/sections/*.tex`, `tables/*.tex`）**：核对概念定义顺序、公式记号、定性措辞（如是否误写 `monotonically`、硬件上限口径）与表格聚合范围脚注；
   - **② 按需查被点名的渲染页图（`paper/page_previews/page-*.png`）**：**仅读取审稿意见点名涉及的那几页 PNG**（切勿无差别全读整本页面图），既抓真实图文错位（如曲线起点数值与正文不符、`cleveref` 印错定理名、公式题号掉行），又当场戳破 PDF/OCR 倒看数字或把页眉当重复标题的审稿幻觉；
   - **③ 查真实实验源码（`experiments/*.py`）**：遇到公平性、初始化、统计口径或训练耗时质疑时，**直接查 `.py` 代码而非盲信自己写的附录**——既防“附录写错自己代码白白招黑”，也能揪出如微批次内重复计算静态算子等纯工程低效；
   - **④ 挖盘上现成原始数据与存量权重（`experiments/results/*.json`）**：优先排查 JSON / 遥测日志里**其实已经跑完落盘、只是未放进论文**的消融列与逐层指标（零算力即可直接破案补表），并确认是否有存量合并权重可做几分钟纯推理补测；
   - **⑤ 查文献溯源锁（`bib_provenance.json`）、`main.bbl` 与外部竞品验真**：核对 `bib_provenance.json` 识别审稿模型因知识截止日期落后产生的“未来编号错觉”；对审稿人点名漏引的陌生近期工作执行 1–2 次联网检索核实真伪与具体任务设定；顺手扫一眼 `main.bbl` 有无作者名切裂或重复会议名等渲染脏字。
2. **落盘直观决策表单 `workspaces/<project>/10_revision_plan.md`（参照 `templates/10_revision_plan.md`）**：
   - **零、审稿源画像与故事线诊断**：速览各审稿源评分倾向，审视是否因支线故事喧宾夺主或把“帕累托权衡”写成“全面解决三难问题”招致集中火力；
   - **一、多 AI 共识核心问题**：审稿必打靶点（对既可“收缩主张口径”又可“补跑实验”的条目明确列出两条路径与成本）；
   - **二、少数/单个 AI 精准抓出的隐蔽实锤问题**：**严防 `1/N` 高价值单点发现被票数淹没**（图文/文码出入、深层理论动力学缺口、盘上现成数据破案及自检 `.bbl`/引用微瑕）；
   - **三、视角偏激 / 过度索求型建议**：严守 `AGENTS.md` 奥卡姆剃刀反缝合铁律，**拒绝盲目重跑全矩阵百组种子，更拒绝为迎合审稿人往干净方法上硬缝外挂路由或新 Loss**，归入 Related Work 辨析、Limitations 或最小核心子集；
   - **四、经核实的单个 AI 幻觉 / 误读 / 过时知识**：附精确 `文件:行号` / `page-XX.png` / JSON 反证，默认**直接驳回不改**（仅当原文位置过偏易致人类审稿人同样看漏时，补 1 句显性路标）；
   - **五、三档高性价比修改路线图**：按 **第一档（零算力必改：清零硬伤 + 调叙事/补推论 + 填盘上已有数据）**、**第二档（极低算力高回报：<1–2h GPU 修纯工程低效重测耗时 / 存量权重补测）**、**第三档（中等算力冲高分：最小反事实机制消融 / 核心方法补种子）** 汇总。
3. **停顿等待用户拍板**：向用户清晰展示核查表单与三档建议，等待用户一句话拍板要改的档位与具体条目。

---

## 二、Step 2：按拍板范围“先实验、后文稿”执行与双门禁交付（零新增轮子）

若用户拍板包含实验修改，**必须等实验结果全部落盘定型后再统一修改 LaTeX，避免反复折腾版面**：

1. **实验端增量闭环（若勾选第二/三档实验项）**：
   - **纯工程等价优化（如加每步权重缓存消除微批重复计算）**：先写 2–3 步单测验证新旧实现前向输出与反向梯度严格浮点等价（`atol <= 1e-5`），即可将新 commit 记入 `compatible_commits` **100% 保留 `ledger.jsonl` 原有精度账本**，仅重跑计时剖析条件；
   - **新增机制对照或补充种子**：严禁写脱离账本的临时野脚本凑数！复用只读 `eval_harness.py`（保持指标口径一致，旧条件自动幂等跳过），按 Stage 7 规范更新 `exp_manifest.json` → `run_matrix.py estimate` 确认卡时 → 更新 `audit_lock.json` → `remote_gpu.py` + `exp_dashboard.py`（**严禁自挂 `schedule` 定时器**）跑完拉回 → 通过 `audit_exp.py --replot --strict-provenance --require-table-evidence` 更新 `07_exp_results.md`（若编码排障日志较重，可提示 `/compact` 后再改论文）。
2. **LaTeX 文稿与文献精准修订（严守防改坏红线）**：
   - **真文献入库**：补引文献一律调 `python scripts/bib_tool.py add --bib workspaces/<project>/paper/references.bib --id "..."` 入库并刷新 `cite_keys.md`，严禁手敲 BibTeX；
   - **局部手术与全文一致性横扫**：先更新 `paper/tables/*.tex`（新增实验数值强制附 `% @evidence:path#key`），再局部修改 `paper/sections/*.tex`（严禁整文件重写导致细节缩水）；**凡修改了数值、基准数或降级了定性词（如删 `monotonically`、改 `beats MTL`），必须跨 `Abstract / Intro / Method / Exp / Conclusion / 图表 Caption / Appendix` 全文检索同步清零旧表述**；
   - **合法控页（严守 `paper/AGENTS.md`）**：若新增补引、Remark 或分析导致正文超出会议 `rf:body_end` 页数上限，精炼冗余词句或将扩展表/完整推论证明下沉至 `sections/99_appendix.tex`，**绝对禁止使用 `\vspace{-...}` 或篡改 `.sty/.cls/.bst`**。
3. **确定性双门禁与变动页视觉复核交付**：
   ```bash
   python scripts/bib_tool.py verify --bib workspaces/<project>/paper/references.bib --tex-dir workspaces/<project>/paper --workspace workspaces/<project>
   python scripts/audit_paper.py audit --paper-dir workspaces/<project>/paper --workspace workspaces/<project> --render-pages --dpi 150 --out workspaces/<project>/09_paper_audit.md
   ```
   - 确认双 `PASS` 后，按需查看本轮发生变动的页面及 `rf:body_end` 末页 `page-*.png`（或派生隔离 `Visual Layout Inspector Subagent`），核实新改公式无掉号超宽、表格无越界、末页留白匀称；
   - 在 `10_revision_plan.md` 中勾选已完成条目并附上修改坐标，向用户交付新版 `paper/main.pdf`（仅当用户明确要求撰写正式会议投稿 Rebuttal 时，才基于核证记录额外导出点对点审稿回复稿）。
