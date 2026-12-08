<p align="center">
  <img src="docs/assets/banner.svg" width="940" alt="ResearchFlow Architecture Banner">
</p>

<h3 align="center">
  <b>Good Insight + Standardized Workflow = Scientific Research</b>
</h3>
<p align="center">
  <i>Don't Rebuild the Agent Runtime — Engineer How Coding Agents Conduct Real Scientific Research.</i>
</p>

<p align="center">
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/Version-v0.7.1-0ea5e9?style=flat-square" alt="Version 0.7.1"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-f59e0b?style=flat-square" alt="MIT License"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/Core_Deps-Zero_(Stdlib_Only)-10b981?style=flat-square" alt="Zero Core Dependencies"></a>
  <a href="AGENTS.md"><img src="https://img.shields.io/badge/Host_Agents-Claude_Code_%7C_Codex_%7C_Antigravity-6366f1?style=flat-square" alt="Host Agents"></a>
  <a href="tests/"><img src="https://img.shields.io/badge/Tests-Passing-22c55e?style=flat-square&logo=pytest&logoColor=white" alt="Tests Passing"></a>
</p>

<p align="center">
  <b>🇺🇸 English</b> · <a href="docs/README_CN.md">🇨🇳 简体中文</a>
</p>

<p align="center">
  <a href="#-at-a-glance">At a Glance</a> ·
  <a href="#-why-researchflow">Why ResearchFlow?</a> ·
  <a href="#️-architecture">Architecture</a> ·
  <a href="#-the-12-stage-research-lifecycle">12-Stage Lifecycle</a> ·
  <a href="#️-system-comparison">Comparison</a> ·
  <a href="#-quick-start">Quick Start</a> ·
  <a href="#️-zero-dependency-cli-toolkit">CLI Toolkit</a>
</p>

---

## ✨ At a Glance

**ResearchFlow** is a lightweight **Research Workspace Protocol** designed to run natively inside modern coding agents (**Claude Code**, **Codex**, **Antigravity**). Instead of maintaining 70,000+ lines of brittle `while True: llm.chat()` plumbing, ResearchFlow equips your host coding agent with **stage-scoped scientific skills**, **context-isolated subagent audits**, and **zero-dependency Python stdlib CLIs**:

| Core Capability | What ResearchFlow Enforces | Failure Mode Eliminated |
| :--- | :--- | :--- |
| **📖 Lossless Primary Sources** | `fetch_paper.py` (`--batch` / `--workers 4` / `--skip-existing`) concurrently unpacks original arXiv `.tex`, `macros.tex`, and shallow-clones official GitHub repos with exact `file:Lstart-Lend` indices (`index.md`). | Lossy `Abstract → Card → Summary` telephone-game distortion & slow serial fetching. |
| **🧭 Zero-Blind-Spot Retrieval** | `cite_graph.py` merges multi-seed S2 + OpenAlex across **3 temporal buckets** (`latest` / `mid-horizon` / `foundational`) + `--scan-bib` 2-hop `.bib` radar + multi-query `--arxiv-recent` zero-lag stream. | Missing 0-citation preprints, counter-evidence, or OpenReview competitors. |
| **🪒 Anti-Accretion & Blind Critic** | Caps novelty at **1–2 tightly coupled primitives**, separates `Baseline-Clean` bugfixes, confirms Stage 4 simulation compute once (`.compute_policy.json`), and pairs Round-1 blind review with Round-2 targeted delta & coupled regression checks (max 2 rounds). | 4-module "patchwork monsters", unbudgeted 60-min CPU loops, and confirmation-bias self-approval. |
| **🧪 Compute-Gated `Gate 0` Pilot** | Confirms compute upfront (never silently taxing the local host), tests flexible single-factor controls on representative validation splits (`05_pilot_report.md`), and enforces a **max-2-refinement circuit breaker** escalating back to Stage 4 Idea Review. | Burning 150 GPU-hours on an empirically dead idea or overfitting thresholds on tiny toy slices. |
| **🛡️ 4D Preflight, Canary & Audit Lock** | 3-slice vertical coding, 4D hardware guards, Gate 2 deterministic wall-clock multiplication (`run_matrix.py estimate` blocking `>25%` budget overruns & `>120m` monoliths), breadth-first `--canary` first-seed waves, and SHA-256 `audit_lock.json`. | 4x runtime blowups from hidden holdout loops, 12-hour uninterruptible monolith jobs, and post-audit silent code drift. |
| **📊 Zero-Token Live Kanban & 4-Lock Audit** | Exclusive workspace-port `exp_dashboard.py` with inner step heartbeats (`live_progress.json`) & `remote_gpu.py wait` (zero `schedule` polling), paired with 4-lock `audit_exp.py` (`--replot --strict-provenance --require-table-evidence`). | Port hijacking across workspaces, frozen `0/20` progress bars, context-exploding timer wakeups, and LLM-fabricated plots/tables. |
| **📝 Single-Source Numbers & Style-Locked LaTeX** | `build_paper_numbers.py` feeds one JSON (`paper_numbers.json`) to both `plots/*.py` and `% @evidence` `.tex` (zero LLM mental math); official native `.bib` + 1-line `cite_keys.md` (`bib_tool.py`); 3-step human-in-the-loop [Sivia](https://github.com/exsinger-hub/Sivia) `Figure 1` (`prompt → web UI → editable .pptx`); Gate 2B 4-way numeric/scope checks & isolated `page-*.png` layout audit. | Figure-table-prose slice mismatches (`Order 4` vs `Orders 4–6`), stale numbers inside `fig1_overview.pdf`, JSON-corrupted BibTeX, multi-page PNG token bloat, and `\vspace{-...}` desk-rejects. |
| **🔄 Human-Paced Multi-Review Revision** | Bounded `<5 MB` rolling snapshots (`audit_paper.py snapshot --max-keep 2`) + viewer-safe `--jobname main_rev` + `promote` auto-cleanup; 6-source review fact-checking into location-mapped `10_revision_plan.md` & `<15 KB` `Q01→QNN` `/compact` ledger (`10_revision_ledger.md`); **1–2 items per turn**, anti-"Self-Own" rhetoric, mid-revision zero-GPU re-review gate & interleaved GPU timing. | Opaque 25-item batch rewrites, Windows PDF file-lock crashes, backup disk bloat, defensive "self-own" score drops, and burning 50%+ wasted GPU hours on unnecessary multi-seed reruns. |

---

## 🔥 Recent Releases

- **`v0.7.1` — Cohesive Stage 9–11 Paper Pipeline: 3-Step `Sivia` Diagramming, 4-Way Cross-Artifact Numeric Locks, Bounded Snapshots & 1–2 Item `/compact` Revision Loop**: Distills a week-long multi-round 22-page ICML paper revision (`15+` external AI reviews, `1,137` `% @evidence` tags) across [`paper-stage9-drafting`](skills/paper-stage9-drafting/SKILL.md), [`paper-stage10-polish`](skills/paper-stage10-polish/SKILL.md), [`paper-stage11-revision`](skills/paper-stage11-revision/SKILL.md), [`audit_paper.py`](scripts/audit_paper.py), and [`bib_tool.py`](scripts/bib_tool.py): (1) **Bounded Rolling Snapshots, Viewer-Safe Previews & Auto-Clean Promotion**: adds `audit_paper.py snapshot` (`max_keep=2` rolling text+PDF backups `<5 MB`, skipping `page_previews/*.png` & build logs), `--jobname main_rev` (avoiding Windows PDF-viewer locks on `main.pdf`), and `promote` (atomic `main_rev.pdf → main.pdf` + automatic temp-file cleanup); (2) **Single-Source Derived Numbers & Gate 2B 4-Way Numeric Consistency**: mandates pre-computing table cells and derived prose deltas/speedups/units/$p$-values into one scope-keyed `paper_numbers.json`, backed by `audit_paper.py` Gate 2B automated checks for **untagged empirical prose floats**, **unfootnoted table-column slice mixing**, **`\cref{tab:...}` prose-to-table value mismatches**, and **stale embedded numbers inside vector figure PDFs (`fig1_overview.pdf`)**; (3) **Practical 3-Step `Sivia` Architecture Figure Workflow (Stage 10)**: aligns with real multimodal ergonomics—Agent generates a template-verified `Sivia` production prompt from draft `main.pdf` → User generates/iterates raster draft in web UI → Agent invokes `Sivia` to reconstruct an archived editable `figures/fig1_overview.pptx` for fine-tuning and vector `.pdf` backfill; (4) **1–2 Item `/compact` Micro-Loop, Anti-"Self-Own" Rhetoric & Official Native `.bib` (`bib_tool.py rebuild`)**: pairs unified location-mapped `10_revision_plan.md` with a `<15 KB` `Q01→QNN` ledger (`10_revision_ledger.md`), enforces 5 anti-self-sabotage & 12-page truncation-resilience writing rules, adds a mid-revision zero-GPU re-review gate + multi-tenant interleaved GPU timing + 6-point Cold-Eye QA, and upgrades `bib_tool.py rebuild` to fetch official native `.bib` (ACL/NeurIPS/PMLR/DOI/OpenReview/arXiv) with `PLACEHOLDER_GOOGLE_SCHOLAR` / `% [manual_bib]` support.
- **`v0.7.0` — Lightweight Multi-Source External Review Triage & Tiered Paper Revision (`Stage 11`)**: Closes the post-draft refinement loop ([`paper-stage11-revision`](skills/paper-stage11-revision/SKILL.md)) when users gather independent external AI or peer reviews into `external_reviews.md`: (1) **Five-Source Ground-Truth Fact-Checking (`10_revision_plan.md`)**: cross-checks reviewer critiques in parallel against local `.tex`, targeted `page-*.png` renders, actual `experiments/*.py` code, already-logged `experiments/results/*.json` telemetry, and `bib_provenance.json` + live competitor verification—separating **multi-reviewer consensus**, **single-reviewer high-value catches**, **overreaching wishlists (guarded by Occam anti-accretion)**, and **verified OCR/cutoff hallucinations** into a 3-tier ROI plan (`0 GPU` / `<1–2h GPU` / targeted `E2`) for one-line user sign-off; (2) **Equivalence-Preserving Optimization & Existing Gate Reuse**: preserves `ledger.jsonl` accuracy runs via `compatible_commits` when 2-step float equivalence holds for pure engineering speedups, and enforces cross-section consistency + `bib_tool.py` / `audit_paper.py` gates on prose edits; (3) **Surgical BibTeX & `cleveref` Hardening**: makes `bib_tool.py` acronym bracing idempotent across repeated upserts, protects corporate/colon authors (`Qwen :` → `{Qwen}`), wires `\AddToHook` `\crefalias` hooks across all 6 conference templates (preventing `\cref{prop:...}` from misprinting `Theorem`), and adds `.bbl` & Stage 11 leak checks to `audit_paper.py`.
- **`v0.6.0` — Ideation Runtime Acceleration, One-Time Simulation Compute Policy & 2-Round Delta Re-Audit (`Stages 1 → 4`)**: Eliminates the 3–4 hour Ideation bottlenecks exposed in forensic session profiling without sacrificing `L2/L3` source depth or falsification rigor: (1) **Stage 4 Upfront Simulation Confirmation & Reuse (`.compute_policy.json`)**: pauses once before `>15s` coupled simulations to confirm execution target (`skip_heavy_sim` / `local_cpu` / `local_gpu` / `remote_gpu`), persists `.compute_policy.json` for zero-reprompt reuse across revision loops, and enforces vectorized NumPy/PyTorch `<=180s` bounds (eliminating 60-minute unvectorized Python loop stalls); (2) **Round-1 Cold Audit vs. Round-2 Targeted Delta & Coupled Regression (Max 2 Rounds)**: replaces dogmatic full-web/full-repo cold restarts on revision passes with explicit `Delta Summary` checks (anti-patchwork subtraction check + delta scoop check on new operators only + full coupled state-machine regression) and defers purely empirical real-data uncertainty to Stage 5 `Gate 0`; (3) **Concurrent Batch CLIs & Single-Pass Stage 2**: upgrades [`fetch_paper.py`](scripts/fetch_paper.py) (`--batch`, repeatable `--arxiv`, `--workers 4`, `--skip-existing`, `--before-date`) and [`cite_graph.py`](scripts/cite_graph.py) (multi-seed positional IDs + repeatable `--arxiv-recent` with `ThreadPoolExecutor` deduplication) so a single `Deep Search & Fetch Subagent` completes retrieval, batch unpacking, and `--scan-bib` in one pass.
- **`v0.5.1` — Lean Context Hygiene for Paper Synthesis (`Stages 8 → 10`)**: Auto-generates compact 1-line-per-paper `paper/cite_keys.md` lookup tables in [`bib_tool.py`](scripts/bib_tool.py) (avoiding full `.bib` reads), keeps Stage 9 default context strictly lean (`08_paper_outline.md` + `07_exp_results.md` + `stage8_writing_conventions.md` + `cite_keys.md` with on-demand JIT access to `04/05/06` & code), and isolates Stage 10 `page-*.png` visual layout inspection inside a disposable `Visual Layout Inspector Subagent` so zero multi-page PNG tokens bloat the main conversation window.
- **`v0.5.0` — Canary Waves, Deterministic Budget Multiplication, Exclusive Heartbeat Kanban & 4-Lock Anti-Fabrication Audit (`Stages 5 → 7B`)**: Hardened the experimentation loop based on full end-to-end multi-day GPU runs: (1) Stage 5 flexible single-factor controls on representative validation splits + a **max-2-refinement circuit breaker** that escalates repeated failures back to Stage 4 `Critical Reviewer` instead of slice-overfitting; (2) Stage 6 dual-layer peer auditing with **strict top-venue/journal priority** over preprints; (3) [`run_matrix.py`](scripts/run_matrix.py) `--canary` breadth-first 1st-seed waves, `estimate` deterministic Gate 2 step/holdout runtime multiplication (`>25%` budget overrun & `>120m` monolith blockers), and `artifact_hashes` output SHA-256 provenance; (4) [`remote_gpu.py wait`](scripts/remote_gpu.py) zero-token blocking wait for short jobs + strict ban on self-scheduled polling timers; (5) [`exp_dashboard.py`](scripts/exp_dashboard.py) exclusive workspace-hashed ports (`SO_EXCLUSIVEADDRUSE`), project-slug banners, and `live_progress.json` inner step heartbeats across both Stage 5 & 7B; and (6) [`audit_exp.py`](scripts/audit_exp.py) 4-lock anti-fabrication enforcement (unconditional sequence/dict AST float check, ledger artifact provenance, `--replot` clean re-execution, and `--require-table-evidence`).
- **`v0.4.0` — Peer-Profiled Paper Synthesis, Anti-Chimeric `.bib` Verification & Visual LaTeX Audit (`Stages 8 → 10`)**: Added [`bib_tool.py`](scripts/bib_tool.py) (zero-LLM-memorization BibTeX resolution across CrossRef/S2/OpenAlex/arXiv, automatic preprint-to-venue upgrades, non-short-circuiting 3D chimeric-citation detection, and citing-sentence ↔ verified-abstract extraction), [`audit_paper.py`](scripts/audit_paper.py) (SHA-256 `.sty/.cls/.bst` tamper locks, anti-desk-reject layout checks, `% @evidence` `mean ± std` table verification, 4-step MiKTeX/TeX Live compilation, exact `rf:body_end` page-budget enforcement, and `pdftoppm` page rasterization), 6 built-in official venue templates (`neurips`, `iclr`, `icml`, `cvpr`, `acl`, `arxiv` + custom template support), and recommended integration with [Sivia](https://github.com/exsinger-hub/Sivia) for editable method overview figures.
- **`v0.3.2` — Vertical-Slice Coding, Fail-First Debugging & Stateful Audit Locks**: Enforced 3-slice tracer-bullet coding order, fail-first minimal-repro debugging with 3-strike soft escalation, hash-bound `audit_lock.json` (`run_matrix.py lock` + blast-radius classification + mid-queue mutation guard), and automatic live-job overwrite protection on `remote_gpu.py push`.
- **`v0.3.1` — Battle-Hardened Experimentation & Live Kanban**: Added `Experiment Setup Auditor Subagent` (`stage6_exp_conventions.md`), `remote_gpu.py exec` quote-free runner & `/tmp` `tmpfs` isolation, modular plugin coding rules, reordered final-lock `Code-to-Claim` audit, **Inspect-Only** live run protection, optional on-demand runtime budgeting, and the zero-token live web dashboard [`exp_dashboard.py`](scripts/exp_dashboard.py).
- **`v0.3.0` — Full Experimentation Loop (`Stages 5 → 7B`)**: Added compute-gated `Gate 0` pilots, *Log Once, Slice Many* experiment/figure planning (`figure_plan.md`), conditional-equivalent hardware adaptation, multi-GPU queue runner [`run_matrix.py`](scripts/run_matrix.py), and post-run verifier [`audit_exp.py`](scripts/audit_exp.py).
- **`v0.2.0` — Ideation Hardening**: Added 3-tier citation balancing, `--scan-bib` 2-hop co-citation radar, `--arxiv-recent`, `--before-date` backtesting cutoffs, Occam anti-accretion caps, and coupled state-machine falsification reviews.

---

## 🤔 Why ResearchFlow?

Most open-source "autonomous research" pipelines promise *"One Command → One Full Paper."* When tested on real frontier ML topics, they break down in three predictable places:

### 1. Where Autonomous Pipelines Fail in **Ideation**
- **Shooting Before Drawing the Target**: Inventing a *"Novel Angle"* and *"Expected +8% Gain"* at Stage 1 before reading a single real paper.
- **800-Character Abstract Compression**: Stripping away theorem assumptions, custom LaTeX macros, appendix ablations, and undocumented tricks in official codebases.
- **Context Pollution & Sycophantic Drift**: Flooding a single chat window with raw searches until repeated context compactions cause amnesia and parameter-prior guessing.

### 2. Where Autonomous Pipelines Fail in **Experimentation**
- **Premature Toy Downgrading vs. Unbudgeted Cartesian Explosions**: Either collapsing LLM/vision ideas into 8-condition MLP toys, or scheduling 200+ runs by guessing peer dataset sizes without checking `8× H100` vs. `1× 24GB/48GB` conventions.
- **Silent Scientific Invalidation on OOM**: Halving `batch_size` on `CUDA OOM` without scaling `grad_accum_steps` or checking `optimizer.step()` / subspace-hook boundaries—changing optimization dynamics behind the researcher's back.
- **1,600-Line Monolithic God-Scripts & Early-Audit Drift**: Packing 15 baselines into one `if/elif` script where fixing memory for Baseline A breaks OOM recovery for Baseline B, after code review already finished.

### 3. Where Autonomous Pipelines Fail in **Paper Writing & Multi-Reviewer Revision**
- **Lossy Markdown-to-LaTeX Regex Converters & Monolithic Batch Rewrites**: Writing prose in Markdown breaks `\citet/\citep` grammar, multi-row `booktabs` tables, and two-column floats; letting an agent batch-rewrite 25 review items in one pass strips authorial control, breaks coupled equations, and creates messy backup clutter or PDF viewer file-lock crashes.
- **Cross-Artifact Numeric & Slice Drift**: Even when individual numbers exist on disk, plots draw 3-order means (`64.0%`), prose and `Figure 1` cite single-order numbers (`46.7%`), table columns silently mix scopes without `†` footnotes, and LLM mental-math speedups (`1.67×` vs `1.06×`) drift out of sync across revisions.
- **Chimeric Citations, JSON-Corrupted BibTeX & Defensive "Self-Own" Score Drops**: Synthesizing `.bib` from API JSON turns journals into `@inproceedings` and pairs arXiv years with conference names; meanwhile, agents appeasing harsh reviewers insert negative Abstract endings, `"rather than a causal proof"` disclaimers, and `(1)–(4)` missing-experiment `Limitations` wishlists that actively lower review scores.
- **Blind Compilation & Desk-Reject Formatting Hacks**: Inspecting `.tex` text instead of rendered PDF pages misses overflowing wide tables, overlapping plot labels, and illegal `\vspace{-...}` margin-squeezing hacks.

> **Our Core Principle — Engineering Autonomy vs. Scientific Authority:**
> The **Agent** has full engineering autonomy to sync SSH environments, profile bottlenecks, recover from crashes, render deterministic vector plots, and typeset LaTeX—but **zero unauthorized authority** to run heavy workloads on your local machine, alter scientific claims, fabricate `.bib` entries, mutate official `.sty` files, silently drop failed seeds, or kill/modify a live experiment without your explicit approval.

---

## 🏛️ Architecture

```mermaid
flowchart TB
    Human["👤 Human Researcher<br/>Scope & Idea Challenges · Compute Negotiation · Outline Sign-Off & Final Polish"]
    Host["🧠 Host Coding Agent (Claude Code / Codex / Antigravity)<br/>JIT Line-Range Reasoning · Modular Plugin Coding · Lean 4-File LaTeX Drafting"]
    Kanban["📊 Local Live Kanban (exp_dashboard.py)<br/>Exclusive Port (8765–8964) · Heartbeat · Zero Agent Tokens"]

    subgraph Protocol["📜 Stage-Scoped Protocol & Skills"]
        Const["AGENTS.md / CLAUDE.md<br/>4-Way Evidence · Anti-Accretion · Inspect-Only · Style-Lock Rules"]
        P1["Phase I: Ideation (Stage 1–4)<br/>idea-stage1 .. idea-stage4"]
        P2["Phase II: Experimentation (Stage 5–7B)<br/>exp-stage5 · stage6 · stage7a · stage7b"]
        P3["Phase III: Paper Synthesis & Revision (Stage 8–11)<br/>paper-stage8 · stage9 · stage10 · stage11"]
    end

    subgraph Subagents["🛡️ Disposable Context-Isolated Subagents"]
        Sub1["Survey, 4-Angle Search & L1–L3 Reader Subagents"]
        Sub2["Blind Critical Reviewer (Stage 4)"]
        Sub3["Experiment Setup & Code-to-Claim Auditors (Stage 6 & 7A)"]
        Sub4["Venue Writing Profiler, Claim/Citation & Visual Layout Auditors (Stage 8 & 10)"]
    end

    subgraph Tools["⚙️ Zero-Dependency Python Stdlib CLIs (scripts/)"]
        T1["cite_graph.py · fetch_paper.py"]
        T2["remote_gpu.py · run_matrix.py · exp_dashboard.py · audit_exp.py"]
        T3["bib_tool.py · audit_paper.py"]
    end

    subgraph Disk["💾 Auditable Workspace State (workspaces/&lt;project&gt;/)"]
        D1["01_scope.md → 02_paper_map.md → 03_idea_discussion.md → 04_handoff.md"]
        D2["05_pilot_report.md → 06_exp_plan.md → 07_exp_results.md &amp; results/ledger.jsonl"]
        D3["08_paper_outline.md → paper/ (paper_numbers.json · sections/*.tex · main.pdf) → 09_paper_audit.md → 10_revision_plan.md &amp; 10_revision_ledger.md"]
    end

    Human <--> Host
    Human -.->|"Real-Time Read-Only View"| Kanban
    Protocol --> Host
    Host --> Subagents
    Subagents --> Tools
    Host --> Tools
    Kanban --> Tools
    Subagents --> Disk
    Host <--> Disk
```

---

## 🔬 The 12-Stage Research Lifecycle

Each stage loads **only one active `SKILL.md`** and persists clean state files to `workspaces/<project>/`, letting you run `/compact` or open a fresh chat window between phases with zero context degradation.

### Phase I — Evidence-Grounded Ideation (`Stages 1 → 4`)

| Stage | Skill | Core Mechanism | Output Artifact |
| :--- | :--- | :--- | :--- |
| **Stage 1**<br/>Landscape & Scope | [`idea-stage1-landscape`](skills/idea-stage1-landscape/SKILL.md) | Survey-first taxonomy discovery (or **1–3 seed-paper fast-track**); formal prerequisite definitions before locking an `A → B → C` lineage branch. | `01_scope.md` |
| **Stage 2**<br/>4-Angle Paper Map | [`idea-stage2-literature-map`](skills/idea-stage2-literature-map/SKILL.md) | Single-pass multi-seed 3-tier citation graph + multi-query `--arxiv-recent` + OpenReview/Workshops + dual operators + counter-evidence + concurrent `fetch_paper.py --batch` + `--scan-bib` 2-hop radar; parallel `L1–L3` audits. | `02_paper_map.md`<br/>`papers/*/notes.md` |
| **Stage 3**<br/>Parsimonious Ideation | [`idea-stage3-ideation`](skills/idea-stage3-ideation/SKILL.md) | Conflict/confound & repo-surgery lenses; **1–2 primitive complexity cap**; `Baseline-Clean` separation; mandatory component search-back; `Explore / Challenge / Refine / Pivot` tracking. | `03_idea_discussion.md` |
| **Stage 4**<br/>Blind Falsification | [`idea-stage4-review-handoff`](skills/idea-stage4-review-handoff/SKILL.md) | `⏸️` **One-time simulation target confirmation (`.compute_policy.json`)**. Round 1 zero-history 5-Scalpel audit + Round 2 targeted delta & coupled vectorized regression (max 2 rounds); exports `Gate 0` Go/No-Go handoff. | `04_handoff.md`<br/>`critical_review.md` |

### Phase II — Pilot Lock, Blueprint Design & Audited Execution (`Stages 5 → 7B`)

| Stage | Skill | Core Mechanism & Human Touchpoints (`⏸️`) | Output Artifact |
| :--- | :--- | :--- | :--- |
| **Stage 5**<br/>`Gate 0` Pilot Lock | [`exp-stage5-pilot`](skills/exp-stage5-pilot/SKILL.md) | `⏸️` **Confirm pilot GPU upfront** (never silently runs on host). Runs flexible single-factor controls on representative val splits, live Kanban monitoring (zero `schedule` timers), and a **max-2-refinement circuit breaker** (escalating to Stage 4 review on 3rd failure). `⏸️` **Locks `GO / SIMPLIFY / PIVOT`**. | `05_pilot_report.md` |
| **Stage 6**<br/>Audited Exp Plan | [`exp-stage6-design`](skills/exp-stage6-design/SKILL.md) | Spawns `Experiment Setup Auditor` with **top-venue/journal priority** (`stage6_exp_conventions.md`); separates **GPU Runs** vs. **Zero-GPU Derived Views**; enforces `<=120m` atomic conditions + breadth-first `Canary Wave`; writes `figure_plan.md`. `⏸️` **Negotiates compute & scope**. | `06_exp_plan.md`<br/>`figures/figure_plan.md`<br/>`exp_manifest.json` |
| **Stage 7A**<br/>Vertical Slice & Lock | [`exp-stage7a-coding`](skills/exp-stage7a-coding/SKILL.md) | 3-slice tracer-bullet coding (`methods/*.py`) + `live_progress.json` heartbeats + `remote_gpu.py exec/wait`; 4D guards; Gate 1 (`test_claims.py`) → Gate 2 (real-data smoke + **`run_matrix.py estimate` blocking `>25%` budget overruns**) → **Gate 3 (blind audit + `audit_lock.json`)** + `/compact` handoff. | `experiments/*`<br/>`audit_lock.json`<br/>`stage7a_code_audit.md` |
| **Stage 7B**<br/>Canary, Kanban & Audit | [`exp-stage7b-execution`](skills/exp-stage7b-execution/SKILL.md) | Runs `--canary` 1st-seed wave before full multi-GPU queue (`run_matrix.py --require-audit-lock`); **exclusive-port live Kanban (`exp_dashboard.py`)**; **Inspect-Only** live rule; **4-lock `audit_exp.py` (`--replot --strict-provenance --require-table-evidence`)**. | `07_exp_results.md`<br/>`figures/*.pdf` |

### Phase III — Peer-Profiled Outline, Style-Locked LaTeX, Visual Audit & External Review Revision (`Stages 8 → 11`)

| Stage | Skill | Core Mechanism & Human Touchpoints (`⏸️`) | Output Artifact |
| :--- | :--- | :--- | :--- |
| **Stage 8**<br/>Style Profile & Outline | [`paper-stage8-outline`](skills/paper-stage8-outline/SKILL.md) | Spawns `Writing Conventions Subagent` to dissect 3–5 peer top-venue `.tex` sources (`stage8_writing_conventions.md`); resolves official native `references.bib` + compact `cite_keys.md` + `bib_provenance.json` via `bib_tool.py`; locks Claim-Evidence grounding & unified notation in `08_paper_outline.md`. `⏸️` **Signs off narrative & venue**. | `08_paper_outline.md`<br/>`paper/references.bib`<br/>`paper/cite_keys.md` |
| **Stage 9**<br/>Single-Source LaTeX Draft | [`paper-stage9-drafting`](skills/paper-stage9-drafting/SKILL.md) | Initializes venue template with SHA-256 `.template_lock.json`; runs `build_paper_numbers.py` so `plots/*.py` & `% @evidence` `.tex` share **one scope-keyed `paper_numbers.json` (zero LLM mental math)**; drafts modular `sections/*.tex` (with realistic `Figure 1` placeholder & anti-self-sabotage redlines) in a **lean 4-file context**; passes 6-gate + Gate 2B 4-way numeric checks. | `paper/main.pdf` (`v0`)<br/>`results/paper_numbers.json`<br/>`paper/sections/*.tex` |
| **Stage 10**<br/>3-Step `Sivia` & Blind Polish | [`paper-stage10-polish`](skills/paper-stage10-polish/SKILL.md) | `⏸️` **3-step human-in-the-loop [Sivia](https://github.com/exsinger-hub/Sivia) `Figure 1`**: Agent drafts `sivia_production_prompt.txt` from `main.pdf` (`v0`) → User generates/iterates raster image in web UI → Agent reconstructs archived editable `figures/fig1_overview.pptx` & vector `fig1_overview.pdf`; runs `bib_tool.py verify --extract-claims`, `Anti-Self-Own Blind Auditor`, and isolated `Visual Layout Inspector` (`page-*.png`). | `paper/main.pdf` (`v1`)<br/>`figures/fig1_overview.pptx`<br/>`09_paper_audit.md` |
| **Stage 11**<br/>Controlled Review Revision | [`paper-stage11-revision`](skills/paper-stage11-revision/SKILL.md) | Rolling `<5 MB` `audit_paper.py snapshot` (`max_keep=2`) + viewer-safe `--jobname main_rev`; 6-source checks into location-mapped `10_revision_plan.md` + `<15 KB` `Q01→QNN` `/compact` ledger (`10_revision_ledger.md`). `⏸️` **Solves 1–2 items/turn** with plain-language briefings, `paper_numbers.json` + Gate 2B 4-way sync, anti-"Self-Own" rules, mid-revision zero-GPU re-review gate, interleaved GPU timing, Cold-Eye QA & `promote` auto-cleanup (`+ paper_arxiv/`). | `10_revision_plan.md`<br/>`10_revision_ledger.md`<br/>`paper/main.pdf` (final) |

> 🎨 **Author's Practical Model Setup & 3-Step `Sivia` Figure Workflow (`Gemini Carbon` + Web ImageGen + `Sivia`)**:
> - **Main Workflow & System Optimization (`Stages 1–11`)**: Our real-world runs—across literature mapping, ideation, GPU experiment coding, and human-paced paper revision—are primarily driven with **Gemini Carbon** (inside Antigravity).
> - **Stage 10 Method Overview Diagrams via [Sivia (`exsinger-hub/Sivia`)](https://github.com/exsinger-hub/Sivia)**: Direct CLI raster image generation inside coding agents is often weak and hard to steer. In practice, the highest-quality workflow is a **3-step relay**: **(1)** let the Agent read Stage 9's `paper/main.pdf` (`v0`) and follow `Sivia` (`design-scientific-figure`) to generate a template-verified `sivia_production_prompt.txt`; **(2)** paste the prompt into a web UI (ChatGPT / Gemini web) to generate the raster draft, sending it back to the Agent to tune the prompt if needed; **(3)** once satisfied, feed the approved image to the Agent (`Codex / GPT` recommended for `Sivia`'s `recreate-scientific-figure` / `edit-powerpoint-live`) to reconstruct an editable `figures/fig1_overview.pptx` for quick fine-tuning and crisp vector `fig1_overview.pdf` export!

---

## ⚖️ System Comparison

| Dimension | AutoResearchClaw | autoresearch (Karpathy) | Agentic Scientist (v3) | AgentLaboratory | AI-Researcher | **ResearchFlow** |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Runtime Architecture** | 23-stage custom pipeline (~71k LOC) | Host coding agent + `program.md` | Headless agents in Docker + `SKILL.md` | Custom multi-role Python loop | Custom Docker agent framework | **Host coding agent + Workspace Protocol (~5k LOC)** |
| **Literature & Source Fidelity** | 800-char truncated abstract cards | None (pure optimization loop) | Post-hoc citation fetch during writeup | 5-paper arXiv summary loop | Seed papers + paged `.tex` viewer | **3-tier graph + `.bib` radar + untouched `.tex` & `repo/` (`L0–L3`)** |
| **Experiment Design Grounding** | Hardcoded hardware prompt + `<=8` cond cap | Human pre-authors `prepare.py` | Human/task pre-authors `task.md` | Free-form dialogue | Single-model engineering plan | **Subagent-audited peer conventions + *Log Once, Slice Many* + `figure_plan.md`** |
| **Baseline & Hardware Fairness** | Rewrites baselines; halves `bs` on OOM without `grad_accum` | Run 0 unmodified `train.py`; `TOTAL_BS` invariant | Sealed RPC evaluator + matched method deadlines | Loose single script; LLM vibe-scores stdout | Bans direct repo imports; 2-epoch dev check | **Official `repo/` surgery + 3-tier params + verified conditional equivalence** |
| **Live Monitoring & Post-Run Audit** | Blocking foreground SSH; regex float check | `> run.log` + `grep`; `git reset` | GPU UUID leases + `.prov.json` `@evidence` | Captures stdout only (`stderr` lost) | Static LLM `Judge Agent` | **Detached SSH + zero-token Web Kanban + append-only `ledger.jsonl` + `audit_exp.py`** |
| **Paper & Citation Fidelity** | Markdown→LaTeX regex; fake `.tex` "PDF review"; short-circuited `.bib` check | None (stops at `results.tsv`) | Heavy Docker `draw.io` + 4-layer read-only claim audit (>20k LOC) | No `.bib`; 1-pass `pdflatex`; reward-hacked edits | Static style templates; LLM-memorized `@article` | **Peer `.tex` profiling + `bib_tool.py` anti-chimeric/entailment check + style-locked `.tex` + `pdftoppm` visual audit + `Sivia` hook** |

---

## ⚡ Quick Start

### 1. Clone & Optional Dev Setup

All core scripts under [`scripts/`](scripts/) use **100% Python 3.10+ standard library** and run out of the box with zero mandatory dependencies:

```bash
git clone https://github.com/legend91019/ResearchFlow.git
cd ResearchFlow

# Optional: install PyMuPDF (fallback for PDF-only papers without arXiv LaTeX source) + pytest
pip install -e ".[pdf,dev]"
```

*(Optional)* Configure academic API keys for higher rate limits, and install a local TeX distribution (TeX Live or MiKTeX + `pdftoppm`) for Stage 9–10 PDF compilation & visual layout checks:
```bash
export S2_API_KEY="your_semantic_scholar_key"   # Auto-falls back to OpenAlex on HTTP 429
export OPENALEX_EMAIL="you@university.edu"      # Joins OpenAlex polite pool
```

### 2. Open in Claude Code, Codex, or Antigravity

Open the `ResearchFlow/` folder in your coding agent. It automatically loads [`AGENTS.md`](AGENTS.md) / [`CLAUDE.md`](CLAUDE.md) and routes to the active stage skill *(in practice we run the main workflow and iterative optimizations with **Gemini Carbon**, and switch to **Codex / GPT** in Stage 10 when invoking `Sivia` for method diagrams)*.

#### Mode A — Start from a Broad Research Direction (`Stage 1 → 4`)
```text
I want to explore continual learning for LLMs with a 24GB–48GB single-GPU budget.
Initialize workspaces/cl_peft and start Stage 1 landscape research.
```

#### Mode B — Fast-Track from 1–3 Seed Papers (`Stage 2 → 4`)
```text
Starting from O-LoRA (arXiv:2310.14152) and InfLoRA (arXiv:2404.00228), initialize workspaces/ortho_cl
and jump directly into Stage 2 4-angle deep search and L1–L3 paper mapping.
```

#### Transitioning into Pilot, Execution & Paper Synthesis (`Stage 5 → 10`)
> **Context Hygiene Tip**: Open a fresh chat window (or run `/compact`) at the 4 standard handoff boundaries: `04_handoff.md` → Stage 5, `exp_manifest.json` → Stage 7A, `audit_lock.json` → Stage 7B (clearing coding/debug logs), and `07_exp_results.md` → Stage 8 (plus `08_paper_outline.md` → Stage 9)!
```text
Read workspaces/ortho_cl/07_exp_results.md and follow ResearchFlow Stage 8 to profile peer writing conventions,
build the verified bibliography, and draft 08_paper_outline.md targeting ICML.
```

---

## 🛠️ Zero-Dependency CLI Toolkit

Every tool in [`scripts/`](scripts/) is standalone, deterministic, and built strictly on Python's standard library:

```bash
# 1. Literature Retrieval: multi-seed 3-tier S2+OpenAlex graph, 2-hop .bib radar, multi-query zero-lag arXiv stream
python scripts/cite_graph.py 2310.14152 2404.00228 --direction both --limit 40 --workers 4 --out search_logs/seeds.md
python scripts/cite_graph.py --scan-bib workspaces/demo --year-min 2024 --limit 25
python scripts/cite_graph.py --arxiv-recent "continual learning lora" --arxiv-recent "subspace merging" --days 30

# 2. Lossless Paper Unpacking: concurrent --batch / multi-arXiv .tex unpacking + index.md + shallow official repo clone
python scripts/fetch_paper.py --workspace workspaces/demo --batch workspaces/demo/search_logs/stage2_fetch_batch.json --workers 4 --skip-existing

# 3. Remote GPU Management, Budget Multiplication & Canary-First Audited Execution
python scripts/remote_gpu.py init --workspace workspaces/demo --ssh "ssh -p 51263 root@gpu.host" --password-env RF_PW
python scripts/remote_gpu.py probe --workspace workspaces/demo
python scripts/run_matrix.py estimate --manifest workspaces/demo/experiments/exp_manifest.json --budget-hours 35
python scripts/run_matrix.py lock --manifest workspaces/demo/experiments/exp_manifest.json --audit-report search_logs/stage7a_code_audit.md
python scripts/remote_gpu.py launch --workspace workspaces/demo --job-id main_exp --workdir experiments \
  --cmd "python run_matrix.py run --manifest exp_manifest.json --ledger results/ledger.jsonl --require-audit-lock --canary --gpus 0,1"

# 4. Exclusive-Port Zero-Token Live Web Kanban & 4-Lock Anti-Fabrication Experiment Auditor
python scripts/exp_dashboard.py --workspace workspaces/demo --job-id main_exp
python scripts/audit_exp.py --manifest workspaces/demo/experiments/exp_manifest.json \
  --ledger workspaces/demo/experiments/results/ledger.jsonl --results-md workspaces/demo/07_exp_results.md \
  --replot --strict-provenance --require-table-evidence

# 5. Authentic Official-Native Bibliography Builder (Preprint-to-Venue Upgrade & Anti-Chimeric Verifier)
python scripts/bib_tool.py import-workspace --workspace workspaces/demo
python scripts/bib_tool.py add --bib workspaces/demo/paper/references.bib --id "arXiv:2106.09685"
python scripts/bib_tool.py rebuild --bib workspaces/demo/paper/references.bib --workers 4
python scripts/bib_tool.py verify --bib workspaces/demo/paper/references.bib \
  --tex-dir workspaces/demo/paper --extract-claims workspaces/demo/search_logs/citation_claims_extract.md

# 6. Style-Locked Template Init, 6-Gate + 4-Way Numeric Auditor & Bounded Revision Snapshots
python scripts/audit_paper.py init-template --workspace workspaces/demo --venue icml
python scripts/audit_paper.py snapshot --workspace workspaces/demo --tag round1 --max-keep 2
python scripts/audit_paper.py audit --paper-dir workspaces/demo/paper --workspace workspaces/demo \
  --jobname main_rev --render-pages --dpi 150 --out workspaces/demo/09_paper_audit.md
python scripts/audit_paper.py promote --workspace workspaces/demo
```

<details>
<summary>📂 <b>Click to inspect a full generated workspace directory layout</b></summary>

```text
workspaces/ortho_cl/
├── .compute_policy.json · .dashboard.json # Persisted Stage 4 sim target & exclusive Kanban port
├── 01_scope.md                         # Taxonomy, compute envelope, locked A→B→C branch
├── 02_paper_map.md                     # Temporal lineage, confound matrix, benchmark index
├── 03_idea_discussion.md               # Verified facts vs. assumptions, minimal novel core
├── 04_handoff.md                       # Code coordinates, Gate 0 spec & Main Table targets
├── 05_pilot_report.md                  # Gate 0 empirical verdict (GO / SIMPLIFY / PIVOT) & ms/step baseline
├── 06_exp_plan.md                      # Plain-language guide, Execution Runs vs. Derived Views, 3-tier fairness
├── 07_exp_results.md                   # Audited results with <!-- @evidence:... --> provenance tags
├── 08_paper_outline.md                 # Pre-verified Claim-Evidence map, unified notation & paragraph outline
├── 09_paper_audit.md                   # Final BibTeX, % @evidence, style-lock & visual PDF audit summary
├── external_reviews.md · 10_revision_plan.md · 10_revision_ledger.md # External reviews, location-mapped triage & <15KB /compact queue
├── paper_snapshots/                    # Rolling max-2 (<5MB) round snapshots (auto-pruned via promote --prune-snapshots)
├── figures/
│   ├── figure_plan.md · sivia_production_prompt.txt # Dual-track chart spec & Stage 10 Sivia production prompt
│   └── fig_e1.pdf · fig1_overview.pptx # Vector data plots & archived editable Sivia PowerPoint source
├── experiments/
│   ├── exp_manifest.json               # Atomic <=120m condition queue, canary flags & sizing metadata
│   ├── audit_lock.json                 # Stateful SHA-256 lock over audited runtime .py modules
│   ├── eval_harness.py · runner.py     # Read-only evaluator & heartbeat-emitting training loop
│   ├── methods/ · plots/ · tests/      # Modular method plugins, zero-hardcode plots & claim tests
│   └── results/ledger.jsonl · paper_numbers.json · live_progress.json # Append-only ledger, single derived-number source & heartbeat
├── paper/
│   ├── AGENTS.md · .template_lock.json # Anti-desk-reject rules & official .sty/.cls/.bst SHA-256 hashes
│   ├── main.tex · main.pdf             # Modular conference entry point & compiled manuscript
│   ├── sections/ · tables/ · figures/  # Lean-context section .tex files & % @evidence booktabs tables
│   ├── references.bib · cite_keys.md · bib_provenance.json # Verified BibTeX, 1-line index & abstract ledger
│   └── page_previews/page-*.png        # 150-DPI rendered pages inspected inside Visual Layout Subagent
├── search_logs/
│   ├── stage2_search_audit.md · critical_review.md · critical_review_r2.md
│   ├── stage6_exp_conventions.md · stage7a_code_audit.md
│   └── stage8_writing_conventions.md · citation_claims_extract.md · stage10_paper_review.md · stage10_layout_audit.md
└── papers/
    └── 2024_inflora/                   # Untouched arXiv .tex source/, official repo/, index.md & notes.md
```

</details>

---

## 🗺️ Roadmap

- [x] **Phase I — Evidence-Grounded Ideation & Zero-Blind-Spot Literature Mapping (`v0.1`–`v0.2`)**
- [x] **Phase II — `Gate 0` Pilot Falsification & Top-Venue-Audited Experiment Design (`v0.3`)**
- [x] **Phase III — 4D-Guarded Vertical-Slice Execution, Canary Waves, Exclusive Heartbeat Kanban & 4-Lock Audit (`v0.3.2`–`v0.5.0`)**
- [x] **Phase IV — Peer-Profiled Paper Synthesis, Lean Context Hygiene (`cite_keys.md`), Anti-Chimeric `.bib` & Subagent Visual Audit (`v0.4.0`–`v0.5.1`)**
- [x] **Phase V-A — Concurrent Batch Literature CLIs, Stage 4 Compute Policy Reuse & 2-Round Delta Re-Audit (`v0.6.0`)**
- [x] **Phase V-B — Multi-Source External Review Triage & Tiered Paper Revision (`Stage 11`, `v0.7.0`)**
- [ ] **Phase V-C — System-Wide End-to-End Polish, Comparative Benchmarking & ResearchFlow Paper Evaluation**

---

## 🧪 Running Tests

```bash
pytest -v
```

---

## 📜 Acknowledgements & License

Informed by source-level analysis and real-world benchmarking alongside [AutoResearchClaw](https://github.com/aiming-lab/AutoResearchClaw), [autoresearch](https://github.com/karpathy/autoresearch), [The Agentic Scientist (AI-Scientist-v3)](https://github.com/SakanaAI/AI-Scientist-v3), [AgentLaboratory](https://github.com/SamuelSchmidgall/AgentLaboratory), and [AI-Researcher](https://github.com/HKUDS/AI-Researcher), with recommended method-diagram integration via [Sivia](https://github.com/exsinger-hub/Sivia).

Released under the [MIT License](LICENSE).
