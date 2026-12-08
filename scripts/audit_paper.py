#!/usr/bin/env python3
"""Deterministic LaTeX paper fidelity, anti-desk-reject style lock, snapshot/promote & compilation audit CLI.

Capabilities for ResearchFlow Stage 8–11:
1. Template Initialization (`init-template`):
   Copies built-in conference templates (`templates/latex/<venue>/`) or custom user templates into
   `workspaces/<project>/paper/`, installs `AGENTS.md` layout redlines, and writes `.template_lock.json`
   with SHA-256 hashes of all `.sty / .cls / .bst` style files.
2. Bounded-Disk Revision Snapshots & Atomic Promotion (`snapshot` / `promote`):
   - `snapshot`: Saves lightweight `.tex` / `.bib` sources + 1 baseline `main.pdf` (`< 3–5 MB`, skipping
     `page_previews/*.png`, `.sty`, and build logs) into `paper_snapshots/<tag>/` with rolling `max_keep=2`.
   - `promote`: Atomically promotes viewer-safe `main_rev.pdf` -> `main.pdf` (and `main_rev.bbl` -> `main.bbl`),
     cleaning up all `main_rev.*` temporary build files and optionally pruning `paper_snapshots/`.
3. Deterministic 6-Gate Paper Audit (`audit`, supporting `--jobname main_rev`):
   - Gate 1 (Style & Anti-Desk-Reject Lock): Verifies `.sty/.cls/.bst` SHA-256 hashes and blocks
     negative `\\vspace{-...}`, `\\baselinestretch` squeezing, unauthorized `geometry`, or margin hacks.
   - Gate 2 (`% @evidence` Numeric Provenance & Gate 2B 4-Way Cross-Artifact Numeric Consistency):
     Verifies `% @evidence` tags against raw JSONs, plus checks (A) untagged empirical decimal metrics in prose,
     (B) unfootnoted aggregation-scope mixing inside the same table column, (C) `\\cref{tab:...}` prose-to-table
     value mismatches, and (D) stale embedded empirical numbers inside vector figure PDFs.
   - Gate 3 (Leak & Cliché Hygiene): Blocks leftover placeholders (`TODO`/`TBD`), leaked internal pipeline
     jargon (`Gate 0`, `Stage 7B`, `ledger.jsonl`, `10_revision_ledger.md`), and excessive AI boilerplate words.
   - Gate 4 (Graphics Asset & Vector-First Check): Validates all `\\includegraphics` targets and headers.
   - Gate 5 (4-Step Compilation & `.log`/`.blg` Diagnostics): Runs `pdflatex -> bibtex -> pdflatex x2`
     (auto-handling Windows MiKTeX headless flags), blocking undefined `[?]` refs/citations and severe
     `Overfull \\hbox` margin overflows.
   - Gate 6 (Exact Main-Body Page Budget & `pdftoppm` Visual Page Rendering): Reads `\\newlabel{rf:body_end}`
     from `.aux` to enforce venue main-body page limits (excluding References & Appendix) and optionally
     rasterizes PDF pages to PNG via `pdftoppm` for multimodal visual inspection.

Zero third-party dependencies required (Python 3.10+ standard library; optional `pymupdf` enhances compressed PDF text extraction).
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
import zlib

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
        re.compile(
            r"\b(?:ledger\.jsonl|exp_manifest\.json|stage2_manifest\.json|audit_lock\.json|"
            r"eval_harness\.py|external_reviews(?:_v\d+)?\.md|paper_review_v\d+\.md|"
            r"10_revision_ledger\.md|stage2_plan\.md|duizhao\.md)\b"
        ),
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
    jobname: str = "main"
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


# ---------------- Bounded-Disk Revision Snapshots & Promotion ----------------

_PREVIEW_TEMP_EXTS: tuple[str, ...] = (
    ".pdf",
    ".aux",
    ".bbl",
    ".blg",
    ".log",
    ".out",
    ".toc",
    ".lof",
    ".lot",
    ".nav",
    ".snm",
    ".vrb",
    ".fls",
    ".fdb_latexmk",
    ".synctex.gz",
)


def snapshot_paper_baseline(
    paper_dir: Path,
    snapshots_root: Path,
    *,
    tag: str = "",
    main_tex: str = "main.tex",
    max_keep: int = 2,
) -> dict[str, Any]:
    """Save lightweight `.tex`/`.bib` sources + 1 baseline PDF (`< 3-5 MB`) with rolling `max_keep` retention."""
    if not paper_dir.is_dir():
        raise FileNotFoundError(f"Paper directory does not exist: {paper_dir}")

    snapshots_root.mkdir(parents=True, exist_ok=True)
    clean_tag = re.sub(r"[^A-Za-z0-9_.\-]+", "_", tag.strip()) if tag and tag.strip() else ""
    if not clean_tag:
        existing_rounds = [
            int(m.group(1))
            for d in snapshots_root.iterdir()
            if d.is_dir() and (m := re.fullmatch(r"round(\d+)", d.name))
        ]
        next_idx = (max(existing_rounds) + 1) if existing_rounds else 1
        clean_tag = f"round{next_idx}"

    dest_dir = snapshots_root / clean_tag
    if dest_dir.exists():
        shutil.rmtree(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)

    copied_rels: list[str] = []
    total_bytes = 0

    for tf in collect_tex_files(paper_dir):
        rel = tf.relative_to(paper_dir)
        out_p = dest_dir / rel
        out_p.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(tf, out_p)
        copied_rels.append(rel.as_posix())
        total_bytes += out_p.stat().st_size

    for extra_name in ("references.bib", "cite_keys.md", "bib_provenance.json", ".template_lock.json"):
        src_extra = paper_dir / extra_name
        if src_extra.is_file():
            out_p = dest_dir / extra_name
            shutil.copy2(src_extra, out_p)
            copied_rels.append(extra_name)
            total_bytes += out_p.stat().st_size

    stem = Path(main_tex).stem
    pdf_src = paper_dir / f"{stem}.pdf"
    pdf_sha = ""
    if pdf_src.is_file():
        pdf_out = dest_dir / pdf_src.name
        shutil.copy2(pdf_src, pdf_out)
        pdf_sha = sha256_file(pdf_out)
        copied_rels.append(pdf_src.name)
        total_bytes += pdf_out.stat().st_size

    existing_seqs = []
    for d in snapshots_root.iterdir():
        meta_f = d / "snapshot_meta.json"
        if d.is_dir() and meta_f.is_file():
            try:
                existing_seqs.append(int(json.loads(meta_f.read_text(encoding="utf-8")).get("seq", 0)))
            except Exception:
                pass
    next_seq = (max(existing_seqs) + 1) if existing_seqs else 1

    meta = {
        "tag": clean_tag,
        "seq": next_seq,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "main_pdf_sha256": pdf_sha,
        "file_count": len(copied_rels),
        "total_bytes": total_bytes,
        "files": copied_rels,
    }
    (dest_dir / "snapshot_meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    pruned_tags: list[str] = []
    if max_keep >= 1:
        snap_dirs: list[tuple[int, float, Path]] = []
        for d in snapshots_root.iterdir():
            if not d.is_dir():
                continue
            seq_val = 0
            meta_f = d / "snapshot_meta.json"
            if meta_f.is_file():
                try:
                    seq_val = int(json.loads(meta_f.read_text(encoding="utf-8")).get("seq", 0))
                except Exception:
                    seq_val = 0
            snap_dirs.append((seq_val, d.stat().st_mtime, d))
        snap_dirs.sort(key=lambda item: (item[0], item[1]))
        while len(snap_dirs) > max_keep:
            _, _, oldest_dir = snap_dirs.pop(0)
            pruned_tags.append(oldest_dir.name)
            shutil.rmtree(oldest_dir)

    return {
        "snapshot_dir": dest_dir.as_posix(),
        "tag": clean_tag,
        "file_count": len(copied_rels),
        "total_bytes": total_bytes,
        "main_pdf_sha256": pdf_sha,
        "pruned_snapshots": pruned_tags,
    }


def promote_revision_build(
    paper_dir: Path,
    *,
    from_jobname: str = "main_rev",
    to_stem: str = "main",
    snapshots_root: Path | None = None,
    prune_snapshots: bool = False,
) -> dict[str, Any]:
    """Promote `<from_jobname>.pdf` -> `<to_stem>.pdf`, remove `<from_jobname>.*` temp files, and optionally prune snapshots."""
    src_stem = from_jobname.strip()
    dst_stem = to_stem.strip()
    if not src_stem or not dst_stem or src_stem == dst_stem:
        raise ValueError(f"`from_jobname` ({src_stem!r}) and `to_stem` ({dst_stem!r}) must be distinct non-empty stems.")

    src_pdf = paper_dir / f"{src_stem}.pdf"
    if not src_pdf.is_file():
        raise FileNotFoundError(f"Preview PDF not found: {src_pdf}")

    dst_pdf = paper_dir / f"{dst_stem}.pdf"
    try:
        shutil.copy2(src_pdf, dst_pdf)
    except OSError as exc:
        raise RuntimeError(
            f"Cannot overwrite `{dst_pdf.name}` (likely locked open in a desktop PDF viewer). "
            f"Close the PDF viewer and re-run `promote` (`{src_pdf.name}` has been preserved)."
        ) from exc

    src_bbl = paper_dir / f"{src_stem}.bbl"
    if src_bbl.is_file():
        try:
            shutil.copy2(src_bbl, paper_dir / f"{dst_stem}.bbl")
        except OSError:
            pass

    removed_temp: list[str] = []
    for ext in _PREVIEW_TEMP_EXTS:
        cand = paper_dir / f"{src_stem}{ext}"
        if cand.is_file():
            try:
                cand.unlink()
                removed_temp.append(cand.name)
            except OSError:
                pass

    snapshots_pruned = False
    if prune_snapshots and snapshots_root is not None and snapshots_root.is_dir():
        shutil.rmtree(snapshots_root)
        snapshots_pruned = True

    return {
        "promoted_pdf": dst_pdf.as_posix(),
        "promoted_sha256": sha256_file(dst_pdf),
        "cleaned_temp_files": removed_temp,
        "snapshots_pruned": snapshots_pruned,
    }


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
        raw_text = tf.read_text(encoding="utf-8", errors="replace")
        raw_lines = raw_text.splitlines()
        for lno, raw_line in enumerate(raw_lines, 1):
            if not raw_line.lstrip().startswith("%"):
                if re.search(r"(?<!\\)\(\s+[+-]?(?:\d|\\|\$).*%[ \t]*@evidence:", raw_line):
                    warnings.append(
                        f"Whitespace right after `(` on `@evidence` line in `{rel_tf}:L{lno}` renders a stray space `( ...`; remove space after `(`."
                    )
                elif re.search(r"(?<!\\)\(\s*$", raw_line) and lno < len(raw_lines) and "@evidence:" in raw_lines[lno]:
                    warnings.append(
                        f"Unescaped newline after `(` before `@evidence` line at `{rel_tf}:L{lno}` renders a stray space `( ...`; end line with `(%`."
                    )
        stripped = strip_tex_comments(raw_text)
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


def check_tex_graphics(tex_files: list[Path], paper_dir: Path) -> tuple[int, list[Path], list[str], list[str]]:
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
    ordered_figs: list[Path] = []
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
                    ordered_figs.append(resolved_fig)
                    if resolved_fig.suffix.lower() in {".pdf", ".png"}:
                        errors.extend(check_figure_binary(resolved_fig))
                    if resolved_fig.suffix.lower() == ".png":
                        vec_alt = resolved_fig.with_suffix(".pdf")
                        if vec_alt.is_file():
                            warnings.append(
                                f"Raster PNG `{resolved_fig.name}` linked at `{rel_tf}:L{lno}` while vector `{vec_alt.name}` exists (prefer vector PDF)."
                            )

    return checked, ordered_figs, errors, warnings


# ---------------- Gate 2B: 4-Way Cross-Artifact Numeric & Scope Consistency ----------------

_SKIP_PROSE_ENVS = {
    "equation",
    "equation*",
    "align",
    "align*",
    "gather",
    "gather*",
    "multline",
    "multline*",
    "algorithm",
    "algorithmic",
    "tikzpicture",
    "lstlisting",
    "verbatim",
    "tabular",
    "tabular*",
    "tabularx",
}
_EMPIRICAL_UNIT_FLOAT_RE = re.compile(
    r"(?<![A-Za-z0-9_.\^=<>])([+-]?\d+\.\d+)\s*(\\%|%|pp\b|ms\b|GiB\b|MiB\b|\\times\b|×)"
)
_ROUND_CAP_VALUES = {0.0, 24.0, 48.0, 50.0, 80.0, 95.0, 99.0, 100.0}
_FOOTNOTE_CELL_RE = re.compile(r"(?:\\dagger|†|\\ddagger|‡|\\tnote|\\textsuperscript|\^\*|\$\^\*\s*\$)")
_MULTI_ORDER_RE = re.compile(r"(?:^|[._\-])(o456|orders456|o123|orders123|3order|multi_order|all_orders)(?:[._\-]|$)")
_SINGLE_ORDER_RE = re.compile(r"(?:^|[._\-])(o[1-9]_only|order[1-9](?:_only)?|single_order)(?:[._\-]|$)")
_BENCH_TOKEN_RE = re.compile(r"(?:^|[._\-/])(stdcl|std_cl|long15|15task|task15|trace)(?:[._\-/]|$)")


def _extract_pdf_visible_text(pdf_path: Path) -> str:
    """Extract visible text from a vector PDF figure (`pymupdf` primary, stdlib `zlib` stream fallback)."""
    try:
        import pymupdf  # type: ignore[import-not-found]

        with pymupdf.open(pdf_path) as doc:
            extracted = "\n".join(page.get_text("text") for page in doc)
            if extracted.strip():
                return extracted
    except Exception:
        pass

    raw = pdf_path.read_bytes()
    chunks: list[str] = []
    for m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", raw, re.S):
        stream_bytes = m.group(1)
        decoded = stream_bytes
        try:
            decoded = zlib.decompress(stream_bytes)
        except Exception:
            pass
        txt = decoded.decode("latin-1", errors="ignore")
        for lit in re.findall(r"\(([^()]*)\)", txt):
            chunks.append(lit)
    return " ".join(chunks)


def _norm_bench_token(tok: str) -> str:
    if tok in {"std_cl", "stdcl"}:
        return "stdcl"
    if tok in {"long15", "15task", "task15"}:
        return "long15"
    return tok


def check_cross_artifact_numeric_consistency(
    tex_files: list[Path],
    paper_dir: Path,
    included_figs: list[Path],
) -> list[str]:
    """Gate 2B: Catch untagged empirical floats, table-column scope mixes, wrong `\\cref{tab:...}`, and stale figure PDF numbers."""
    warnings: list[str] = []

    # Pre-index table labels -> decimal float strings appearing in that table block/file, and collect all manuscript decimals
    table_label_numbers: dict[str, set[str]] = {}
    all_manuscript_floats: list[float] = []

    for tf in tex_files:
        raw_text = tf.read_text(encoding="utf-8", errors="replace")
        stripped = strip_tex_comments(raw_text)
        no_commas = re.sub(r"(?<=\d),(?=\d{3}\b)", "", stripped)
        for d_str in re.findall(r"\b\d+\.\d+\b", no_commas):
            try:
                all_manuscript_floats.append(float(d_str))
            except ValueError:
                pass

        # Index `\begin{table*?}` blocks first; fall back to whole file for standalone `tables/*.tex`
        blocks = list(re.finditer(r"\\begin\{table\*?\}(.*?)\\end\{table\*?\}", no_commas, re.S))
        if blocks:
            for bm in blocks:
                btxt = bm.group(1)
                nums_in_block = set(re.findall(r"\b\d+\.\d+\b", btxt))
                for lbl in re.findall(r"\\label\{(tab:[^}]+)\}", btxt):
                    table_label_numbers.setdefault(lbl.strip(), set()).update(nums_in_block)
        for lbl in re.findall(r"\\label\{(tab:[^}]+)\}", no_commas):
            if lbl.strip() not in table_label_numbers:
                table_label_numbers[lbl.strip()] = set(re.findall(r"\b\d+\.\d+\b", no_commas))

    # Check A (Untagged empirical prose floats), Check B (Table column scope mix), Check C (`\cref{tab:...}` value target)
    untagged_hits: list[str] = []

    for tf in tex_files:
        rel_tf = tf.relative_to(paper_dir).as_posix()
        is_table_file = rel_tf.startswith("tables/")
        raw_lines = tf.read_text(encoding="utf-8", errors="replace").splitlines()

        env_stack: list[str] = []
        in_table_float = False
        col_offset = 0
        tabular_id = 0
        # (tabular_id, col_idx) -> list of (lno, has_footnote, order_scope, bench_scope)
        col_scopes: dict[tuple[int, int], list[tuple[int, bool, str, str]]] = {}

        for idx, raw_line in enumerate(raw_lines):
            lno = idx + 1
            stripped_line = strip_tex_comments(raw_line)

            for m_beg in re.finditer(r"\\begin\{([^}]+)\}", stripped_line):
                ename = m_beg.group(1).strip()
                if ename in {"table", "table*"}:
                    in_table_float = True
                if ename in {"tabular", "tabular*", "tabularx"}:
                    tabular_id += 1
                    col_offset = 0
                if ename in _SKIP_PROSE_ENVS:
                    env_stack.append(ename)

            ev_m = LATEX_EVIDENCE_RE.match(raw_line)
            in_tabular = is_table_file or any(e in {"tabular", "tabular*", "tabularx"} for e in env_stack)

            # Check B: Track `% @evidence` column scopes inside tables
            if in_tabular and ev_m:
                code_prefix = ev_m.group(1)
                ev_target = f"{ev_m.group(2).strip()}#{ev_m.group(3).strip()}".lower()
                cells_on_line = re.split(r"(?<!\\)&", code_prefix)
                cell_col = col_offset + len(cells_on_line) - 1
                target_cell = cells_on_line[-1]
                has_fn = _FOOTNOTE_CELL_RE.search(target_cell) is not None

                ord_scope = ""
                if _MULTI_ORDER_RE.search(ev_target):
                    ord_scope = "multi_order"
                elif _SINGLE_ORDER_RE.search(ev_target):
                    ord_scope = "single_order"

                bm_m = _BENCH_TOKEN_RE.search(ev_target)
                bench_scope = _norm_bench_token(bm_m.group(1)) if bm_m else ""

                col_scopes.setdefault((tabular_id, cell_col), []).append((lno, has_fn, ord_scope, bench_scope))

            if in_tabular:
                col_offset += len(re.findall(r"(?<!\\)&", stripped_line))
                if re.search(r"\\\\(?:\s*\[[^\]]*\])?", stripped_line):
                    col_offset = 0

            # Check C: Prose `% @evidence` decimal value vs `\cref{tab:...}` on current/adjacent sentence lines
            if not is_table_file and not in_table_float and not env_stack and ev_m:
                code_no_comma = re.sub(r"(?<=\d),(?=\d{3}\b)", "", ev_m.group(1))
                cleaned_prefix = re.sub(r"\\(?:cite\w*|ref|eqref|cref|Cref|label)\{[^}]*\}", " ", code_no_comma)
                ev_floats = re.findall(r"\b\d+\.\d+\b", cleaned_prefix)
                if ev_floats:
                    shown_str = ev_floats[-1]
                    win_lines = [stripped_line]
                    if idx > 0 and raw_lines[idx - 1].strip():
                        win_lines.insert(0, strip_tex_comments(raw_lines[idx - 1]))
                    if idx + 1 < len(raw_lines) and raw_lines[idx + 1].strip():
                        win_lines.append(strip_tex_comments(raw_lines[idx + 1]))
                    window_txt = " ".join(win_lines)
                    cited_tabs: list[str] = []
                    for cm in re.finditer(r"\\(?:cref|Cref|ref|autoref)\{([^}]+)\}", window_txt):
                        for tok in cm.group(1).split(","):
                            t_clean = tok.strip()
                            if t_clean.startswith("tab:") and t_clean in table_label_numbers:
                                cited_tabs.append(t_clean)
                    if cited_tabs and not any(shown_str in table_label_numbers[tl] for tl in cited_tabs):
                        matching_other = sorted(
                            tl for tl, nums in table_label_numbers.items() if shown_str in nums and tl not in cited_tabs
                        )
                        if matching_other:
                            warnings.append(
                                f"Cross-reference table mismatch at `{rel_tf}:L{lno}`: value `{shown_str}` is absent from cited "
                                f"`{', '.join(cited_tabs)}` (found in `{', '.join(matching_other)}`)."
                            )

            # Check A: Untagged empirical decimal floats with units in prose & captions
            if not is_table_file and not env_stack and not ev_m and stripped_line.strip():
                scrubbed = re.sub(r"(?<=\d),(?=\d{3}\b)", "", stripped_line)
                scrubbed = re.sub(
                    r"\\(?:cite\w*|ref|eqref|cref|Cref|label|hspace\*?|vspace\*?)\{[^}]*\}|\[[^\]]*(?:width|height|scale|trim)[^\]]*\]",
                    " ",
                    scrubbed,
                )
                for um in _EMPIRICAL_UNIT_FLOAT_RE.finditer(scrubbed):
                    val_f = abs(float(um.group(1)))
                    unit_s = um.group(2)
                    if val_f in _ROUND_CAP_VALUES and unit_s in {"GiB", "MiB", "%", r"\%"}:
                        continue
                    untagged_hits.append(f"`{um.group(1)}{unit_s}` ({rel_tf}:L{lno})")

            for m_end in re.finditer(r"\\end\{([^}]+)\}", stripped_line):
                ename = m_end.group(1).strip()
                if ename in {"table", "table*"}:
                    in_table_float = False
                if ename in env_stack:
                    env_stack.remove(ename)

        # Evaluate Check B column scope majorities for this file
        for (_, col_idx), entries in sorted(col_scopes.items()):
            if len(entries) < 3:
                continue
            for axis_idx, axis_name in ((2, "order aggregation"), (3, "benchmark")):
                counts: dict[str, int] = {}
                for item in entries:
                    tok = item[axis_idx]
                    if tok:
                        counts[tok] = counts.get(tok, 0) + 1
                if len(counts) < 2:
                    continue
                maj_tok, maj_cnt = max(counts.items(), key=lambda kv: kv[1])
                if maj_cnt < 2:
                    continue
                for row_lno, has_fn, ord_s, ben_s in entries:
                    cur_tok = ord_s if axis_idx == 2 else ben_s
                    if cur_tok and cur_tok != maj_tok and counts[cur_tok] < maj_cnt and not has_fn:
                        warnings.append(
                            f"Table column {axis_name} scope mix at `{rel_tf}:L{row_lno}` (col {col_idx + 1}): "
                            f"binds `{cur_tok}` without a footnote marker (`†`/`‡`/`*`) while {maj_cnt} sibling rows bind `{maj_tok}`."
                        )

    if untagged_hits:
        preview = ", ".join(untagged_hits[:8])
        more = f" (+{len(untagged_hits) - 8} more)" if len(untagged_hits) > 8 else ""
        warnings.append(
            f"Untagged empirical metric float(s) in prose/captions without `% @evidence:` ({len(untagged_hits)} hit(s)): "
            f"{preview}{more}. Bind derived numbers to `paper_numbers.json` to prevent memory/edit drift."
        )

    # Check D: Vector figure PDF embedded empirical number drift check
    for fig_p in included_figs:
        if fig_p.suffix.lower() != ".pdf" or not fig_p.is_file():
            continue
        fig_txt = _extract_pdf_visible_text(fig_p)
        if not fig_txt.strip():
            continue
        fig_txt_clean = re.sub(r"(?<=\d),(?=\d{3}\b)", "", fig_txt)
        cand_tokens: list[tuple[str, float]] = []
        for rm in re.finditer(r"(?<![A-Za-z0-9_.])(\d+\.\d+)\s*[–\-~]\s*(\d+\.\d+)\s*(%|pp\b|MiB\b|GiB\b|ms\b|×|x\b)", fig_txt_clean):
            cand_tokens.append((f"{rm.group(1)}{rm.group(3)}", float(rm.group(1))))
            cand_tokens.append((f"{rm.group(2)}{rm.group(3)}", float(rm.group(2))))
        for sm in re.finditer(r"(?<![A-Za-z0-9_.])(\d+\.\d+)\s*(%|pp\b|MiB\b|GiB\b|ms\b|×|x\b)", fig_txt_clean):
            cand_tokens.append((f"{sm.group(1)}{sm.group(2)}", float(sm.group(1))))

        stale_in_fig: list[str] = []
        seen_tok: set[str] = set()
        for disp_tok, fval in cand_tokens:
            if disp_tok in seen_tok:
                continue
            seen_tok.add(disp_tok)
            # Ignore round axis tick labels like 0.0%, 20.0%, 50.0%, 100.0%, 1.0x, 2.0x
            if fval == int(fval) and (int(fval) % 5 == 0 or int(fval) in {1, 2, 3, 4}):
                continue
            if not any(abs(fval - mval) <= 0.051 for mval in all_manuscript_floats):
                stale_in_fig.append(disp_tok)

        if stale_in_fig:
            rel_fig = fig_p.relative_to(paper_dir).as_posix() if fig_p.is_relative_to(paper_dir) else fig_p.name
            warnings.append(
                f"Figure `{rel_fig}` embeds empirical number(s) not found anywhere in manuscript `.tex`: "
                f"`{', '.join(stale_in_fig[:6])}` — check for stale hardcoded diagram/plot text."
            )

    return warnings


# ---------------- LaTeX Compilation, Log Parsing & Page Rendering ----------------


def _is_miktex(exe_path: str) -> bool:
    return "miktex" in exe_path.lower()


def compile_latex_four_step(
    paper_dir: Path,
    main_tex: str = "main.tex",
    timeout_sec: int = 120,
    jobname: str = "",
) -> tuple[bool, list[str]]:
    """Run `pdflatex -> bibtex -> pdflatex -> pdflatex` cleanly across TeX Live and MiKTeX."""
    pdflatex_bin = shutil.which("pdflatex")
    bibtex_bin = shutil.which("bibtex")
    if not pdflatex_bin:
        return False, ["`pdflatex` executable not found on PATH."]

    stem = jobname.strip() if jobname and jobname.strip() else Path(main_tex).stem
    pdf_cmd = [pdflatex_bin, "-interaction=nonstopmode", "-file-line-error"]
    if jobname and jobname.strip():
        pdf_cmd.append(f"-jobname={stem}")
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
    jobname: str = "",
    do_compile: bool = True,
    render_pages: bool = False,
    dpi: int = 150,
    max_body_pages_override: int | None = None,
    max_hbox_pt: float = 6.0,
) -> PaperAuditReport:
    stem = jobname.strip() if jobname and jobname.strip() else Path(main_tex).stem
    rep = PaperAuditReport(passed=True, main_tex=main_tex, jobname=stem)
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
    n_figs, included_figs, g4_errs, g4_warns = check_tex_graphics(tex_files, paper_dir)
    rep.checked_figures = n_figs
    rep.errors.extend(g4_errs)
    rep.warnings.extend(g4_warns)

    # Gate 2B: 4-way cross-artifact numeric & scope consistency check
    g2b_warns = check_cross_artifact_numeric_consistency(tex_files, paper_dir, included_figs)
    rep.warnings.extend(g2b_warns)

    # Gate 5 & 6: Compilation, `.log/.blg/.aux` diagnostics, page budget & optional PNG rendering
    pdf_path = paper_dir / f"{stem}.pdf"
    if do_compile:
        rep.compiled, comp_errs = compile_latex_four_step(paper_dir, main_tex=main_tex, jobname=stem)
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

    p_snap = sub.add_parser("snapshot", help="Save a lightweight (<5 MB) round baseline snapshot with rolling max-keep retention.")
    p_snap.add_argument("--workspace", required=True, help="Path to workspaces/<project>.")
    p_snap.add_argument("--paper-dir", default="", help="Target paper dir (default: <workspace>/paper).")
    p_snap.add_argument("--snapshots-dir", default="", help="Snapshots root dir (default: <workspace>/paper_snapshots).")
    p_snap.add_argument("--tag", default="", help="Snapshot tag (default: auto-increment `round1`, `round2`, ...).")
    p_snap.add_argument("--main-tex", default="main.tex", help="Entry TeX filename (default: main.tex).")
    p_snap.add_argument("--max-keep", type=int, default=2, help="Max rolling snapshots to retain (default: 2).")

    p_prom = sub.add_parser("promote", help="Atomically promote `main_rev.pdf` -> `main.pdf` and clean temporary preview build files.")
    p_prom.add_argument("--workspace", required=True, help="Path to workspaces/<project>.")
    p_prom.add_argument("--paper-dir", default="", help="Target paper dir (default: <workspace>/paper).")
    p_prom.add_argument("--from-jobname", default="main_rev", help="Preview jobname stem to promote (default: main_rev).")
    p_prom.add_argument("--to-stem", default="main", help="Canonical PDF/BBL stem to update (default: main).")
    p_prom.add_argument("--prune-snapshots", action="store_true", help="Also delete `<workspace>/paper_snapshots/` upon final closure.")

    p_aud = sub.add_parser("audit", help="Run deterministic 6-gate audit, LaTeX compilation, and optional page rasterization.")
    p_aud.add_argument("--paper-dir", required=True, help="Path to workspaces/<project>/paper.")
    p_aud.add_argument("--workspace", default="", help="Workspace root for resolving `% @evidence:` paths (default: parent of paper-dir).")
    p_aud.add_argument("--main-tex", default="main.tex", help="Entry TeX filename inside paper-dir (default: main.tex).")
    p_aud.add_argument(
        "--jobname",
        default="",
        help="Optional pdflatex/bibtex jobname (e.g. `main_rev` to compile `main_rev.pdf` while `main.pdf` stays locked/untouched).",
    )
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

    if args.subcmd == "snapshot":
        ws = Path(args.workspace).resolve()
        pdir = Path(args.paper_dir).resolve() if args.paper_dir else (ws / "paper")
        sroot = Path(args.snapshots_dir).resolve() if args.snapshots_dir else (ws / "paper_snapshots")
        info = snapshot_paper_baseline(
            pdir,
            sroot,
            tag=args.tag,
            main_tex=args.main_tex,
            max_keep=max(1, args.max_keep),
        )
        print(json.dumps(info, indent=2, ensure_ascii=False))
        return 0

    if args.subcmd == "promote":
        ws = Path(args.workspace).resolve()
        pdir = Path(args.paper_dir).resolve() if args.paper_dir else (ws / "paper")
        sroot = ws / "paper_snapshots"
        info = promote_revision_build(
            pdir,
            from_jobname=args.from_jobname,
            to_stem=args.to_stem,
            snapshots_root=sroot,
            prune_snapshots=args.prune_snapshots,
        )
        print(json.dumps(info, indent=2, ensure_ascii=False))
        return 0

    if args.subcmd == "audit":
        pdir = Path(args.paper_dir).resolve()
        ws = Path(args.workspace).resolve() if args.workspace else pdir.parent.resolve()
        rep = run_paper_audit(
            pdir,
            workspace_dir=ws,
            main_tex=args.main_tex,
            jobname=args.jobname,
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
