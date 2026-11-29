---
name: exp-stage7a-coding
description: Stage 7A of ResearchFlow Experimentation. Enforces 3-slice vertical coding (tracer-bullet first), modular plugin isolation, 4D device-agnostic resource hygiene, fail-first minimal-repro debugging with soft escalation, and a hash-bound Code-to-Claim audit lock (audit_lock.json).
---

# Stage 7A — 纵向切片编码、四维资源护栏与状态化盲审锁 (`exp-stage7a-coding`)

本技能承接用户确认后的 `06_exp_plan.md`、`figures/figure_plan.md` 与 `exp_manifest.json`，负责采用**纵向切片顺序**编写健壮的实验与绘图代码，并在正式挂起长耗时实验前完成**最小闭环打通 → 全分支同进程真数据冒烟与四维资源体检 → 绑定文件 SHA-256 的状态化独立盲审锁（`audit_lock.json`）**。

> **两条最高工程铁律**：
> 1. **先跑通端到端纵向最小闭环，再横向铺开 Baseline 矩阵**（严禁一口气写完上千行、十几个方法才第一次上真机，导致底座接口错位引发全局返工）。
> 2. **独立盲审不仅放在真机适配与性能优化定型之后，且必须签发 `experiments/audit_lock.json` 与代码文件哈希强绑定**——后续凡改动运行时 `.py` 代码，旧审计锁自动失效，未经对应范围复核严禁直接开跑。

---

## 一、Step 1：模块化目录解耦与“三步纵向切片（Vertical Slice）”开发顺序

1. **严禁编写上千行 `if/elif` 单文件大泥球（Modular Plugin Isolation）**：
   必须按职责解耦目录结构，避免改一个基线的内存逻辑把其他方法改崩：
   - `experiments/eval_harness.py`：只读评测器、确定性训练/验证切分与统一口径指标计算（SHA-256 写入 `exp_manifest.json`，严禁触碰测试集调参）；
   - `experiments/runner.py`：共享训练循环、条件等价微批累积、OOM 退避与检查点管理；
   - `experiments/methods/<method_family>.py`：各对比基线与我方变体的独立实现（对照 `papers/<slug>/repo/` 官方源码逐行核对，通过统一钩子接口接入 `runner.py`）；
   - `experiments/plots/`：读取 `results/` 原始 JSON/CSV/NPZ 的确定性制表与绘图脚本（严禁硬编码结果数字）。
2. **强制按“三步纵向切片（3-Slice Tracer-Bullet Order）”推进编码**（严禁横向大爆炸式一次性写完全部模块）：
   - **Slice 1 — 最小参考闭环（Tracer Bullet）**：先只写 `eval_harness.py` + `runner.py` + `1 个最简 Baseline` + `Ours 核心方法`（及机制触发测试），立即通过 `remote_gpu.py exec` 在少量真实数据上跑通“**数据加载 → 训练 2 步 → 评测生成 → 结果 JSON 落盘 → 制表脚本干跑**”全链路，第一时间钉死数据字典键名、分词/解码接口与显存分配器配置；
   - **Slice 2 — 批量接入其余 Baseline 并同进程复用底座冒烟**：公共底座钉死后，对照官方仓库编写其余 `methods/*.py`（本地先过接口单测），一次性 `push` 到远端，**在同一个验证进程内仅加载一次底座权重**批量跑完各方法的 2 步真数据冒烟、输出格式核验与后处理算子耗时检查（避免每写一个文件就冷启动重拉一次大模型浪费时间与上下文）；
   - **Slice 3 — 扩展副底座/辅助实验与完整矩阵锁定**：验证跨底座模型特殊配置差异（如默认 `generation_config`）、干跑全套 `plots/*.py`，最终冻结 `exp_manifest.json`。
3. **严禁瞎猜外部下载源与高风险手搓底层轮子**：
   - **数据源唯一事实核验**：优先直接打包同步本地 `papers/<slug>/repo/` 中已有的数据集，或使用 `stage6_exp_conventions.md` 已验证的官方归档包；**绝对禁止凭记忆编造未经验证的 HuggingFace 数据集 ID，绝对禁止用 `try/except: pass` 静默吞掉下载失败放空目录过检**（资产准备脚本末尾必须对所有数据集文件非空做硬断言）；
   - **原生接口优先与收益-风险权衡**：优化吞吐时优先查阅并使用框架原生支持参数（如 `logits_to_keep=1`）；**评估任何底层优化时必须同时权衡运行时间收益与引入数值不等价 Bug 的维护成本**——若收益有限却需从零重写复杂解码/算子循环对抗库版本差异，果断放弃手搓、采用原生实现。

---

## 二、Step 2：跨设备通用“四维资源护栏”与条件等价适配

无论目标机器是 24GB 消费卡、48GB 工作站卡还是 80GB 集群卡，编码时必须同时兜住 **四个物理维度**：

1. **维度 1 — GPU 显存与条件等价微批适配**：
   - 强制断言 `assert effective_batch_size % (micro_batch_size * num_gpus) == 0`；变长序列按全局有效批总监督词元数精确归一化 Loss；梯度裁剪、协方差/草图累积与投影严格绑定在 `optimizer.step()` 有效步边界；
   - 注意分配器兼容性：若某特殊批次调用 `torch.cuda.set_per_process_memory_fraction(...)`，须在 `exp_manifest.json` 对应条目的 `"env": {"PYTORCH_ALLOC_CONF": ""}` 中关闭 `expandable_segments` 防底层冲突；
   - 所有评测入口（含 `Zero-Shot`、`MTL` 等特殊分支）统一包裹自动降批 OOM 保护。
2. **维度 2 — 主机物理内存（Host CPU RAM `RSS`）防强杀**：
   - 大模型权重 CPU 备份、全协方差或对角 Fisher 矩阵极易撑爆 32–64GB 主机内存触发 Linux `OOM-Killer`！对重型矩阵优先采用分块流式计算；切勿对 `mmap` 张量调用 `.clone()` 拉回匿名内存；若为重型方法释放了 CPU 初始权重备份，外层重试逻辑必须检查备份存在性（防 `KeyError` 或拿脏权重重跑）。
3. **维度 3 — 磁盘空间与 `/tmp` 内存盘隔离**：
   - 远端机器根分区 `/` 常不足 30GB，且 `/tmp` 常为 RAM 挂载的 `tmpfs` 内存盘！统一使用 `remote_gpu.py`（已自动将 `TMPDIR`、`HF_HOME`、`MODELSCOPE_CACHE`、`TORCH_HOME`、`PIP_CACHE_DIR` 重定向至大容量数据目录）；
   - 模型权重只保留单一共享副本（过滤冗余 `.pth`/`.bin` 重复格式）；仅对单次耗时 `> 60–90 分钟` 的长序列开启任务级断点（采用 `.tmp` 原子覆写单份最新断点，严禁每跑一组存一份十几 GB 完整模型撑爆硬盘）。
4. **维度 4 — 重型 Baseline 后处理算子耗时防卡死**：
   - 严禁未经测速把大矩阵特征分解（如 `[14336, 14336] eigh`）丢给少核 CPU 死算，也严禁把几万个微小矩阵逐一调 GPU `cusolver` 承受同步延迟，或让 CPU 每步流式拷十几 GB Fisher 导致 GPU 利用率跌破 `20%`！按矩阵规模合理放置设备（大矩阵乘法/大分解上 GPU 逐流执行后立即释放显存，极小秩矩阵走亚毫秒 CPU LAPACK）。

---

## 三、Step 3：科学排障闭环协议、防“改 A 坏 B”回归锁与三道门禁

### 1. 科学排障闭环协议（Fail-First Debugging Protocol & 柔性熔断升级）
遇到任何运行报错、数值不等价或显存异常时，**严禁直接凭猜测改主工程然后重跑十几分钟的大脚本试错**，必须执行以下标准闭环：
1. **秒级最小失败复现优先（Minimal Repro via `exec`）**：用 10–25 行独立小脚本通过 `python scripts/remote_gpu.py exec --workspace ... --script repro.py` 在 **5–10 秒内**复现完整异常栈，并直接打印远端真实环境信息（如 `inspect.signature(...)`、`model.generation_config`、张量 shape/device）；
2. **单点最小补丁验证**：先让最小复现脚本变绿，再将补丁合入对应模块并运行受影响分支回归测试，最后才恢复完整冒烟验证；
3. **同根因连续失败“柔性三振升级”机制**（防止沉没成本局部死磕）：
   - **第 1 次失败**：常规局部定位与最小补丁修复；
   - **第 2 次同根因失败**：强制写出独立最小复现脚本，逐行核查第三方库当前版本源码或官方实现默认配置，严禁继续盲猜；
   - **第 3 次仍未解决**：**立即停止在同一条自定义技术路径上继续叠补丁**！优先退回框架官方原生路径、回滚到最近可用版本，必要时派生独立诊断 Subagent 或向用户如实报告阻塞根因。

### 2. 每次修改/提速/修 Bug 必过的“防改 A 坏 B”三项回归锁
凡对代码做性能优化、内存裁剪或 Bug 修复，落盘前必须核查：
1. **跨方法指标口径与数值等价锁**：加速手段（如跳格评测 `diag_last`、批内长度分桶）是否改变了任何指标（如遗忘率 `Fgt`）的数学定义？数据字典键名（如原始 `"prompt"` vs 预分词键）与模型输出前导换行符（如代码补全首字符 `\n`）是否在真实样本上实测非空？
2. **异常恢复路径注入锁**：不能只测正常路径！必须用 `unittest.mock` 人为抛一次 `OutOfMemoryError` 验证降批重试包装器自身不会因语法捕获顺序（如 `except TypeError:` 内嵌套抛错）或缺失字典键而崩溃。
3. **下游图表与清单同步锁**：凡改动 `eval_harness.py` 或输出字段，立即重生成 `exp_manifest.json`（刷新 `evaluator_sha256`）并干跑全部 `plots/*.py` 与制表脚本验证零断链。

---

### 3. 点火前依次通过的三道门禁（Gate 1 → Gate 2 → Gate 3 + `audit_lock.json`）

1. **门禁 1 — 本地机制、真实样本 Schema 与异常注入测试（`experiments/tests/test_claims.py`）**：
   - 覆盖 `06_exp_plan.md` 声明的核心代数/梯度触发断言、`grad_accum` 条件等价断言、**真实数据集样本格式解析断言**、**模拟 OOM 异常自愈断言**，以及 `audit_exp.py` 绘图脚本反硬编码 AST 扫描。
2. **门禁 2 — 远端真机“全方法分支 2 步真数据冒烟”与四维资源探针**：
   - 用 `remote_gpu.py probe` 与 `remote_gpu.py push` 部署远端环境和数据集（硬断言所有数据集文件非空）；
   - 通过 `remote_gpu.py exec` 在真实底座与真实样本上（同进程复用底座权重），对**清单涉及的每一个方法分支与特殊运行模式（含 `Ours`、重型 `Baseline/Oracle`、特殊显存认证分支等）各跑 2 步训练 + 1 次任务切换算子 + 1 小批评测**，记录最坏状态下的 **`worst_case_peak_vram_gb`、`peak_cpu_rss_gb`、磁盘余量与各方法算子耗时**；
   - *(可选)* 若用户在 Stage 6 提出了明确的时间预算上限，在此处用实测各环节秒数乘以 `exp_manifest.json` 精确调用次数核验总时长（若超支，先向用户汇报透明裁剪选项，获批后再调整清单）。
3. **门禁 3（状态化终锁门禁！）— 历史隔离盲审 + 签发 `experiments/audit_lock.json`**：
   - **仅当门禁 1 与门禁 2 全部通过、所有性能与显存代码彻底改定型后**，派生零编码对话历史的 `Code-to-Claim & Regression Blind Auditor Subagent`，对照 `04_handoff.md`、`06_exp_plan.md`、`figure_plan.md` 全面盲审最终代码（公式符号一致性、三层超参公平性、测试集物理隔离、异常恢复分支完备性、全套表格与图片字段绑定无遗漏），写入 `search_logs/stage7a_code_audit.md`；
   - 清零所有阻断项并重跑 `test_claims.py` 全绿后，**必须立即执行代码哈希锁签发命令**，将通过审计的运行时 `.py` 文件指纹固化到 `experiments/audit_lock.json`：
     ```bash
     python scripts/run_matrix.py lock \
       --manifest workspaces/<project>/experiments/exp_manifest.json \
       --audit-report search_logs/stage7a_code_audit.md \
       --note "Stage 7A Gate 3 full blind audit passed"
     ```
   - 随后正式进入 **Stage 7B（`skills/exp-stage7b-execution/SKILL.md`）**。
