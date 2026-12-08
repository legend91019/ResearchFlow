from __future__ import annotations

from pathlib import Path
import re

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_required_protocol_files_exist() -> None:
    expected = [
        "AGENTS.md",
        "CLAUDE.md",
        "README.md",
        "docs/README_CN.md",
        "docs/assets/banner.svg",
        "pyproject.toml",
        "scripts/cite_graph.py",
        "scripts/fetch_paper.py",
        "scripts/remote_gpu.py",
        "scripts/run_matrix.py",
        "scripts/exp_dashboard.py",
        "scripts/audit_exp.py",
        "scripts/bib_tool.py",
        "scripts/audit_paper.py",
        "templates/01_scope.md",
        "templates/02_paper_map.md",
        "templates/03_idea_discussion.md",
        "templates/04_handoff.md",
        "templates/05_pilot_report.md",
        "templates/06_exp_plan.md",
        "templates/07_exp_results.md",
        "templates/08_paper_outline.md",
        "templates/09_paper_audit.md",
        "templates/10_revision_plan.md",
        "templates/10_revision_ledger.md",
        "templates/figure_plan.md",
        "templates/paper_note.md",
        "templates/search_audit.md",
        "templates/latex/AGENTS.md",
        "templates/latex/arxiv/main.tex",
        "templates/latex/neurips/main.tex",
        "templates/latex/iclr/main.tex",
        "templates/latex/icml/main.tex",
        "templates/latex/cvpr/main.tex",
        "templates/latex/acl/main.tex",
        "skills/idea-stage1-landscape/SKILL.md",
        "skills/idea-stage2-literature-map/SKILL.md",
        "skills/idea-stage3-ideation/SKILL.md",
        "skills/idea-stage4-review-handoff/SKILL.md",
        "skills/exp-stage5-pilot/SKILL.md",
        "skills/exp-stage6-design/SKILL.md",
        "skills/exp-stage7a-coding/SKILL.md",
        "skills/exp-stage7b-execution/SKILL.md",
        "skills/paper-stage8-outline/SKILL.md",
        "skills/paper-stage9-drafting/SKILL.md",
        "skills/paper-stage10-polish/SKILL.md",
        "skills/paper-stage11-revision/SKILL.md",
    ]
    for rel in expected:
        path = REPO_ROOT / rel
        assert path.is_file(), f"Missing protocol file: {rel}"


def test_skills_have_valid_yaml_frontmatter() -> None:
    skills_dir = REPO_ROOT / "skills"
    skill_files = list(skills_dir.glob("*/SKILL.md"))
    assert len(skill_files) == 12
    for sf in skill_files:
        text = sf.read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
        assert m is not None, f"Missing YAML frontmatter in {sf}"
        header = m.group(1)
        assert f"name: {sf.parent.name}" in header
        assert "description:" in header


def test_bilingual_readme_cross_links() -> None:
    en_text = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    cn_text = (REPO_ROOT / "docs/README_CN.md").read_text(encoding="utf-8")
    assert "docs/README_CN.md" in en_text
    assert "../README.md" in cn_text


def test_v02_anti_accretion_and_pilot_handoff_invariants() -> None:
    agents = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
    s2 = (REPO_ROOT / "skills/idea-stage2-literature-map/SKILL.md").read_text(encoding="utf-8")
    s3 = (REPO_ROOT / "skills/idea-stage3-ideation/SKILL.md").read_text(encoding="utf-8")
    s4 = (REPO_ROOT / "skills/idea-stage4-review-handoff/SKILL.md").read_text(encoding="utf-8")
    t4 = (REPO_ROOT / "templates/04_handoff.md").read_text(encoding="utf-8")

    assert "奥卡姆剃刀" in agents
    assert "--scan-bib" in s2 and "--arxiv-recent" in s2
    assert "Mandatory Component Search-Back" in s3
    assert "Minimum Novel Core" in s4 and "Coupled Simulation" in s4
    assert "READY_FOR_PILOT" in s4 and "NEEDS_SIMPLIFICATION" in s4
    assert "Gate 0" in t4 and "Go / No-Go" in t4


def test_v03_experiment_phase_invariants() -> None:
    agents = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
    s5 = (REPO_ROOT / "skills/exp-stage5-pilot/SKILL.md").read_text(encoding="utf-8")
    s6 = (REPO_ROOT / "skills/exp-stage6-design/SKILL.md").read_text(encoding="utf-8")
    s7a = (REPO_ROOT / "skills/exp-stage7a-coding/SKILL.md").read_text(encoding="utf-8")
    s7b = (REPO_ROOT / "skills/exp-stage7b-execution/SKILL.md").read_text(encoding="utf-8")

    assert "工程自主权与科学决策权严格分离" in agents and "Inspect-Only" in agents
    assert "严禁未经用户明确授权直接在宿主本机" in s5
    assert "stage6_exp_conventions.md" in s6 and "figure_plan.md" in s6 and "Derived Views" in s6
    assert (
        "test_claims.py" in s7a
        and "worst_case_peak_vram_gb" in s7a
        and "remote_gpu.py exec" in s7a
        and "Vertical Slice" in s7a
        and "Debugging Protocol" in s7a
        and "audit_lock.json" in s7a
    )
    assert (
        "run_matrix.py" in s7b
        and "--require-audit-lock" in s7b
        and "Blast Radius" in s7b
        and "exp_dashboard.py" in s7b
        and "audit_exp.py" in s7b
        and "invalidate" in s7b
    )


def test_v04_paper_writing_phase_invariants() -> None:
    agents = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
    pyproject = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    s8 = (REPO_ROOT / "skills/paper-stage8-outline/SKILL.md").read_text(encoding="utf-8")
    s9 = (REPO_ROOT / "skills/paper-stage9-drafting/SKILL.md").read_text(encoding="utf-8")
    s10 = (REPO_ROOT / "skills/paper-stage10-polish/SKILL.md").read_text(encoding="utf-8")
    latex_agents = (REPO_ROOT / "templates/latex/AGENTS.md").read_text(encoding="utf-8")

    assert "dependencies = []" in pyproject
    assert "paper-stage8-outline" in agents and "paper-stage9-drafting" in agents and "paper-stage10-polish" in agents
    assert "stage8_writing_conventions.md" in s8 and "bib_tool.py" in s8 and "08_paper_outline.md" in s8
    assert "audit_paper.py init-template" in s9 and "@evidence:" in s9 and "rf:body_end" in s9
    assert "Sivia" in s10 and "--extract-claims" in s10 and "--render-pages" in s10
    assert "Desk-Reject" in latex_agents and "\\vspace{-" in latex_agents

    for venue in ("arxiv", "neurips", "iclr", "icml", "cvpr", "acl"):
        main_tex = (REPO_ROOT / "templates" / "latex" / venue / "main.tex").read_text(encoding="utf-8")
        assert "\\label{rf:body_end}" in main_tex, f"Missing rf:body_end marker in {venue}/main.tex"


def test_v05_experiment_hardening_invariants() -> None:
    agents = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
    pyproject = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    s5 = (REPO_ROOT / "skills/exp-stage5-pilot/SKILL.md").read_text(encoding="utf-8")
    s6 = (REPO_ROOT / "skills/exp-stage6-design/SKILL.md").read_text(encoding="utf-8")
    s7a = (REPO_ROOT / "skills/exp-stage7a-coding/SKILL.md").read_text(encoding="utf-8")
    s7b = (REPO_ROOT / "skills/exp-stage7b-execution/SKILL.md").read_text(encoding="utf-8")

    assert 'version = "0.7.1"' in pyproject
    assert "remote_gpu.py wait" in agents and "四大标准阶段切点" in agents and "cite_keys.md" in agents
    assert (
        "exp_dashboard.py" in s5
        and "remote_gpu.py wait" in s5
        and "Critical Reviewer Subagent" in s5
        and "绝对禁止 Agent 自行设置任何 `schedule`" in s5
    )
    assert "Top-Venue" in s6 and "Canary Wave" in s6 and "120 分钟" in s6
    assert "live_progress.json" in s7a and "run_matrix.py estimate" in s7a and "/compact" in s7a
    assert (
        "--canary" in s7b
        and "--replot" in s7b
        and "--strict-provenance" in s7b
        and "--require-table-evidence" in s7b
    )
    s8 = (REPO_ROOT / "skills/paper-stage8-outline/SKILL.md").read_text(encoding="utf-8")
    s9 = (REPO_ROOT / "skills/paper-stage9-drafting/SKILL.md").read_text(encoding="utf-8")
    s10 = (REPO_ROOT / "skills/paper-stage10-polish/SKILL.md").read_text(encoding="utf-8")
    assert "cite_keys.md" in s8 and "cite_keys.md" in s9 and "JIT On-Demand" in s9
    assert "Visual Layout Inspector Subagent" in s10 and "stage10_layout_audit.md" in s10


def test_v06_idea_speedup_invariants() -> None:
    agents = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
    s2 = (REPO_ROOT / "skills/idea-stage2-literature-map/SKILL.md").read_text(encoding="utf-8")
    s4 = (REPO_ROOT / "skills/idea-stage4-review-handoff/SKILL.md").read_text(encoding="utf-8")
    s5 = (REPO_ROOT / "skills/exp-stage5-pilot/SKILL.md").read_text(encoding="utf-8")

    assert ".compute_policy.json" in agents and "--batch" in agents
    assert "stage2_fetch_batch.json" in s2 and "--workers 4" in s2 and "--skip-existing" in s2
    assert (
        ".compute_policy.json" in s4
        and "skip_heavy_sim" in s4
        and "Delta Summary" in s4
        and "2-Round Convergence Cap" in s4
        and "critical_review_r2.md" in s4
    )
    assert ".compute_policy.json" in s5


def test_v07_stage11_revision_invariants() -> None:
    agents = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
    s9 = (REPO_ROOT / "skills/paper-stage9-drafting/SKILL.md").read_text(encoding="utf-8")
    s10 = (REPO_ROOT / "skills/paper-stage10-polish/SKILL.md").read_text(encoding="utf-8")
    s11 = (REPO_ROOT / "skills/paper-stage11-revision/SKILL.md").read_text(encoding="utf-8")
    t10 = (REPO_ROOT / "templates/10_revision_plan.md").read_text(encoding="utf-8")
    t10_ledger = (REPO_ROOT / "templates/10_revision_ledger.md").read_text(encoding="utf-8")

    assert (
        "paper-stage11-revision" in agents
        and "10_revision_plan.md" in agents
        and "10_revision_ledger.md" in agents
        and "--jobname main_rev" in agents
        and "paper_numbers.json" in agents
    )
    assert "paper_numbers.json" in s9 and "build_paper_numbers.py" in s9 and "Self-Own" in s9
    assert (
        "sivia_production_prompt.txt" in s10
        and "fig1_overview.pptx" in s10
        and "recreate-scientific-figure" in s10
        and "Self-Own" in s10
    )
    assert (
        "external_reviews.md" in s11
        and "snapshot" in s11
        and "promote" in s11
        and "--jobname main_rev" in s11
        and "paper_numbers.json" in s11
        and "Gate 2B" in s11
        and "page-*.png" in s11
        and "fig1_overview.pdf" in s11
        and "bib_provenance.json" in s11
        and "compatible_commits" in s11
        and "10_revision_plan.md" in s11
        and "10_revision_ledger.md" in s11
        and "每次 1–2 题" in s11
        and "/compact" in s11
        and "Self-Own" in s11
        and "零算力中间复测门" in s11
        and "轮询穿插计时" in s11
        and "Cold-Eye" in s11
        and "paper_arxiv" in s11
    )
    assert (
        "第一档" in t10
        and "第二档" in t10
        and "第三档" in t10
        and "第四档" in t10
        and "对应送审论文精确位置" in t10
    )
    assert "Q01" in t10_ledger and "/compact" in t10_ledger and "main_rev.pdf" in t10_ledger
    for venue in ("arxiv", "neurips", "iclr", "icml", "cvpr", "acl"):
        main_tex = (REPO_ROOT / "templates" / "latex" / venue / "main.tex").read_text(encoding="utf-8")
        assert "\\crefalias{theorem}{proposition}" in main_tex


