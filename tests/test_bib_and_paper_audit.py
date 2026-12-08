from __future__ import annotations

import json
from pathlib import Path
import shutil
from typing import Any

import pytest

from scripts.audit_paper import (
    init_paper_template,
    parse_latex_logs_and_aux,
    promote_revision_build,
    run_paper_audit,
    snapshot_paper_baseline,
)
from scripts.bib_tool import (
    BibRecord,
    collect_tex_files,
    enrich_record_with_official_bibtex,
    fetch_candidates_for_query,
    format_bibtex_entry,
    format_claim_entailment_packet,
    import_workspace_papers,
    load_provenance,
    rebuild_bib_file,
    run_bib_verification,
    sanitize_official_bibtex,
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


def test_official_bibtex_sanitization_and_rebuild_preserves_cite_keys(tmp_path: Path) -> None:
    # 1. SIAM official DOI BibTeX with raw `&` in publisher and en-dash pages must stay `@article` & escape `\&`
    siam_raw = (
        "@article{Ghashami_2016, title={Frequent Directions: Simple and Deterministic Matrix Sketching}, "
        "volume={45}, number={5}, journal={SIAM Journal on Computing}, "
        "publisher={Society for Industrial & Applied Mathematics (SIAM)}, "
        "author={Ghashami, Mina and Liberty, Edo and Phillips, Jeff M. and Woodruff, David P.}, "
        "year={2016}, pages={1762\u20131792}, DOI={10.1137/15m1009718}, url={http://dx.doi.org/10.1137/15m1009718}}"
    )
    siam_clean = sanitize_official_bibtex(siam_raw, "ghashami2016frequent")
    assert siam_clean is not None
    assert "@article{ghashami2016frequent," in siam_clean
    assert "journal = {SIAM Journal on Computing}" in siam_clean
    assert "pages = {1762--1792}" in siam_clean
    assert r"Industrial \& Applied" in siam_clean
    assert "url =" not in siam_clean  # deduplicated against doi

    # 2. arXiv official `@misc` with missing colon space, Unicode hyphen, and broken accent braces
    arxiv_raw = (
        "@misc{liu2026mlora,\n"
        "  title={MLoRA:Continual Low-Rank Adaptation},\n"
        "  author={Hao\u2010Li Zhang and Jos{'e} Hern{'a}ndez-Lobato},\n"
        "  year={2026},\n"
        "  eprint={2610.02283},\n"
        "  archivePrefix={arXiv},\n"
        "  primaryClass={cs.LG},\n"
        "  url={https://arxiv.org/abs/2610.02283},\n"
        "}"
    )
    ax_clean = sanitize_official_bibtex(arxiv_raw, "liu2026mlora")
    assert ax_clean is not None
    assert "@article{liu2026mlora," in ax_clean
    assert "{MLoRA}: Continual {Low-Rank} Adaptation" in ax_clean
    assert "Hao-Li Zhang" in ax_clean
    assert r"Jos{\'e} Hern{\'a}ndez-Lobato" in ax_clean
    assert "journal = {arXiv preprint arXiv:2610.02283}" in ax_clean

    # 3. `rebuild_bib_file` upgrades `hu2021lora` via OpenReview `_bibtex` + reconciles `yelong shen` ONLY via official arXiv `.bib`
    bib_p = tmp_path / "references.bib"
    prov_p = tmp_path / "bib_provenance.json"
    bib_p.write_text(
        "@article{hu2021lora,\n"
        "  title = {{LoRA}: {Low-Rank} Adaptation of Large Language Models},\n"
        "  author = {Edward J. Hu and Yelong Shen},\n"
        "  year = {2021},\n"
        "  journal = {arXiv preprint arXiv:2106.09685},\n"
        "  doi = {10.48550/arXiv.2106.09685},\n"
        "  url = {https://www.semanticscholar.org/paper/a8ca46b171467ceb2d7652fbfb67fe701ad86092},\n"
        "}\n",
        encoding="utf-8",
    )

    def fake_or_json(url: str, headers: dict[str, str]) -> dict[str, Any]:
        _ = headers
        if "openreview.net" in url:
            return {
                "notes": [
                    {
                        "content": {
                            "venue": "ICLR 2022 Poster",
                            "_bibtex": (
                                "@inproceedings{hu2022lora,\n"
                                "  title={Lo{RA}: Low-Rank Adaptation of Large Language Models},\n"
                                "  author={Edward J. Hu and yelong shen and J. van de Weijer and Mary McDonald},\n"
                                "  booktitle={International Conference on Learning Representations},\n"
                                "  year={2022},\n"
                                "  url={https://openreview.net/forum?id=nZeVKeeFYf9}\n"
                                "}"
                            ),
                        }
                    }
                ]
            }
        return {"message": {"items": []}}

    def fake_ax_text(url: str, headers: dict[str, str]) -> str:
        _ = headers
        if "arxiv.org/bibtex/2106.09685" in url:
            return (
                "@misc{hu2021lora,\n"
                "  title={LoRA: Low-Rank Adaptation of Large Language Models},\n"
                "  author={Edward J. Hu and Yelong Shen and J. van de Weijer and Mary McDonald},\n"
                "  year={2021},\n"
                "  eprint={2106.09685},\n"
                "  archivePrefix={arXiv}\n"
                "}"
            )
        return ""

    summary = rebuild_bib_file(
        bib_p,
        prov_p,
        json_fetcher=fake_or_json,
        text_fetcher=fake_ax_text,
        max_workers=1,
    )
    assert len(summary) == 1
    assert summary[0][0] == "hu2021lora"
    assert summary[0][1] == "openreview_bibtex"
    rebuilt_txt = bib_p.read_text(encoding="utf-8")
    assert "@inproceedings{hu2021lora," in rebuilt_txt
    assert "Edward J. Hu and Yelong Shen and J. van de Weijer and Mary McDonald" in rebuilt_txt
    assert "year = {2022}," in rebuilt_txt
    assert "https://openreview.net/forum?id=nZeVKeeFYf9" in rebuilt_txt
    assert "semanticscholar.org" not in rebuilt_txt


def test_gpt_guards_idempotence_workshop_casing_and_placeholders(tmp_path: Path) -> None:
    # 1. Strict idempotence f(f(x)) == f(x) + no mutation of math `$f:X\to Y$`, URL `&`/`%20`, DOI, or `McDonald`/`LeCun`
    tricky_raw = (
        "@inproceedings{lecun2025math,\n"
        "  title = {MLoRA:Continual Operators $f:X\\to Y$ for Research & Development at 100% Scale},\n"
        "  author = {Yann LeCun and Mary McDonald and Jos{'e} Hern{'a}ndez\u2010Lobato},\n"
        "  booktitle = {Proceedings of Research & Development 50% Track},\n"
        "  publisher = {Society for Industrial & Applied Mathematics},\n"
        "  year = {2025},\n"
        "  pages = {10\u201325},\n"
        "  url = {https://example.org/paper?id=1&name=a%20b},\n"
        "}"
    )
    pass1 = sanitize_official_bibtex(tricky_raw, "lecun2025math")
    assert pass1 is not None
    pass2 = sanitize_official_bibtex(pass1, "lecun2025math")
    assert pass2 == pass1  # strict f(f(x)) == f(x)
    assert "$f:X\\to Y$" in pass1  # math colon untouched!
    assert "{MLoRA}: Continual" in pass1  # prose colon spaced!
    assert r"Research \& Development at 100\% Scale" in pass1
    assert r"\\\\&" not in pass1 and r"\\&" not in pass1
    assert "Yann LeCun and Mary McDonald" in pass1  # never turned into Lecun or Mcdonald!
    assert "url = {https://example.org/paper?id=1&name=a%20b}," in pass1  # URL `&` and `%20` untouched!

    # 2. Default `sanitize_official_bibtex` preserves 30+ authors without truncating
    thirty_authors = " and ".join(f"Author{i} Surname{i}" for i in range(30))
    mega_raw = f"@misc{{team2024mega, title={{The Mega Model}}, author={{{thirty_authors}}}, year={{2024}}, eprint={{2407.21783}}, archivePrefix={{arXiv}}}}"
    full_sanitized = sanitize_official_bibtex(mega_raw, "team2024mega")
    assert full_sanitized is not None
    assert "Author29 Surname29" in full_sanitized
    assert "others" not in full_sanitized

    # 3. `rebuild_bib_file`: rejects Workshop auto-upgrade, emits placeholders for mega-authors & timeouts, and preserves user paste
    bib_p = tmp_path / "references.bib"
    prov_p = tmp_path / "bib_provenance.json"
    bib_p.write_text(
        "@article{lu2026muon,\n"
        "  title = {Muon Continual Adaptation},\n"
        "  author = {Ming Lu and Wei Chen},\n"
        "  year = {2026},\n"
        "  journal = {arXiv preprint arXiv:2605.08949},\n"
        "}\n\n"
        "@article{llama2024herd,\n"
        "  title = {The Mega Model},\n"
        "  author = {Author0 Surname0 and Author1 Surname1},\n"
        "  year = {2024},\n"
        "  journal = {arXiv preprint arXiv:2407.21783},\n"
        "}\n\n"
        "@inproceedings{missing2020conf,\n"
        "  title = {Unresolvable Conference Paper},\n"
        "  author = {Alice Smith},\n"
        "  year = {2020},\n"
        "  booktitle = {International Conference on Learning Representations},\n"
        "}\n",
        encoding="utf-8",
    )

    def fake_ws_or_json(url: str, headers: dict[str, str]) -> dict[str, Any]:
        _ = headers
        if "openreview.net" in url and "Muon" in url:
            return {
                "notes": [
                    {
                        "content": {
                            "venue": "NeurIPS 2026 Workshop on Continual Learning",
                            "_bibtex": (
                                "@inproceedings{lu2026ws, title={Muon Continual Adaptation}, "
                                "author={Ming Lu and Wei Chen}, booktitle={NeurIPS 2026 Workshop on Continual Learning}, year={2026}}"
                            ),
                        }
                    }
                ]
            }
        return {"notes": [], "message": {"items": []}}

    def fake_text(url: str, headers: dict[str, str]) -> str:
        _ = headers
        if "2605.08949" in url:
            return "@misc{lu2026muon, title={Muon Continual Adaptation}, author={Ming Lu and Wei Chen}, year={2026}, eprint={2605.08949}, archivePrefix={arXiv}}"
        if "2407.21783" in url:
            return mega_raw
        return ""

    summary = rebuild_bib_file(bib_p, prov_p, json_fetcher=fake_ws_or_json, text_fetcher=fake_text, max_workers=1, mega_author_threshold=25)
    by_k = {ck: src for ck, src, _ in summary}
    assert by_k["lu2026muon"] == "arxiv_bibtex"  # Workshop rejected; stayed clean official arXiv!
    assert by_k["llama2024herd"] == "manual_placeholder"  # Mega-author placeholder emitted!
    assert by_k["missing2020conf"] == "manual_placeholder"  # Missing official venue -> placeholder (NOT downgraded to arXiv or synthesized)!

    # Provenance still holds all 30 authors for `llama2024herd`!
    prov_loaded = load_provenance(prov_p)
    assert len(prov_loaded["llama2024herd"]["authors"]) == 30

    # `verify` blocks while placeholders remain in `references.bib`
    rep_before, _ = run_bib_verification(bib_p, prov_path=prov_p, online=False)
    assert rep_before.passed is False
    assert any("Manual Google Scholar BibTeX required for `llama2024herd`" in e for e in rep_before.errors)

    # Simulate user replacing `llama2024herd` with Google Scholar `.bib`: next `rebuild` must preserve it as `manual_user_bib`!
    cur_bib = bib_p.read_text(encoding="utf-8")
    gs_block = (
        "@article{llama2024herd,\n"
        "  title={The Mega Model},\n"
        "  author={Surname0, Author0 and Surname1, Author1 and others},\n"
        "  journal={arXiv preprint arXiv:2407.21783},\n"
        "  year={2024}\n"
        "}"
    )
    idx_ph = cur_bib.index("% === [PLACEHOLDER_GOOGLE_SCHOLAR] reason: mega_author_list")
    idx_end = cur_bib.index("}\n", idx_ph) + 1
    bib_p.write_text(cur_bib[:idx_ph] + gs_block + cur_bib[idx_end:], encoding="utf-8")

    summary2 = rebuild_bib_file(bib_p, prov_p, json_fetcher=fake_ws_or_json, text_fetcher=fake_text, max_workers=1, mega_author_threshold=25)
    by_k2 = {ck: src for ck, src, _ in summary2}
    assert by_k2["llama2024herd"] == "manual_user_bib"
    assert "Surname0, Author0 and Surname1, Author1 and others" in bib_p.read_text(encoding="utf-8")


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


def test_stage11_jobname_snapshot_isolation_and_paren_evidence_hygiene(tmp_path: Path) -> None:
    ws = tmp_path / "ws_rev"
    res_dir = ws / "experiments" / "results"
    res_dir.mkdir(parents=True)
    (res_dir / "summary.json").write_text(
        json.dumps({"ours": {"acc": 78.46, "acc_std": 0.31, "forget": 1.12, "ms": 8147.2}}),
        encoding="utf-8",
    )

    paper_dir = ws / "paper"
    init_paper_template(paper_dir, "arxiv")
    _populate_minimal_sections(paper_dir, cite_key="hu2022lora")

    # 1. `snapshots/` inside `paper/` must be ignored by `collect_tex_files`
    snap_dir = paper_dir / "snapshots" / "round1_baseline" / "sections"
    snap_dir.mkdir(parents=True)
    (snap_dir / "01_intro.tex").write_text("Leaked TODO and Stage 7B in old snapshot.", encoding="utf-8")
    collected_rels = [p.relative_to(paper_dir).as_posix() for p in collect_tex_files(paper_dir)]
    assert all("snapshots" not in r for r in collected_rels)

    # 2. `(` + whitespace/newline before `% @evidence:` triggers warning, and `10_revision_ledger.md` leak triggers error
    exp_tex = paper_dir / "sections" / "04_experiments.tex"
    exp_tex.write_text(
        "\\section{Experiments}\n"
        "Latency was (\n"
        "8147.2 ms % @evidence:experiments/results/summary.json#ours.ms\n"
        ") as tracked in 10_revision_ledger.md.\n",
        encoding="utf-8",
    )
    (paper_dir / "main_rev.aux").write_text("\\relax\n\\newlabel{rf:body_end}{{4}{6}}\n", encoding="utf-8")
    (paper_dir / "main_rev.log").write_text("Output written on main_rev.pdf (8 pages, 42000 bytes).\n", encoding="utf-8")
    (paper_dir / "main_rev.pdf").write_bytes(b"%PDF-1.5\nmock")

    rep = run_paper_audit(
        paper_dir,
        workspace_dir=ws,
        jobname="main_rev",
        do_compile=False,
        max_body_pages_override=8,
    )
    assert rep.jobname == "main_rev"
    assert rep.pdf_exists is True
    assert rep.total_pages == 8
    assert rep.body_pages == 6
    assert not (paper_dir / "main.pdf").exists()
    assert any("10_revision_ledger.md" in e for e in rep.errors)
    assert any("Unescaped newline after `(`" in w for w in rep.warnings)

    # 3. Live `--jobname main_rev` 4-step compile produces `main_rev.pdf` while leaving `main.pdf` untouched
    if shutil.which("pdflatex") is not None and shutil.which("bibtex") is not None:
        for stale in ("main_rev.aux", "main_rev.log", "main_rev.pdf"):
            (paper_dir / stale).unlink()
        exp_tex.write_text(
            "\\section{Experiments}\n"
            "Latency was (%\n"
            "8147.2 ms % @evidence:experiments/results/summary.json#ours.ms\n"
            ") under clean execution.\n",
            encoding="utf-8",
        )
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
        live_rep = run_paper_audit(paper_dir, workspace_dir=ws, jobname="main_rev", do_compile=True)
        assert live_rep.passed is True, f"`--jobname main_rev` failed: {live_rep.errors}"
        assert (paper_dir / "main_rev.pdf").is_file()
        assert not (paper_dir / "main.pdf").exists()


def test_bounded_snapshots_promote_cleanup_and_gate2b_numeric_locks(tmp_path: Path) -> None:
    ws = tmp_path / "ws_g2b"
    res_dir = ws / "experiments" / "results"
    res_dir.mkdir(parents=True)
    (res_dir / "paper_numbers.json").write_text(
        json.dumps(
            {
                "long15_o456": {"a": 80.10, "b": 80.50, "c": 81.20},
                "long15_order4": {"oracle": 80.92},
                "trace": {"op": 66.36, "var_loss_start": 64.00, "var_loss_end": 74.80},
            }
        ),
        encoding="utf-8",
    )

    paper_dir = ws / "paper"
    init_paper_template(paper_dir, "arxiv")
    _populate_minimal_sections(paper_dir, cite_key="hu2022lora")
    (res_dir / "summary.json").write_text(
        json.dumps({"ours": {"acc": 78.46, "acc_std": 0.31, "forget": 1.12}}),
        encoding="utf-8",
    )

    # 1. Bounded rolling snapshots (`max_keep=2`) skip `page_previews/*.png` & `.log` and auto-prune `round1`
    (paper_dir / "main.pdf").write_bytes(b"%PDF-1.5\nbaseline-r1")
    (paper_dir / "main.log").write_text("huge compiler log", encoding="utf-8")
    prev_dir = paper_dir / "page_previews"
    prev_dir.mkdir()
    (prev_dir / "page-01.png").write_bytes(b"\x89PNG\r\n\x1a\nbig-image")

    snaps_root = ws / "paper_snapshots"
    s1 = snapshot_paper_baseline(paper_dir, snaps_root, tag="round1", max_keep=2)
    assert s1["pruned_snapshots"] == []
    assert not (snaps_root / "round1" / "page_previews").exists()
    assert not (snaps_root / "round1" / "main.log").exists()
    assert (snaps_root / "round1" / "main.pdf").is_file()

    snapshot_paper_baseline(paper_dir, snaps_root, tag="round2", max_keep=2)
    s3 = snapshot_paper_baseline(paper_dir, snaps_root, tag="round3", max_keep=2)
    assert s3["pruned_snapshots"] == ["round1"]
    assert sorted(d.name for d in snaps_root.iterdir() if d.is_dir()) == ["round2", "round3"]

    # 2. `promote_revision_build` promotes `main_rev.pdf` -> `main.pdf`, cleans `main_rev.*`, and prunes snapshots
    (paper_dir / "main_rev.pdf").write_bytes(b"%PDF-1.5\npromoted-v2")
    (paper_dir / "main_rev.bbl").write_text("\\begin{thebibliography}{1}\\end{thebibliography}\n", encoding="utf-8")
    (paper_dir / "main_rev.aux").write_text("\\relax\n", encoding="utf-8")
    (paper_dir / "main_rev.log").write_text("log\n", encoding="utf-8")

    prom = promote_revision_build(
        paper_dir,
        from_jobname="main_rev",
        to_stem="main",
        snapshots_root=snaps_root,
        prune_snapshots=True,
    )
    assert (paper_dir / "main.pdf").read_bytes() == b"%PDF-1.5\npromoted-v2"
    assert (paper_dir / "main.bbl").is_file()
    assert not (paper_dir / "main_rev.pdf").exists()
    assert not (paper_dir / "main_rev.aux").exists()
    assert not (paper_dir / "main_rev.log").exists()
    assert prom["snapshots_pruned"] is True
    assert not snaps_root.exists()

    # 3. Gate 2B 4-way numeric & scope drift checks:
    #    (A) untagged empirical float `28.00\%` in prose,
    #    (B) unfootnoted `order4` row mixed into `o456` column,
    #    (C) `\cref{tab:main}` cited for `66.36\%` which actually lives in `tab:trace`,
    #    (D) `fig1_overview.pdf` embedding stale `46.7%` while `.tex` says `64.00%` & `74.80%`.
    fig_dir = paper_dir / "figures"
    fig_dir.mkdir(exist_ok=True)
    minimal_pdf = (
        b"%PDF-1.4\n%" + (b"padding-for-256b-binary-check-" * 10) + b"\n"
        b"1 0 obj<<>>endobj\n2 0 obj<< /Length 44 >>\nstream\n"
        b"BT (FD misses 46.7-74.8% variance) Tj ET\n"
        b"endstream\nendobj\ntrailer<<>>\n%%EOF\n"
    )
    (fig_dir / "fig1_overview.pdf").write_bytes(minimal_pdf)

    (paper_dir / "tables" / "tab_main.tex").write_text(
        "\\begin{table}[t]\\caption{15-Task}\\label{tab:main}\n"
        "\\begin{tabular}{lc}\\toprule\n"
        "Method & 15-Task \\\\ \\midrule\n"
        "A & 80.10 % @evidence:experiments/results/paper_numbers.json#long15_o456.a\n\\\\\n"
        "B & 80.50 % @evidence:experiments/results/paper_numbers.json#long15_o456.b\n\\\\\n"
        "C & 81.20 % @evidence:experiments/results/paper_numbers.json#long15_o456.c\n\\\\\n"
        "Oracle & 80.92 % @evidence:experiments/results/paper_numbers.json#long15_order4.oracle\n\\\\\n"
        "\\bottomrule\\end{tabular}\\end{table}\n",
        encoding="utf-8",
    )
    (paper_dir / "tables" / "tab_trace.tex").write_text(
        "\\begin{table}[t]\\caption{TRACE}\\label{tab:trace}\n"
        "\\begin{tabular}{lc}\\toprule\n"
        "Ours & 66.36 % @evidence:experiments/results/paper_numbers.json#trace.op\n\\\\\n"
        "\\bottomrule\\end{tabular}\\end{table}\n",
        encoding="utf-8",
    )
    (paper_dir / "sections" / "04_experiments.tex").write_text(
        "\\section{Experiments}\n"
        "\\begin{figure}[t]\\includegraphics{fig1_overview.pdf}\\caption{Overview.}\\end{figure}\n"
        "\\input{tables/tab_main}\n"
        "\\input{tables/tab_trace}\n"
        "Uncaptured variance rises from 64.00\\% % @evidence:experiments/results/paper_numbers.json#trace.var_loss_start\n"
        "to 74.80\\%. % @evidence:experiments/results/paper_numbers.json#trace.var_loss_end\n"
        "1B retention hit 28.00\\% from memory.\n"
        "TRACE OP reached 66.36\\% (\\cref{tab:main}). % @evidence:experiments/results/paper_numbers.json#trace.op\n",
        encoding="utf-8",
    )

    rep = run_paper_audit(paper_dir, workspace_dir=ws, do_compile=False)
    assert rep.passed is True
    assert any("Untagged empirical metric float(s)" in w and "28.00" in w for w in rep.warnings)
    assert any("order aggregation scope mix" in w and "single_order" in w for w in rep.warnings)
    assert any("Cross-reference table mismatch" in w and "66.36" in w and "tab:trace" in w for w in rep.warnings)
    assert any("fig1_overview.pdf" in w and "46.7%" in w for w in rep.warnings)

    # Adding `$^\dagger$` footnote marker resolves the table column scope-mix warning
    (paper_dir / "tables" / "tab_main.tex").write_text(
        (paper_dir / "tables" / "tab_main.tex")
        .read_text(encoding="utf-8")
        .replace("80.92 %", "80.92$^\\dagger$ %"),
        encoding="utf-8",
    )
    rep_fixed = run_paper_audit(paper_dir, workspace_dir=ws, do_compile=False)
    assert not any("order aggregation scope mix" in w for w in rep_fixed.warnings)



