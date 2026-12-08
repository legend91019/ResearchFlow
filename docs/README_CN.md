<p align="center">
  <img src="assets/banner.svg" width="940" alt="ResearchFlow Architecture Banner">
</p>

<h3 align="center">
  <b>好的 Insight + 标准工作流 = 科研</b>
</h3>
<p align="center">
  <i>不重复造简陋的 Agent 运行时 —— 专注于设计编码智能体做真实科研的证据协议、工程护栏与决策机制。</i>
</p>

<p align="center">
  <a href="../pyproject.toml"><img src="https://img.shields.io/badge/Version-v0.7.1-0ea5e9?style=flat-square" alt="Version 0.7.1"></a>
  <a href="../LICENSE"><img src="https://img.shields.io/badge/License-MIT-f59e0b?style=flat-square" alt="MIT License"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+"></a>
  <a href="../pyproject.toml"><img src="https://img.shields.io/badge/Core_Deps-零第三方依赖_(纯标准库)-10b981?style=flat-square" alt="Zero Core Dependencies"></a>
  <a href="../AGENTS.md"><img src="https://img.shields.io/badge/Host_Agents-Claude_Code_%7C_Codex_%7C_Antigravity-6366f1?style=flat-square" alt="Host Agents"></a>
  <a href="../tests/"><img src="https://img.shields.io/badge/Tests-Passing-22c55e?style=flat-square&logo=pytest&logoColor=white" alt="Tests Passing"></a>
</p>

<p align="center">
  <a href="../README.md">🇺🇸 English</a> · <b>🇨🇳 简体中文</b>
</p>

<p align="center">
  <a href="#-核心亮点速览">核心亮点</a> ·
  <a href="#-为什么做-researchflow">为什么做 ResearchFlow？</a> ·
  <a href="#️-全栈协议架构">协议架构</a> ·
  <a href="#-十二阶段科研全生命周期">十二阶段工作流</a> ·
  <a href="#️-与现有开源系统的对比">系统对比</a> ·
  <a href="#-快速开始">快速开始</a> ·
  <a href="#️-零依赖命令行工具箱">命令行工具箱</a>
</p>

---

## ✨ 核心亮点速览

**ResearchFlow** 是一套原生运行在现代编码智能体宿主（**Claude Code**、**Codex**、**Antigravity**）之上的 **科研工作空间协议（Research Workspace Protocol）**。它摒弃了数万行脆弱的自造 Agent 循环，通过**按阶段加载的科研技能（Skills）**、**上下文隔离的独立审计子智能体**与**纯 Python 标准库确定性工具**，贯通从文献调研、极简 Idea 推演、远程多卡实验到顶会 LaTeX 论文成稿的完整闭环：

| 八大核心能力 | ResearchFlow 具体机制 | 彻底解决的科研翻车痛点 |
| :--- | :--- | :--- |
| **📖 一手源码并发零损挂载** | `fetch_paper.py`（支持 `--batch`、`--workers 4`、`--skip-existing`）多线程并发解包 arXiv `.tex` 源码与官方代码仓，生成精确到行号的 `index.md`。 | 告别“800 字摘要→卡片→综述”传话筒失真与单线程手搓脚本串行拉取耗时。 |
| **🧭 零盲区并发文献召回** | `cite_graph.py` 支持多种子并发 S2 + OpenAlex **三桶时间均衡**、本地 `.bib` 二跳共引雷达（`--scan-bib`）与多词并发零延迟 arXiv 流（`--arxiv-recent`）。 | 杜绝漏检 0 引用最新撞车预印本、OpenReview 论文与负面反证研究。 |
| **🪒 奥卡姆反拼盘 + 两轮增量盲审** | 严控 **1–2 个紧耦合原语**，Stage 4 一次性前置确认耦合仿真算力（`.compute_policy.json` 循环复用），执行首轮五刀盲审 + 次轮靶向增量与向量化级联回归复审（最多 2 轮封顶）。 | 终结“4 个缺陷焊 4 个补丁”缝合怪、宿主 CPU 跑 60 分钟慢循环卡死与 3 轮全网重搜空转。 |
| **🧪 算力确认与防过拟合 `Gate 0`** | 开跑前强制确认算力（绝不擅占宿主本机），在代表性验证分布上做单因子可归因验证，并设**最多 2 轮修正熔断（超限回退 Stage 4 复审 Idea）**。 | 防止盲烧上百卡时跑死路，也杜绝在单一小验证切片上拧阈值过拟合。 |
| **🛡️ 确定性估时 + 金丝雀 + 审计锁** | 三步纵向切片开发、四维护栏、Gate 2 `run_matrix.py estimate` 确定性卡时乘算（拦截 `>25%` 超支与 `>120m` 巨石包）、`--canary` 首种子早筛与 `audit_lock.json` 代码锁。 | 根治漏算留出集导致估时失真 4 倍、12 小时黑盒大包无法断点和脱审串版。 |
| **📊 独占心跳看板与四重防编造审计** | `exp_dashboard.py` 自动分配课题独占端口并展示 `live_progress.json` 内层步级心跳（配合 `remote_gpu.py wait` 彻底禁用 `schedule` 盯梢），`audit_exp.py` 强制重绘与全表溯源。 | 消除跨课题端口静默劫持、`0/20` 进度冻结、定时器空烧百万 Token 与 LLM 编造图表数据。 |
| **📝 单一数值源与样式锁成文** | `build_paper_numbers.py` 输出唯一派生数值账本 `paper_numbers.json` 同源供给 `plots/*.py` 与 `% @evidence` `.tex`（禁绝 LLM 心算）；`bib_tool.py` 直取官方原生 `.bib` + `cite_keys.md`；三步人机接力 [Sivia](https://github.com/exsinger-hub/Sivia) 架构图（`提示词 → 网页端生图 → 可编辑 .pptx`）；Gate 2B 四向数值锁与隔离 `page-*.png` 版面巡检。 | 根治图表与正文聚合切片错配（单序 vs 多序均值）、`fig1_overview.pdf` 残留旧数字、JSON 拼接伪 `.bib`、多页 PNG 撑爆窗口与违规 `\vspace{-...}` Desk-Reject。 |
| **🔄 逐题受控多源外审精修** | 封顶 2 份的 `<5 MB` 轻量滚动快照（`audit_paper.py snapshot`）+ `--jobname main_rev` 免锁预览 + `promote` 一键清场；六源核查产出位置映射合一表 `10_revision_plan.md` 与 `<15 KB` `Q01→QNN` `/compact` 账本 `10_revision_ledger.md`；**每次 1–2 题协同**、反“防御性自爆”文风、零算力中间复测门与云卡轮询穿插计时。 | 告别一口气乱改 25 处失控重写、PDF 阅读器文件锁崩溃、备份垃圾塞满磁盘、讨好式“自爆”降分，以及盲跑冗余多种子浪费 50%+ 卡时。 |

---

## 🔥 版本动态

- **`v0.7.1` — Stage 9–11 论文成稿与精修全链路打通：三步 `Sivia` 人机架构图、四向跨图表数值锁、封顶轻量快照与“每次 1–2 题 + `/compact`”微循环**：完整凝练为期一周的 22 页顶会论文多轮外审精修实战（`15+` 份多源 AI 审稿、`1,137` 处 `% @evidence` 全绿），联动升级 [`paper-stage9-drafting`](../skills/paper-stage9-drafting/SKILL.md)、[`paper-stage10-polish`](../skills/paper-stage10-polish/SKILL.md)、[`paper-stage11-revision`](../skills/paper-stage11-revision/SKILL.md)、[`audit_paper.py`](../scripts/audit_paper.py) 与 [`bib_tool.py`](../scripts/bib_tool.py)：① **封顶轻量快照、免文件锁预览与自动清场**：为 `audit_paper.py` 新增 `snapshot`（只备纯文本与基准 PDF、跳过 PNG/日志，默认 `max_keep=2` 封顶 `<5 MB`）、`--jobname main_rev`（规避桌面阅读器锁死 `main.pdf`）与 `promote`（原子转正并自动清零 `main_rev.*` 临时文件）；② **唯一派生数值源（`paper_numbers.json`）与 Gate 2B 四向跨产物数值校验**：强制预先由脚本统一算出表格主值与正文差值/加速比/单位/$p$ 值同源喂给绘图与 `.tex`，并在 `audit_paper.py` 新增**正文裸经验浮点数漏标告警**、**同表同列无角标切片混用检测**、**`\cref{tab:...}` 句子数值跨表反查**及**矢量图 PDF（含 `fig1_overview.pdf`）内嵌旧数字孤岛检测**；③ **Stage 10 落地的三步人机接力 `Sivia` 制图流**：贴合真实多模态体验——Agent 读初稿 PDF 按 `Sivia` 模板生成长提示词 → 用户网页端高质量生图并交互调词 → Agent 调 `Sivia` 重建永久归档的可编辑 `figures/fig1_overview.pptx` 供微调导出矢量 `.pdf`；④ **“每次 1–2 题 + `/compact`”进度账本、反“防御性自爆”护栏与官方原生 `.bib` 重整（`bib_tool.py rebuild`）**：以位置映射合一表 `10_revision_plan.md` 搭配 `<15 KB` 账本 `10_revision_ledger.md` 实现高频 `/compact` 零失忆接力，固化五大反自残/抗 12 页截断文风红线、Stage 1 收官零算力中间复测门、云卡轮询穿插计时、六点冷眼 QA，以及直取官方原生 `.bib` + `PLACEHOLDER_GOOGLE_SCHOLAR` / `% [manual_bib]` 机制。
- **`v0.7.0` — 外部多源审稿轻量实证核查与分档论文修订（`Stage 11`）**：基于真实课题多源 AI 审稿与改稿实战，打通定稿后的迭代增强闭环（[`paper-stage11-revision`](../skills/paper-stage11-revision/SKILL.md)）：① **五源本地实证核查与四类归并表单（`10_revision_plan.md`）**：当用户将多渠道审稿意见汇总至 `external_reviews.md` 后，引导宿主 LLM 并行核对 `.tex`、被点名的那几页 `page-*.png`、真实实验代码 `experiments/*.py`、盘上现成未报 JSON 遥测数据及 `bib_provenance.json` + 外部竞品真伪检索，清晰剥离**多源共识靶点**、**单个模型精准抓出的隐蔽实锤（防被票数淹没）**、**越界索求（严守奥卡姆反缝合红线）**与**审稿 OCR/知识截断幻觉**，输出零算力/极低算力/冲高分三档路线图供用户一句话拍板；② **浮点等价优化免废账本与既有门禁复用**：明确纯工程提速（如步级权重缓存）经 2 步输出/梯度等价单测后可直接记入 `compatible_commits` 保留全部原精度账本，文稿修订强制跨章节同步口径并复用 `bib_tool.py` / `audit_paper.py` 门禁；③ **BibTeX 与 `cleveref` 细节防呆**：修复 `bib_tool.py` 重复入库时的缩略词多重花括号嵌套与机构作者冒号切裂（`Qwen :` → `{Qwen}`），在全部 6 套会议模板内置 `\AddToHook` `\crefalias`（根治 `\cref{prop:...}` 错印为 `Theorem`），并在 `audit_paper.py` 补充 `.bbl` 脏字与 Stage 11 内部词防泄露检查。
- **`v0.6.0` — Idea 板块（`Stage 1 → 4`）耗时深度提速、耦合仿真算力一次性确认与两轮靶向增量复审**：在不牺牲文献召回率、`L2/L3` 原文代码深度与耦合证伪严谨性的前提下，精准铲除多轮实战剖析定位出的三大时间黑洞：① **Stage 4 前置耦合仿真确认与循环复用（`.compute_policy.json`）**：区分 `<=10s` 纯代数快检与 `>15s` 耦合状态机模拟，首次进入 Stage 4 时暂停请用户一次性确认是否运行及目标位置（`skip_heavy_sim` / `local_cpu` / `local_gpu` / `remote_gpu`），落盘 `.compute_policy.json` 供后续返修循环自动复用，并强制张量向量化与 `<=180s` 硬上限（彻底杜绝上千行纯 Python 慢循环卡死本机 CPU 一小时）；② **首轮全量盲审 vs. 次轮靶向增量与级联回归复审（最多 2 轮封顶）**：废除返修轮“从零重搜全网 + 重读 20 篇未改动论文”的教条，改为传入《变更与删减对照表（Delta Summary）》聚焦反打补丁核查、新增算子靶向查重与全链路耦合回归验算，将纯真实数据经验强弱疑问交由 Stage 5 `Gate 0` 真机裁决；③ **原生并发批处理 CLI 与 Stage 2 单通管线**：升级 [`fetch_paper.py`](../scripts/fetch_paper.py)（`--batch`、多 `--arxiv`、`--workers 4`、`--skip-existing`、`--before-date`）与 [`cite_graph.py`](../scripts/cite_graph.py)（多种子并发合图 + 多词并发 `--arxiv-recent` 自动去重），由单个 `Deep Search & Fetch Subagent` 一通完成检索、并发解包与 `--scan-bib` 补漏。
- **`v0.5.1` — 论文撰写板块（`Stage 8 → 10`）主窗口上下文极致瘦身**：① [`bib_tool.py`](../scripts/bib_tool.py) 在入库时自动同步生成单行极简速查表 `paper/cite_keys.md`，排大纲与写正文免读数百行 `.bib` 源码；② Stage 9 收紧为仅常驻 4 份轻量核心文件（`08_paper_outline.md` + `07_exp_results.md` + `stage8_writing_conventions.md` + `cite_keys.md`），其余 `04/05/06` 与源码一律按需局部查阅（JIT），避免重复膨胀与早期废案命名污染；③ Stage 10 将 `page-*.png` 编译后逐页视觉版面巡检拆入一次性隔离 `Visual Layout Inspector Subagent` 输出精简文字诊断单，彻底实现主窗口零大图堆积。
- **`v0.5.0` — 首种子金丝雀早筛、确定性卡时对账、独占心跳看板与四重防编造审计（`Stage 5 → 7B` 深度进化）**：基于长周期多基准端到端实战复盘全面升级实验板块：① Stage 5 升级为代表性验证集弹性单因子可归因对照 + **“最多 2 轮修正硬熔断 → 超限上报 Stage 4 `Critical Reviewer` 复审 Idea”** 防小切片过拟合机制；② Stage 6 建立**已录用顶会/顶刊最高权重优先**的双层文献核查规范，根治“预印本偏食症”；③ [`run_matrix.py`](../scripts/run_matrix.py) 新增 `--canary` 首种子横向早筛波次、`estimate` 确定性步级/留出集乘算估时器（拦截 `>25%` 预算超支与 `>120m` 粗粒度巨石包）及 `artifact_hashes` 产出文件 SHA-256 血统登记；④ [`remote_gpu.py wait`](../scripts/remote_gpu.py) 支持短任务本地 Python 零 Token 阻塞等待，并在 Stage 5 & 7B 全面禁止自挂 `schedule` 定时器盯梢；⑤ [`exp_dashboard.py`](../scripts/exp_dashboard.py) 实现 `SO_EXCLUSIVEADDRUSE` 课题独占端口自动分配、页面课题名高亮标识与 `live_progress.json` 子步骤实时心跳条；⑥ [`audit_exp.py`](../scripts/audit_exp.py) 升级四重防造假铁桶（无短路 AST 序列/字典硬编码拦截、账本数据血统校验、`--replot` 干净重绘核验与 `--require-table-evidence` 定量表格强制溯源）。
- **`v0.4.0` — 同方向顶会写法画像、防缝合怪 `.bib` 核验与样式锁定 LaTeX 论文闭环（`Stage 8 → 10`）**：新增零依赖工具 [`bib_tool.py`](../scripts/bib_tool.py)（联查 CrossRef/S2/OpenAlex/arXiv 拉取真实 BibTeX、自动将预印本升级为正式顶会版、不短路三维联合防“缝合怪”校验、抽取引用原句配对真实摘要供盲审）与 [`audit_paper.py`](../scripts/audit_paper.py)（官方 `.sty/.cls/.bst` SHA-256 防篡改锁、防 Desk-Reject 缩版宏拦截、`mean ± std` 三线表 `% @evidence` 溯源、兼容 MiKTeX/TeX Live 四步编译、`rf:body_end` 精确正文页数核定与 `pdftoppm` 页面光栅化），内置 6 套官方会议模板（`neurips`、`iclr`、`icml`、`cvpr`、`acl`、`arxiv` 及自定义模板接入协议），并无缝支持将初稿 PDF 导入 [Sivia](https://github.com/exsinger-hub/Sivia) 生成可编辑方法架构图回填。
- **`v0.3.2` — 纵向切片编码、最小复现熔断与状态化代码哈希审计锁**：新增 Stage 7A 三步纵向切片（Tracer-Bullet）编码顺序、秒级最小复现优先排障与连续失败“三振柔性升级”熔断机制、`run_matrix.py lock` 状态化代码指纹锁（`audit_lock.json` + 爆炸半径分级增量复核 + 队列运行期防篡改校验），以及 `remote_gpu.py push` 在线任务运行态防误覆盖保护。
- **`v0.3.1` — 实战加固与零 Token 实时看板版**：基于真实大模型实验全流程复盘，新增 Stage 6 独立《前人实验设置核查报告》子智能体（`stage6_exp_conventions.md`）、`remote_gpu.py exec` 免引号转义同步执行与 `/tmp` `tmpfs` 自动隔离、模块化代码解耦规范、调整至性能优化定型后的**终锁代码盲审**、在线实验**只读诊断红线**、按需可选时间估算指南，以及零 Token 本地实时看板 [`exp_dashboard.py`](../scripts/exp_dashboard.py)。
- **`v0.3.0` — 实验先导、设计与保真执行闭环（`Stage 5 → 7B`）**：新增 `Gate 0` 先导定型、“一跑多切”实验与双轨图表规划（`figure_plan.md`）、条件等价显存适配、多卡只增账本队列 [`run_matrix.py`](../scripts/run_matrix.py) 与确定性审计器 [`audit_exp.py`](../scripts/audit_exp.py)。
- **`v0.2.0` — Idea 阶段深度加固版**：升级三桶时间均衡引文网、`--scan-bib` 二跳雷达、`--arxiv-recent`、`--before-date` 历史回测锁、奥卡姆极简预算与跨模块级联数值反证。

---

## 🤔 为什么做 ResearchFlow？

市面上不少开源 Auto-Research 框架主打*“输入一句话，全自动跑完发论文”*，但在真实前沿课题上往往栽倒在三个重灾区：

### 1. Idea 构思阶段的常见崩塌
- **未读文献先射箭**：第 1 步还没看任何真实论文，就靠模型先验瞎编创新点、钦定数据集甚至预估涨点幅度；
- **逐层摘要丢失关键细节**：把摘要压成卡片再拼综述，彻底抹掉了原论文定理隐式条件、附录受控实验和官方代码里的隐藏超参；
- **单窗口长跑失忆**：在同一会话连刷几百步触发多次上下文压缩（Compaction），导致模型半失忆后靠猜测编造参数。

### 2. 实验设计与执行阶段的常见崩塌
- **玩具化降级 vs. 盲目排满交叉乘积**：要么硬塞进单文件跑 8 组 CIFAR/MLP 玩具实验，要么不查同行算力前提（拿单张显卡硬套别人 `8× H100` 的全量数据集与多模型全交叉乘积）导致几十天跑不完；
- **显存不足时静默改坏科学公平性**：遇到 `CUDA OOM` 直接把 `batch_size` 砍半却不翻倍 `grad_accum_steps`，或把统计/投影钩子误绑在微步上，悄悄改变了优化语义；
- **千行单文件大泥球与“先审后改脱审”**：把十几个基线塞进一个 1,600 行的 `if/elif` 脚本，先做完代码审查，后面为了修显存或提速大改几百行引发连环“改 A 坏 B”。

### 3. 论文撰写与多轮审稿修订阶段的常见崩塌
- **Markdown 正则转 LaTeX 毁版面 & 一次性批量改稿失控**：先写 Markdown 再硬转 `.tex` 会毁掉 `\citet/\citep`、复杂三线表与双栏浮动体；让 Agent 对着审稿意见一口气批量乱改 25 处，不仅让作者彻底失去把控，还会引发阅读器文件锁崩溃或满磁盘备份垃圾；
- **跨图表 / 表格 / 正文 / 架构图的数值与切片错位**：即便单个数字真实存在，也极易出现“图画三序均值 `64.0%`、正文和图 1 写单序 `46.7%`”、同一表列混塞不同统计范围未标 `†`、或 Agent 心算加速比（`1.67×` vs `1.06×`）改完底表后前后失步；
- **JSON 拼接伪 `.bib`、“缝合怪”假引与讨好式“防御性自爆（Self-Own）”降分**：拿 API JSON 拼 BibTeX 会把经典期刊印成会议论文、把 arXiv 年份配给顶会；而 Agent 为迎合严厉审稿人惯用的摘要结尾道歉、`"rather than a causal proof"` 免责句和 `(1)–(4)` 未跑实验 `Limitations` 清单，反而直接喂给审稿人扣分靶子；
- **“只看 `.tex` 不看 PDF”的睁眼瞎排版与违规缩版**：不看渲染页图，放任重绘图标签撞线、宽表越界，甚至乱塞 `\vspace{-4mm}` 或私改 `.sty` 触发顶会直接 Desk-Reject。

> **ResearchFlow 的核心权限准则 —— 工程自主权与科学决策权严格分离**：
> Agent 拥有充分的**工程自主权**（免密部署环境、剖析算子瓶颈、断点恢复、确定性渲染矢量图表与 LaTeX 编译精排），但**绝不拥有越界的科学篡改权**——未经允许严禁占宿主本机跑模型、严禁手敲未核实的 `.bib`、严禁篡改官方 `.sty` 样式、严禁静默删种子/条件、严禁擅自杀掉或改动正在运行的在线实验。

---

## 🏛️ 全栈协议架构

```mermaid
flowchart TB
    Human["👤 人类研究者<br/>方向收敛 · 假设质询 · 算力协商 · 大纲立意拍板与终稿把关"]
    Host["🧠 宿主主 Agent (Claude Code / Codex / Antigravity)<br/>按行号 JIT 原片核验 · 模块化插件编码 · 4 文件极简常驻 LaTeX 撰写"]
    Kanban["📊 本地课题独占实时看板 (exp_dashboard.py)<br/>自动端口 (8765–8964) · 步级心跳 · 零 Agent Token"]

    subgraph Protocol["📜 全局协议与按需单阶段技能"]
        Const["AGENTS.md / CLAUDE.md<br/>证据四分法 · 奥卡姆剃刀 · 在线实验只读红线 · 样式防篡改锁"]
        P1["第一板块：Idea 构思 (Stage 1–4)<br/>idea-stage1 .. idea-stage4"]
        P2["第二板块：实验闭环 (Stage 5–7B)<br/>exp-stage5 · stage6 · stage7a · stage7b"]
        P3["第三板块：论文撰写、精排与外审修订 (Stage 8–11)<br/>paper-stage8 · stage9 · stage10 · stage11"]
    end

    subgraph Subagents["🛡️ 上下文隔离任务子智能体 (用完即焚)"]
        Sub1["综述、四视角深搜与 L1–L3 原文/代码审计 Subagents"]
        Sub2["零历史包袱反证审稿人 (Stage 4)"]
        Sub3["前人实验核查员与终锁代码盲审员 (Stage 6 & 7A)"]
        Sub4["同方向写法画像员、事实/引用盲审员与页面版面巡检员 (Stage 8 & 10)"]
    end

    subgraph Tools["⚙️ 零第三方依赖标准库工具箱 (scripts/)"]
        T1["cite_graph.py · fetch_paper.py"]
        T2["remote_gpu.py · run_matrix.py · exp_dashboard.py · audit_exp.py"]
        T3["bib_tool.py · audit_paper.py"]
    end

    subgraph Disk["💾 可追溯磁盘知识、实验与手稿资产 (workspaces/&lt;project&gt;/)"]
        D1["01_scope.md → 02_paper_map.md → 03_idea_discussion.md → 04_handoff.md"]
        D2["05_pilot_report.md → 06_exp_plan.md → 07_exp_results.md &amp; results/ledger.jsonl"]
        D3["08_paper_outline.md → paper/ (paper_numbers.json · sections/*.tex · main.pdf) → 09_paper_audit.md → 10_revision_plan.md &amp; 10_revision_ledger.md"]
    end

    Human <--> Host
    Human -.->|"浏览器实时只读监控"| Kanban
    Protocol --> Host
    Host --> Subagents
    Subagents --> Tools
    Host --> Tools
    Kanban --> Tools
    Subagents --> Disk
    Host <--> Disk
```

---

## 🔬 十二阶段科研全生命周期

每个阶段**仅按需加载当前对应的单个 `SKILL.md`**，所有状态实时沉淀至 `workspaces/<project>/`，方便随时通过 `/compact` 或新开干净会话无缝接力，彻底杜绝长上下文失忆。

### 第一板块：实证型 Idea 构思与文献建图（`Stage 1 → 4`）

| 阶段 | 技能入口 | 核心认知与防漂移机制 | 核心落盘产物 |
| :--- | :--- | :--- | :--- |
| **阶段 1**<br/>方向广搜与定界 | [`idea-stage1-landscape`](../skills/idea-stage1-landscape/SKILL.md) | 综述优先梳理分类树（或 **1–3 篇种子论文直入**）；先铺垫精确形式化定义，锁定 `A → B → C` 问题分支。 | `01_scope.md` |
| **阶段 2**<br/>四视角动态建图 | [`idea-stage2-literature-map`](../skills/idea-stage2-literature-map/SKILL.md) | 单通完成多种子并发三桶引文网 + 多词并发 `--arxiv-recent` + OpenReview + 正逆对偶/反证检索 + `fetch_paper.py --batch` 并发解包 + `--scan-bib` 二跳补漏；并行 `L1–L3` 精读。 | `02_paper_map.md`<br/>`papers/*/notes.md` |
| **阶段 3**<br/>受约束极简构思 | [`idea-stage3-ideation`](../skills/idea-stage3-ideation/SKILL.md) | 文献冲突破局与基线代码手术；**1–2 个原语极简上限**；剥离 `Baseline-Clean`；新算子强制回跳查重；区分 `Explore/Challenge/Refine/Pivot`。 | `03_idea_discussion.md` |
| **阶段 4**<br/>独立级联反证 | [`idea-stage4-review-handoff`](../skills/idea-stage4-review-handoff/SKILL.md) | `⏸️` **首次一次性确认耦合仿真算力（`.compute_policy.json` 循环复用）**。首轮零历史五刀盲审 + 次轮靶向增量查重与向量化级联回归（最多 2 轮封顶）；导出 `Gate 0` 先导接力包。 | `04_handoff.md`<br/>`critical_review.md` |

### 第二板块：先导定型、实验设计与保真执行（`Stage 5 → 7B`）

| 阶段 | 技能入口 | 核心工程护栏与人类拍板节点（`⏸️`） | 核心落盘产物 |
| :--- | :--- | :--- | :--- |
| **阶段 5**<br/>`Gate 0` 先导定型 | [`exp-stage5-pilot`](../skills/exp-stage5-pilot/SKILL.md) | `⏸️` **前置确认先导算力**（绝不擅跑宿主本机）。在代表性验证分布上执行弹性单因子可归因验证，接入实时看板（禁挂定时器），执行**最多 2 轮修正熔断（满 3 轮未过上报 Stage 4 复审 Idea）**。`⏸️` **拍板 `GO / SIMPLIFY / PIVOT`**。 | `05_pilot_report.md` |
| **阶段 6**<br/>顶会审计实验设计 | [`exp-stage6-design`](../skills/exp-stage6-design/SKILL.md) | 派子智能体以**已录用顶会/顶刊最高权重**双层核查实验维度与基线代码；白话导读 + 拆分**跑卡批次**与**零算力切片**；强制单条件 `<=120m` 原子粒度与首种子 `Canary Wave`；输出 `figure_plan.md`。`⏸️` **协商算力与范围**。 | `06_exp_plan.md`<br/>`figures/figure_plan.md`<br/>`exp_manifest.json` |
| **阶段 7A**<br/>纵向切片与估时锁 | [`exp-stage7a-coding`](../skills/exp-stage7a-coding/SKILL.md) | 三步纵向切片编码 + `live_progress.json` 步级心跳 + `remote_gpu.py exec/wait`；四维护栏；门禁 1（`test_claims.py`）→ 门禁 2（全分支真数据冒烟 + **`run_matrix.py estimate` 拦截 `>25%` 预算超支**）→ **门禁 3（独立盲审 + `audit_lock.json`）** + `/compact` 交接。 | `experiments/*`<br/>`audit_lock.json`<br/>`stage7a_code_audit.md` |
| **阶段 7B**<br/>金丝雀看板与强审计 | [`exp-stage7b-execution`](../skills/exp-stage7b-execution/SKILL.md) | 先跑 `--canary` 首种子早筛再跑多卡队列（`run_matrix.py --require-audit-lock`）；**独占端口步级心跳看板 `exp_dashboard.py`**；严守**在线实验只读红线**；执行 **`audit_exp.py --replot --strict-provenance --require-table-evidence` 四重防编造审计**。 | `07_exp_results.md`<br/>`figures/*.pdf` |

### 第三板块：同方向写法画像、样式锁定 LaTeX、视觉精排与外审修订（`Stage 8 → 11`）

| 阶段 | 技能入口 | 核心防幻觉机制与人类交互节点（`⏸️`） | 核心落盘产物 |
| :--- | :--- | :--- | :--- |
| **阶段 8**<br/>写法画像与深度大纲 | [`paper-stage8-outline`](../skills/paper-stage8-outline/SKILL.md) | 派 `Writing Conventions Subagent` 精读本方向 3–5 篇锚点顶会 `.tex`（`stage8_writing_conventions.md`）；调用 `bib_tool.py` 直取官方原生 `.bib` 并生成单行速查表 `cite_keys.md`；在 `08_paper_outline.md` 完成前置严格事实对齐与统一符号表。`⏸️` **确认论文故事线与目标会议模板**。 | `08_paper_outline.md`<br/>`paper/references.bib`<br/>`paper/cite_keys.md` |
| **阶段 9**<br/>单一数值源与初稿 | [`paper-stage9-drafting`](../skills/paper-stage9-drafting/SKILL.md) | `audit_paper.py init-template` 锁定 `.sty` SHA-256；前置生成图表与 `.tex` 同源读取的**唯一派生数值账本 `paper_numbers.json`（禁绝 LLM 心算）**；在**仅常驻 4 份轻量文档**的上下文中内嵌 Figure 1 真实占位框与反自爆护栏撰写 `sections/*.tex`，通过六门禁 + 四向数值自检产出初稿 `v0`。 | `paper/main.pdf` (`v0`)<br/>`results/paper_numbers.json`<br/>`paper/sections/*.tex` |
| **阶段 10**<br/>三步 `Sivia` 与内审 | [`paper-stage10-polish`](../skills/paper-stage10-polish/SKILL.md) | `⏸️` **三步人机接力 [Sivia](https://github.com/exsinger-hub/Sivia) 架构图**：Agent 读 `main.pdf` (`v0`) 出 `sivia_production_prompt.txt` → 用户网页端高质量生图并交互调词 → Agent 调 `Sivia` 重建永久归档的可编辑 `figures/fig1_overview.pptx` 与矢量 `fig1_overview.pdf`；运行官方 `.bib` 校验、反自爆事实盲审与隔离 `page-*.png` 版面巡检交付送审稿 `v1`。 | `paper/main.pdf` (`v1`)<br/>`figures/fig1_overview.pptx`<br/>`09_paper_audit.md` |
| **阶段 11**<br/>多源外审受控精修 | [`paper-stage11-revision`](../skills/paper-stage11-revision/SKILL.md) | 拍封顶 2 份的轻量快照 `snapshot` + `--jobname main_rev` 免锁预览；六源核查产出位置映射合一表 `10_revision_plan.md` 与 `<15 KB` `Q01→QNN` `/compact` 账本 `10_revision_ledger.md`。`⏸️` **每次 1–2 题协同**，严守同源改数 + Gate 2B 四向校验、反自爆修辞、零算力中间复测门、云卡轮询穿插计时、六点冷眼 QA 与 `promote` 自动清场（及 `paper_arxiv/` 双轨打包）。 | `10_revision_plan.md`<br/>`10_revision_ledger.md`<br/>`paper/main.pdf` (终稿) |

> 🎨 **作者实操模型搭配与 Stage 10 `Sivia` 三步人机制图经验（`Gemini Carbon` + 网页端生图 + `Sivia`）**：
> - **主流程实操与逐题改稿（Stage 1–11）**：本项目的日常课题推进、实验落地与多轮审稿逐题精修主要使用 **Gemini Carbon**（Antigravity）配合高频手动 `/compact` 完成，长链路推理与代码工程非常稳健。
> - **Stage 10 方法架构图三步接力（[Sivia (`exsinger-hub/Sivia`)](https://github.com/exsinger-hub/Sivia)）**：编码 Agent 终端直接调生图模型往往效果较弱且难控细节。实测最高效的流程是：① 先让 Agent 读取 Stage 9 产出的 `paper/main.pdf`（`v0`），按 `Sivia`（`design-scientific-figure`）模板规范生成完整长提示词 `sivia_production_prompt.txt`；② 用户拿提示词去网页端（ChatGPT / Gemini 网页版）生图，不满意就把图发回给 Agent 说明痛点迭代调词；③ 位图构图满意后发给 Agent（推荐切用绘版表现更好的 `Codex / GPT` 跑 `Sivia` 的 `recreate-scientific-figure` / `edit-powerpoint-live`），重建为原生可编辑的 `figures/fig1_overview.pptx`，人工或协同微调公式上下标后导出高清矢量 `paper/figures/fig1_overview.pdf` 回填正文！

---

## ⚖️ 与现有开源系统的对比

| 对比维度 | AutoResearchClaw | autoresearch (Karpathy) | Agentic Scientist (v3) | AgentLaboratory | AI-Researcher | **ResearchFlow** |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **运行载体架构** | 自建 23 阶段重型管线（~7.1 万行） | 宿主编码 Agent + `program.md` | Docker Headless Agent + `SKILL.md` | 自建多角色对话循环 | 自建 Docker 智能体框架 | **原生编码宿主 + 科研工作空间协议（~5,000 行）** |
| **文献阅读与防漏检** | 800 字截断摘要卡片 | 无文献检索 | 写论文阶段后置检索 | 5 篇摘要循环即停 | 给定种子文献 + 翻页读 `.tex` | **三桶引文网 + `.bib` 二跳雷达 + 零删改 `.tex` 与代码审计 (`L0–L3`)** |
| **实验与图表规划** | 提示词写死硬件 + 砍到 `<=8` 条件 | 人工预置 `prepare.py` | 人工/预置 `task.md` | 自由对话无结构矩阵 | 单模型单数据集工程计划 | **子智能体核查同行真实设置 + 一跑多切 + 前置双轨 `figure_plan.md`** |
| **基线保真与硬件适配** | 从零重写基线；OOM 直接砍半 `bs` 改坏等价性 | Run 0 跑原版；锁死 `TOTAL_BS` | 密封裁判容器 + 等时预留 | 单脚本散装代码；LLM 凭感觉打分 | 禁引原仓重写；仅跑 2 轮检查 | **官方 `repo/` 外科复用 + 三层参数公平 + 条件等价验证与四维护栏** |
| **运行监控与结果审计** | 前台阻塞 SSH（断线易丢状态）；正则查数字 | 重定向日志 + `grep`；Git 回滚 | GPU UUID 租约 + `.prov.json` 溯源 | 仅抓 stdout（丢失报错 stderr） | 静态代码阅读打勾 | **守护队列 + 零 Token 本地实时看板 + 只增账本 `ledger.jsonl` + `audit_exp.py`** |
| **论文成稿与防假引核验** | Markdown 正则转 TeX；只读 `.tex` 伪视觉审稿；文献核查短路 | 不包含论文撰写 | 重型容器 `draw.io` + 四层只读证据审计（>2 万行） | 无 `.bib`；单遍编译；裁判不见真数据诱发造假 | 固定领域句法模板；文末默写 `@article` 键名失步 | **同方向锚点 `.tex` 写法画像 + `bib_tool.py` 防缝合怪/蕴含盲审 + 样式锁 `.tex` + `pdftoppm` 真视觉巡检 + `Sivia` 衔接** |

---

## ⚡ 快速开始

### 1. 克隆仓库与可选开发包

[`scripts/`](../scripts/) 下所有核心命令行工具 **100% 基于 Python 3.10+ 标准库**，零依赖开箱即用：

```bash
git clone https://github.com/legend91019/ResearchFlow.git
cd ResearchFlow

# 可选：安装纯 PDF 论文回退解析器（无 LaTeX 源码时使用）与 pytest 测试工具
pip install -e ".[pdf,dev]"
```

*（可选）* 配置学术检索 API 密钥提升并发限额；运行 Stage 9–10 论文编译与视觉巡检需本机装有 TeX 发行版（TeX Live 或 MiKTeX，含 `pdflatex`、`bibtex`、`pdftoppm`）：
```bash
export S2_API_KEY="your_semantic_scholar_key"   # 遇 429 自动降级至 OpenAlex
export OPENALEX_EMAIL="you@university.edu"      # 加入 OpenAlex Polite Pool 高速通道
```

### 2. 在 Claude Code / Codex / Antigravity 中直接对话推进

用宿主编码工具打开 `ResearchFlow/` 目录，系统会自动加载 [`AGENTS.md`](../AGENTS.md) / [`CLAUDE.md`](../CLAUDE.md) 并按当前工作区进度挂载对应阶段技能*（作者实操与优化主要用 **Gemini Carbon** 推进，到 Stage 10 用 `Sivia` 画方法架构图时建议换用绘图表现更好的 **Codex / GPT**）*：

```text
# 起点 A（宽泛大方向 → Stage 1）
我想探索大模型持续学习方向，手头可调配单张 24G–48G 显卡。请初始化 workspaces/cl_peft 开始阶段 1 广搜定界。

# 起点 B（已有 1–3 篇种子论文 → 直入 Stage 2）
围绕 O-LoRA (arXiv:2310.14152) 和 InfLoRA (arXiv:2404.00228)，初始化 workspaces/ortho_cl 直接开始阶段 2 四视角深搜与建图。

# 四大标准阶段清窗接力（推荐在 04→Stage 5、exp_manifest→Stage 7A、audit_lock→Stage 7B、07→Stage 8 及 08→Stage 9 前新开窗口或 /compact）
请读取 workspaces/ortho_cl/07_exp_results.md，按照 ResearchFlow 阶段 8 调研同方向顶会写法、构建真实文献库并起草面向 ICML 的 08_paper_outline.md。
```

---

## 🛠️ 零依赖命令行工具箱

[`scripts/`](../scripts/) 下全部 **8 个脚本** 均可在任意终端或由 Agent 独立调用：

```bash
# 1. 文献检索雷达：多种子并发三桶引文网、本地 .bib 二跳共引扫描、多词并发零延迟 arXiv 预印本流
python scripts/cite_graph.py 2310.14152 2404.00228 --direction both --limit 40 --workers 4 --out search_logs/seeds.md
python scripts/cite_graph.py --scan-bib workspaces/demo --year-min 2024 --limit 25
python scripts/cite_graph.py --arxiv-recent "continual learning lora" --arxiv-recent "subspace merging" --days 30

# 2. 原始论文并发解包：通过 --batch 清单或多 --arxiv 并发无损提取 .tex 源码、生成 index.md 并浅克隆官方代码仓
python scripts/fetch_paper.py --workspace workspaces/demo --batch workspaces/demo/search_logs/stage2_fetch_batch.json --workers 4 --skip-existing

# 3. 远程 GPU 运维、确定性卡时对账与首种子金丝雀多卡队列
python scripts/remote_gpu.py init --workspace workspaces/demo --ssh "ssh -p 51263 root@gpu.host" --password-env RF_PW
python scripts/remote_gpu.py probe --workspace workspaces/demo
python scripts/run_matrix.py estimate --manifest workspaces/demo/experiments/exp_manifest.json --budget-hours 35
python scripts/run_matrix.py lock --manifest workspaces/demo/experiments/exp_manifest.json --audit-report search_logs/stage7a_code_audit.md
python scripts/remote_gpu.py launch --workspace workspaces/demo --job-id main_exp --workdir experiments \
  --cmd "python run_matrix.py run --manifest exp_manifest.json --ledger results/ledger.jsonl --require-audit-lock --canary --gpus 0,1"

# 4. 课题独占端口实时心跳看板与四重防造假保真审计
python scripts/exp_dashboard.py --workspace workspaces/demo --job-id main_exp
python scripts/audit_exp.py --manifest workspaces/demo/experiments/exp_manifest.json \
  --ledger workspaces/demo/experiments/results/ledger.jsonl --results-md workspaces/demo/07_exp_results.md \
  --replot --strict-provenance --require-table-evidence

# 5. 官方原生真实文献库构建（自动预印本升正式顶会版、重整清洗与防“缝合怪”引用核验）
python scripts/bib_tool.py import-workspace --workspace workspaces/demo
python scripts/bib_tool.py add --bib workspaces/demo/paper/references.bib --id "arXiv:2106.09685"
python scripts/bib_tool.py rebuild --bib workspaces/demo/paper/references.bib --workers 4
python scripts/bib_tool.py verify --bib workspaces/demo/paper/references.bib \
  --tex-dir workspaces/demo/paper --extract-claims workspaces/demo/search_logs/citation_claims_extract.md

# 6. 会议样式防篡改初始化、六门禁 + 四向数值一致性审计与封顶轻量修订快照
python scripts/audit_paper.py init-template --workspace workspaces/demo --venue icml
python scripts/audit_paper.py snapshot --workspace workspaces/demo --tag round1 --max-keep 2
python scripts/audit_paper.py audit --paper-dir workspaces/demo/paper --workspace workspaces/demo \
  --jobname main_rev --render-pages --dpi 150 --out workspaces/demo/09_paper_audit.md
python scripts/audit_paper.py promote --workspace workspaces/demo
```

<details>
<summary>📂 <b>点击展开课题工作空间（<code>workspaces/&lt;project&gt;/</code>）完整产物结构</b></summary>

```text
workspaces/ortho_cl/
├── .compute_policy.json · .dashboard.json # 持久化的 Stage 4 仿真设备策略与课题独占看板端口记录
├── 01_scope.md                         # 学术分类树、算力边界、锁定的 A→B→C 问题分支
├── 02_paper_map.md                     # 时序演进脉络、机制/混杂矩阵、主实验目录索引
├── 03_idea_discussion.md               # 已验证事实 vs. 工作假设、最小创新核与废案归档
├── 04_handoff.md                       # 代码改动坐标、Gate 0 先导规格与主表靶标
├── 05_pilot_report.md                  # Gate 0 真机实证裁决 (GO / SIMPLIFY / PIVOT) 与吞吐基线
├── 06_exp_plan.md                      # 白话批次导读、跑卡批次 vs. 零算力切片、三层参数公平协议
├── 07_exp_results.md                   # 附带 <!-- @evidence:... --> 溯源标签的完整实验结果报告
├── 08_paper_outline.md                 # 前置严格事实映射、全文统一符号表与逐节段落级大纲
├── 09_paper_audit.md                   # 终稿文献核验、% @evidence、样式锁与 PDF 视觉巡检报告
├── external_reviews.md · 10_revision_plan.md · 10_revision_ledger.md # 外审汇总、位置映射合一表单与 <15KB /compact 逐题账本
├── paper_snapshots/                    # 封顶保留 2 份 (<5MB) 的轻量轮次快照（定稿可由 promote --prune-snapshots 清空）
├── figures/
│   ├── figure_plan.md · sivia_production_prompt.txt # 双轨图表设计书与 Stage 10 Sivia 生产级长提示词
│   └── fig_e1.pdf · fig1_overview.pptx # 矢量实验数据图及永久归档的 Sivia 原生可编辑架构图源文件
├── experiments/
│   ├── exp_manifest.json               # <=120m 原子条件队列、canary 早筛标记与估时元数据
│   ├── audit_lock.json                 # 绑定运行时 .py 文件 SHA-256 的状态化盲审锁
│   ├── eval_harness.py · runner.py     # 只读同口径评测器与发射步级心跳的训练循环
│   ├── methods/ · plots/ · tests/      # 模块化方法插件、零硬编码绘图脚本与机制单测
│   └── results/ledger.jsonl · paper_numbers.json · live_progress.json # 只增账本、图表文稿同源派生数值账本与实时心跳
├── paper/
│   ├── AGENTS.md · .template_lock.json # 防 Desk-Reject 红线与官方 .sty/.cls/.bst SHA-256 哈希锁
│   ├── main.tex · main.pdf             # 模块化顶会主入口与编译定稿 PDF
│   ├── sections/ · tables/ · figures/  # 4 文件轻量上下文撰写的章节 .tex 与 % @evidence 三线表
│   ├── references.bib · cite_keys.md · bib_provenance.json # 真查 BibTeX、单行速查索引与摘要溯源账本
│   └── page_previews/page-*.png        # 交由隔离子智能体逐页巡检的 150 DPI 页面图像
├── search_logs/
│   ├── stage2_search_audit.md · critical_review.md · critical_review_r2.md
│   ├── stage6_exp_conventions.md · stage7a_code_audit.md
│   └── stage8_writing_conventions.md · citation_claims_extract.md · stage10_paper_review.md · stage10_layout_audit.md
└── papers/
    └── 2024_inflora/                   # 一字未改的原始 arXiv .tex 源码、官方 repo/、index.md 与 notes.md
```

</details>

---

## 🗺️ 演进路线图

- [x] **第一阶段 — 实证型 Idea 讨论与零盲区文献建图（`v0.1`–`v0.2`，已完成）**
- [x] **第二阶段 — `Gate 0` 先导定型与顶会审计驱动的实验/图表设计（`v0.3`，已完成）**
- [x] **第三阶段 — 纵向切片开发、金丝雀早筛、课题独占心跳看板与四重防编造审计（`v0.3.2`–`v0.5.0`，已完成）**
- [x] **第四阶段 — 同方向写法画像、轻量上下文（`cite_keys.md`）、防缝合怪 `.bib` 与隔离子智能体视觉巡检（`v0.4.0`–`v0.5.1`，已完成）**
- [x] **第五阶段 A — 原生并发文献批处理 CLI、Stage 4 耦合仿真算力策略复用与两轮靶向增量复审（`v0.6.0`，已完成）**
- [x] **第五阶段 B — 外部多源审稿实证核查、防幻觉归并与分档论文修订闭环（`Stage 11`，`v0.7.0`，已完成）**
- [ ] **第五阶段 C — 全流程端到端交互收口打磨、跨基准对比消融实验与 ResearchFlow 系统论文撰写**

---

## 🧪 运行测试

```bash
pytest -v
```

---

## 📜 致谢与开源协议

ResearchFlow 的设计吸收了对 [AutoResearchClaw](https://github.com/aiming-lab/AutoResearchClaw)、[autoresearch](https://github.com/karpathy/autoresearch)、[The Agentic Scientist (AI-Scientist-v3)](https://github.com/SakanaAI/AI-Scientist-v3)、[AgentLaboratory](https://github.com/SamuelSchmidgall/AgentLaboratory) 与 [AI-Researcher](https://github.com/HKUDS/AI-Researcher) 的源码级对比分析与真实课题实战经验，并推荐搭配 [Sivia](https://github.com/exsinger-hub/Sivia) 完成出版级方法架构图制作。

本项目基于 [MIT License](../LICENSE) 开源。
