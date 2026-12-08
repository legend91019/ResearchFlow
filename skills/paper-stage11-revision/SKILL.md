---
name: paper-stage11-revision
description: Stage 11 of ResearchFlow Paper Synthesis. Locks an immutable baseline snapshot and viewer-safe main_rev.pdf build target, cross-checks multi-source external AI or peer reviews across 6 local ground-truth sources into a unified location-mapped triage form (10_revision_plan.md) and a compact easy-to-hard /compact ledger (10_revision_ledger.md), drives human-paced 1-2 item micro-loops with anti-self-sabotage writing guardrails and mid-revision zero-GPU re-evaluation, executes byte-aligned / interleaved-timing Stage 2 GPU supplements with reversal narrative pivots, and passes 6-point cold-eye QA before final or dual-track arXiv/GitHub release.
---

# Stage 11 — 外部多源审稿实证核查、逐题受控精修与多轮定稿闭环 (`paper-stage11-revision`)

当 Stage 10 交付初版 `paper/main.pdf` 后，研究者通常会将 PDF 送交多个外部强模型或审稿工具（如 Gemini、GPT、Claude、Stanford Paper Review，或真实会议同行审稿人）汇总为 `workspaces/<project>/external_reviews.md`（或多轮 `paper_review_v1.md` / `v2.md`）。

本阶段严禁“对 AI 审稿照单全收、一口气全自动乱改 20 处导致作者失控与防御性降分”！核心法则是：**先锁快照与免锁预览目标 → 六源实证去幻觉并建立“问题 ↔ 论文精确位置 ↔ 措施”合一表单与 `<15 KB` 由易到难进度账本 → 在主窗口以“每次 1–2 题、先大白话讲透再落笔、主动 `/compact` 清窗接力”推进零算力精修 → 经零算力中间复测砍掉伪算力需求后统一批处理靶向补训 → 通过六点冷眼语义/视觉质检定稿交付**。

---

## 一、Step 0：送审基准核定、不可变快照与免锁双 PDF 预览保护

在修改任何一行 `.tex` 或绘图脚本前，必须先完成基线固定：

1. **核定唯一送审基准并清零残留差异**：
   - 核实外部审稿人实际阅读的精确 PDF（页数、SHA-256 及生成时间），对比当前 `paper/sections/*.tex` 与该 PDF 渲染文本是否 100% 一致（若工作区存在未定稿的半截草稿残留，先与用户确认对齐回干净送审基线，绝不在错位版本上盲改）。
2. **创建有上限的轻量轮次快照（Bounded-Disk Rolling Snapshot，封顶保留 2 份 `<5 MB`）**：
   - 仅在每轮外审修订开工前拍一次轻量快照（只备份纯文本 `.tex / .bib` + 1 份送审 `main.pdf`，**自动跳过**十几 MB 的 `page_previews/*.png`、`.sty` 与编译临时日志，并按 `--max-keep 2` 自动滚动淘汰更早的旧快照，绝不堆积备份垃圾占满磁盘）：
     ```bash
     python scripts/audit_paper.py snapshot --workspace workspaces/<project> --tag round1 --max-keep 2
     ```
3. **免锁单预览文件滚动机制（`--jobname main_rev`）**：
   - 逐题修订全过程中，用户常在桌面阅读器打开原版 `paper/main.pdf` 做左右屏比对（Windows 下直接重编 `main.pdf` 会报文件锁崩溃并污染 `main.log`）。
   - 因此，轮内绝不制造 `v2_1.pdf / v2_2.pdf` 等碎片文件，保持 `paper/main.pdf` 只读不动，始终滚动编译单一预览目标 **`--jobname main_rev`**（`paper/main_rev.pdf`）：
     ```bash
     python scripts/audit_paper.py audit --paper-dir workspaces/<project>/paper --workspace workspaces/<project> --jobname main_rev --render-pages --dpi 150
     ```
   - 直至整轮全部题目拍板且用户关闭阅读器后，再通过 `audit_paper.py promote` 一键转正并自动清场所有 `main_rev.*` 临时文件。

---

## 二、Step 1：六源实证交叉质证、合一位置映射表单与由易到难账本（⏸️ 强制停顿节点）

**绝对禁止仅按审稿提及票数盲目排优，或未经查证源码数据就顺着审稿人写改稿承诺！** 读取外部审稿文件后，并行对照本工作区 **6 类一手材料** 逐条验真：

1. **六源本地实证深挖**：
   - **① 文稿与表格源码（`paper/sections/*.tex`, `tables/*.tex`）**：核对定义顺序、公式投影算子、范围限定词（如 `monotonically`、`over published baselines`、显存上限口径）与表格聚合脚注（如某基线仅跑单序是否缺 `†` 注记）；
   - **② 按需查阅被点名的渲染页图（`paper/page_previews/page-*.png`）**：**仅读取审稿点名涉及的那几页 PNG**（严禁整本十几页大图全塞主窗口），既抓真实图文错位（曲线起点与正文不符、`cleveref` 印错 `Theorem/Proposition`、公式题号挤压掉行），又当场戳破**宽表错列读取、倒看数字（`0.90 → 0.06`）、波浪号看成横线或把页眉当重复章节标题**等 PDF/OCR 审稿幻觉；
   - **③ 实验与绘图脚本源码（`experiments/*.py`, `plots/*.py`）**：遇到公平性、初始化、子采样口径或耗时质疑时，**直接查 `.py` 代码而非盲信自己写的附录**（防“附录写错自己代码白白招黑”）；排查绘图脚本图例是否泄漏内部工程代号、图内是否画有硬编码文字框（如 `Sweet Spot`）；排查拟议工程加速（如微批权重缓存）在梯度累加下是否会因非叶子张量二次 `backward()` 崩溃；
   - **④ 深挖盘上现成遥测与逐题预测（`experiments/results/*.json`, `*_preds.jsonl`）**：优先搜寻盘上**其实已跑完落盘、只是未写入论文**的常规批大小零开销耗时、跨数据集奇异谱/有效秩遥测与消融列；若审稿质疑单种子统计显著性，优先用盘上现成逐题预测日志直接计算**精确配对 McNemar 检验 $p$ 值或配对 Bootstrap 置信区间**（零 GPU 即可硬核破案！）；
   - **⑤ 非脚本静态矢量图内嵌文字（如 `paper/figures/fig1_overview.pdf` / `.pptx` / `.drawio`）**：凡修改核心统计比例、模块名或符号，必须提取或查看架构图内嵌矢量字，**严防只改 `.tex` 漏改 Figure 1 内嵌数字造成首页自我打脸**；
   - **⑥ 文献溯源锁（`bib_provenance.json`）、`main.bbl` 与重名竞品检索**：核对 `bib_provenance.json` 识别审稿模型因知识截止日期产生的“未来 arXiv 编号错觉”；联网核实审稿点名漏引的近期工作是否真实存在、设定是否相同、**是否存在与本文消融简称高度重名混淆风险**（且对 RAG 型审稿工具切忌只丢裸 `\citep{...}`，必须配 1 句明确机制边界对比）；顺手排查 `.bbl` 脏字与经典期刊误标 `@inproceedings` 等问题。
   - **跨论点逻辑防反噬自检**：核查对次要异常的解释（如用“纯天花板效应”解释某模型无增益）是否会反向拆台全文主机制因果链（当审稿意见复杂、`>15` 条时，可派一次性只读子智能体对初版表单做冷眼交叉挑刺）。
2. **同步落盘两份互补文档（全量表单 + `<15 KB` `/compact` 接力账本）**：
   - **`workspaces/<project>/10_revision_plan.md`（参照 `templates/10_revision_plan.md`）**：采用人类审阅最高效的 **“问题 ↔ 送审论文精确位置（页码+章节/图表+源码行号） ↔ 六源核查实证 ↔ 修改措施与避坑预警”合一表结构**，清晰划分为 **多源共识真问题 (`C`)**、**单个 AI 精准抓出的隐蔽实锤 (`S`，严防被票数淹没)**、**越界索求 (`W`，严守奥卡姆反缝合)** 与 **经核实幻觉 (`H`，铁证驳回)**；
   - **`workspaces/<project>/10_revision_ledger.md`（参照 `templates/10_revision_ledger.md`，体量严控 `<15 KB`）**：将所有拟改项**按由易到难排成 `Q01 → QNN` 序列**，严格切分为 **Stage 1（零算力全量精修：第一档格式/`.bib`/排版微瑕 → 第二档技术表述/盘上数据深挖/图表重绘/叙事校准）** 与 **Stage 2（靶向算力补强：第三档极低算力等价提速/补测 → 第四档反事实机制干预）**，每题精准记录 `external_reviews.md#Lstart-Lend` 行号指针与幻觉免疫清单。
3. **⏸️ 强制停顿拍板**：向用户展示归并表单与 `Q01 → QNN` 排序账本，请用户确认纳改范围与推进节奏（**默认每次仅推进 1–2 题［或同类微瑕小批次］，绝对禁止未经明确指令一次性改写整篇论文！**）。

---

## 三、Step 2：Stage 1 零算力受控微循环、主动 `/compact` 卫生与反“自爆”修辞铁律

### 1. 主窗口“每次 1–2 题”六步交互微循环（切勿拆成碎片化改稿子智能体）
论文修改牵一发而动全身（共享 `rf:body_end` 页数上限、统一符号与跨节伏笔），**所有文稿编辑必须在持有全局脉络的主会话中完成**（子智能体仅用于高 I/O 文献查证或终稿只读冷眼审计）。每处理一道 `Q##` 严格遵循以下六步：
1. **查透根因，禁靠记忆背数**：落笔前必读相关 `.tex`、脚本与 JSON 实数（**严禁凭对话记忆默写指标导致张冠李戴**）。若遇 `.bib` 普遍存在 JSON 合成污染（期刊变会议、arXiv 年份配顶会名、S2 哈希链接），使用 `python scripts/bib_tool.py rebuild --bib workspaces/<project>/paper/references.bib` 直取官方原生 `.bib`；遇超长作者团队或网络超时的 `PLACEHOLDER_GOOGLE_SCHOLAR` 占位符，请用户贴入 Google Scholar 条目并以 `% [manual_bib]` 标记（**切勿在 `.bib` 条目外写含 `@` 的 `% @...` 注释以免经典 `bibtex` 解析崩溃，并核对模型代际防 Scholar 聚类串版**）。
2. **大白话第一性原理“先讲明白再动手”**：先用直观中文白话 + 具体 PDF 页码/极简算例向用户讲透：**① 审稿人到底在挑哪页哪句的刺 → ② 代码/数学/原始数据的真实底牌是什么 → ③ 备选改法及对前后文与页数的影响**。若用户表示“没看懂”，必须用玩具数字把公式或实验逻辑拆透（让人类作者彻底读懂每处改动，作者亲自通读往往能揪出 15+ 份 AI 审稿漏掉的主语/基线锚点硬伤）。
3. **重绘图与新增大表先出独立 PNG 预览**：凡涉及重设计数据图（如双联 Pareto 图；9+ 方法标注优先宽敞双子图而非拥挤三子图，被替换旧图可移入附录保持零数据隐藏）或新增流派对比表（先调研本方向锚点论文客观数学属性列，拒绝自嗨列名），**先渲染独立预览图供用户肉眼拍板视觉与配色，再同步修改 `.tex`**（暂时放不下正文的获批资产可在账本标 `📌 挂钩待放入 Q##`）。
4. **用户明确拍板后落笔，同源刷新 `paper_numbers.json` 并当轮结清 `rf:body_end` 行数账**：
   - **同源改数防错位**：凡新增统计指标（如配对 $p$ 值、常规耗时加速比）或切换统计切片（如单序 `Order 4` 切为三序均值 `Orders 4–6`），**必须先更新并重跑 `experiments/build_paper_numbers.py` 刷新唯一数值账本与 `plots/*.py` 数据图**（若涉及架构图内嵌数字，同步更新归档的 `figures/fig1_overview.pptx` 重导 `fig1_overview.pdf`），严禁靠 LLM 心算硬改 `.tex` 局部文字！
   - **局部手术与当轮控页**：严禁整文件重写；凡改动数值或定性口径必须横扫 `Abstract / Intro / Method / 图表 Caption / Exp / Conclusion / Appendix` 全文同步。若正文逼近页数上限，每新增几行必须当轮通过精炼套话、消除段末 1–3 词孤行（runt lines）或将次要子表下沉附录把页数收平，**严禁留到最后暴力删减核心消融基线，绝对禁止 `\vspace{-...}` 或改 `.sty`**。
5. **免锁编译六门禁（含 Gate 2B 四向数值防错位）与变动页放大巡检**：运行 `audit_paper.py audit --jobname main_rev --render-pages` 与 `bib_tool.py verify --offline`，确认 `rf:body_end <= max_body_pages`、`% @evidence` 100% 全绿、**Gate 2B 四向数值检查（裸经验数字漏标、同表同列切片混用、`\cref{tab:...}` 跨表错指、矢量图 PDF 内嵌旧数字孤岛）零告警**、0 编译/超宽报错，并**查看变动页 PNG** 核实公式无掉号、图字无碰撞；若因控页删减了任何此前答应保留的次要句，必须主动告知用户，严禁静默漏改。
6. **更新 `10_revision_ledger.md` 并主动管理 `/compact` 切点**：勾选 `[x] Q##` 并写下 1–2 行定稿摘要。每完成 **1–2 道重型工具/绘图/全书核查题**（或连续 **4–6 道轻量文字微修题**）及跨阶段节点，主动提示用户发送复合口令 **`/compact 进入 Q##（或下一阶段指令）`**；`/compact` 恢复后直接读 `<15 KB` 的 `10_revision_ledger.md` 并按 `#L###` 局部截取 20–40 行审稿原文，实现零膨胀、零失忆接力。

### 2. 反“防御性自爆（Self-Own）”与抗截断五大顶会修辞铁律
实战证明，Agent 为讨好严苛审稿人惯用的过度防御写法反而会导致审稿评分暴跌，改稿时必须严守：
- **① 黄金位置禁负向收尾**：严禁在 `Abstract` 或 `Introduction` 结尾挂道歉式折衷尾巴；方法权衡统一在实验分析节客观前置讨论，并配齐对冲实证（如生成流 `LA` 或高容量反转）。
- **② 正向界定范围，严禁自我拆台免责句**：禁用 `"rather than an isolated causal proof"`、`(rather than residual off-diagonal drift)` 或违背正则化/权重衰减数学事实的臆测自残句；改用正向实证表述（`"identifies a consistent empirical interaction..."`）。论述对比方法“欠拟合”时，必须以无约束空白基线（而非多任务联合上限 `MTL`）作为参考锚点。
- **③ `Limitations` 写连贯方法论边界，禁列 `(1)(2)(3)(4)` 自爆愿望清单**：严禁把未跑的评测集（如 `"open-ended coding / full dataset / multi-seed sweeps remain follow-ups"`）列成编号清单喂给审稿人照抄扣分！收敛为 1 段 3–4 句得体的方法论适用边界与自然扩展方向。
- **④ 工程流式旋钮与种子号归口附录，禁刷满正文图注**：将缓冲区行数、子采样上限等底层工程常数移入附录复现节（防把 `Method` 写成代码说明书并招来无谓超参盘问）；遵循本领域顶会惯例，在附录中性交代一次确定性种子即可（忌用 `"fixed seed"`，**更切忌在正文多张图表 Caption 反复刷 `(seed=42)` 人为放大单种子显著度**）。
- **⑤ 抗 12 页 PDF 截断自包含性**：外部 AI 审稿器常在 12–13 页截断长附录论文。正文引用附录推论或复杂度时，**严禁丢出未定义的孤立符号（如 `1+ε`）或无算式支撑的开销数字**，必须在正文行内直接写出 1 行核心定义/闭式算式摘要再指向附录完整证明。

### 3. 💡 Stage 1 收官后的“零算力中间复测门（Mid-Revision Re-Review Gate）”
当 Stage 1 全部零算力题目落袋且 `main_rev.pdf` 全绿后，**在租用任何 GPU 跑 Stage 2 之前**，强烈建议用户先拿新版 PDF 快速做一次外部基准复审（如 `Stanford Paper Review`）：既能当场检验零算力精修是否实打实涨分、有无缩页误伤，更常能发现诸如“配对显著性与去图注 `seed=42` 已彻底消解多种子质疑”，从而**直接省下 `>50%` 的高成本冗余算力**，将 Stage 2 火力 100% 集中于最新评审仍追问的核心机制缺口。

---

## 四、Step 3：Stage 2 靶向算力补强、轮询穿插计时与结果反转叙事重构（按需执行）

若拍板执行 Stage 2 实验项，**必须先在本地写好自包含执行蓝图 `workspaces/<project>/stage2_plan.md`（供 `/compact` 后直接读取），等实验全部落盘后再统一回填 LaTeX**：

1. **大白话三项前置把关（`⏸️` 租卡/开跑前确认）**：
   - 向用户清晰列出每组新增实验：**① 针对哪几位审稿人的哪条质疑 → ② 具体设置与拟填入的精确图表/章节 → ③ 跨机器表格拼行审计**（显式标注每张受影响表属于：*完全不动*、*同机整表全重测*［耗时表必须同会话重测全部对比行，严禁新旧机器拼表！］、*全新独立表*，或*同行补行*［须先过下方字节级对齐探针］）。
2. **只读锁复用、字节级环境对齐与 `/compact` 独立代码复审**：
   - **主入口复用与只读锁**：保持原 `eval_harness.py` SHA-256 与原 `exp_manifest.json` / `ledger.jsonl` 只读，复用原训练入口扩展分支并单独维护 `stage2_manifest.json`（锁定相同选参协议与 RNG 隔离；纯工程等价优化如按步叶子张量缓存须先过本地 CPU 多微批前向+反向梯度 `<1e-6` 等价单测，即可记入 `compatible_commits` 免废原精度账本）；
   - **云卡字节级对齐探针**：新租机器开跑前核对 Python / PyTorch / CUDA / `transformers` 版本、权重哈希、**不同模型源（如 HuggingFace vs. ModelScope）同名 `tokenizer` 的 `pad_token` 差异**，并跑显存/数值探针确认峰值显存与原环境零偏差；
   - **两步点火与省钱提醒**：环境对齐后提示用户 `/compact` 对新增实验代码做一次干净的一致性复审，随后通过 `remote_gpu.py` + `exp_dashboard.py`（禁挂 `schedule` 轮询）跑完打包拉回，并第一时间提醒用户停机/销毁按时计费云实例。
3. **多租户云 GPU 轮询穿插计时铁律（Round-Robin Interleaved Timing）**：
   - 共享云宿主机存在明显 CPU/频率负载波浪，顺序串行测速极易出现“加了额外算子反而比空白基线快 10%+”的物理假象！凡重测单步耗时或墙钟开销表，**必须在同一进程窗口内执行 `N 轮 × 每方法 K 步`（如 `4 轮 × 5 步`）轮询穿插计时**，核验物理单调性成立后方可入表。
4. **⏸️ 实验结果反转 / 超参平台期时的“全书多点位联动叙事重构门”**：
   - 若补跑结果推翻了初稿局部假说（如某优化器组合不仅没崩反而刷出最高分，或完全关闭裁剪 `c_clip → ∞` 表现持平），**回填前必须先梳理全书耦合点位地图**（`Abstract` + `Intro` + `Method` + `图表/图内标注框/Caption` + `Experiments` + `Conclusion`），用直观数据与用户对齐新机理解释（如升级为“优化器无关通用白化插件”或“宽平台鲁棒 + 浅层极端汇点护栏”），再 `/compact` 通读全稿一次性彻底刷新，严禁只塞表格数字而留存矛盾旧正文！

---

## 五、Step 4：六点冷眼语义/视觉回归质检、多轮收敛判据与双轨发布打包

### 1. 确定性双门禁 + 六点冷眼语义/视觉回归质检（Cold-Eye QA）
先跑通确定性门禁（所有新增正文与表格实数均须补齐 `% @evidence:path#key` 并 `bib_tool.py add/verify` 全绿）：
```bash
python scripts/bib_tool.py verify --bib workspaces/<project>/paper/references.bib --tex-dir workspaces/<project>/paper --workspace workspaces/<project>
python scripts/audit_paper.py audit --paper-dir workspaces/<project>/paper --workspace workspaces/<project> --jobname main_rev --render-pages --dpi 150 --out workspaces/<project>/09_paper_audit.md
```
随后由主窗口逐项（或派一次性只读 **`Cold-Eye Revision Auditor Subagent`**）执行脚本无法替代的 **六点语义与视觉回归核查**：
1. **`\cref` 语义目标对齐**：核实每处新改 `\cref{tab:...}` / `\cref{fig:...}` 指向的图表确实包含该句所引的数据集与指标（防分类附表与生成附表错引）；
2. **承诺列与表格粗体层级完整性**：核实正文/Caption 提及的列在 `tabular` 中无遗漏，且内部未恢复消融行与外部发表基线用 `\midrule` 分隔清晰、最优粗体无倒挂；
3. **重绘图与架构图放大防撞检视**：逐页检查重绘图表与 `fig1_overview.pdf` 的 PNG，确认新增柱子/改名图例无**文字压文字或撞分割线**，且图内硬编码文字框（如 `>65%` 框注）已与最新正文同步；
4. **括号换行空格排查**：确认无 `(` 后直接换行或留空格接 `% @evidence` 导致的 `( 8147.2 ms` 排版瑕疵（一律紧贴写 `(%`）；
5. **控页缩句限定词与并列主语核查**：对照 `paper_snapshots/round<R>_baseline/` 检查被压缩句，确保未因省 1 行误删关键限定词（如 `"over published baselines"`、`"prior"`），且分号前后多方法主语归属与加速比区间（`A–B× faster than X and Y`）对每个对象均精确成立；
6. **零记忆背数终核**：确认所有新写对比数值均直接源自 JSON / `.tex` 表并附 `% @evidence` 校验通过。

### 2. 多轮审稿（Round 2+）收敛与防过拟合停机准则
- 若对修订稿开展新一轮多源外部审稿（如 `paper_review_v2.md`），同样先做三桶分诊（`S` 单点真勘误 → `C` 跨表口径微调 → `H` 宽表错列 OCR 幻觉与算力愿望单），按小批次受控清零勘误；
- **果断停机准则**：当主流审稿源已给出明确接收推荐，且剩余意见开始**原样复读论文自身 `Limitations` 中的 Future Work**、纠结真实最新年份文献、或随机轮换边缘 RAG 文献时，主动建议用户果断停笔收官——**严禁为迎合单一自动审稿器的打分天花板在控页中误砍核心对比基线或关键闭式算式导致分数倒退**。

### 3. 定稿一键转正清场（`promote`）与可选双轨发布打包（arXiv + 独立脱敏复现仓）
- **一键转正并自动清理预览与快照垃圾**：确认用户已关闭桌面 PDF 阅读器后，运行 `promote` 将 `main_rev.pdf`（及 `.bbl`）原子转正为 `paper/main.pdf`，并**自动删除全部 `main_rev.*` 临时编译文件**（整篇课题终审结项时可加 `--prune-snapshots` 一并清空 `paper_snapshots/` 释放磁盘）：
  ```bash
  python scripts/audit_paper.py promote --workspace workspaces/<project>
  ```
  同步勾选完结 `10_revision_ledger.md` 与 `09_paper_audit.md`（若需正式会议 Rebuttal，可基于实证账本一键导出点对点回复稿）；
- **可选双轨公开打包（动手前必须先向用户确认备份与署名/仓库边界，绝不直接污染匿名投稿目录 `paper/`！）**：
  - **arXiv 预印本派生包（`workspaces/<project>/paper_arxiv/`）**：独立拷贝 `paper/` 填入真实作者单位与代码链接，验证正文与附录零意外串页，打包内含编译好 `main.bbl`（剔除 `.pdf/.log/.aux`）的干净 `.tar.gz`/`.zip` 源码包，并同步提供一份**剥离自定义 LaTeX 宏、仅含纯文本与基础 `$...$` MathJax 的网页元数据摘要**方便直接粘贴上传；
  - **独立脱敏开源复现仓**：在 `ResearchFlow/` 外部独立目录组装，彻底剥离 `.ssh/`、`.remote_host.json`、`01..10_*.md`、`external_reviews*.md`、修订账本及本机绝对路径（统一规范化为 `python3`），完整保留只读 `eval_harness.py`、原始结果 JSON、`plots/*.py`（支持 10 秒零 GPU 重出全部图表）、独立 `pytest` 单测与双语 `README.md`。
