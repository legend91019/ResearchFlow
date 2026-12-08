# 10 Item-by-Item Revision Queue & `/compact` Handoff Ledger — <论文标题>

> **执行契约（供每次 `/compact` 后直接读取接力，文件体量严控 `< 15 KB`）**：
> 1. **推进节奏**：默认**每次仅解决 1–2 个问题**（或经用户同意的 3–5 项同类微小勘误小批次），严格执行 **“查透源码数据 → 大白话讲明问题与方案（重绘图先出 PNG 预览） → 用户拍板 → `--jobname main_rev` 六门禁编译与变动页放大巡检（严守 `rf:body_end` 页数上限） → 更新本账本 1–2 行定稿摘要”**。
> 2. **零失忆清窗**：每完成 1–2 道重型图表/全书核查题（或 4–6 道轻量文字题）及阶段切换前，落盘本账本并提示用户发送 **`/compact <下一题号或下一阶段指令>`**；恢复后**直接读取本账本**并按 `#L###` 行号局部查阅 `external_reviews.md`，**严禁整文件重读百 KB 原始审稿汇总**。
> 3. **基准与阶段指针**：轻量滚动快照位于 `paper_snapshots/round<R>/`（`audit_paper.py snapshot --max-keep 2`，`<5 MB`），当前预览输出至 `paper/main_rev.pdf`（保持 `paper/main.pdf` 免锁只读，整轮定稿后运行 `audit_paper.py promote` 转正并自动清理全部 `main_rev.*` 临时文件）。*（当 Stage 1 全部勾选完成进入 Stage 2 时，在此注明直接读取同目录 `stage2_plan.md`。）*

---

## 一、待逐个解决的问题排序总表（由易到难 `Q01` → `QNN`）

### 第一档（Stage 1A）：纯格式、官方 `.bib` 重整、图题与排版微瑕（0 GPU · 快速热身）
- [ ] **`Q01`**｜`<简明问题标题，如：全书官方原生 .bib 重整与 Google Scholar 占位符核验>`
  - **审稿出处**：`<分诊编号 C/S> — <审稿人名 章节条目> (external_reviews.md#Lstart-Lend)`
  - **涉及位置**：`<PDF 页码 + paper/sections/xxx.tex#L.. / paper/references.bib>`
  - **状态**：`待处理`
- [ ] **`Q02`**｜`<简明问题标题>`
  - **审稿出处**：`<分诊编号> — <审稿人名> (external_reviews.md#Lstart-Lend)`
  - **涉及位置**：`<PDF 页码 + 具体文件#行号>`
  - **状态**：`待处理`

### 第二档（Stage 1B）：技术表述、理论边界、盘上现成数据深挖与反“自爆”叙事打磨（0 GPU · 逐题亲自审定）
- [ ] **`Q03`**｜`<简明问题标题，如：盘上逐题预测配对显著性检验回填 / 核心对比图重绘 / 去自残免责句>`
  - **审稿出处**：`<分诊编号> — <审稿人名> (external_reviews.md#Lstart-Lend)`
  - **涉及位置**：`<PDF 页码 + 具体文件/绘图脚本/静态矢量图>`
  - **状态**：`待处理` *（如有跨题延期放入的表格/段落，用 `📌 挂钩待放入 Q##` 显式标记防遗忘）*

> 💡 **Stage 1 收官中间复测检查点**：`[ ]` 已完成全部零算力题目并通过基准外部复审检验分数变化，据此裁定下方 Stage 2 最终需跑队列并落盘 `stage2_plan.md`。

### 第三档（Stage 2A）：极低算力工程等价提速与零样本/存量权重补测（< 1–2 GPU 小时）
- [ ] **`Q04`**｜`<简明问题标题，如：按步叶子张量缓存优化与同机 N×K 轮询穿插重测耗时表>`
  - **审稿出处**：`<分诊编号> — <审稿人名> (external_reviews.md#Lstart-Lend)`
  - **涉及位置**：`<experiments/xxx.py + paper/tables/tab_xxx.tex>`
  - **状态**：`待 Stage 1 收官后统一批处理`

### 第四档（Stage 2B）：冲高分核心反事实机制干预对照（中等算力 · 靶向全覆盖）
- [ ] **`Q05`**｜`<简明问题标题，如：核心机制三组反事实干预消融与单变量优化器对照>`
  - **审稿出处**：`<分诊编号> — <审稿人名> (external_reviews.md#Lstart-Lend)`
  - **涉及位置**：`<experiments/xxx.py + paper/sections/04_experiments.tex>`
  - **状态**：`待 Stage 1 收官后统一批处理`

---

## 二、经核实无需改动的审稿幻觉 / 误读免疫备忘（`H1` → `Hk`，防 `/compact` 后误改）
- **`H1`**（`<审稿人>` `external_reviews.md#L..`）：`<一句话记录错误指控与本地铁证，如 OCR 倒看数字 / 宽表错列 / 知识截止日期误判真实年份文献>`。

---

## 三、已完成修订记录（`/compact` 后从此继续）
- *(每解决完 1 题在此追加 1–2 行：`✅ Q##（核心定稿决策与改动文件）：@evidence X/X PASS，.bib Y/Y PASS，0 警告，rf:body_end = M / M 页对齐，预览已输出至 paper/main_rev.pdf`。)*
