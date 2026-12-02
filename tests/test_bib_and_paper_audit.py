from __future__ import annotations

import json
from pathlib import Path
import shutil
from typing import Any

import pytest

from scripts.audit_paper import (
    init_paper_template,
    parse_latex_logs_and_aux,
    run_paper_audit,
)
from scripts.bib_tool import (
    BibRecord,
    fetch_candidates_for_query,
    format_bibtex_entry,
    format_claim_entailment_packet,
    import_workspace_papers,
    load_provenance,
    run_bib_verification,
    select_best_canonical_record,
    upsert_bib_records,
)


def _populate_minimal_sections(paper_dir: Path, cite_key: str = "hu2022lora") -> None:
    sec_dir = paper_dir / "sections"
    tab_dir = paper_dir / "tables"
    sec_dir.mkdir(parents=True, exist_ok=True)
    tab_dir.mkdir(parents=True, exist_ok=True)

    (sec_dir / "00_abstract.tex").write_text(
        "We study continual low-rank adaptation and achieve strong retention without replay.\n",
        encoding="utf-8",
    )
    (sec_dir / "01_intro.tex").write_text(
        f"\\section{{Introduction}}\\label{{sec:intro}}\n"
        f"Parameter-efficient fine-tuning via low-rank adapters \\citep{{{cite_key}}} enables scalable adaptation.\n",
        encoding="utf-8",
    )
    (sec_dir / "02_related_work.tex").write_text(
        f"\\section{{Related Work}}\\label{{sec:related}}\n"
        f"Unlike \\citet{{{cite_key}}}, which focuses on single-task adaptation, our formulation preserves cross-task geometry.\n",
        encoding="utf-8",
    )
    (sec_dir / "03_method.tex").write_text(
        "\\section{Method}\\label{sec:method}\n"
        "Given input covariance $\\Sigma$, we apply variance-restored right whitening in \\cref{sec:intro}:\n"
        "\\begin{equation}\\label{eq:whiten}\n"
        "W_{\\text{new}} = W_0 + B A \\Sigma^{-1/2}.\n"
        "\\end{equation}\n"
        "\\begin{proposition}\\label{prop:isom}\n"
        "Right whitening preserves column covariance.\n"
        "\\end{proposition}\n"
        "By \\cref{prop:isom}, updates stay isometric.\n",
        encoding="utf-8",
    )
    (tab_dir / "tab_main.tex").write_text(
        "\\begin{table}[t]\n"
        "\\centering\n"
        "\\small\n"
        "\\caption{Main comparison on continual learning benchmarks.}\\label{tab:main}\n"
        "\\begin{tabular}{lcc}\n"
        "\\toprule\n"
        "Method & Avg. Acc (\\%) & Forgetting (\\%) \\\\\n"
        "\\midrule\n"
        "Standard LoRA & 71.20 $\\pm$ 0.45 & 12.40 $\\pm$ 0.60 \\\\\n"
        "\\textbf{Ours} & \\textbf{78.46} $\\pm$ 0.31 % @evidence:experiments/results/summary.json#ours.acc\n"
        "& \\textbf{1.12} $\\pm$ 0.31 % @evidence:experiments/results/summary.json#ours.forget\n"
        "\\\\\n"
        "\\bottomrule\n"
        "\\end{tabular}\n"
        "\\end{table}\n",
        encoding="utf-8",
    )
    (sec_dir / "04_experiments.tex").write_text(
        "\\section{Experiments}\\label{sec:exp}\n"
        "\\input{tables/tab_main}\n"
        "As shown in \\cref{tab:main} and \\cref{eq:whiten}, our approach reaches 78.46\\% % @evidence:experiments/results/summary.json#ours.acc\n"
        "average accuracy with a standard deviation of 0.31\\%. % @evidence:experiments/results/summary.json#ours.acc_std\n",
        encoding="utf-8",
    )
    (sec_dir / "05_conclusion.tex").write_text(
        "\\section{Conclusion}\\label{sec:conc}\n"
        "Variance-restored whitening resolves gradient starvation under fixed rank budgets.\n",
        encoding="utf-8",
    )


def test_preprint_to_venue_upgrade_and_acronym_protection() -> None:
    def fake_json(url: str, headers: dict[str, str]) -> dict[str, Any]:
        _ = headers
        if "semanticscholar.org" in url:
            return {
                "title": "LoRA: Low-Rank Adaptation of Large Language Models",
                "year": 2022,
                "venue": "International Conference on Learning Representations (ICLR)",
                "authors": [{"name": "Edward J. Hu"}, {"name": "Yelong Shen"}],
                "externalIds": {"ArXiv": "2106.09685"},
                "abstract": "We propose Low-Rank Adaptation, or LoRA, which freezes pretrained weights.",
            }
        return {"results": []}

    atom_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <entry>
        <id>http://arxiv.org/abs/2106.09685v2</id>
        <published>2021-06-17T00:00:00Z</published>
        <title>LoRA: Low-Rank Adaptation of Large Language Models</title>
        <summary>Preprint summary text.</summary>
        <author><name>Edward J. Hu</name></author>
        <author><name>Yelong Shen</name></author>
      </entry>
    </feed>"""

    cands = fetch_candidates_for_query(
        "arXiv:2106.09685",
        json_fetcher=fake_json,
        text_fetcher=lambda u, h: atom_xml,
    )
    best = select_best_canonical_record("arXiv:2106.09685", cands)
    assert best is not None
    assert best.year == 2022
    assert "ICLR" in best.venue
    assert best.arxiv_id == "2106.09685"
    best.cite_key = "hu2022lora"

    bib_str = format_bibtex_entry(best)
    assert "@inproceedings{hu2022lora," in bib_str
    assert "{LoRA}" in bib_str
    assert "booktitle = {International Conference on Learning Representations (ICLR)}" in bib_str


def test_non_short_circuiting_arxiv_fallback_when_openalex_misses(tmp_path: Path) -> None:
    """Regression guard: OpenAlex missing a fresh arXiv preprint must NOT short-circuit arXiv verification."""
    bib_path = tmp_path / "references.bib"
    bib_path.write_text(
        "@article{chen2026fresh,\n"
        "  title = {Fresh Preprint on Test-Time Scaling},\n"
        "  author = {Lin Chen and Mei Wang},\n"
        "  year = {2026},\n"
        "  journal = {arXiv preprint arXiv:2611.99999},\n"
        "  eprint = {2611.99999},\n"
        "}\n",
        encoding="utf-8",
    )

    def fake_json_empty(url: str, headers: dict[str, str]) -> dict[str, Any]:
        _ = (url, headers)
        return {"results": [], "data": []}

    atom_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <entry>
        <id>http://arxiv.org/abs/2611.99999v1</id>
        <published>2026-11-20T00:00:00Z</published>
        <title>Fresh Preprint on Test-Time Scaling</title>
        <summary>We investigate calibrated test-time compute allocation.</summary>
        <author><name>Lin Chen</name></author>
        <author><name>Mei Wang</name></author>
      </entry>
    </feed>"""

    rep, _ = run_bib_verification(
        bib_path,
        online=True,
        json_fetcher=fake_json_empty,
        text_fetcher=lambda u, h: atom_xml,
        inter_query_delay=0.0,
    )
    assert rep.passed is True
    assert rep.verified_count == 1
    assert rep.phantom_count == 0


def test_chimeric_citation_undefined_cite_and_claim_extraction(tmp_path: Path) -> None:
    paper_dir = tmp_path / "paper"
    paper_dir.mkdir()
    bib_path = paper_dir / "references.bib"
    prov_path = paper_dir / "bib_provenance.json"

    # Real entry + Chimeric entry (real author Vaswani grafted onto Hu's LoRA title!)
    bib_path.write_text(
        "@inproceedings{hu2022lora,\n"
        "  title = {{LoRA}: Low-Rank Adaptation of Large Language Models},\n"
        "  author = {Edward J. Hu and Yelong Shen},\n"
        "  year = {2022},\n"
        "  booktitle = {ICLR},\n"
        "}\n\n"
        "@inproceedings{vaswani2022chimera,\n"
        "  title = {LoRA: Low-Rank Adaptation of Large Language Models},\n"
        "  author = {Ashish Vaswani and Noam Shazeer},\n"
        "  year = {2022},\n"
        "  booktitle = {NeurIPS},\n"
        "}\n",
        encoding="utf-8",
    )
    (paper_dir / "main.tex").write_text(
        "Prior work \\citep{hu2022lora} freezes pretrained weights. "
        "Another study \\citet{vaswani2022chimera} and \\citep{ghost2025missing} claim optimality.\n",
        encoding="utf-8",
    )

    def fake_json(url: str, headers: dict[str, str]) -> dict[str, Any]:
        _ = (url, headers)
        return {
            "data": [
                {
                    "title": "LoRA: Low-Rank Adaptation of Large Language Models",
                    "year": 2022,
                    "venue": "ICLR",
                    "authors": [{"name": "Edward J. Hu"}, {"name": "Yelong Shen"}],
                    "externalIds": {"ArXiv": "2106.09685"},
                    "abstract": "We propose Low-Rank Adaptation (LoRA) for freezing weights.",
                }
            ],
            "results": [],
        }

    rep, usages = run_bib_verification(
        bib_path,
        tex_dir=paper_dir,
        prov_path=prov_path,
        online=True,
        json_fetcher=fake_json,
        text_fetcher=lambda u, h: "<feed xmlns='http://www.w3.org/2005/Atom'></feed>",
        inter_query_delay=0.0,
    )
    assert rep.passed is False
    assert rep.verified_count == 1
    assert rep.mismatch_count == 1
    assert rep.undefined_citations == ["ghost2025missing"]
    assert any("author mismatch" in err for err in rep.errors)

    packet = format_claim_entailment_packet(usages, load_provenance(prov_path), paper_dir)
    assert "\\cite{hu2022lora}" in packet
    assert "We propose Low-Rank Adaptation (LoRA)" in packet
    assert "Prior work \\citep{hu2022lora} freezes pretrained weights." in packet


def test_import_workspace_papers_offline(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    p1 = ws / "papers" / "2022_lora"
    p1.mkdir(parents=True)
    (p1 / "metadata.json").write_text(
        json.dumps(
            {
                "title": "LoRA: Low-Rank Adaptation of Large Language Models",
                "authors": ["Edward J. Hu", "Yelong Shen"],
                "published": "2022-01-20",
                "venue": "ICLR",
                "arxiv_id": "2106.09685",
                "summary": "Low-rank adaptation freezes weights.",
            }
        ),
        encoding="utf-8",
    )
    bib_p = ws / "paper" / "references.bib"
    prov_p = ws / "paper" / "bib_provenance.json"
    imported = import_workspace_papers(ws, bib_p, prov_p, online_upgrade=False)
    assert len(imported) == 1
    assert imported[0].cite_key == "hu2022lora"
    cite_idx = ws / "paper" / "cite_keys.md"
    assert bib_p.is_file() and prov_p.is_file() and cite_idx.is_file()
    idx_txt = cite_idx.read_text(encoding="utf-8")
    assert "| `hu2022lora` | Hu et al. (2022) | ICLR | LoRA: Low-Rank Adaptation of Large Language Models |" in idx_txt


def test_style_tamper_desk_reject_hacks_and_evidence_audit(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    res_dir = ws / "experiments" / "results"
    res_dir.mkdir(parents=True)
    (res_dir / "summary.json").write_text(
        json.dumps({"ours": {"acc": 0.7846, "acc_std": 0.31, "forget": 0.0112}}),
        encoding="utf-8",
    )

    paper_dir = ws / "paper"
    init_paper_template(paper_dir, "icml")
    assert (paper_dir / "AGENTS.md").is_file()
    assert (paper_dir / ".template_lock.json").is_file()

    _populate_minimal_sections(paper_dir)
    # Valid static audit first
    clean_rep = run_paper_audit(paper_dir, workspace_dir=ws, do_compile=False)
    assert clean_rep.passed is True
    assert clean_rep.checked_evidence_tags == 4

    # Inject style tamper + negative vspace + geometry override + leaked internal jargon + tampered metric
    sty = paper_dir / "icml2026.sty"
    orig_sty = sty.read_bytes()
    sty.write_bytes(orig_sty + b"\n% hacked margin\n")

    bad_sec = paper_dir / "sections" / "05_conclusion.tex"
    bad_sec.write_text(
        "\\usepackage{geometry}\n"
        "\\vspace{-4mm}\n"
        "In Gate 0 and Baseline-Clean we delve into a pivotal tapestry of paradigm shift in this realm.\n"
        "Accuracy reached 92.50\\%. % @evidence:experiments/results/summary.json#ours.acc\n"
        "TODO: finish discussion.\n",
        encoding="utf-8",
    )

    bad_rep = run_paper_audit(paper_dir, workspace_dir=ws, do_compile=False)
    assert bad_rep.passed is False
    joined = "\n".join(bad_rep.errors)
    assert "DESK-REJECT RISK" in joined
    assert "\\vspace{-...}" in joined
    assert "geometry" in joined
    assert "Gate 0" in joined
    assert "Baseline-Clean" in joined
    assert "TODO/TBD/FIXME" in joined
    assert "Excessive AI cliché" in joined
    assert "@evidence numeric mismatch" in joined


def test_log_and_aux_parser_overfull_hbox_undefined_and_page_budget(tmp_path: Path) -> None:
    paper_dir = tmp_path / "paper"
    init_paper_template(paper_dir, "icml")
    _populate_minimal_sections(paper_dir)

    (tmp_path / "experiments" / "results").mkdir(parents=True)
    (tmp_path / "experiments" / "results" / "summary.json").write_text(
        json.dumps({"ours": {"acc": 78.46, "acc_std": 0.31, "forget": 1.12}}),
        encoding="utf-8",
    )

    # Simulate compiled log with Overfull \hbox (12.4pt), undefined ref, and body ending on page 9 (> 8 for ICML)
    (paper_dir / "main.log").write_text(
        "LaTeX Warning: Citation `missing2026key' on page 2 undefined on input line 14.\n"
        "Overfull \\hbox (12.45pt too wide) in alignment at lines 18--29\n"
        "Output written on main.pdf (11 pages, 204800 bytes).\n",
        encoding="utf-8",
    )
    (paper_dir / "main.aux").write_text(
        "\\relax\n\\newlabel{rf:body_end}{{5}{9}{Conclusion}{section.5}{}}\n",
        encoding="utf-8",
    )

    tot_p, body_p, errs, _ = parse_latex_logs_and_aux(paper_dir, "main", max_hbox_pt=6.0)
    assert tot_p == 11
    assert body_p == 9
    assert any("Undefined citation" in e for e in errs)
    assert any("Overfull \\hbox" in e for e in errs)

    rep = run_paper_audit(paper_dir, workspace_dir=tmp_path, do_compile=False)
    assert rep.passed is False
    assert any("Main-body page limit exceeded for `icml`: main body ends on page 9 (max allowed: 8)" in e for e in rep.errors)


def test_idempotent_bib_braces_author_colon_and_stage11_audit_guards(tmp_path: Path) -> None:
    bib_p = tmp_path / "references.bib"
    prov_p = tmp_path / "bib_provenance.json"

    rec = BibRecord(
        cite_key="qwen2024qwen2",
        entry_type="article",
        title="Qwen2 Technical Report on LoRA and VQ-VAE",
        authors=["Qwen :", "An Yang", "Baosong Yang"],
        year=2024,
        arxiv_id="2407.10671",
    )
    # Repeated upserts must keep single `{LoRA}` braces (never `{{{{LoRA}}}}`) and sanitize `Qwen :` -> `{Qwen}`
    upsert_bib_records(bib_p, prov_p, [rec])
    upsert_bib_records(bib_p, prov_p, [BibRecord(cite_key="hu2022lora", title="LoRA Adaptation", authors=["Edward Hu"], year=2022)])
    upsert_bib_records(bib_p, prov_p, [BibRecord(cite_key="extra2025", title="Extra Work", authors=["OpenAI Team"], year=2025)])

    bib_txt = bib_p.read_text(encoding="utf-8")
    assert "{{LoRA}}" not in bib_txt
    assert "{LoRA}" in bib_txt
    assert "{Qwen} and An Yang" in bib_txt
    assert "{OpenAI Team}" in bib_txt

    # Stage 11 leak patterns + cleveref shared-counter alias warning + dirty .bbl warning
    paper_dir = tmp_path / "paper_custom"
    (paper_dir / "sections").mkdir(parents=True)
    (paper_dir / "main.tex").write_text(
        "\\documentclass{article}\n"
        "\\usepackage[capitalize,noabbrev]{cleveref}\n"
        "\\newtheorem{theorem}{Theorem}[section]\n"
        "\\newtheorem{proposition}[theorem]{Proposition}\n"
        "\\begin{document}\n"
        "\\begin{proposition}\\label{prop:one}Test.\\end{proposition}\n"
        "See \\cref{prop:one}. As noted in Stage 11 and external_reviews.md.\n"
        "See also 10_revision_plan.md.\n"
        "\\label{rf:body_end}\n"
        "\\end{document}\n",
        encoding="utf-8",
    )
    (paper_dir / "main.bbl").write_text(
        "\\bibitem{bad} Qwen, :, An, Y. {{{{LoRA}}}} test.\n",
        encoding="utf-8",
    )
    (paper_dir / "main.aux").write_text("\\relax\n", encoding="utf-8")

    rep = run_paper_audit(paper_dir, workspace_dir=tmp_path, do_compile=False)
    assert rep.passed is False
    err_str = "\n".join(rep.errors)
    warn_str = "\n".join(rep.warnings)
    assert "Stage 11" in err_str
    assert "external_reviews.md" in err_str
    assert "10_revision_plan.md" in err_str
    assert "crefalias{theorem}{proposition}" in warn_str
    assert "Malformed author token" in warn_str
    assert "Excessive nested braces" in warn_str


@pytest.mark.skipif(
    shutil.which("pdflatex") is None or shutil.which("bibtex") is None,
    reason="Local TeX distribution (pdflatex + bibtex) not installed",
)
@pytest.mark.parametrize("venue", ["arxiv", "neurips", "iclr", "icml", "cvpr", "acl"])
def test_live_compile_all_six_builtin_templates(tmp_path: Path, venue: str) -> None:
    ws = tmp_path / f"ws_{venue}"
    res_dir = ws / "experiments" / "results"
    res_dir.mkdir(parents=True)
    (res_dir / "summary.json").write_text(
        json.dumps({"ours": {"acc": 78.46, "acc_std": 0.31, "forget": 1.12}}),
        encoding="utf-8",
    )

    paper_dir = ws / "paper"
    init_paper_template(paper_dir, venue)
    _populate_minimal_sections(paper_dir, cite_key="hu2022lora")

    rec = BibRecord(
        cite_key="hu2022lora",
        entry_type="inproceedings",
        title="LoRA: Low-Rank Adaptation of Large Language Models",
        authors=["Edward J. Hu", "Yelong Shen"],
        year=2022,
        venue="International Conference on Learning Representations",
        arxiv_id="2106.09685",
        abstract="We propose Low-Rank Adaptation.",
        verified_source="semantic_scholar",
    )
    upsert_bib_records(paper_dir / "references.bib", paper_dir / "bib_provenance.json", [rec])

    do_render = venue == "arxiv" and shutil.which("pdftoppm") is not None
    rep = run_paper_audit(
        paper_dir,
        workspace_dir=ws,
        do_compile=True,
        render_pages=do_render,
        dpi=100,
    )
    assert rep.passed is True, f"Template `{venue}` failed audit: {rep.errors}"
    assert rep.pdf_exists is True
    assert rep.total_pages >= 1
    assert rep.body_pages >= 1
    if do_render:
        assert len(rep.rendered_page_images) == rep.total_pages
