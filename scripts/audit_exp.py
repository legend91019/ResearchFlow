#!/usr/bin/env python3
"""Deterministic post-execution coverage, provenance, integrity, and plotting audit CLI.

Audits an experiment directory before accepting `07_exp_results.md`:
1. Coverage Audit    : Cross-checks `exp_manifest.json` planned runs against `ledger.jsonl`
                       (flags missing/pending/failed/invalidated runs so nothing is silently dropped).
2. Provenance Audit  : Verifies `evaluator_sha256` immutability and checks whether valid `completed`
                       runs mix incompatible `git_commit` versions without explicit `compatible_commits`.
3. Integrity Audit   : Rejects `NaN`/`Inf` metric values and missing `metrics_file` outputs.
4. Mechanism Warning : Emits an `INVESTIGATE` warning (not a blind failure) when two distinct methods
                       or ablations on the same `(benchmark, seed)` produce identical metric vectors.
5. Plotting & Table  : AST-scans `plots/*.py` to catch hardcoded float arrays without data-file reads,
   Rendering Audit     verifies declared output figures (`.pdf`/`.png` headers & dimensions), and
                       optionally checks `@evidence[[path#key]]` tags in `07_exp_results.md`.

Zero third-party dependencies required (Python 3.10+ standard library only).
"""

from __future__ import annotations

import argparse
import ast
from dataclasses import asdict, dataclass, field
import json
import math
from pathlib import Path
import re
import struct
import subprocess
import sys
from typing import Any

try:
    from scripts.run_matrix import (
        classify_code_drift,
        collect_code_hashes,
        load_ledger_records,
        load_manifest,
        resolve_audit_lock_path,
        resolve_effective_states,
        sha256_file,
    )
except ModuleNotFoundError:
    from run_matrix import (  # type: ignore[no-redef]
        classify_code_drift,
        collect_code_hashes,
        load_ledger_records,
        load_manifest,
        resolve_audit_lock_path,
        resolve_effective_states,
        sha256_file,
    )

EVIDENCE_TAG_RE = re.compile(
    r"([+-]?\d+\.\d+)(?:[`*\s%]|(?:±|\\pm|\+-)\s*\d+\.\d+)*<!--\s*@evidence:([^#>]+)#([A-Za-z0-9_.-]+)\s*-->"
)
RESULT_PATH_LITERAL_RE = re.compile(
    r"(?:^|/|(?:\.\./)+)(results/[A-Za-z0-9_./-]+\.(?:json|jsonl|csv|tsv|npz|npy))$"
)
MD_FLOAT_CELL_RE = re.compile(r"(?<![A-Za-z0-9_])[+-]?\d+\.\d+(?![A-Za-z0-9_])")

LAYOUT_KWARG_WHITELIST = {
    "figsize",
    "xlim",
    "ylim",
    "zlim",
    "bbox_to_anchor",
    "rect",
    "pad",
    "wspace",
    "hspace",
    "width_ratios",
    "height_ratios",
    "dashes",
    "color",
    "c",
    "facecolor",
    "edgecolor",
    "alpha",
    "margins",
    "position",
    "xy",
    "xytext",
    "yticks",
    "xticks",
    "bins",
    "quantiles",
    "percentiles",
    "aspect",
    "gridspec_kw",
}
LAYOUT_VAR_SUBSTRINGS = (
    "color",
    "rgb",
    "rgba",
    "palette",
    "cmap",
    "figsize",
    "xlim",
    "ylim",
    "zlim",
    "tick",
    "bin",
    "margin",
    "ratio",
    "bbox",
    "offset",
    "pos",
    "alpha",
    "dash",
    "style",
    "width",
    "lw",
    "zorder",
    "pad",
    "grid",
)
LAYOUT_CALL_WHITELIST = {
    "set_xlim",
    "set_ylim",
    "set_zlim",
    "set_xticks",
    "set_yticks",
    "subplots",
    "figure",
    "GridSpec",
    "subplots_adjust",
    "linspace",
    "arange",
    "logspace",
}


@dataclass
class AuditReport:
    passed: bool
    total_planned: int = 0
    completed_count: int = 0
    failed_count: int = 0
    invalidated_count: int = 0
    pending_count: int = 0
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    commits_seen: list[str] = field(default_factory=list)
    checked_plots: int = 0
    replotted_scripts: int = 0
    checked_figures: int = 0
    checked_artifacts: int = 0
    checked_evidence_tags: int = 0
    untagged_table_rows: int = 0


def _contains_nonfinite(obj: Any) -> bool:
    if isinstance(obj, float):
        return math.isnan(obj) or math.isinf(obj)
    if isinstance(obj, dict):
        return any(_contains_nonfinite(v) for v in obj.values())
    if isinstance(obj, list):
        return any(_contains_nonfinite(v) for v in obj)
    return False


def _numeric_signature(metrics: dict[str, Any]) -> tuple[tuple[str, float], ...]:
    pairs: list[tuple[str, float]] = []
    for k, v in sorted(metrics.items()):
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            pairs.append((k, round(float(v), 6)))
    return tuple(pairs)


def _is_signed_float_literal(node: ast.AST) -> bool:
    if isinstance(node, ast.Constant) and isinstance(node.value, float):
        return True
    if (
        isinstance(node, ast.UnaryOp)
        and isinstance(node.op, (ast.USub, ast.UAdd))
        and isinstance(node.operand, ast.Constant)
        and isinstance(node.operand.value, float)
    ):
        return True
    return False


def _mark_subtree(root_node: ast.AST, bucket: set[int]) -> None:
    for sub in ast.walk(root_node):
        bucket.add(id(sub))


def _target_is_layout_var(targets: list[ast.AST]) -> bool:
    names: list[str] = []
    for t in targets:
        for sub in ast.walk(t):
            if isinstance(sub, ast.Name):
                names.append(sub.id.lower())
    return bool(names) and all(any(tok in nm for tok in LAYOUT_VAR_SUBSTRINGS) for nm in names)


def extract_plot_result_paths(py_path: Path) -> set[str]:
    """Extract literal `results/...` data file paths referenced inside a plot script."""
    src = py_path.read_text(encoding="utf-8", errors="replace")
    try:
        tree = ast.parse(src, filename=str(py_path))
    except SyntaxError:
        return set()
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            norm = node.value.strip().replace("\\", "/")
            m = RESULT_PATH_LITERAL_RE.search(norm)
            if m:
                found.add(m.group(1))
    return found


def scan_plot_script_ast(py_path: Path) -> list[str]:
    """Enforce zero hardcoded empirical float arrays/dicts in plot scripts, even when file I/O is present."""
    src = py_path.read_text(encoding="utf-8", errors="replace")
    try:
        tree = ast.parse(src, filename=str(py_path))
    except SyntaxError as exc:
        return [f"SyntaxError in plot script {py_path.name}: {exc}"]

    data_load_names = {
        "load",
        "loads",
        "read_text",
        "read_bytes",
        "open",
        "read_csv",
        "read_json",
        "read_parquet",
        "loadtxt",
        "genfromtxt",
        "fromfile",
    }
    has_data_read = False
    whitelisted_ids: set[int] = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and _target_is_layout_var(node.targets):
            _mark_subtree(node.value, whitelisted_ids)
        elif isinstance(node, ast.AnnAssign) and node.value is not None and _target_is_layout_var([node.target]):
            _mark_subtree(node.value, whitelisted_ids)
        elif isinstance(node, ast.keyword) and node.arg in LAYOUT_KWARG_WHITELIST:
            _mark_subtree(node.value, whitelisted_ids)
        elif isinstance(node, ast.Call):
            fn_name = ""
            if isinstance(node.func, ast.Name):
                fn_name = node.func.id
            elif isinstance(node.func, ast.Attribute):
                fn_name = node.func.attr
            if fn_name in data_load_names:
                has_data_read = True
            if fn_name in LAYOUT_CALL_WHITELIST:
                for arg in node.args:
                    _mark_subtree(arg, whitelisted_ids)
                for kw in node.keywords:
                    _mark_subtree(kw.value, whitelisted_ids)

    seq_float_literals = 0
    dict_float_literals = 0
    for node in ast.walk(tree):
        if id(node) in whitelisted_ids:
            continue
        if isinstance(node, (ast.List, ast.Tuple)):
            floats_in_seq = [elt for elt in node.elts if _is_signed_float_literal(elt)]
            if len(floats_in_seq) >= 3:
                seq_float_literals += len(floats_in_seq)
        elif isinstance(node, ast.Dict):
            str_float_pairs = [
                k
                for k, v in zip(node.keys, node.values)
                if isinstance(k, ast.Constant)
                and isinstance(k.value, str)
                and v is not None
                and _is_signed_float_literal(v)
            ]
            if len(str_float_pairs) >= 3:
                dict_float_literals += len(str_float_pairs)

    issues: list[str] = []
    if not has_data_read:
        issues.append(f"Plot script `{py_path.name}` does not read any external JSON/CSV/NPZ data file.")
    if seq_float_literals >= 3:
        issues.append(
            f"Plot script `{py_path.name}` contains {seq_float_literals} hardcoded float literals in data sequences "
            "(all plotted series must be loaded dynamically from `results/`, even if `open`/`load` is called elsewhere)."
        )
    if dict_float_literals >= 3:
        issues.append(
            f"Plot script `{py_path.name}` contains {dict_float_literals} hardcoded float values in a dictionary literal "
            "(load all baseline/ablation metrics from `results/`)."
        )
    return issues


def check_figure_binary(fig_path: Path) -> list[str]:
    if not fig_path.is_file():
        return [f"Missing figure file: {fig_path}"]
    size = fig_path.stat().st_size
    if size < 256:
        return [f"Figure file {fig_path.name} is suspiciously tiny ({size} bytes)."]

    head = fig_path.read_bytes()[:32]
    suffix = fig_path.suffix.lower()
    if suffix == ".pdf" and not head.startswith(b"%PDF-"):
        return [f"Figure file {fig_path.name} does not have a valid %PDF- header."]
    if suffix == ".png":
        if not head.startswith(b"\x89PNG\r\n\x1a\n"):
            return [f"Figure file {fig_path.name} does not have a valid PNG header."]
        if len(head) >= 24 and head[12:16] == b"IHDR":
            width, height = struct.unpack(">II", head[16:24])
            if width < 200 or height < 120:
                return [f"PNG {fig_path.name} resolution too small ({width}x{height}px)."]
    return []


def resolve_json_keypath(data: Any, keypath: str) -> float:
    cur = data
    for part in keypath.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        elif isinstance(cur, list) and part.isdigit() and int(part) < len(cur):
            cur = cur[int(part)]
        else:
            raise KeyError(f"Key segment {part!r} not found in path {keypath!r}")
    if not isinstance(cur, (int, float)) or isinstance(cur, bool):
        raise ValueError(f"Resolved value at {keypath!r} is not numeric: {cur!r}")
    return float(cur)


def count_untagged_markdown_table_rows(text: str) -> tuple[int, list[str]]:
    """Detect Markdown table data rows containing decimal floats without any `@evidence:` provenance tag."""
    untagged_examples: list[str] = []
    count = 0
    lines = text.splitlines()
    in_table = False
    seen_sep = False

    for lineno, raw in enumerate(lines, start=1):
        s = raw.strip()
        if not s.startswith("|") or s.count("|") < 2:
            in_table = False
            seen_sep = False
            continue
        inner = s.strip("|").strip()
        if re.fullmatch(r"[\s:|=-]+", inner) and "-" in inner:
            in_table = True
            seen_sep = True
            continue
        if not in_table or not seen_sep:
            in_table = True
            continue
        if MD_FLOAT_CELL_RE.search(s) and "@evidence:" not in s:
            count += 1
            if len(untagged_examples) < 5:
                untagged_examples.append(f"L{lineno}: {s[:90]}")
    return count, untagged_examples


def verify_markdown_evidence_tags(
    md_path: Path,
    base_dir: Path,
    require_table_evidence: bool = False,
) -> tuple[int, int, list[str], list[str]]:
    text = md_path.read_text(encoding="utf-8")
    errors: list[str] = []
    warnings: list[str] = []
    checked = 0
    cache: dict[Path, Any] = {}

    for match in EVIDENCE_TAG_RE.finditer(text):
        checked += 1
        shown_val = float(match.group(1))
        rel_file = match.group(2).strip()
        keypath = match.group(3).strip()
        target = (base_dir / rel_file).resolve()
        if not target.is_file():
            alt_target = (md_path.parent / rel_file).resolve()
            if alt_target.is_file():
                target = alt_target
        if not target.is_file():
            errors.append(f"@evidence file missing: {rel_file} (referenced in {md_path.name})")
            continue
        if target not in cache:
            cache[target] = json.loads(target.read_text(encoding="utf-8"))
        try:
            raw_val = resolve_json_keypath(cache[target], keypath)
        except Exception as exc:
            errors.append(f"@evidence key resolution failed for {rel_file}#{keypath}: {exc}")
            continue

        # Support both direct match (e.g. 78.46 vs 78.458) and fraction-to-percent (0.7846 vs 78.46)
        diff_direct = abs(shown_val - raw_val)
        diff_pct = abs(shown_val - raw_val * 100.0)
        if min(diff_direct, diff_pct) > 0.06:
            errors.append(
                f"@evidence numeric mismatch for {rel_file}#{keypath}: report shows {shown_val}, raw value is {raw_val}"
            )

    untagged_cnt, examples = count_untagged_markdown_table_rows(text)
    if untagged_cnt > 0:
        msg = (
            f"`{md_path.name}` has {untagged_cnt} quantitative table row(s) with decimal numbers lacking "
            f"`<!-- @evidence:path#key -->` provenance tags (e.g. {', '.join(examples[:3])})."
        )
        if require_table_evidence:
            errors.append(msg)
        else:
            warnings.append(f"UNTAGGED_TABLE_NUMBERS: {msg}")
    elif require_table_evidence and checked == 0:
        errors.append(f"`{md_path.name}` contains zero `@evidence:` provenance tags (`--require-table-evidence` is enabled).")

    return checked, untagged_cnt, errors, warnings


def run_audit(
    manifest_path: Path,
    ledger_path: Path,
    base_dir: Path,
    plots_dir: Path | None = None,
    figures_dir: Path | None = None,
    results_md: Path | None = None,
    replot: bool = False,
    strict_provenance: bool = False,
    require_table_evidence: bool = False,
) -> AuditReport:
    report = AuditReport(passed=True)
    base_dir = base_dir.resolve()
    manifest = load_manifest(manifest_path)
    records = load_ledger_records(ledger_path)
    states = resolve_effective_states(records)
    report.total_planned = len(manifest["runs"])

    # 1. Evaluator SHA-256 provenance lock
    eval_rel = str(manifest.get("evaluator_path", "")).strip()
    expected_eval_sha = str(manifest.get("evaluator_sha256", "")).strip()
    if eval_rel:
        eval_file = (base_dir / eval_rel).resolve()
        if not eval_file.is_file():
            report.errors.append(f"Evaluator script missing: {eval_rel}")
        elif expected_eval_sha:
            actual_sha = sha256_file(eval_file)
            if actual_sha.lower() != expected_eval_sha.lower():
                report.errors.append(
                    f"Evaluator SHA-256 tampered ({eval_rel}): expected {expected_eval_sha}, got {actual_sha}"
                )

    # 1b. Stateful `audit_lock.json` verification (if present or declared in manifest)
    lock_path = resolve_audit_lock_path(manifest, base_dir)
    if lock_path.is_file():
        try:
            lock_data = json.loads(lock_path.read_text(encoding="utf-8"))
            if str(lock_data.get("audit_status", "")).lower() != "passed":
                report.errors.append(f"Audit lock `{lock_path.name}` status is not passed: {lock_data.get('audit_status')!r}")
            expected_rt = lock_data.get("runtime_files")
            if isinstance(expected_rt, dict):
                actual_rt, _ = collect_code_hashes(base_dir)
                drift = classify_code_drift(
                    {str(k): str(v) for k, v in expected_rt.items()},
                    actual_rt,
                    eval_rel=eval_rel,
                )
                if drift["changed"]:
                    report.errors.append(
                        f"Runtime code drifted after `{lock_path.name}` [{drift['blast_radius']}]: {drift['changed']}. {drift['remediation']}"
                    )
        except Exception as exc:
            report.errors.append(f"Failed to parse/verify `{lock_path.name}`: {exc}")
    elif str(manifest.get("audit_lock_path", "")).strip():
        report.errors.append(f"Declared `audit_lock_path` missing: {lock_path}")

    # 2. Coverage, version compatibility, artifact provenance registry, and metric integrity
    commits_used: set[str] = set()
    sig_buckets: dict[tuple[str, str], list[str]] = {}
    provenanced_rel_paths: set[str] = set()
    has_ledger_artifact_hashes = False

    for da in manifest.get("derived_artifacts") or []:
        da_s = str(da).strip()
        if da_s:
            try:
                provenanced_rel_paths.add((base_dir / da_s).resolve().relative_to(base_dir).as_posix())
            except ValueError:
                provenanced_rel_paths.add(da_s.replace("\\", "/"))

    for item in manifest["runs"]:
        cid = str(item["condition_id"]).strip()
        st = states.get(cid)
        if not st:
            report.pending_count += 1
            report.errors.append(f"Missing/unexecuted planned condition: {cid}")
            continue

        status = str(st.get("status", ""))
        if status == "completed":
            report.completed_count += 1
            c_sha = str(st.get("git_commit", "")).strip()
            if c_sha and c_sha != "unversioned":
                commits_used.add(c_sha)

            m_rel = str(st.get("metrics_file") or item.get("metrics_file") or "").strip()
            if m_rel:
                try:
                    provenanced_rel_paths.add((base_dir / m_rel).resolve().relative_to(base_dir).as_posix())
                except ValueError:
                    provenanced_rel_paths.add(m_rel.replace("\\", "/"))

            art_hashes = st.get("artifact_hashes")
            if isinstance(art_hashes, dict) and art_hashes:
                has_ledger_artifact_hashes = True
                for rel_p, exp_digest in art_hashes.items():
                    rel_s = str(rel_p).strip().replace("\\", "/")
                    provenanced_rel_paths.add(rel_s)
                    art_fp = (base_dir / rel_s).resolve()
                    report.checked_artifacts += 1
                    if not art_fp.is_file():
                        report.errors.append(f"Provenanced result artifact missing for `{cid}`: {rel_s}")
                    elif exp_digest and sha256_file(art_fp).lower() != str(exp_digest).lower():
                        report.errors.append(
                            f"Result artifact `{rel_s}` tampered on disk after `{cid}` completed (SHA-256 mismatch vs ledger)."
                        )

            metrics = st.get("metrics")
            if isinstance(metrics, dict):
                if _contains_nonfinite(metrics):
                    report.errors.append(f"Non-finite (NaN/Inf) metric detected in completed run: {cid}")
                sig = _numeric_signature(metrics)
                if sig:
                    bench_seed = f"{item.get('benchmark', '')}::seed={item.get('seed', '')}"
                    sig_buckets.setdefault((bench_seed, str(sig)), []).append(cid)
            elif item.get("metrics_file"):
                report.errors.append(f"Completed run {cid} has empty/unparsed metrics payload.")
        elif status == "failed":
            report.failed_count += 1
            report.errors.append(f"Planned condition failed and remains unresolved: {cid}")
        elif status == "invalidated":
            report.invalidated_count += 1
            report.errors.append(f"Planned condition was invalidated and has not been re-run: {cid}")
        else:
            report.pending_count += 1
            report.errors.append(f"Planned condition in non-terminal state ({status}): {cid}")

    report.commits_seen = sorted(commits_used)
    compatible = {str(x).strip() for x in (manifest.get("compatible_commits") or []) if str(x).strip()}
    if len(commits_used) > 1 and not commits_used.issubset(compatible):
        report.errors.append(
            f"Completed runs mix multiple git commits {sorted(commits_used)} not listed in manifest `compatible_commits`."
        )

    # 3. Identical-metric investigation warning (never blind error—identical ablations can be real findings)
    for (bench_seed, _), cids in sorted(sig_buckets.items()):
        if len(cids) >= 2:
            report.warnings.append(
                f"INVESTIGATE_IDENTICAL_METRICS on ({bench_seed}): conditions {cids} produced identical numeric metrics. "
                "Verify whether an ablation flag is unwired or the mechanism genuinely had zero effect."
            )

    # 4. Plot scripts AST anti-hardcoding check, artifact provenance check, and optional `--replot` execution
    enforce_prov = strict_provenance or has_ledger_artifact_hashes
    if plots_dir and plots_dir.is_dir():
        plot_files = sorted(plots_dir.glob("*.py"))
        for py_file in plot_files:
            report.checked_plots += 1
            ast_errs = scan_plot_script_ast(py_file)
            for err in ast_errs:
                report.errors.append(err)

            for ref_rel in sorted(extract_plot_result_paths(py_file)):
                cand_a = (base_dir / ref_rel).resolve()
                cand_b = (plots_dir / ref_rel).resolve()
                resolved_ref = cand_a if cand_a.is_file() else (cand_b if cand_b.is_file() else cand_a)
                try:
                    norm_rel = resolved_ref.relative_to(base_dir).as_posix()
                except ValueError:
                    norm_rel = ref_rel
                if not resolved_ref.is_file():
                    if enforce_prov:
                        report.errors.append(f"Plot script `{py_file.name}` reads missing result file `{norm_rel}`.")
                    continue
                if norm_rel not in provenanced_rel_paths and norm_rel != "results/ledger.jsonl":
                    msg = (
                        f"Plot script `{py_file.name}` reads `{norm_rel}` which is not registered in `ledger.jsonl` "
                        "completed run artifacts or `manifest.derived_artifacts`."
                    )
                    if enforce_prov:
                        report.errors.append(msg)
                    else:
                        report.warnings.append(f"UNPROVENANCED_PLOT_INPUT: {msg}")

            if replot and not ast_errs:
                proc = subprocess.run(
                    [sys.executable, str(py_file)],
                    cwd=str(base_dir),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    timeout=120,
                    check=False,
                )
                report.replotted_scripts += 1
                if proc.returncode != 0:
                    err_tail = (proc.stderr or proc.stdout or "").strip()[-400:]
                    report.errors.append(
                        f"Plot script `{py_file.name}` failed during `--replot` (exit {proc.returncode}): {err_tail}"
                    )

    # 5. Expected figure binary header & dimension check
    expected_figs = manifest.get("expected_figures") or []
    for fig_rel in expected_figs:
        fig_path = (base_dir / str(fig_rel)).resolve()
        report.checked_figures += 1
        report.errors.extend(check_figure_binary(fig_path))
    if figures_dir and figures_dir.is_dir() and not expected_figs:
        for fig_path in sorted(list(figures_dir.glob("*.pdf")) + list(figures_dir.glob("*.png"))):
            report.checked_figures += 1
            report.errors.extend(check_figure_binary(fig_path))

    # 6. Markdown `@evidence` numeric grounding & quantitative table coverage check
    if results_md and results_md.is_file():
        cnt, untagged_cnt, ev_errs, ev_warns = verify_markdown_evidence_tags(
            results_md,
            base_dir,
            require_table_evidence=require_table_evidence,
        )
        report.checked_evidence_tags = cnt
        report.untagged_table_rows = untagged_cnt
        report.errors.extend(ev_errs)
        report.warnings.extend(ev_warns)

    report.passed = len(report.errors) == 0
    return report


def format_markdown_report(rep: AuditReport) -> str:
    verdict = "PASS" if rep.passed else "FAIL"
    lines = [
        f"# Experiment Audit Report — `{verdict}`",
        "",
        f"- **Planned Conditions**: `{rep.total_planned}`",
        f"- **Completed (Valid)**: `{rep.completed_count}` | **Failed**: `{rep.failed_count}` | **Invalidated**: `{rep.invalidated_count}` | **Pending**: `{rep.pending_count}`",
        f"- **Git Commits in Valid Runs**: `{', '.join(rep.commits_seen) if rep.commits_seen else 'unversioned'}`",
        f"- **Checked Plot Scripts**: `{rep.checked_plots}` | **Checked Figures**: `{rep.checked_figures}` | **Checked `@evidence` Tags**: `{rep.checked_evidence_tags}`",
        "",
    ]
    if rep.errors:
        lines.append("## Blocking Errors")
        for e in rep.errors:
            lines.append(f"- [ERROR] {e}")
        lines.append("")
    if rep.warnings:
        lines.append("## Investigation Warnings")
        for w in rep.warnings:
            lines.append(f"- [WARN] {w}")
        lines.append("")
    if not rep.errors and not rep.warnings:
        lines.append("All coverage, provenance, integrity, and rendering checks passed cleanly.")
    return "\n".join(lines) + "\n"


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="ResearchFlow deterministic post-experiment auditor.")
    p.add_argument("--manifest", required=True, help="Path to `exp_manifest.json`.")
    p.add_argument("--ledger", default="results/ledger.jsonl", help="Path to `ledger.jsonl`.")
    p.add_argument("--workdir", default="", help="Experiment root directory (defaults to manifest parent).")
    p.add_argument("--plots-dir", default="plots", help="Directory containing `plot_*.py` scripts.")
    p.add_argument("--figures-dir", default="figures", help="Directory containing rendered `.pdf`/`.png` figures.")
    p.add_argument("--results-md", default="", help="Optional path to `07_exp_results.md` for `@evidence` verification.")
    p.add_argument("--replot", action="store_true", help="Re-execute all `plots/*.py` scripts cleanly before verifying figures.")
    p.add_argument(
        "--strict-provenance",
        action="store_true",
        help="Fail if any `plots/*.py` reads a `results/` file not tracked by `ledger.jsonl` or `derived_artifacts`.",
    )
    p.add_argument(
        "--require-table-evidence",
        action="store_true",
        help="Fail if quantitative table rows in `--results-md` omit `<!-- @evidence:path#key -->` tags.",
    )
    p.add_argument("--out", default="", help="Optional path to write Markdown audit report.")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    manifest_path = Path(args.manifest).resolve()
    base_dir = Path(args.workdir).resolve() if args.workdir else manifest_path.parent
    ledger_path = (base_dir / args.ledger).resolve() if not Path(args.ledger).is_absolute() else Path(args.ledger).resolve()
    plots_dir = (base_dir / args.plots_dir).resolve() if args.plots_dir else None
    figures_dir = (base_dir / args.figures_dir).resolve() if args.figures_dir else None
    results_md = (base_dir / args.results_md).resolve() if args.results_md else None

    rep = run_audit(
        manifest_path,
        ledger_path,
        base_dir,
        plots_dir,
        figures_dir,
        results_md,
        replot=bool(args.replot),
        strict_provenance=bool(args.strict_provenance),
        require_table_evidence=bool(args.require_table_evidence),
    )
    if args.out:
        out_p = Path(args.out).resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(format_markdown_report(rep), encoding="utf-8")

    print(json.dumps(asdict(rep), indent=2, ensure_ascii=False))
    return 0 if rep.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
