---
name: exp-stage5-pilot
description: Stage 5 of ResearchFlow Experimentation. Pauses to confirm pilot compute (never silently running on the local host), executes a representative Gate 0 Pilot Falsification Test via remote_gpu.py + zero-token exp_dashboard.py, enforces a max-2-refinement circuit breaker (escalating to Stage 4 Idea Review on repeated failure), and locks the parsimonious method specification in 05_pilot_report.md.
---

# Stage 5 — `Gate 0` 先导实证、反过拟合护栏与方法定型 (`exp-stage5-pilot`)

在投入大算力构建全套主实验与消融矩阵之前，本技能承接 `04_handoff.md` 第 3 节，在真实底座模型与**具备完整分布代表性的验证集**上，以**受控弹性预算（常规单卡 `1–6 小时`，重型方向经用户知情确认可放宽至半天到一天 `12–24 小时` 以内，绝不因盲目卡死时长导致验证失真）**完成核心工作假设的**生死证伪**与**奥卡姆实战减法**，顺手测准真机吞吐率与显存基线，产出 `05_pilot_report.md`。

---

## 一、Step 1：算力与验证分布前置确认（⏸️ 强制停顿节点 — 严禁擅跑宿主本机）

1. 读取 `workspaces/<project>/04_handoff.md`（重点核对第 2 节核心公式/代码坐标与第 3 节 `Gate 0` 设置及 Go/No-Go 门槛）与 `03_idea_discussion.md`。
2. **算力边界铁律（承接 `.compute_policy.json` 与 `.remote_host.json`）**：
   - **严禁未经用户明确授权直接在宿主本机（Host CPU 或本机 GPU）上运行真实模型训练、推理或下载大模型权重**！（注意：即便 Stage 4 的 `.compute_policy.json` 曾允许在 `local_cpu` 跑 3 分钟合成数学仿真，也**绝不代表**允许在宿主本机跑 Stage 5 真实大模型先导实验！）
   - 若 Stage 4 已绑定远程 GPU（存在 `.remote_host.json` 且 `.compute_policy.json` 为 `remote_gpu`），向用户简明汇报 `Gate 0` 拟跑的模型、代表性验证集构成、对照项与预计时长（常规 `1–6h` 或半天内），请用户一键确认是否直接沿用该远程 GPU 启动；否则请用户提供本次 `Gate 0` 使用的远程 GPU SSH 连接或明确指定设备。

---

## 二、Step 2：远程环境初始化与“最小单因子可归因”先导构建

拿到用户确认的计算资源后，在 `workspaces/<project>/gate0_pilot/` 下构建最小可复现实验包：

1. **免转义连接与硬件探针**（使用零依赖工具 `scripts/remote_gpu.py`，免手搓密码转义）：
   ```bash
   # 首次绑定（通过环境变量或 stdin 一次性注入 Ed25519 公钥，绝不落盘明文密码）
   python scripts/remote_gpu.py init --workspace workspaces/<project> --ssh "ssh -p <port> <user>@<host>" --password-env RF_SSH_PASS
   # 核验显卡型号、显存、根盘 '/' 与数据盘（如 /root/autodl-tmp）剩余空间及 PyTorch/CUDA 环境
   python scripts/remote_gpu.py probe --workspace workspaces/<project>
   ```
2. **验证集分布代表性护栏（严防小切片失真与测试集泄漏）**：
   - **100% 物理封存官方 `test` 集**（仅使用官方 `val / dev / train` 划分，并将验证池拆为“开发集 A + 留出交叉核验集 B”两半）；
   - 先导验证集必须**按真实比例覆盖目标任务的核心异质维度**（如同时包含长文本与短文本、稀疏低基率簇与稠密高基率簇），严禁只在单一短文本玩具切片上锁死敏感阈值（否则正式大流极易出现全面弃权或崩溃）。
3. **弹性“最小单因子可归因对照”设计（拒绝生搬硬套固定 $2\times 2$ 模板）**：
   - 紧扣 `04_handoff.md` 第 3 节，按候选方法真实结构选择最精炼、每次仅变动单一机制因子的对照形态（而非机械凑齐 $2\times 2$ 格子）：
     - **单核心原语方法**：采用 `1×2` 或 `1×3` 对照（`Vanilla / Zero-Shot` vs. `Baseline-Clean` vs. `Baseline-Clean + 单核心原语`）；
     - **含附加子模块的方法**：采用**递进剥离阶梯**（`Baseline-Clean` → `+ 核心原语` → `+ 完整双模块`），仅当两组件存在强交互耦合时才构造正交因子对照；
     - **评分/检索/准则类方法**：优先采用**同轨迹零额外 GPU 多算子离线重评**（在线跑 1 次交互轨迹落盘，离线零算力同时评测 5–8 种竞争打分算子）；
   - 若核心故事包含“前人基线存在某种几何/统计退化现象”，同步记录该现象的定量诊断指标（可直接复用于论文引言/方法前导章节的动机探针图），并在运行循环中每隔若干步向 `gate0_pilot/results/live_progress.json` 原子覆写步级进度与实时中间指标。
4. **点火前两步快检**：
   - **代数/梯度单元测试**：编写极简测试验证核心算子数学性质（如正交性、等距性、边界非 `NaN`）；
   - **15 秒真机冒烟与长短样本吞吐标定**：跳过前 5–10 步编译/预热后，分别实测短样本与长样本/膨胀状态下的 **`steady_ms_per_step`**、**后处理/留出评测耗时**与 **`peak_vram_gb`**。

---

## 三、Step 3：后台守护运行 + 本地实时看板（严禁 Agent 挂定时器盯梢！）

1. 通过 `remote_gpu.py push` 秒传代码，并用 `remote_gpu.py launch` 挂入远端独立会话组后台运行（自动将 `HF_HOME` / `MODELSCOPE_CACHE` / `TORCH_HOME` / `TMPDIR` 重定向至数据盘）：
   ```bash
   python scripts/remote_gpu.py push --workspace workspaces/<project> --src gate0_pilot
   python scripts/remote_gpu.py launch --workspace workspaces/<project> --job-id gate0 --workdir gate0_pilot --gpu 0 --cmd "python run_gate0.py"
   ```
2. **严格区分短冒烟等待与后台训练监控（100% 杜绝 `schedule` 空烧缓存 Token）**：
   - **若任务预计 `<= 15–20 分钟`**（如快速小规模探针）：直接调用本地 Python 阻塞等待命令，跑完或异常时一次性返回，中间消耗 **0 个 LLM Token**：
     ```bash
     python scripts/remote_gpu.py wait --workspace workspaces/<project> --job-id gate0 --progress-file gate0_pilot/results/live_progress.json --timeout 1500 --abort-on-anomaly
     ```
   - **若任务预计 `> 20 分钟`**（常规 1–6h 或半天级先导实验）：点火后 `10–15 秒` 做**唯一一次存活快照检查**（`remote_gpu.py status` 确认进程未秒崩），随后**立即在本机后台启动独占端口实时看板**（`run_command(..., IsDaemon=true)`），把看板 URL 发给用户后 **Agent 立即结束当前回合停手**：
     ```bash
     python scripts/exp_dashboard.py --workspace workspaces/<project> --exp-subdir gate0_pilot --job-id gate0
     ```
   - **最高禁令**：**未经用户在对话中明确开口要求，绝对禁止 Agent 自行设置任何 `schedule` 定时唤醒去盯后台训练进度！** 全程交由零 Token 看板每 15 秒实时更新步数与指标，待用户通知跑完或主动提问时再执行 `remote_gpu.py pull` 拉回 `gate0_pilot/results/`。

---

## 四、Step 4：连调熔断护栏（最多 2 轮修正）与方法定型裁决（⏸️ 强制停顿节点）

### 🚨 反“小切片过拟合”与“最多 2 轮修正熔断 → 上报 Stage 4 复审 Idea”铁律
1. **严格限制修正轮次（`Gate 0` 后至多允许 `Gate 0b`、`Gate 0c` 两轮修正）**：
   - 每一轮重跑前必须明确界定性质：**① 纯工程实现 Bug 修复**（如索引错位、边界失忆，须同步应用到同壳对照基线保持公平），或 **② 方法组件做减法/调整**；
   - **严禁在同一小验证切片上连续拧核宽、准入阈值、混合权重去“凑过门槛”**！凡调整超参或门控规则，必须在预设留出的另一半未见验证子集（验证集 B）上确认无退化。
2. **满 3 轮未达标硬熔断（Escalation to Stage 4 Idea Review）**：
   - 若经过 **`Gate 0 → Gate 0b → Gate 0c` 共 3 轮** 后，候选核心机制仍无法在不外挂新规则补丁的前提下稳定跑赢 `Baseline-Clean`（或正负子簇严重顾此失彼）：**立即触发硬熔断，绝对禁止继续开 `Gate 0d / 0e` 硬磨**！
   - 必须如实汇总 3 轮实测反证数据，**派生历史隔离的 Stage 4 `Critical Reviewer Subagent`**（参照 `skills/idea-stage4-review-handoff/SKILL.md`，仿真算力直接沿用已落盘的 `.compute_policy.json` 无需重复询问硬件）结合真机失败现象重新审视 Idea 核心假设本身是否存在根本性边界缺陷，再停顿向用户汇报审查结论与抉择选项。

### 三选一最终定型裁决（暂停等待用户拍板）
参照 `templates/05_pilot_report.md` 如实撰写 `workspaces/<project>/05_pilot_report.md`（严禁报喜不报忧），给出三选一裁决并**暂停等待用户拍板**：
- **`GO`（原方案验证通过）**：核心假设与交叉验证门槛全部达标，锁定当前规格进入 Stage 6；
- **`SIMPLIFY / REFINE`（奥卡姆实战减法锁定更优变体）**：若实测发现**去掉某附加子模块后的极简变体效果更优或持平**，优先锁定极简变体作为主方法（同步更新 `04_handoff.md` 主线规格）；
- **`PIVOT / ESCALATE_TO_STAGE4`（核心假设受阻或满 3 轮熔断）**：诚实报告失效根因与 Stage 4 复审意见，与用户决策重构核心假设、收缩问题设定或退回 `skills/idea-stage3-ideation/SKILL.md`，绝不带病硬闯 Stage 6/7 烧冤枉钱。
