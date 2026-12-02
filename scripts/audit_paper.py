#!/usr/bin/env python3
"""Deterministic LaTeX paper fidelity, anti-desk-reject style lock & compilation audit CLI.

Capabilities for ResearchFlow Stage 8–10:
1. Template Initialization (`init-template`):
   Copies built-in conference templates (`templates/latex/<venue>/`) or custom user templates into
   `workspaces/<project>/paper/`, installs `AGENTS.md` layout redlines, and writes `.template_lock.json`
   with SHA-256 hashes of all `.sty / .cls / .bst` style files.
2. Deterministic 6-Gate Paper Audit (`audit`):
   - Gate 1 (Style & Anti-Desk-Reject Lock): Verifies `.sty/.cls/.bst` SHA-256 hashes and blocks
     negative `\\vspace{-...}`, `\\baselinestretch` squeezing, unauthorized `geometry`, or margin hacks.
   - Gate 2 (`% @evidence` Numeric Provenance): Verifies LaTeX inline evidence tags (including `mean \\pm std`
     table cells) against raw JSON experiment outputs.
   - Gate 3 (Leak & Cliché Hygiene): Blocks leftover placeholders (`TODO`/`TBD`), leaked internal pipeline
     jargon (`Gate 0`, `Stage 7B`, `ledger.jsonl`, `Baseline-Clean`), and excessive AI boilerplate words.
   - Gate 4 (Graphics Asset & Vector-First Check): Validates all `\\includegraphics` targets and headers.
   - Gate 5 (4-Step Compilation & `.log`/`.blg` Diagnostics): Runs `pdflatex -> bibtex -> pdflatex x2`
     (auto-handling Windows MiKTeX headless flags), blocking undefined `[?]` refs/citations and severe
     `Overfull \\hbox` margin overflows.
   - Gate 6 (Exact Main-Body Page Budget & `pdftoppm` Visual Page Rendering): Reads `\\newlabel{rf:body_end}`
     from `.aux` to enforce venue main-body page limits (excluding References & Appendix) and optionally
     rasterizes PDF pages to PNG via `pdftoppm` for multimodal visual inspection.

Zero third-party dependencies required (Python 3.10+ standard library only).
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Any

try:
    from scripts.audit_exp import check_figure_binary, resolve_json_keypath
    from scripts.bib_tool import collect_tex_files, strip_tex_comments
except ModuleNotFoundError:
    from audit_exp import check_figure_binary, resolve_json_keypath  # type: ignore[no-redef]
    from bib_tool import collect_tex_files, strip_tex_comments  # type: ignore[no-redef]

REPO_ROOT = Path(__file__).resolve().parents[1]
BUILTIN_TEMPLATES_DIR = REPO_ROOT / "templates" / "latex"

VENUE_SPECS: dict[str, dict[str, Any]] = {
    "neurips": {"max_body_pages": 9, "columns": 1, "allow_geometry": False, "display_name": "NeurIPS"},
    "iclr": {"max_body_pages": 10, "columns": 1, "allow_geometry": False, "display_name": "ICLR"},
    "icml": {"max_body_pages": 8, "columns": 2, "allow_geometry": False, "display_name": "ICML"},
    "cvpr": {"max_body_pages": 8, "columns": 2, "allow_geometry": False, "display_name": "CVPR"},
    "acl": {"max_body_pages": 8, "columns": 2, "allow_geometry": False, "display_name": "ACL / EMNLP"},
    "arxiv": {"max_body_pages": 0, "columns": 1, "allow_geometry": True, "display_name": "arXiv Preprint"},
    "custom": {"max_body_pages": 0, "columns": 0, "allow_geometry": False, "display_name": "Custom Template"},
}

PLACEHOLDER_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("TODO/TBD/FIXME placeholder", re.compile(r"\b(?:TODO|TBD|FIXME|XXX)\b")),
    ("Bracketed template placeholder", re.compile(r"\[(?:INSERT|PLACEHOLDER|FILL|YOUR\s+TITLE|AUTHOR)[^\]]*\]", re.I)),
    ("Lorem ipsum dummy text", re.compile(r"\blorem\s+ipsum\b", re.I)),
]

INTERNAL_JARGON_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Gate 0 internal stage term", re.compile(r"\bGate\s*0\b", re.I)),
    ("ResearchFlow internal stage ID", re.compile(r"\bStage\s*(?:1|2|3|4|5|6|7A|7B|8|9|10|11)\b")),
    ("Workspace state filename leak", re.compile(r"\b(?:0[1-9]|1[0-9])_[a-z_]+\.md\b")),
    (
        "Experiment/review harness filename leak",
        re.compile(r"\b(?:ledger\.jsonl|exp_manifest\.json|audit_lock\.json|eval_harness\.py|external_reviews\.md)\b"),
    ),
    ("Internal Baseline-Clean label", re.compile(r"\bBaseline-Clean\b")),
]

AI_CLICHE_WORDS: tuple[str, ...] = (
    "delve",
    "delves",
    "delving",
    "pivotal",
    "testament",
    "tapestry",
    "paradigm shift",
    "realm",
    "underscores",
    "meticulously",
    "groundbreaking",
    "it is worth noting",
)

LATEX_EVIDENCE_RE = re.compile(r"^(.*?)%\s*@evidence:([^#\s]+)#([A-Za-z0-9_.\-]+)\s*$")
OVERFULL_HBOX_RE = re.compile(
    r"Overfull \\hbox \(([0-9]+(?:\.[0-9]+)?)pt too wide\) in (?:paragraph|alignment) at lines (\d+)--(\d+)"
)


@dataclass
class PaperAuditReport:
    passed: bool
    venue: str = "unknown"
    main_tex: str = "main.tex"
    compiled: bool = False
    pdf_exists: bool = False
    total_pages: int = 0
    body_pages: int = 0
    max_body_pages: int = 0
    checked_style_files: int = 0
    checked_evidence_tags: int = 0
    checked_figures: int = 0
    ai_cliche_count: int = 0
    rendered_page_images: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------- Template Initialization & Locking ----------------


def init_paper_template(
    paper_dir: Path,
    venue: str,
    *,
    templates_root: Path = BUILTIN_TEMPLATES_DIR,
    max_body_pages_override: int | None = None,
    overwrite_tex: bool = False,
) -> Path:
    venue_key = venue.strip().lower()
    if venue_key not in VENUE_SPECS:
        raise ValueError(f"Unsupported venue {venue!r}. Choose from: {sorted(VENUE_SPECS.keys())}")

    paper_dir.mkdir(parents=True, exist_ok=True)
    for sub in ("sections", "tables", "figures"):
        (paper_dir / sub).mkdir(parents=True, exist_ok=True)

    if venue_key == "custom":
        src_dir = paper_dir / "custom_template"
        if not src_dir.is_dir():
            raise FileNotFoundError(
                f"Custom template directory not found: {src_dir}. Place your downloaded .sty/.cls/.bst and sample .tex there first."
            )
    else:
        src_dir = templates_root / venue_key
        if not src_dir.is_dir():
            raise FileNotFoundError(f"Built-in template directory missing: {src_dir}")

    # Copy style, bibliography style, and skeleton files
    for item in sorted(src_dir.rglob("*")):
        if item.is_dir():
            continue
        rel = item.relative_to(src_dir)
        dest = paper_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        if item.suffix.lower() == ".tex" and dest.exists() and not overwrite_tex:
            continue
        if item.suffix.lower() == ".bib" and dest.exists():
            continue
        shutil.copy2(item, dest)

    # Copy anti-desk-reject `AGENTS.md` into `paper/`
    style_agents = templates_root / "AGENTS.md"
    if style_agents.is_file():
        shutil.copy2(style_agents, paper_dir / "AGENTS.md")

    # Record SHA-256 lock of all `.sty`, `.cls`, `.bst` files in `paper/` (excluding custom_template staging dir)
    style_hashes: dict[str, str] = {}
    for ext in ("*.sty", "*.cls", "*.bst"):
        for sp in sorted(paper_dir.rglob(ext)):
            if "custom_template" in sp.relative_to(paper_dir).parts:
                continue
            rel_posix = sp.relative_to(paper_dir).as_posix()
            style_hashes[rel_posix] = sha256_file(sp)

    spec = dict(VENUE_SPECS[venue_key])
    if max_body_pages_override is not None:
        spec["max_body_pages"] = max_body_pages_override

    lock_payload = {
        "schema_version": "0.4",
        "venue": venue_key,
        "display_name": spec["display_name"],
        "max_body_pages": spec["max_body_pages"],
        "columns": spec["columns"],
        "allow_geometry": spec["allow_geometry"],
        "locked_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "style_files": style_hashes,
    }
    lock_path = paper_dir / ".template_lock.json"
    lock_path.write_text(json.dumps(lock_payload, indent=2) + "\n", encoding="utf-8")
    return lock_path


# ---------------- Deterministic Static Gates ----------------


def check_style_lock_and_desk_reject_hacks(
    paper_dir: Path,
    tex_files: list[Path],
) -> tuple[str, int, int, list[str], list[str]]:
    """Return (venue, max_body_pages, checked_style_files, errors, warnings)."""
    errors: list[str] = []
    warnings: list[str] = []
    lock_path = paper_dir / ".template_lock.json"
    venue = "unknown"
    max_body_pages = 0
    allow_geometry = True
    checked_styles = 0

    if lock_path.is_file():
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
        venue = str(lock.get("venue") or "unknown")
        max_body_pages = int(lock.get("max_body_pages") or 0)
        allow_geometry = bool(lock.get("allow_geometry", venue == "arxiv"))
        style_map = lock.get("style_files") or {}
        for rel_s, expected_sha in sorted(style_map.items()):
            checked_styles += 1
            sp = paper_dir / rel_s
            if not sp.is_file():
                errors.append(f"Official style file deleted: `{rel_s}` (protected by `.template_lock.json`).")
            else:
                actual_sha = sha256_file(sp)
                if actual_sha.lower() != str(expected_sha).lower():
                    errors.append(
                        f"Official style file modified (DESK-REJECT RISK): `{rel_s}` SHA-256 changed from {str(expected_sha)[:12]} to {actual_sha[:12]}."
                    )
    else:
        warnings.append("Missing `.template_lock.json` in paper directory (run `audit_paper.py init-template` to lock official style files).")

    # Scan visible `.tex` lines for forbidden layout squeezing
    neg_vspace_re = re.compile(r"\\vspace\s*\*?\s*\{\s*-\s*[0-9.]")
    baselinestretch_re = re.compile(r"\\(?:renewcommand\s*\{\s*\\baselinestretch\s*\}|linespread)\s*\{\s*([0-9.]+)\s*\}")
    geometry_re = re.compile(r"\\usepackage(?:\s*\[[^\]]*\])?\s*\{\s*geometry\s*\}|\\geometry\s*\{")
    neg_len_re = re.compile(
        r"\\(?:addtolength|setlength)\s*\{\s*\\(?:textheight|textwidth|columnsep|topmargin|headsep|footskip|bibsep|itemsep)\s*\}\s*\{\s*-[0-9.]"
    )

    for tf in tex_files:
        rel_name = tf.relative_to(paper_dir).as_posix()
        stripped = strip_tex_comments(tf.read_text(encoding="utf-8", errors="replace"))
        for lno, line in enumerate(stripped.splitlines(), 1):
            if neg_vspace_re.search(line):
                errors.append(f"Desk-reject layout hack (`\\vspace{{-...}}`) in `{rel_name}:L{lno}`: `{line.strip()[:80]}`")
            m_bs = baselinestretch_re.search(line)
            if m_bs:
                try:
                    val = float(m_bs.group(1))
                    if val < 0.98:
                        errors.append(f"Desk-reject line-spacing squeeze ({val}) in `{rel_name}:L{lno}`.")
                except ValueError:
                    pass
            if not allow_geometry and geometry_re.search(line):
                errors.append(
                    f"Unauthorized `geometry` margin override in `{rel_name}:L{lno}` (forbidden for `{venue}` template)."
                )
            if neg_len_re.search(line):
                errors.append(f"Desk-reject negative length squeeze in `{rel_name}:L{lno}`: `{line.strip()[:80]}`")

    return venue, max_body_pages, checked_styles, errors, warnings


def verify_tex_evidence_tags(tex_files: list[Path], paper_dir: Path, base_dir: Path) -> tuple[int, list[str]]:
    """Verify `% @evidence:rel/path.json#key` tags in `.tex` prose and `mean \\pm std` table cells."""
    checked = 0
    errors: list[str] = []
    cache: dict[Path, Any] = {}

    for tf in tex_files:
        rel_tf = tf.relative_to(paper_dir).as_posix()
        for lno, raw_line in enumerate(tf.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            m = LATEX_EVIDENCE_RE.match(raw_line)
            if not m:
                continue
            checked += 1
            code_prefix = m.group(1)
            rel_json = m.group(2).strip()
            keypath = m.group(3).strip()

            # Isolate the last table cell before `% @evidence:` (split on unescaped `&`)
            cells = re.split(r"(?<!\\)&", code_prefix)
            target_cell = cells[-1]

            # Extract candidate numbers: if keypath targets std/se/ci, allow post-\pm number; else strip `\pm std` first
            key_lower = keypath.lower()
            wants_uncertainty = any(
                key_lower.endswith(suf) for suf in ("std", "se", "sem", "ci", "err")
            )
            if wants_uncertainty:
                m_pm = re.search(r"(?:\\pm|±)(?:[\s${}]|\\[A-Za-z]+)*([+-]?\d+(?:\.\d+)?)", target_cell)
                nums = [float(m_pm.group(1))] if m_pm else [float(x) for x in re.findall(r"[+-]?\d+\.\d+|[+-]?\d+", target_cell)]
            else:
                cleaned_cell = re.sub(r"(?:\\pm|±)(?:[\s${}]|\\[A-Za-z]+)*[+-]?\d+(?:\.\d+)?", " ", target_cell)
                cleaned_cell = re.sub(r"\\(?:cite\w*|ref|eqref|cref|Cref|label)\{[^}]*\}", " ", cleaned_cell)
                nums = [float(x) for x in re.findall(r"[+-]?\d+\.\d+|[+-]?\d+", cleaned_cell)]

            if not nums:
                errors.append(f"No numeric literal found before `% @evidence:{rel_json}#{keypath}` at `{rel_tf}:L{lno}`.")
                continue
            shown_val = nums[-1]

            json_path = (base_dir / rel_json).resolve()
            if not json_path.is_file():
                errors.append(f"@evidence file missing: `{rel_json}` (referenced at `{rel_tf}:L{lno}`).")
                continue
            if json_path not in cache:
                cache[json_path] = json.loads(json_path.read_text(encoding="utf-8"))
            try:
                raw_val = resolve_json_keypath(cache[json_path], keypath)
            except Exception as exc:
                errors.append(f"@evidence key resolution failed for `{rel_json}#{keypath}` at `{rel_tf}:L{lno}`: {exc}")
                continue

            diff_direct = abs(shown_val - raw_val)
            diff_pct = abs(shown_val - raw_val * 100.0)
            if min(diff_direct, diff_pct) > 0.06:
                errors.append(
                    f"@evidence numeric mismatch at `{rel_tf}:L{lno}` (`{rel_json}#{keypath}`): TeX shows {shown_val}, raw JSON is {raw_val}."
                )

    return checked, errors


def check_hygiene_and_cliches(tex_files: list[Path], paper_dir: Path) -> tuple[int, list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    cliche_hits: list[str] = []

    for tf in tex_files:
        rel_tf = tf.relative_to(paper_dir).as_posix()
        stripped = strip_tex_comments(tf.read_text(encoding="utf-8", errors="replace"))
        for lno, line in enumerate(stripped.splitlines(), 1):
            for label, pat in PLACEHOLDER_PATTERNS:
                if pat.search(line):
                    errors.append(f"{label} in `{rel_tf}:L{lno}`: `{line.strip()[:80]}`")
            for label, pat in INTERNAL_JARGON_PATTERNS:
                if pat.search(line):
                    errors.append(f"Leaked internal workflow term ({label}) in `{rel_tf}:L{lno}`: `{line.strip()[:80]}`")
            lower_line = line.lower()
            for word in AI_CLICHE_WORDS:
                if re.search(rf"\b{re.escape(word)}\b", lower_line):
                    cliche_hits.append(f"`{word}` ({rel_tf}:L{lno})")

    if len(cliche_hits) >= 5:
        errors.append(
            f"Excessive AI cliché vocabulary ({len(cliche_hits)} occurrences >= 5): {', '.join(cliche_hits[:8])}"
        )
    elif cliche_hits:
        warnings.append(
            f"AI cliché words detected ({len(cliche_hits)} occurrence(s); consider tightening prose): {', '.join(cliche_hits)}"
        )

    # Guard against `cleveref` + shared `[theorem]` counter printing `Theorem X` instead of `Proposition/Lemma X`
    combined_tex = "\n".join(
        strip_tex_comments(tf.read_text(encoding="utf-8", errors="replace")) for tf in tex_files
    )
    if re.search(r"\\usepackage(?:\s*\[[^\]]*\])?\s*\{[^}]*\bcleveref\b[^}]*\}", combined_tex):
        for m_thm in re.finditer(r"\\newtheorem\s*\{\s*([A-Za-z]+)\s*\}\s*\[\s*theorem\s*\]", combined_tex):
            env_name = m_thm.group(1)
            if env_name == "theorem":
                continue
            uses_env = re.search(rf"\\begin\s*\{{\s*{re.escape(env_name)}\s*\}}", combined_tex) is not None
            has_alias = re.search(
                rf"\\crefalias\s*\{{\s*theorem\s*\}}\s*\{{\s*{re.escape(env_name)}\s*\}}",
                combined_tex,
            ) is not None
            if uses_env and not has_alias:
                warnings.append(
                    f"`\\newtheorem{{{env_name}}}[theorem]` used with `cleveref` without `\\crefalias{{theorem}}{{{env_name}}}` "
                    f"(`\\cref` may misprint `Theorem` instead of `{env_name.capitalize()}`; add `\\AddToHook{{env/{env_name}/begin}}{{\\crefalias{{theorem}}{{{env_name}}}}}`)."
                )

    return len(cliche_hits), errors, warnings


def check_tex_graphics(tex_files: list[Path], paper_dir: Path) -> tuple[int, list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    checked = 0

    gpaths: list[Path] = [paper_dir, paper_dir / "figures"]
    gpath_re = re.compile(r"\\graphicspath\s*\{(.*)\}")
    inc_re = re.compile(r"\\includegraphics(?:\s*\[[^\]]*\])?\s*\{([^}]+)\}")

    for tf in tex_files:
        stripped = strip_tex_comments(tf.read_text(encoding="utf-8", errors="replace"))
        for gm in gpath_re.finditer(stripped):
            for sub in re.findall(r"\{([^}]+)\}", gm.group(1)):
                cand_dir = (paper_dir / sub.strip()).resolve()
                if cand_dir not in gpaths:
                    gpaths.append(cand_dir)

    seen_files: set[Path] = set()
    for tf in tex_files:
        rel_tf = tf.relative_to(paper_dir).as_posix()
        stripped = strip_tex_comments(tf.read_text(encoding="utf-8", errors="replace"))
        for lno, line in enumerate(stripped.splitlines(), 1):
            for im in inc_re.finditer(line):
                raw_target = im.group(1).strip()
                resolved_fig: Path | None = None
                exts = [""] if Path(raw_target).suffix else [".pdf", ".png", ".jpg", ".jpeg"]
                for gp in gpaths:
                    for ext in exts:
                        cand = (gp / f"{raw_target}{ext}").resolve()
                        if cand.is_file():
                            resolved_fig = cand
                            break
                    if resolved_fig is not None:
                        break

                checked += 1
                if resolved_fig is None:
                    errors.append(f"Missing `\\includegraphics{{{raw_target}}}` asset at `{rel_tf}:L{lno}`.")
                    continue

                if resolved_fig not in seen_files:
                    seen_files.add(resolved_fig)
                    if resolved_fig.suffix.lower() in {".pdf", ".png"}:
                        errors.extend(check_figure_binary(resolved_fig))
                    if resolved_fig.suffix.lower() == ".png":
                        vec_alt = resolved_fig.with_suffix(".pdf")
                        if vec_alt.is_file():
                            warnings.append(
                                f"Raster PNG `{resolved_fig.name}` linked at `{rel_tf}:L{lno}` while vector `{vec_alt.name}` exists (prefer vector PDF)."
                            )

    return checked, errors, warnings


# ---------------- LaTeX Compilation, Log Parsing & Page Rendering ----------------


def _is_miktex(exe_path: str) -> bool:
    return "miktex" in exe_path.lower()


def compile_latex_four_step(
    paper_dir: Path,
    main_tex: str = "main.tex",
    timeout_sec: int = 120,
) -> tuple[bool, list[str]]:
    """Run `pdflatex -> bibtex -> pdflatex -> pdflatex` cleanly across TeX Live and MiKTeX."""
    pdflatex_bin = shutil.which("pdflatex")
    bibtex_bin = shutil.which("bibtex")
    if not pdflatex_bin:
        return False, ["`pdflatex` executable not found on PATH."]

    stem = Path(main_tex).stem
    pdf_cmd = [pdflatex_bin, "-interaction=nonstopmode", "-file-line-error"]
    if _is_miktex(pdflatex_bin):
        pdf_cmd.append("--enable-installer")
    pdf_cmd.append(main_tex)

    clean_env = dict(os.environ)
    # Prevent user-home texmf overrides while preserving MiKTeX / Windows LOCALAPPDATA package cache
    clean_env.setdefault("max_print_line", "1000")

    compile_errors: list[str] = []

    def _run_step(cmd: list[str], step_label: str) -> subprocess.CompletedProcess[str] | None:
        try:
            return subprocess.run(
                cmd,
                cwd=str(paper_dir),
                env=clean_env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout_sec,
                check=False,
            )
        except subprocess.TimeoutExpired:
            compile_errors.append(f"{step_label} timed out after {timeout_sec}s.")
            return None

    # Pass 1: pdflatex
    res1 = _run_step(pdf_cmd, "pdflatex (pass 1)")
    if res1 is None:
        return False, compile_errors

    # Pass 2: bibtex (only if .aux contains \bibdata and \citation)
    aux_path = paper_dir / f"{stem}.aux"
    if aux_path.is_file() and bibtex_bin:
        aux_txt = aux_path.read_text(encoding="utf-8", errors="replace")
        if "\\bibdata{" in aux_txt and "\\citation{" in aux_txt:
            res_bib = _run_step([bibtex_bin, stem], "bibtex")
            if res_bib is not None and res_bib.returncode != 0:
                blg_path = paper_dir / f"{stem}.blg"
                blg_tail = blg_path.read_text(encoding="utf-8", errors="replace")[-800:] if blg_path.is_file() else res_bib.stdout[-800:]
                compile_errors.append(f"BibTeX returned non-zero exit code ({res_bib.returncode}): {blg_tail.strip()}")

    # Pass 3 & 4: pdflatex x 2 to settle citations, TOC, and `rf:body_end` page labels
    res2 = _run_step(pdf_cmd, "pdflatex (pass 2)")
    if res2 is None:
        return False, compile_errors
    res3 = _run_step(pdf_cmd, "pdflatex (pass 3)")
    if res3 is None:
        return False, compile_errors

    pdf_path = paper_dir / f"{stem}.pdf"
    if res3.returncode != 0 or not pdf_path.is_file():
        compile_errors.append(f"Final `pdflatex` failed (exit code {res3.returncode}). Inspect `{stem}.log`.")
        return False, compile_errors

    return True, compile_errors


def parse_latex_logs_and_aux(
    paper_dir: Path,
    stem: str = "main",
    *,
    max_hbox_pt: float = 6.0,
) -> tuple[int, int, list[str], list[str]]:
    """Parse `.log`, `.blg`, and `.aux` to return (total_pages, body_pages, errors, warnings)."""
    errors: list[str] = []
    warnings: list[str] = []
    total_pages = 0
    body_pages = 0

    log_path = paper_dir / f"{stem}.log"
    if log_path.is_file():
        log_txt = log_path.read_text(encoding="utf-8", errors="replace")

        # Total PDF page count
        m_pages = re.search(r"Output written on .*?\((\d+)\s+pages?,\s+\d+\s+bytes\)", log_txt, re.S)
        if m_pages:
            total_pages = int(m_pages.group(1))

        # Fatal `! ...` or `file:line: ...` LaTeX errors
        for m_err in re.finditer(r"(?:^!\s+([^\n]+)|^([A-Za-z0-9_./\-]+\.tex:\d+:\s+[^\n]+))", log_txt, re.M):
            msg = (m_err.group(1) or m_err.group(2) or "").strip()
            if msg and msg not in errors:
                errors.append(f"LaTeX compiler error: {msg}")

        # Undefined citations / references (`[?]` in PDF)
        for m_uc in re.finditer(r"LaTeX Warning: Citation `([^']+)' on page \d+ undefined", log_txt):
            errors.append(f"Undefined citation in compiled PDF (`[?]`): `{m_uc.group(1)}`")
        for m_ur in re.finditer(r"LaTeX Warning: Reference `([^']+)' on page \d+ undefined", log_txt):
            errors.append(f"Undefined cross-reference in compiled PDF (`??`): `{m_ur.group(1)}`")
        if "LaTeX Warning: There were multiply-defined labels." in log_txt:
            errors.append("Multiply-defined `\\label{...}` detected in `main.log`.")

        # Overfull \hbox checks
        for m_hb in OVERFULL_HBOX_RE.finditer(log_txt):
            pt = float(m_hb.group(1))
            l1, l2 = m_hb.group(2), m_hb.group(3)
            if pt > max_hbox_pt:
                errors.append(
                    f"Severe horizontal overflow (`Overfull \\hbox` {pt:.2f}pt > {max_hbox_pt:.1f}pt) at lines {l1}--{l2}. Resize wide table/equation."
                )
            elif pt >= 1.5:
                warnings.append(f"Minor `Overfull \\hbox` ({pt:.2f}pt) at lines {l1}--{l2}.")

    blg_path = paper_dir / f"{stem}.blg"
    if blg_path.is_file():
        blg_txt = blg_path.read_text(encoding="utf-8", errors="replace")
        for m_miss in re.finditer(r"Warning--I didn't find a database entry for \"([^\"]+)\"", blg_txt):
            errors.append(f"BibTeX missing database entry for `{m_miss.group(1)}`.")
        for m_emp in re.finditer(r"Warning--empty ([a-z]+) in ([A-Za-z0-9_:\-]+)", blg_txt):
            warnings.append(f"BibTeX incomplete metadata: empty `{m_emp.group(1)}` in `{m_emp.group(2)}`.")

    bbl_path = paper_dir / f"{stem}.bbl"
    if bbl_path.is_file():
        bbl_txt = bbl_path.read_text(encoding="utf-8", errors="replace")
        if re.search(r",\s*:,", bbl_txt):
            warnings.append(
                f"Malformed author token (`, :,`) rendered in `{stem}.bbl` (wrap corporate/team authors in `{{...}}` in `references.bib`)."
            )
        if "{{{{" in bbl_txt:
            warnings.append(
                f"Excessive nested braces (`{{{{{{{{`) detected in `{stem}.bbl`; clean redundant braces in `references.bib`."
            )

    aux_path = paper_dir / f"{stem}.aux"
    if aux_path.is_file():
        aux_txt = aux_path.read_text(encoding="utf-8", errors="replace")
        # Matches `\newlabel{rf:body_end}{{section}{page}...}` with or without hyperref
        m_body = re.search(r"\\newlabel\{rf:body_end\}\{\{[^}]*\}\{(\d+)\}", aux_txt)
        if m_body:
            body_pages = int(m_body.group(1))

    return total_pages, body_pages, errors, warnings


def render_pdf_pages_png(pdf_path: Path, out_dir: Path, dpi: int = 150) -> tuple[list[str], str]:
    """Rasterize compiled PDF pages to PNG via `pdftoppm` for multimodal visual layout inspection."""
    pdftoppm_bin = shutil.which("pdftoppm")
    if not pdftoppm_bin:
        return [], "`pdftoppm` not found on PATH; skipped page PNG rendering."
    if not pdf_path.is_file():
        return [], f"PDF file missing: {pdf_path}"

    out_dir.mkdir(parents=True, exist_ok=True)
    for old_png in out_dir.glob("page-*.png"):
        old_png.unlink()

    prefix = out_dir / "page"
    res = subprocess.run(
        [pdftoppm_bin, "-png", "-r", str(dpi), str(pdf_path), str(prefix)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=90,
        check=False,
    )
    if res.returncode != 0:
        return [], f"`pdftoppm` failed (exit {res.returncode}): {res.stderr.strip()[:300]}"

    rendered = [p.as_posix() for p in sorted(out_dir.glob("page-*.png"))]
    return rendered, ""


# ---------------- Full Paper Audit Orchestration ----------------


def run_paper_audit(
    paper_dir: Path,
    *,
    workspace_dir: Path | None = None,
    main_tex: str = "main.tex",
    do_compile: bool = True,
    render_pages: bool = False,
    dpi: int = 150,
    max_body_pages_override: int | None = None,
    max_hbox_pt: float = 6.0,
) -> PaperAuditReport:
    rep = PaperAuditReport(passed=True, main_tex=main_tex)
    if not paper_dir.is_dir():
        rep.errors.append(f"Paper directory does not exist: {paper_dir}")
        rep.passed = False
        return rep

    base_dir = workspace_dir.resolve() if workspace_dir else paper_dir.parent.resolve()
    tex_files = collect_tex_files(paper_dir)
    if not tex_files:
        rep.errors.append(f"No `.tex` files found in {paper_dir}")
        rep.passed = False
        return rep

    # Gate 1: Official style SHA-256 lock & anti-desk-reject layout checks
    venue, locked_max_pages, n_styles, g1_errs, g1_warns = check_style_lock_and_desk_reject_hacks(paper_dir, tex_files)
    rep.venue = venue
    rep.checked_style_files = n_styles
    rep.max_body_pages = max_body_pages_override if max_body_pages_override is not None else locked_max_pages
    rep.errors.extend(g1_errs)
    rep.warnings.extend(g1_warns)

    # Gate 2: `% @evidence` numeric provenance check
    n_ev, g2_errs = verify_tex_evidence_tags(tex_files, paper_dir, base_dir)
    rep.checked_evidence_tags = n_ev
    rep.errors.extend(g2_errs)

    # Gate 3: Placeholder, internal pipeline jargon & AI cliché check
    n_cliche, g3_errs, g3_warns = check_hygiene_and_cliches(tex_files, paper_dir)
    rep.ai_cliche_count = n_cliche
    rep.errors.extend(g3_errs)
    rep.warnings.extend(g3_warns)

    # Gate 4: `\includegraphics` binary asset & vector-first check
    n_figs, g4_errs, g4_warns = check_tex_graphics(tex_files, paper_dir)
    rep.checked_figures = n_figs
    rep.errors.extend(g4_errs)
    rep.warnings.extend(g4_warns)

    # Gate 5 & 6: Compilation, `.log/.blg/.aux` diagnostics, page budget & optional PNG rendering
    stem = Path(main_tex).stem
    pdf_path = paper_dir / f"{stem}.pdf"
    if do_compile:
        rep.compiled, comp_errs = compile_latex_four_step(paper_dir, main_tex=main_tex)
        rep.errors.extend(comp_errs)

    rep.pdf_exists = pdf_path.is_file()
    if (paper_dir / f"{stem}.log").is_file() or (paper_dir / f"{stem}.aux").is_file():
        tot_p, body_p, log_errs, log_warns = parse_latex_logs_and_aux(paper_dir, stem=stem, max_hbox_pt=max_hbox_pt)
        rep.total_pages = tot_p
        rep.body_pages = body_p
        rep.errors.extend(log_errs)
        rep.warnings.extend(log_warns)

        if rep.max_body_pages > 0:
            if rep.body_pages > 0:
                if rep.body_pages > rep.max_body_pages:
                    rep.errors.append(
                        f"Main-body page limit exceeded for `{rep.venue}`: main body ends on page {rep.body_pages} (max allowed: {rep.max_body_pages}). Tighten prose or move secondary material to `\\appendix` without layout hacks."
                    )
            else:
                rep.warnings.append(
                    "Marker `\\label{rf:body_end}` not found in `.aux`; could not verify main-body page limit separately from References/Appendix."
                )

    if render_pages and rep.pdf_exists:
        imgs, warn_msg = render_pdf_pages_png(pdf_path, paper_dir / "page_previews", dpi=dpi)
        rep.rendered_page_images = imgs
        if warn_msg:
            rep.warnings.append(warn_msg)

    rep.passed = len(rep.errors) == 0
    return rep


def format_paper_audit_markdown(rep: PaperAuditReport) -> str:
    verdict = "PASS" if rep.passed else "FAIL"
    body_str = (
        f"{rep.body_pages} / {rep.max_body_pages}"
        if (rep.max_body_pages > 0 and rep.body_pages > 0)
        else (str(rep.body_pages) if rep.body_pages > 0 else "untracked")
    )
    lines = [
        f"# Paper Fidelity & Compilation Audit Report — `{verdict}`",
        "",
        f"- **Target Venue Template**: `{rep.venue}` | **Main TeX**: `{rep.main_tex}` | **PDF Generated**: `{rep.pdf_exists}`",
        f"- **Total PDF Pages**: `{rep.total_pages}` | **Main-Body Pages (`rf:body_end`)**: `{body_str}`",
        f"- **Locked Style Files Verified**: `{rep.checked_style_files}` | **`% @evidence` Tags Verified**: `{rep.checked_evidence_tags}` | **Figures Checked**: `{rep.checked_figures}` | **AI Cliché Hits**: `{rep.ai_cliche_count}`",
    ]
    if rep.rendered_page_images:
        lines.append(f"- **Rendered Visual Inspection Pages**: `{len(rep.rendered_page_images)}` PNG(s) in `page_previews/`")
    lines.extend(["", "## Blocking Errors"])
    if rep.errors:
        for e in rep.errors:
            lines.append(f"- [ERROR] {e}")
    else:
        lines.append("- None.")
    lines.extend(["", "## Warnings"])
    if rep.warnings:
        for w in rep.warnings:
            lines.append(f"- [WARN] {w}")
    else:
        lines.append("- None.")
    return "\n".join(lines) + "\n"


# ---------------- CLI Entry Point ----------------


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="ResearchFlow deterministic LaTeX template lock & paper audit CLI.")
    sub = p.add_subparsers(dest="subcmd", required=True)

    p_init = sub.add_parser("init-template", help="Initialize built-in or custom LaTeX template with SHA-256 style lock.")
    p_init.add_argument("--workspace", required=True, help="Path to workspaces/<project>.")
    p_init.add_argument("--paper-dir", default="", help="Target paper dir (default: <workspace>/paper).")
    p_init.add_argument(
        "--venue",
        required=True,
        choices=sorted(VENUE_SPECS.keys()),
        help="Built-in venue template or `custom` (reads from <paper-dir>/custom_template/).",
    )
    p_init.add_argument("--max-body-pages", type=int, default=None, help="Optional override for main-body page limit.")
    p_init.add_argument("--overwrite-tex", action="store_true", help="Overwrite existing .tex skeleton files if present.")

    p_aud = sub.add_parser("audit", help="Run deterministic 6-gate audit, LaTeX compilation, and optional page rasterization.")
    p_aud.add_argument("--paper-dir", required=True, help="Path to workspaces/<project>/paper.")
    p_aud.add_argument("--workspace", default="", help="Workspace root for resolving `% @evidence:` paths (default: parent of paper-dir).")
    p_aud.add_argument("--main-tex", default="main.tex", help="Entry TeX filename inside paper-dir (default: main.tex).")
    p_aud.add_argument("--skip-compile", action="store_true", help="Run static & existing-log checks without invoking pdflatex/bibtex.")
    p_aud.add_argument("--render-pages", action="store_true", help="Render compiled PDF pages to PNG via pdftoppm.")
    p_aud.add_argument("--dpi", type=int, default=150, help="DPI for pdftoppm page rendering (default: 150).")
    p_aud.add_argument("--max-body-pages", type=int, default=None, help="Override main-body page limit.")
    p_aud.add_argument("--max-hbox-pt", type=float, default=6.0, help="Max allowed Overfull \\hbox in pt before failing (default: 6.0).")
    p_aud.add_argument("--out", default="", help="Optional output Markdown report path.")

    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.subcmd == "init-template":
        ws = Path(args.workspace).resolve()
        pdir = Path(args.paper_dir).resolve() if args.paper_dir else (ws / "paper")
        lock_file = init_paper_template(
            pdir,
            args.venue,
            max_body_pages_override=args.max_body_pages,
            overwrite_tex=args.overwrite_tex,
        )
        print(f"[OK] Initialized `{args.venue}` template at {pdir} (style lock: {lock_file.name})")
        return 0

    if args.subcmd == "audit":
        pdir = Path(args.paper_dir).resolve()
        ws = Path(args.workspace).resolve() if args.workspace else pdir.parent.resolve()
        rep = run_paper_audit(
            pdir,
            workspace_dir=ws,
            main_tex=args.main_tex,
            do_compile=not args.skip_compile,
            render_pages=args.render_pages,
            dpi=args.dpi,
            max_body_pages_override=args.max_body_pages,
            max_hbox_pt=args.max_hbox_pt,
        )
        md = format_paper_audit_markdown(rep)
        if args.out:
            out_p = Path(args.out).resolve()
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(md, encoding="utf-8")
        sys.stdout.write(md)
        return 0 if rep.passed else 1

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
