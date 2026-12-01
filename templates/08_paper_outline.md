# 08 Paper Narrative & Claim-Evidence Outline — <论文拟定英文标题>

- **立项日期**：YYYY-MM-DD
- **目标会议/期刊模板**：`<neurips | iclr | icml | cvpr | acl | arxiv | custom>`（正文页数上限：`<N 页>`，单/双栏：`<单栏 | 双栏>`）
- **同方向顶会写法画像依据**：`search_logs/stage8_writing_conventions.md`（参考锚点论文：`<slug_1>`, `<slug_2>`, `<slug_3>`）
- **已验证真实文献库**：`paper/references.bib` + `paper/bib_provenance.json` + 轻量速查索引 `paper/cite_keys.md`（当前已核实入库 `<M>` 篇，零 LLM 默写条目）
- **唯一实证事实基准**：以 `05_pilot_report.md`（最终锁定方法规格）、`07_exp_results.md`（经 `audit_exp.py` 验证的实验结果）与实际运行代码 `experiments/methods/*.py` 为准；任何早期在 `04_handoff.md` 中被先导实验简化或推翻的子模块一律排除在正文主张之外。

---

## 1. 核心科学叙事与 Claim-Evidence 严格映射表（前置防夸大审查）

- **一句话核心故事线（Core Thesis）**：...
- **与最近邻工作的精确机制区分（避免稻草人对比）**：...

| 贡献编号 | 论文拟声明的核心主张（Claim，精确控制适用边界） | 绑定的唯一事实源（`07_exp_results.md` 表/节、源码文件或定理） | 必须同步交代的前提或局限边界 |
| :---: | :--- | :--- | :--- |
| **C1** | ... | ... | ... |
| **C2** | ... | ... | ... |
| **C3** | ... | ... | ... |

---

## 2. 全文统一数学符号与术语命名表（Notation & Terminology Contract）

> Stage 9 撰写所有章节（`Intro / Related Work / Method / Experiments`）及后续制作架构图必须严格共用此表，严禁同物异名或符号冲突；内部工程代号（如 `Baseline-Clean`、`Gate 0`）在此映射为规范学术命名：

| 对象 / 概念 | 统一 LaTeX 符号或学术名称 | 维度 / 定义说明 | 对应代码变量或文件坐标 |
| :--- | :--- | :--- | :--- |
| 本文提出方法名 | `\textsc{MethodName}` | ... | `experiments/methods/...` |
| 公平对齐基线名 | ...（替代内部 `Baseline-Clean`） | ... | `experiments/methods/...` |
| ... | `$...$` | ... | ... |

---

## 3. 章节顺序与段落级详细大纲（对齐本方向顶会写法画像）

> 章节先后顺序（如 `Related Work` 置于第 2 节或第 5 节）与篇幅预算依据 `stage8_writing_conventions.md` 设定；每段写明**段旨句（Topic Sentence）**、**论证逻辑**及**拟引用的真实 `cite_key`**。

### Abstract（约 `<150–220>` 词）
- **四句逻辑链**（问题背景与瓶颈 → 核心洞察与方法机制 → 关键实验增益与开销表现 → 结论意义）：...

### Section 1: Introduction（预计 `<X>` 页，共 `<K>` 段）
- **P1（领域背景与核心任务）**：...（拟引代表作：`\citep{...}`）
- **P2（现有主流范式的演进脉络与结构性瓶颈）**：...（顺承 `02_paper_map.md` 演进轴，拟引：`\citet{...}, \citep{...}`）
- **P3（核心洞察与本文方法机制直觉）**：...（呼应预留的 Figure 1 Overview）
- **P4（实证亮点与贡献点汇总）**：...（严格对齐第 1 节 `C1–C3`）

### Section 2: Related Work（或置于 Experiments 后；分 `<2–4>` 个主题小节）
- **小节 2.1 `<流派/子问题名称>`**：梳理 `\citet{...}` 等代表路线 → **句尾差异化定位**：明确指出本文与之在 `<假设/机制/开销>` 上的本质区别。
- **小节 2.2 `<流派/子问题名称>`**：...

### Section 3: Preliminaries & Method（预计 `<Y>` 页）
- **3.1 问题形式化与前人瓶颈剖析**：核心定义与关键方程草稿 ...
- **3.2 `<核心方法模块>`**：动机 → 数学方程 → 算法直觉与复杂度分析（精确对齐 `experiments/methods/<ours>.py`）...
- **Figure 1（方法原理/架构图）图意规划**：拟展示的输入输出流、核心算子对比与关键信息（待 Stage 9 出初稿 PDF 后可导入 `Sivia` 生成高清图回填）。

### Section 4: Experiments（预计 `<Z>` 页）
- **4.1 实验设置（Setup）**：Benchmarks、Baselines、评测指标与公平对齐协议（依据 `06_exp_plan.md`）...
- **4.2 主实验对比（Table 1 预览与核心发现）**：...
- **4.3 去混杂消融与反事实分析（Table 2 / Figure 预览）**：...
- **4.4 机制探针、超参敏感度与计算开销对账**：...

### Section 5: Conclusion & Limitations
- **核心总结与诚实局限性陈述**（对齐 `07_exp_results.md` 第 5 节）：...

### Appendix（按需规划，承接超页证明/完整超参表/扩展切片）
- ...

---

## 4. 图表与三线表排布清单（Tables & Figures Allocation）

| 编号 | 类型 | 栏宽（单栏/通栏/环绕） | 放置章节 | 数据源或生成方式（附 `% @evidence` 映射说明） | 是否需微调 `plots/*.py` 版式 |
| :--- | :---: | :---: | :---: | :--- | :---: |
| `Figure 1` | 方法架构图 | 通栏 `figure*` / 单栏 | Sec 1 或 Sec 3 | 初稿预留框 → Stage 10 推荐经 `Sivia` 生成回填 | — |
| `Table 1` | 主实验三线表 | 通栏 `table*` / 单栏 | Sec 4.2 | `experiments/results/...` → `paper/tables/tab_main.tex` | — |
| `Figure 2` | 实验数据图 | ... | Sec 4.x | `figures/fig_e1.pdf` | 是 / 否 |
