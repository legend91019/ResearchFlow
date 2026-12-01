---
name: exp-stage7a-coding
description: Stage 7A of ResearchFlow Experimentation. Enforces 3-slice vertical coding (tracer-bullet first), modular plugin isolation, 4D resource hygiene, live_progress.json sub-step heartbeats, deterministic Gate 2 runtime multiplication via run_matrix.py estimate, and a hash-bound Code-to-Claim audit lock (audit_lock.json) before clean handoff to Stage 7B.
---

# Stage 7A — 纵向切片编码、四维资源护栏、确定性估时对账与终锁盲审 (`exp-stage7a-coding`)

本技能承接用户确认后的 `06_exp_plan.md`、`figures/figure_plan.md` 与 `exp_manifest.json`，负责采用**纵向切片顺序**编写模块化实验与确定性绘图代码，并在正式点火前依次通过**本地机制与反硬编码单测（Gate 1）→ 远端全分支真数据冒烟与 `run_matrix.py estimate` 确定性卡时核准（Gate 2）→ 绑定文件 SHA-256 的状态化独立盲审锁 `audit_lock.json`（Gate 3）**。

> **三条最高工程铁律**：
> 1. **先跑通端到端纵向最小闭环，再横向铺开 Baseline 矩阵**（严禁一口气写完上千行、十几个方法才第一次上真机）。
> 2. **短冒烟用 `remote_gpu.py exec / wait` 零 Token 等待，严禁挂 `schedule` 定时器轮询空烧上下文**。
> 3. **Gate 2 必须用真机实测吞吐通过 `run_matrix.py estimate` 做确定性总卡时与单条件粒度对账（超预算 `>25%` 强制暂停汇报）；Gate 3 签完 `audit_lock.json` 后主动提示 `/compact` 清窗再进 Stage 7B**。

---

## 一、Step 1：模块化目录解耦、内层实时心跳与“三步纵向切片（Vertical Slice）”开发

1. **严禁编写上千行 `if/elif` 单文件大泥球（Modular Plugin Isolation）**：
   必须按职责解耦目录结构，避免改一个基线把其他方法改崩：
   - `experiments/eval_harness.py`：物理隔离测试集真值的只读评测器、确定性数据切分与统一口径指标计算（SHA-256 写入 `exp_manifest.json`，严禁触碰测试集调参）；
   - `experiments/runner.py`：共享训练/推理循环、条件等价微批累积、OOM 退避、原子检查点管理，以及**内层步级实时心跳写入器**——每隔若干步/题（及进入 `holdout` 等子阶段时）向 `experiments/results/live_progress.json` 原子覆写 `{"condition_id": ..., "phase": ..., "step": ..., "total_steps": ..., "pct": ..., "metrics": {...}}`（确保 Stage 7B `exp_dashboard.py` 每 15 秒实时展示内层步数与中间指标，绝不黑盒盲跑）；
   - `experiments/methods/<method_family>.py`：各对比基线与我方变体的独立插件（对照 `papers/<slug>/repo/` 官方源码核对，通过统一接口接入 `runner.py`）；
   - `experiments/plots/`：读取 `results/` 账本登记原始数据（或 `manifest.derived_artifacts` 确定性派生文件）的制表与绘图脚本（**严禁硬编码任何实验数值序列或方法字典，哪怕脚本里写了 `open/json.load` 也会被 `audit_exp.py` AST 拦截**）。
2. **强制按“三步纵向切片（3-Slice Tracer-Bullet Order）”推进编码**：
   - **Slice 1 — 最小参考闭环（Tracer Bullet）**：先只写 `eval_harness.py` + `runner.py` + `1 个最简 Baseline` + `Ours 核心方法`（及机制触发测试），立即通过 `remote_gpu.py exec` 在少量真实数据上跑通“**数据加载 → 运行 2 步并刷新 `live_progress.json` → 留出/生成评测 → 结果 JSON 落盘 → 绘图脚本干跑**”全链路；
   - **Slice 2 — 批量接入其余 Baseline 并同进程复用底座冒烟**：公共底座钉死后，对照官方仓库编写其余 `methods/*.py`（本地先过单测），一次性 `push` 到远端，**在同一个验证进程内仅加载一次底座权重**批量跑完各方法的 2 步真数据冒烟、输出格式核验与算子测速；
   - **Slice 3 — 扩展副底座/辅助实验与细粒度清单校准**：验证副底座特殊配置、干跑全套 `plots/*.py`，确保 `exp_manifest.json` 保持单条件 `<= 90–120 分钟` 的原子粒度（严禁把全方法×全种子捆成一个十几小时的黑盒脚本）。
3. **数据源唯一事实核验与原生接口优先**：
   - 优先打包同步本地 `papers/<slug>/repo/` 现成数据集或 `stage6_exp_conventions.md` 已验证归档包；**绝对禁止凭记忆编造 HuggingFace 数据集 ID，绝对禁止用 `try/except: pass` 静默吞掉下载失败**（资产准备脚本末尾必须对所有数据文件非空做硬断言）；
   - 若某数据准备或缓存脚本需在远端运行数分钟（`<= 15–20 分钟`），统一调用 `remote_gpu.py launch` 配合 **`remote_gpu.py wait --job-id ... --timeout 1200`** 在本地 Python 阻塞等待完成，**严禁设置 `schedule` 定时器反复唤醒烧 Token**。

---

## 二、Step 2：跨设备通用“四维资源护栏”与条件等价适配

编码时必须同时兜住 **四个物理维度**：
1. **维度 1 — GPU 显存与条件等价微批适配**：强制断言 `assert effective_batch_size % (micro_batch_size * num_gpus) == 0`；变长序列按全局有效批总监督词元数精确归一化 Loss；梯度裁剪与子空间投影严格绑定在 `optimizer.step()` 有效步边界；所有评测与留出分支统一包裹自动降批 OOM 保护（注意 `set_per_process_memory_fraction` 与 `expandable_segments` 互斥）。
2. **维度 2 — 主机物理内存（Host CPU RAM `RSS`）防强杀**：重型协方差/Fisher 矩阵采用分块流式计算；禁对 `mmap` 张量调 `.clone()`；释放 CPU 备份权重后重试分支须检查存在性。
3. **维度 3 — 磁盘空间与 `/tmp` 内存盘隔离**：统一通过 `remote_gpu.py` 将 `TMPDIR / HF_HOME / MODELSCOPE_CACHE / TORCH_HOME / PIP_CACHE_DIR` 导向数据盘；共享单一权重副本（过滤冗余 `.bin/.pth`）；长条件（含长留出评测循环！）必须按固定步长用 `.tmp` 原子覆写单份检查点，防断电重跑。
4. **维度 4 — 重型算子设备放置防卡死**：按矩阵规模合理放置 GPU 流式执行或亚毫秒 CPU LAPACK，防 GPU 利用率跌破 `20%`。

---

## 三、Step 3：科学排障协议、防回归锁与点火前三道门禁

### 1. 科学排障闭环协议（Debugging Protocol — 秒级最小复现 & 柔性三振熔断）
1. **秒级最小失败复现优先（`remote_gpu.py exec`）**：遇到报错或数值异常，先写 10–25 行独立小脚本通过 `python scripts/remote_gpu.py exec --workspace ... --script repro.py` 在 **5–10 秒内**复现完整异常栈与真实签名；
2. **单点补丁与三项回归锁**：修复后同步核查 **① 跨方法指标口径与数值等价锁**、**② `unittest.mock` 注入 `OutOfMemoryError` 自愈恢复锁**、**③ `exp_manifest.json` 哈希与 `plots/*.py` 零断链锁**；
3. **同根因连续 3 次失败柔性熔断**：第 3 次仍未解决立即停止在同一自定义路径叠补丁，退回官方原生实现或如实升级汇报。

---

### 2. 点火前依次必过的三道门禁（Gate 1 → Gate 2 → Gate 3 + `audit_lock.json`）

1. **门禁 1 — 本地机制、真实样本 Schema 与反硬编码单测（`experiments/tests/test_claims.py`）**：
   - 覆盖 `06_exp_plan.md` 声明的机制触发断言、真值物理剥离断言、条件等价断言、模拟 OOM 自愈断言，以及调用 `audit_exp.scan_plot_script_ast` 验证全部 `plots/*.py` 零硬编码数组/字典。
2. **门禁 2 — 远端真机“全分支真数据冒烟” + `run_matrix.py estimate` 确定性卡时与粒度硬核准**：
   - 在真实底座与**包含长文本、膨胀状态、多步交互及留出集样本**的真实数据上，同进程跑通全部方法分支冒烟，记录最坏状态下的 **`worst_case_peak_vram_gb`、`peak_cpu_rss_gb`、磁盘余量**，并将实测单步耗时、膨胀态耗时与单题留出评测耗时写入 `experiments/results/gate2_timing.json`；
   - **强制运行确定性乘算估时与原子粒度检查（严禁靠心算漏算留出集或多步乘积！）**：
     ```bash
     python scripts/run_matrix.py estimate \
       --manifest workspaces/<project>/experiments/exp_manifest.json \
       --timing-profile workspaces/<project>/experiments/results/gate2_timing.json \
       --gpus 0 \
       --budget-hours <agreed_budget_or_0>
     ```
   - **超预算 / 粗粒度熔断**：① 若输出存在 `granularity_warnings`（单条件 `> 120m` 或多方法多种子巨石包），当场将清单拆细；② 若用户设定了时间/资金预算且 `over_budget == true`（实测折算总时长超出约定预算 **`> 25%`**），**严禁直接签锁开跑**！必须先向用户透明汇报 `top_time_consumers` 耗时大户拆解表与无损裁剪方案（如留出集抽样/减少次要波次种子），获批调整清单后再进入门禁 3。
3. **门禁 3（状态化终锁门禁）— 历史隔离盲审 + 签发 `audit_lock.json` + 清窗交接**：
   - **仅当门禁 1 与门禁 2 全部通过、所有代码与细粒度清单彻底改定型后**，派生零编码对话历史的 `Code-to-Claim & Regression Blind Auditor Subagent` 对照 `04_handoff.md`、`06_exp_plan.md`、`figure_plan.md` 全面盲审最终代码，写入 `search_logs/stage7a_code_audit.md`；
   - 清零阻断项并重跑 `test_claims.py` 全绿后，立即签发代码 SHA-256 锁 `experiments/audit_lock.json`：
     ```bash
     python scripts/run_matrix.py lock \
       --manifest workspaces/<project>/experiments/exp_manifest.json \
       --audit-report search_logs/stage7a_code_audit.md \
       --note "Stage 7A Gate 3 full blind audit passed"
     ```
   - **标准清窗切点（Stage 7A → Stage 7B）**：此时全部实验代码已由 `audit_lock.json` 哈希冻结，不再需要编码期的十余万行终端排障上下文——向用户汇报三道门禁验收结果，**主动建议用户先执行一次 `/compact`（或开启新窗口）再进入 Stage 7B（`skills/exp-stage7b-execution/SKILL.md`）正式点火**。
