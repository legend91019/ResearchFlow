---
name: idea-stage2-literature-map
description: Stage 2 of ResearchFlow Ideation. Executes 4-angle deep search (3-tier citation graph, zero-lag arXiv stream, lateral routes, analogous/dual mechanisms, and counter-evidence), runs 2-hop local .bib co-citation radar, performs dynamic L0-L3 paper reading via isolated subagents, and builds a non-strawman 02_paper_map.md.
---

# Stage 2 — 四视角深搜与动态分级建图 (`idea-stage2-literature-map`)

本技能承接 `01_scope.md`，目标不是盲目堆砌论文数量，而是**摸清选定细分线路从 `A → B → C` 的完整机制演进、横向竞争路线、同构/对偶机制与负面反证证据**，产出一份事实与主张严格分离、绝不矮化前人工作的 `02_paper_map.md`。

---

## 一、Step 1：单通四视角深搜 + 并发批量拉取 + 二跳共引补漏（Single-Pass Deep Search & Fetch Subagent）

读取 `workspaces/<project>/01_scope.md` 后，派发**单个**隔离的 `Deep Search & Fetch Subagent` **一气呵成完成“检索 → 初筛审计 → 并发批量解包 → `.bib` 二跳共引雷达补漏”**（严禁拆成“搜索 Subagent → 串行拉取 Subagent”两段接力，也严禁手搓临时 Python 脚本循环串行调用 CLI！若 `01_scope.md` 设有时间截断 `YYYY-MM-DD`，所有 `cite_graph.py` 与 `fetch_paper.py` 命令必须显式附加 `--before-date YYYY-MM-DD`，且严禁查阅或纳入截断日及之后的网页/文献/仓库）：

| 搜索视角 | 具体执行方式（原生并发批处理） | 核心目的 |
| :--- | :--- | :--- |
| **1. 纵向演化与零延迟流** | ① **多种子一次并发建图**：将全部种子论文合并为单条命令 `python scripts/cite_graph.py <seed1> <seed2> ... --direction both --limit 50 --workers 4 --out workspaces/<project>/search_logs/stage2_cite_graph.md --json-out workspaces/<project>/search_logs/stage2_cite_graph.json`（双源合并 + 跨种子自动去重标记共引锚点 + 最新前沿 `C` / 近 1–2 年顶会中坚 `B_recent` / 经典高引 `B_early` 三桶均衡）；<br>② **多路零延迟预印本并发扫描**：单条命令传入多组检索词 `python scripts/cite_graph.py --arxiv-recent "<核心任务词>" --arxiv-recent "<对偶/替代机制词>" --arxiv-recent "<failure/rethinking词>" --days 30 --limit 30 --out workspaces/<project>/search_logs/stage2_arxiv_recent.md` 直连 arXiv API 抓取最近 30 天新预印本 | 理清 `A → B → C` 演进脉络，捕获刚挂出的贴身竞争工作 |
| **2. 横向路线与多渠道搜索** | 用宿主 Web Search 检索同一任务设定下采用其他技术路线的代表工作；**必须覆盖 `OpenReview`（含 Workshop 论文，防漏无 arXiv 版本的强相关工作）及 `ACL Anthology / CVF`**。**检索纪律：合并布尔同义词（如 `(pruning OR simplification OR compression OR merging)`），将全阶段 Web Search 精准控制在 `8–15 次` 高信噪比复合查询内，严禁拆成三四十条近义词重复刷屏** | 看清本路线在全局坐标系中的真实优劣，消除渠道与同义词盲区 |
| **3. 相邻与对偶机制搜索** | 剥离当前业务名词，提炼底层数学/优化/统计机制关键词，**同时检索正向与逆向对偶算子**（例如做“多合一参数吸收”时，同步检索训练期的“一拆多保分布分裂重定位”；做“跨任务记忆治理”时，同步检索“单任务内上下文自适应删压”） | 识别已被相邻场景解决的数学对偶方程或潜在混杂机制 |
| **4. 反证与失效搜索（必做）** | 专门组合 `rethinking OR revisiting OR limitations OR failure OR instability OR illusion` 等词检索 arXiv / OpenReview / Web | 在投入算力前，查明是否已有研究证明该路线存在伪增益、超参脆弱性或更平庸的替代解释 |

### 强制输出：防漏筛审计表（`search_logs/stage2_search_audit.md`）
子智能体完成初筛后挑选约 **15–25 篇**进入论文池，并按 `templates/search_audit.md` 写出审计文件（含 **`临界淘汰审计表 Borderline Excluded Top 5–10`**）。
> **防误杀硬规则**：
> 1. 凡与核心研究问题直接同赛道的**近 3–6 个月新预印本**，严禁以“刚发布、0 引用或无开源代码”为由仅看摘要就打入 `L0` 淘汰池；
> 2. 全栈系统/编解码器管线论文内部常藏有独立的评分或优化算子，初筛拿不准时必须拉取源码看方法章节公式再决定去留。

---

## 二、Step 2：候选分层（L0 → L3）、原生并发批量拉取与 `.bib` 二跳共引补漏

同一 `Deep Search & Fetch Subagent` 将入选论文按角色与初始阅读深度分级（身份不锁死，后续可随时动态升档），并**直接调用 `fetch_paper.py --batch` 一次性并发拉取全部入选论文源码与重点代码仓**：

1. **角色与初始阅读等级分配**：
   - **`Direct Baseline`（严控 1–3 篇，初始定为 `L3` 或 `L2`）**：① 方法逻辑与实验扎实；② **有官方开源代码仓库**（在 batch 清单中填入 `repo` 字段自动浅克隆）；③ 在该细分方向有较好认可度/代表性；④ 发表时间较新（优先近 1–2 年顶会或高关注新工作）。
   - **`Counter-Evidence`（反证/复现/机制剖析论文）与高威胁 `Recent Frontier`（约 5–10 篇，强制至少 `L2`）**：**凡涉及核心理论边界、贴身竞争的近半年新工作或反证研究，必须拉取源码升至 `L2`（含检查 Appendix 中的定理推导与受控对比表）**，严禁停留在 `L1` 或 `L0`。
   - **`Foundational / Survey`（约 3–5 篇，初始定为 `L1`）**：用于锚定 `A → B → C` 的起点定义、标准问题形式化与经典对比基线（若为综述，必须通查 `index.md` 列出的全部附表）。
   - **`Cross-Domain`（可选，默认 0 篇）**：仅当明确需要借鉴相邻数学/系统机制或用户提出时纳入。

2. **写入 `search_logs/stage2_fetch_batch.json` 并一键并发抓取（4 线程并发 + 断点跳过已存在目录）**：
   ```json
   [
     {"arxiv": "2404.12345", "slug": "2024_inflora", "role": "Direct Baseline", "repo": "https://github.com/liangyanshuo/InfLoRA"},
     {"arxiv": "2501.09876", "slug": "2025_recent_comp", "role": "Recent Frontier"},
     {"arxiv": "2410.01122", "slug": "2024_counter_study", "role": "Counter-Evidence"}
   ]
   ```
   ```bash
   python scripts/fetch_paper.py \
     --workspace workspaces/<project> \
     --batch workspaces/<project>/search_logs/stage2_fetch_batch.json \
     --workers 4 \
     --skip-existing
   ```
   （少量无专属 slug/repo 需求的 arXiv ID 也可直接用 `python scripts/fetch_paper.py --workspace workspaces/<project> --arxiv 2404.12345 --arxiv 2501.09876 --workers 4 --skip-existing` 并发拉取；回测模式必须附加 `--before-date YYYY-MM-DD`）。

3. **立即执行本地 `.bib` 二跳共引雷达（零 API 开销防漏网）**：
   首批论文并发解包完成后，紧接着运行：
   ```bash
   python scripts/cite_graph.py --scan-bib workspaces/<project> --year-min <近2-3年起算年份> --limit 25 --out workspaces/<project>/search_logs/stage2_bib_radar.md
   ```
   检查输出中被 `>= 2` 篇本地论文共同引用、但尚未归档的高相关文献；若发现漏掉的 `1–3` 篇重要先驱或贴身对手，立即用 `fetch_paper.py --arxiv ... --skip-existing` 补拉解包并同步更新 `stage2_search_audit.md`。

---

## 三、Step 3：隔离并行精读建档（Parallel Paper Reader Subagents）

待 `Deep Search & Fetch Subagent` 返回后，主 Agent **按批次并行派发 `Paper Reader Subagent` 建档**（例如每篇 `L3 Direct Baseline` 单独 1 个 Subagent，其余 `L1/L2` 论文每 3–5 篇打包 1 个并行 Subagent；严禁主 Agent 在主窗口通读十几篇长文，也严禁单线程逐篇串行精读）：
- 先读 `papers/<slug>/index.md` 定位宏定义（`macros.tex`）、章节、定理与实验表行号；
- **L1（机制阅读）**：引言核心段、方法主干章节、主实验表（含 caption 与脚注）；
- **L2（全文与附录精读）**：在 L1 基础上完整核对定理/命题条件、消融实验及 **Appendix 中的理论证明与特殊受控实验（如等范数/等预算表）**；
- **L3（代码审计）**：在 L2 基础上对照 `repo/` 代码树，核查代码实际实现是否与论文公式完全一致（是否存在未写入正文的归一化、掩码缺失、样本删失或隐藏超参）；
- 严格按 `templates/paper_note.md` 写入 `papers/<slug>/notes.md`，原样保留公式与源码坐标，强制拆分 `[作者声称]` 与 `[实验实证]`。

---

## 四、Step 4：反稻草人汇总生成 `02_paper_map.md` 并与用户对齐

主 Agent 读取各篇 `papers/<slug>/notes.md` 与 `stage2_bib_radar.md`，参照 `templates/02_paper_map.md` 生成 `workspaces/<project>/02_paper_map.md`：
- **反稻草人核对纪律**：浓缩填写第 3 节对比矩阵时，必须如实保留前人工作已有的筛选、正则或兼容机制（例如前人已有参数空间 KL 筛选但缺图像曲率门控，必须如实写明，严禁笼统贬低为“无门控方法”）。
- 向用户清晰同步：① `A → B → C` 的完整演进故事；② 1–3 篇 `Direct Baseline` 的代码审计实况；③ 反证文献与二跳共引雷达揭示的警示或未解矛盾；④ 小方向主实验共识。

经用户确认后，建议开启新会话（或 `/compact`）进入 **阶段 3（`skills/idea-stage3-ideation/SKILL.md`）**。
