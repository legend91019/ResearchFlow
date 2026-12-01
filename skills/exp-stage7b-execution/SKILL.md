---
name: exp-stage7b-execution
description: Stage 7B of ResearchFlow Experimentation. Executes a breadth-first Canary Wave before full multi-GPU/remote queues via run_matrix.py, launches the exclusive-port live heartbeat Kanban (exp_dashboard.py) with zero schedule polling, enforces Read-Only Live Inspection, and runs 4-lock anti-fabrication audit_exp.py (--replot --strict-provenance --require-table-evidence).
---

# Stage 7B — 金丝雀早筛、多卡断点队列、零 Token 实时看板与防编造保真交付 (`exp-stage7b-execution`)

本技能承接通过终锁盲审的 `experiments/` 代码、`exp_manifest.json` 与 `audit_lock.json`，负责**按“首种子金丝雀早筛 → 全量队列”安全执行实验、拉起独占端口带步级心跳的零 Token 本地看板、严守在线实验只读红线，并在跑完后通过四重防造假确定性审计交付 `07_exp_results.md`**。

---

## 一、Step 1：首种子金丝雀早筛（Canary Wave）+ 独占端口实时看板（100% 禁自挂定时器！）

1. **推送锁版代码（强制校验 `audit_lock.json` 与在线防覆盖锁）**：
   ```bash
   python scripts/remote_gpu.py push --workspace workspaces/<project> --src experiments
   python scripts/remote_gpu.py push --workspace workspaces/<project> --src ../../scripts/run_matrix.py --dest experiments/run_matrix.py
   ```
   - `remote_gpu.py push` 内置运行态保护：只要远端存在 `RUNNING` 任务默认拒绝覆盖；`run_matrix.py run --require-audit-lock` 在队列启动前及每个 `condition_id` 拉起前双重校验运行时 `.py` SHA-256 与 `audit_lock.json` 一致，并在每个条件完成后自动将产出文件的 SHA-256 记入 `ledger.jsonl` 的 `artifact_hashes`。
2. **两阶段安全点火（大规模矩阵优先跑 `--canary` 首种子横向早筛！）**：
   - **第一波（多基准/长周期矩阵强烈推荐：`--canary` 金丝雀早筛波次，耗总预算 `< 10%`）**：
     ```bash
     python scripts/remote_gpu.py launch --workspace workspaces/<project> --job-id main_canary --workdir experiments \
       --cmd "python run_matrix.py run --manifest exp_manifest.json --ledger results/ledger.jsonl --require-audit-lock --canary --gpus 0 --commit $(git rev-parse --short=12 HEAD)"
     ```
     先花 1–3 小时跑通前置缓存与各主基准的第 1 个种子（`seed_0`）。确认主方法在真实长流上无灾难性超参反转（如过度弃权垫底）后，再挂起全量队列（幂等 `ledger.jsonl` 自动跳过已完成的 `seed_0`，**零算力浪费**）：
   - **第二波（全量单卡/多卡守护队列，多卡直接传 `--gpus 0,1,2,3`）**：
     ```bash
     python scripts/remote_gpu.py launch --workspace workspaces/<project> --job-id main_exp --workdir experiments \
       --cmd "python run_matrix.py run --manifest exp_manifest.json --ledger results/ledger.jsonl --require-audit-lock --gpus 0 --commit $(git rev-parse --short=12 HEAD)"
     ```
3. **启动独占端口 + 步级心跳本地实时看板（`scripts/exp_dashboard.py` — 零 Agent Token！）**：
   - 点火后 `10–15 秒` 内做**唯一一次启动存活快照确认**（确认进程未秒崩），随即在本机后台守护启动实时看板（`run_command(..., IsDaemon=true)`，不写死冲突端口，由工具按课题自动分配独占端口并写入 `workspaces/<project>/.dashboard.json`）：
     ```bash
     python scripts/exp_dashboard.py --workspace workspaces/<project> --job-id main_exp
     ```
   - 读取终端打印（或 `.dashboard.json`）中的专属 `http://127.0.0.1:<port>` 地址发给用户——页面顶部醒目展示当前 `project_slug`，每 15 秒自动刷新远端 GPU/RAM/磁盘、总条件进度、**当前条件内层步级心跳条（`live_progress.json`）与实时中间指标**。
   - **最高禁令（告别后台盯梢烧钱）**：把看板链接发给用户后，**Agent 必须立即结束回合停手！未经用户在对话中明确开口要求，绝对禁止自设任何短周期或长周期 `schedule` 定时器轮询后台实验！**

---

## 二、Step 2：在线实验“只读诊断红线”与三类异常分级处置

### 🚨 在线实验“只读诊断红线”（Inspect-Only Live Experiment Rule — 最高铁律）
当正式队列正在远端运行时，若用户发消息询问状态（如*“跑到哪了 / 帮我评估还剩多久”*）：
1. **默认仅拥有 100% 只读检查权限**！只能调用 `exp_dashboard.py --once`、`remote_gpu.py status`、`remote_gpu.py profile` 或只读查看日志定位实况并清晰汇报；
2. **未经用户明确下达修改/停机指令，绝对禁止私自修改实验代码、绝对禁止执行 `remote_gpu.py kill` 杀进程或擅自重启队列！**

---

### 获批介入后的三类故障分级处置与爆炸半径（Blast Radius）重锁
1. **Ⅰ 类：基础设施与物理资源中断**（SSH 断连、抢占重启）：代码零改动直接重跑同一 `run_matrix.py run` 自动跳过已完成项续接。
2. **Ⅱ 类：代码实现 Bug 或算子性能修复**（遵循 `remote_gpu.py exec` 最小复现与三项回归锁，按 `run_matrix.py` 四级 **Blast Radius** 最小化返工并重签 `audit_lock.json`）：
   - **`NONE`（仅改 `plots/*.py` 或测试脚本）**：不影响运行时锁，无需重跑实验，仅需重过 `--replot` 与 AST 审计；
   - **`ISOLATED_METHODS`（仅改独立 `methods/<name>.py`）**：跑该方法单测 + 2 步冒烟 + 增量代码核查；`run_matrix.py invalidate --pattern "<该方法正则>"` 仅失效该方法旧账本（其余方法合法保留并记入 `compatible_commits`），随后 `run_matrix.py lock` 重签锁；
   - **`SHARED_CORE`（改动 `runner.py` 等公共管道）**：`invalidate` 受影响结果，重跑 `test_claims.py` + 2 步冒烟 + 增量盲审后重签 `run_matrix.py lock`；
   - **`EVALUATOR`（改动 `eval_harness.py`）**：获用户批准后刷新 `evaluator_sha256`、失效全部旧结果、干跑图表并通过盲审后重签锁。
3. **Ⅲ 类：真实科学负结果或金丝雀波次反转**：
   - **严禁静默删减失败的数据集/种子、暗调 Baseline 或私自编造修图**！如实保留结果向用户汇报，由人类研究者决策是否回退调整方案或收缩 Claim 边界。

---

## 三、Step 3：零编造确定性图表渲染、`audit_exp.py` 四重强审与清窗交付

全部计划条件完成并通过 `remote_gpu.py pull` 拉回本地 `workspaces/<project>/experiments/results/` 后：

1. **确保 100% 实验真实数据驱动的图表与汇总表（零 LLM 编造容忍）**：
   - 若存在表 B 零算力派生分析文件，必须通过确定性 Python 聚合脚本从 `ledger.jsonl` 登记的原始结果计算产出，并将派生相对路径登记在 `exp_manifest.json` 的 `"derived_artifacts"` 中（**严禁手工编写或让 LLM 凭印象拼凑无血统的 `.json/.csv` 数据文件**）；
   - 对照 `figures/figure_plan.md` 运行 `experiments/plots/plot_*.py` 导出矢量 `.pdf` + `300 DPI .png` 至 `workspaces/<project>/figures/`，回填 `figure_plan.md` 实测观察结论。
2. **撰写全表强制溯源的 `07_exp_results.md` 并执行 `audit_exp.py` 终审**：
   - 按 `templates/07_exp_results.md` 撰写结果报告，**所有定量结果表格的每一行指标数值必须附 `<!-- @evidence:experiments/results/...#key -->` 溯源标签**（优先由确定性制表脚本直接从结果 JSON 导出带标签的 Markdown 行，杜绝手抄错数或捏造数字）；
   - 强制开启 `--replot`、`--strict-provenance` 与 `--require-table-evidence` 执行全量保真审计，确保 `PASS`（零阻断报错）：
     ```bash
     python scripts/audit_exp.py \
       --manifest workspaces/<project>/experiments/exp_manifest.json \
       --ledger workspaces/<project>/experiments/results/ledger.jsonl \
       --plots-dir workspaces/<project>/experiments/plots \
       --figures-dir workspaces/<project>/figures \
       --results-md workspaces/<project>/07_exp_results.md \
       --replot \
       --strict-provenance \
       --require-table-evidence \
       --out workspaces/<project>/experiments/results/audit_report.md
     ```
   - 逐一核实报告中的 `INVESTIGATE_IDENTICAL_METRICS` 告警并交代物理原因；确认 `PASS` 后向用户交付完整实验结果与图表包，并**主动提示用户执行 `/compact` 或开启新会话窗口进入 Stage 8（`skills/paper-stage8-outline/SKILL.md`）开始论文大纲与撰写**。
