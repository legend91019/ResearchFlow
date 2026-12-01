#!/usr/bin/env python3
"""Domain-agnostic multi-GPU experiment queue runner & append-only ledger manager.

Philosophy:
- Generic tools enforce the execution & provenance protocol; project scripts define domain logic.
- Each planned experiment unit in `exp_manifest.json` is an opaque shell command + `condition_id`
  + expected `metrics_file` path. Works identically for LLM continual learning, 3DGS, reasoning,
  multimodal VLM, or API-based agent benchmarks.

Key capabilities:
1. `run`        : Schedules pending/failed/invalidated `condition_id`s across 1..N GPUs in parallel
                  (`--gpus 0,1,2,3` or `--workers N` for CPU/API runs), skipping conditions that
                  already have a valid `completed` entry in the append-only `ledger.jsonl`.
                  Supports breadth-first first-seed `--canary` waves, `--tier`/`--wave` filtering,
                  and SHA-256 output artifact provenance recording (`artifact_hashes`).
2. `lock`       : Signs `audit_lock.json` binding runtime `.py` SHA-256 hashes after Gate 3 blind audit.
3. `estimate`   : Deterministically multiplies Gate 2 empirical step/holdout timings across manifest
                  counts, flags `>120m` coarse monolithic conditions, and blocks `>25%` budget overruns.
4. `invalidate` : Appends `invalidated` tombstone records to `ledger.jsonl` (never deleting history!)
                  when a shared/common code bug is fixed, ensuring pre-bugfix and post-bugfix runs
                  are never mixed in final tables.
5. `summary`    : Prints live completion/failure/invalidation counts from `manifest` + `ledger`.

Zero third-party dependencies (Python 3.10+ standard library only).
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import queue
import re
import shlex
import subprocess
import sys
import threading
import time
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def current_git_commit(cwd: Path) -> str:
    try:
        res = subprocess.run(
            ["git", "rev-parse", "--short=12", "HEAD"],
            cwd=str(cwd),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=5,
            check=False,
        )
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip()
    except Exception:
        pass
    return "unversioned"


def load_manifest(manifest_path: Path) -> dict[str, Any]:
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    runs = data.get("runs")
    if not isinstance(runs, list) or not runs:
        raise ValueError(f"Manifest {manifest_path} must contain a non-empty 'runs' list.")
    seen: set[str] = set()
    for item in runs:
        cid = str(item.get("condition_id", "")).strip()
        raw_cmd = item.get("command", "")
        cmd_ok = (len(raw_cmd) > 0) if isinstance(raw_cmd, list) else bool(str(raw_cmd).strip())
        if not cid or not cmd_ok:
            raise ValueError(f"Every run in {manifest_path} requires non-empty 'condition_id' and 'command'.")
        if cid in seen:
            raise ValueError(f"Duplicate condition_id in manifest: {cid!r}")
        seen.add(cid)
    return data


AUDIT_IGNORED_DIRS = {
    "__pycache__",
    ".git",
    ".venv",
    "venv",
    ".cache",
    "results",
    "logs",
    "checkpoints",
    "data",
    "datasets",
    ".pytest_cache",
}
AUDIT_AUX_TOP_DIRS = {"plots", "tests"}
AUDIT_IGNORED_FILES = {"run_matrix.py", "audit_exp.py", "exp_dashboard.py", "remote_gpu.py"}


def collect_code_hashes(base_dir: Path) -> tuple[dict[str, str], dict[str, str]]:
    """Return `(runtime_py_hashes, aux_py_hashes)` keyed by relative POSIX path under `base_dir`."""
    runtime_hashes: dict[str, str] = {}
    aux_hashes: dict[str, str] = {}
    if not base_dir.is_dir():
        return runtime_hashes, aux_hashes

    for root, dirs, files in os.walk(base_dir):
        dirs[:] = sorted(
            d for d in dirs if d not in AUDIT_IGNORED_DIRS and not d.startswith(".rf_") and not d.startswith(".code_snapshot")
        )
        root_p = Path(root)
        for fname in sorted(files):
            if not fname.endswith(".py") or fname in AUDIT_IGNORED_FILES:
                continue
            fpath = root_p / fname
            rel_posix = fpath.relative_to(base_dir).as_posix()
            top_part = rel_posix.split("/", 1)[0]
            digest = sha256_file(fpath)
            if top_part in AUDIT_AUX_TOP_DIRS:
                aux_hashes[rel_posix] = digest
            else:
                runtime_hashes[rel_posix] = digest
    return runtime_hashes, aux_hashes


def classify_code_drift(
    expected_runtime: dict[str, str],
    actual_runtime: dict[str, str],
    eval_rel: str = "",
) -> dict[str, Any]:
    """Compare locked vs. current runtime `.py` SHA-256 map and classify blast radius."""
    added = sorted(k for k in actual_runtime if k not in expected_runtime)
    removed = sorted(k for k in expected_runtime if k not in actual_runtime)
    modified = sorted(k for k in expected_runtime if k in actual_runtime and expected_runtime[k] != actual_runtime[k])
    changed = sorted(set(added) | set(removed) | set(modified))

    norm_eval = Path(eval_rel).as_posix() if eval_rel else ""
    if not changed:
        blast = "NONE"
        remediation = "No runtime code drift."
        methods: list[str] = []
    elif norm_eval and norm_eval in changed:
        blast = "EVALUATOR"
        methods = []
        remediation = (
            "Evaluator changed: refresh `evaluator_sha256` in `exp_manifest.json`, `invalidate` all prior ledger runs, "
            "re-run `test_claims.py` + `plots/` dry-run + blind audit check, then re-sign via `run_matrix.py lock`."
        )
    elif all(p.startswith("methods/") for p in changed):
        blast = "ISOLATED_METHODS"
        methods = sorted({Path(p).stem for p in changed})
        remediation = (
            f"Isolated method module(s) {methods} changed: re-run unit tests + 2-step real-data smoke + targeted audit "
            f"for {methods}, `invalidate` only matching ledger runs if any exist, then re-sign via `run_matrix.py lock`."
        )
    else:
        blast = "SHARED_CORE"
        methods = []
        remediation = (
            "Shared runtime code changed: `invalidate` affected ledger runs, re-run `test_claims.py` + 2-step smoke "
            "+ incremental blind audit on shared changes, then re-sign via `run_matrix.py lock`."
        )

    return {
        "changed": changed,
        "added": added,
        "removed": removed,
        "modified": modified,
        "blast_radius": blast,
        "affected_methods": methods,
        "remediation": remediation,
    }


def resolve_audit_lock_path(manifest: dict[str, Any], base_dir: Path, lock_override: str = "") -> Path:
    raw = lock_override or str(manifest.get("audit_lock_path", "")).strip() or "audit_lock.json"
    p = Path(raw)
    return p.resolve() if p.is_absolute() else (base_dir / p).resolve()


def verify_audit_lock(
    manifest: dict[str, Any],
    base_dir: Path,
    require_lock: bool = False,
    lock_override: str = "",
) -> tuple[Path | None, dict[str, str]]:
    """Verify `audit_lock.json` against current runtime `.py` files and return `(lock_path, runtime_hashes)`."""
    lock_path = resolve_audit_lock_path(manifest, base_dir, lock_override=lock_override)
    actual_runtime, _ = collect_code_hashes(base_dir)
    explicit_in_manifest = bool(str(manifest.get("audit_lock_path", "")).strip())

    if not lock_path.is_file():
        if require_lock or explicit_in_manifest:
            raise RuntimeError(
                f"Audit lock required before execution, but `{lock_path}` was not found. "
                "Complete Stage 7A Gate 3 blind audit and run `python scripts/run_matrix.py lock --manifest ...`."
            )
        return None, actual_runtime

    lock_data = json.loads(lock_path.read_text(encoding="utf-8"))
    if str(lock_data.get("audit_status", "")).lower() != "passed":
        raise RuntimeError(f"Audit lock `{lock_path}` has non-passing status: {lock_data.get('audit_status')!r}")

    expected_runtime = lock_data.get("runtime_files")
    if not isinstance(expected_runtime, dict):
        raise ValueError(f"Audit lock `{lock_path}` is missing a valid `runtime_files` hash map.")

    drift = classify_code_drift(
        expected_runtime={str(k): str(v) for k, v in expected_runtime.items()},
        actual_runtime=actual_runtime,
        eval_rel=str(manifest.get("evaluator_path", "")).strip(),
    )
    if drift["changed"]:
        raise RuntimeError(
            f"Audit lock invalidated [{drift['blast_radius']}] — runtime files modified since `{lock_path.name}` was signed: "
            f"{drift['changed']}. {drift['remediation']}"
        )
    return lock_path, actual_runtime


def load_ledger_records(ledger_path: Path) -> list[dict[str, Any]]:
    if not ledger_path.exists():
        return []
    records: list[dict[str, Any]] = []
    for lineno, raw in enumerate(ledger_path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw.strip()
        if not line:
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Corrupted JSONL in {ledger_path}:{lineno}: {exc}") from exc
    return records


def resolve_effective_states(records: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Collapse append-only ledger events into the latest terminal/active state per `condition_id`."""
    latest: dict[str, dict[str, Any]] = {}
    for rec in records:
        cid = str(rec.get("condition_id", "")).strip()
        if not cid:
            continue
        status = str(rec.get("status", ""))
        if status == "invalidated":
            prev = dict(latest.get(cid, {}))
            prev["status"] = "invalidated"
            prev["invalidated_at"] = rec.get("timestamp", "")
            prev["invalidation_reason"] = rec.get("reason", "")
            latest[cid] = prev
        else:
            latest[cid] = dict(rec)
    return latest


class LedgerWriter:
    """Thread-safe append-only JSONL ledger + atomic `progress.json` writer."""

    def __init__(self, ledger_path: Path, progress_path: Path | None, total_runs: int) -> None:
        self.ledger_path = ledger_path
        self.progress_path = progress_path
        self.total_runs = total_runs
        self._lock = threading.Lock()
        self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
        if self.progress_path:
            self.progress_path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, record: dict[str, Any]) -> None:
        line = json.dumps(record, ensure_ascii=False) + "\n"
        with self._lock:
            with self.ledger_path.open("a", encoding="utf-8") as f:
                f.write(line)
                f.flush()
                os.fsync(f.fileno())
            if self.progress_path:
                self._write_progress_unlocked()

    def _write_progress_unlocked(self) -> None:
        assert self.progress_path is not None
        recs = load_ledger_records(self.ledger_path)
        states = resolve_effective_states(recs)
        counts = {"completed": 0, "failed": 0, "running": 0, "invalidated": 0}
        wall_times: list[float] = []
        for st in states.values():
            s = str(st.get("status", ""))
            if s == "started":
                counts["running"] += 1
            elif s in counts:
                counts[s] += 1
            if s == "completed" and isinstance(st.get("wall_sec"), (int, float)):
                wall_times.append(float(st["wall_sec"]))

        remaining = max(0, self.total_runs - counts["completed"])
        avg_sec = (sum(wall_times) / len(wall_times)) if wall_times else 0.0
        snap = {
            "updated_at": utc_now_iso(),
            "total_planned": self.total_runs,
            "completed": counts["completed"],
            "running": counts["running"],
            "failed": counts["failed"],
            "invalidated": counts["invalidated"],
            "remaining": remaining,
            "mean_completed_wall_sec": round(avg_sec, 2),
        }
        tmp = self.progress_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(snap, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, self.progress_path)


def verify_evaluator_lock(manifest: dict[str, Any], base_dir: Path) -> tuple[str, str]:
    eval_rel = str(manifest.get("evaluator_path", "")).strip()
    expected_sha = str(manifest.get("evaluator_sha256", "")).strip()
    if not eval_rel:
        return "", ""
    eval_path = (base_dir / eval_rel).resolve()
    if not eval_path.is_file():
        raise FileNotFoundError(f"Evaluator script declared in manifest not found: {eval_path}")
    actual_sha = sha256_file(eval_path)
    if expected_sha and actual_sha.lower() != expected_sha.lower():
        raise RuntimeError(
            f"Evaluator SHA-256 mismatch for {eval_rel}: expected {expected_sha}, got {actual_sha}. "
            "Evaluation harness was modified after manifest lock!"
        )
    return eval_rel, actual_sha


TRANSIENT_RESULT_FILES = {
    "ledger.jsonl",
    "progress.json",
    "progress.json.tmp",
    "live_progress.json",
    "live_progress.json.tmp",
    "live_stream_progress.json",
    "audit_report.md",
}
TRACKED_DATA_SUFFIXES = {".json", ".jsonl", ".csv", ".tsv", ".npz", ".npy"}


def _snapshot_results_mtime(results_dir: Path) -> dict[str, tuple[int, int]]:
    snap: dict[str, tuple[int, int]] = {}
    if not results_dir.is_dir():
        return snap
    base_dir = results_dir.parent
    for root, dirs, files in os.walk(results_dir):
        dirs[:] = [d for d in dirs if d != "logs" and not d.startswith(".")]
        root_p = Path(root)
        for fn in files:
            if fn in TRANSIENT_RESULT_FILES or Path(fn).suffix.lower() not in TRACKED_DATA_SUFFIXES:
                continue
            fp = root_p / fn
            try:
                st = fp.stat()
                snap[fp.relative_to(base_dir).as_posix()] = (st.st_mtime_ns, st.st_size)
            except OSError:
                continue
    return snap


def collect_condition_artifacts(
    item: dict[str, Any],
    base_dir: Path,
    results_dir: Path,
    pre_snap: dict[str, tuple[int, int]] | None,
    single_worker: bool,
) -> dict[str, str]:
    """Collect SHA-256 provenance hashes for result data files produced by `item`."""
    cid = str(item.get("condition_id", "")).strip()
    candidates: set[Path] = set()

    metrics_rel = str(item.get("metrics_file", "")).strip()
    if metrics_rel:
        mp = (base_dir / metrics_rel).resolve()
        if mp.is_file():
            candidates.add(mp)

    for key in ("artifacts", "output_files"):
        raw_list = item.get(key)
        if isinstance(raw_list, list):
            for pat in raw_list:
                pat_s = str(pat).strip()
                if not pat_s:
                    continue
                if any(ch in pat_s for ch in ("*", "?", "[")):
                    for hit in base_dir.glob(pat_s):
                        if hit.is_file():
                            candidates.add(hit.resolve())
                else:
                    hp = (base_dir / pat_s).resolve()
                    if hp.is_file():
                        candidates.add(hp)

    if results_dir.is_dir():
        cid_dir = (results_dir / cid).resolve()
        if cid_dir.is_dir():
            for fp in cid_dir.rglob("*"):
                if fp.is_file() and fp.suffix.lower() in TRACKED_DATA_SUFFIXES:
                    candidates.add(fp.resolve())

    if single_worker and pre_snap is not None and results_dir.is_dir():
        post_snap = _snapshot_results_mtime(results_dir)
        for rel_posix, sig in post_snap.items():
            if pre_snap.get(rel_posix) != sig:
                fp = (base_dir / rel_posix).resolve()
                if fp.is_file():
                    candidates.add(fp)

    hashes: dict[str, str] = {}
    base_resolved = base_dir.resolve()
    for fp in sorted(candidates):
        try:
            rel = fp.relative_to(base_resolved).as_posix()
        except ValueError:
            continue
        hashes[rel] = sha256_file(fp)
    return hashes


def select_canary_condition_ids(runs: list[dict[str, Any]]) -> set[str]:
    """Select prep runs + breadth-first first-seed (`seed_0`) runs across primary benchmarks."""
    prep_tags = {"prep", "canary", "setup", "wave0"}
    non_canary_tiers = {"ablation", "aux", "scaling", "wave2", "wave3", "stress", "sensitivity"}

    selected: set[str] = set()
    primary_candidates: list[dict[str, Any]] = []

    for it in runs:
        cid = str(it.get("condition_id", "")).strip()
        tier_l = str(it.get("tier", "main")).strip().lower()
        wave_l = str(it.get("wave", "")).strip().lower()
        if bool(it.get("canary")) or tier_l in prep_tags or wave_l in prep_tags:
            selected.add(cid)
            continue
        if tier_l not in non_canary_tiers and wave_l not in non_canary_tiers:
            primary_candidates.append(it)

    if not primary_candidates:
        primary_candidates = [
            it for it in runs if str(it.get("condition_id", "")).strip() not in selected
        ]

    first_seed_by_bench: dict[str, Any] = {}
    seen_bench_method_no_seed: set[tuple[str, str]] = set()
    for it in primary_candidates:
        cid = str(it.get("condition_id", "")).strip()
        bench = str(it.get("benchmark") or "default").strip()
        method = str(it.get("method") or cid).strip()
        seed = it.get("seed")
        if seed is not None and seed != "":
            if bench not in first_seed_by_bench:
                first_seed_by_bench[bench] = seed
            if seed == first_seed_by_bench[bench]:
                selected.add(cid)
        else:
            bm = (bench, method)
            if bm not in seen_bench_method_no_seed:
                seen_bench_method_no_seed.add(bm)
                selected.add(cid)
    return selected


def estimate_manifest_runtime(
    manifest: dict[str, Any],
    timing_profile: dict[str, Any] | None = None,
    workers: int = 1,
    budget_hours: float = 0.0,
    max_condition_minutes: float = 120.0,
    overrun_tolerance: float = 0.25,
) -> dict[str, Any]:
    """Deterministically multiply Gate 2 empirical timings across manifest runs & audit condition granularity."""
    t_prof = timing_profile or {}
    bench_timings = t_prof.get("benchmarks") if isinstance(t_prof.get("benchmarks"), dict) else {}
    default_step_sec = float(t_prof.get("default_sec_per_step", 0.0) or 0.0)
    default_holdout_sec = float(t_prof.get("default_sec_per_holdout", default_step_sec) or 0.0)

    runs = manifest.get("runs") or []
    canary_ids = select_canary_condition_ids(runs)
    per_run: list[dict[str, Any]] = []
    granularity_warnings: list[str] = []
    unestimated_conditions: list[str] = []
    by_tier_min: dict[str, float] = {}

    for it in runs:
        cid = str(it.get("condition_id", "")).strip()
        tier = str(it.get("tier", "main")).strip() or "main"
        bench = str(it.get("benchmark", "")).strip()
        b_cfg = bench_timings.get(bench) if isinstance(bench_timings.get(bench), dict) else {}

        bundled_methods = int(it.get("n_methods", 1) or 1)
        seeds_field = it.get("seeds")
        bundled_seeds = len(seeds_field) if isinstance(seeds_field, list) and seeds_field else int(it.get("n_seeds", 1) or 1)
        bundle_factor = max(1, bundled_methods * bundled_seeds)

        est_min: float | None = None
        if isinstance(it.get("estimated_minutes"), (int, float)):
            est_min = float(it["estimated_minutes"])
        else:
            n_steps = float(it.get("n_steps") or it.get("n_episodes") or b_cfg.get("n_steps") or 0.0)
            step_s = float(it.get("sec_per_step") or b_cfg.get("sec_per_step") or default_step_sec or 0.0)
            avg_env_steps = float(it.get("avg_env_steps") or b_cfg.get("avg_env_steps") or 1.0)

            n_hold = float(it.get("n_holdout") or b_cfg.get("n_holdout") or 0.0)
            hold_s = float(it.get("sec_per_holdout") or b_cfg.get("sec_per_holdout") or default_holdout_sec or step_s)
            hold_act_rate = float(it.get("holdout_active_rate", b_cfg.get("holdout_active_rate", 1.0)))

            post_s = float(it.get("postproc_sec") or b_cfg.get("postproc_sec") or 0.0)
            if (n_steps > 0 and step_s > 0) or (n_hold > 0 and hold_s > 0) or post_s > 0:
                online_sec = n_steps * avg_env_steps * step_s * bundle_factor
                holdout_sec = n_hold * hold_act_rate * hold_s * bundle_factor
                est_min = (online_sec + holdout_sec + post_s) / 60.0

        if est_min is None:
            unestimated_conditions.append(cid)
            est_val = 0.0
        else:
            est_val = round(max(0.0, est_min), 2)

        by_tier_min[tier] = by_tier_min.get(tier, 0.0) + est_val
        per_run.append(
            {
                "condition_id": cid,
                "tier": tier,
                "benchmark": bench,
                "estimated_minutes": est_val if est_min is not None else None,
                "bundle_factor": bundle_factor,
                "is_canary": cid in canary_ids,
            }
        )

        if est_min is not None and est_val > max_condition_minutes:
            granularity_warnings.append(
                f"Condition `{cid}` estimated at {est_val:.1f} min (> {max_condition_minutes:.0f} min atomic cap). "
                "Split across `benchmark x seed` or `benchmark x method x seed`."
            )
        elif bundle_factor > 1 and (bundled_seeds > 1 or bundled_methods > 2):
            granularity_warnings.append(
                f"Condition `{cid}` bundles {bundled_methods} method(s) x {bundled_seeds} seed(s) ({bundle_factor}x) in a single opaque job."
            )

    eff_workers = max(1, int(workers))
    total_min = sum(r["estimated_minutes"] or 0.0 for r in per_run)
    max_single_min = max((r["estimated_minutes"] or 0.0 for r in per_run), default=0.0)
    wall_min = max(max_single_min, total_min / eff_workers)
    canary_min = sum((r["estimated_minutes"] or 0.0) for r in per_run if r["is_canary"])

    total_gpu_h = round(total_min / 60.0, 2)
    wall_h = round(wall_min / 60.0, 2)
    canary_h = round(canary_min / 60.0, 2)
    cap_h = round(budget_hours * (1.0 + overrun_tolerance), 2) if budget_hours > 0 else None
    over_budget = bool(budget_hours > 0 and wall_h > (budget_hours * (1.0 + overrun_tolerance)))

    ranked = sorted(
        [r for r in per_run if r["estimated_minutes"] is not None],
        key=lambda x: float(x["estimated_minutes"] or 0.0),
        reverse=True,
    )

    return {
        "status": "over_budget" if over_budget else "ok",
        "total_conditions": len(runs),
        "workers": eff_workers,
        "total_gpu_hours": total_gpu_h,
        "estimated_wall_hours": wall_h,
        "canary_condition_count": len(canary_ids),
        "canary_gpu_hours": canary_h,
        "budget_hours": budget_hours if budget_hours > 0 else None,
        "budget_ceiling_with_tolerance_hours": cap_h,
        "over_budget": over_budget,
        "by_tier_gpu_hours": {k: round(v / 60.0, 2) for k, v in sorted(by_tier_min.items())},
        "top_time_consumers": ranked[:5],
        "unestimated_conditions": unestimated_conditions,
        "granularity_warnings": granularity_warnings,
    }


def execute_one_condition(
    item: dict[str, Any],
    base_dir: Path,
    log_dir: Path,
    gpu_slot: str | None,
    writer: LedgerWriter,
    git_sha: str,
    eval_sha: str,
    frozen_runtime_hashes: dict[str, str] | None = None,
    single_worker: bool = False,
) -> dict[str, Any]:
    cid = str(item["condition_id"]).strip()
    if frozen_runtime_hashes is not None:
        live_runtime, _ = collect_code_hashes(base_dir)
        if live_runtime != frozen_runtime_hashes:
            drift = classify_code_drift(frozen_runtime_hashes, live_runtime)
            raise RuntimeError(
                f"Frozen-Queue violation before launching `{cid}`: runtime `.py` files mutated while queue was active: "
                f"{drift['changed']}"
            )
    raw_cmd = item["command"]
    if isinstance(raw_cmd, list):
        cmd = subprocess.list2cmdline([str(x) for x in raw_cmd]) if os.name == "nt" else shlex.join([str(x) for x in raw_cmd])
    else:
        cmd = str(raw_cmd).strip()
    metrics_rel = str(item.get("metrics_file", "")).strip()
    safe_name = re.sub(r"[^A-Za-z0-9_.-]+", "_", cid)
    log_file = log_dir / f"{safe_name}.log"
    log_dir.mkdir(parents=True, exist_ok=True)

    started_at = utc_now_iso()
    writer.append(
        {
            "condition_id": cid,
            "status": "started",
            "gpu": gpu_slot if gpu_slot is not None else "",
            "git_commit": git_sha,
            "evaluator_sha256": eval_sha,
            "command": cmd,
            "log_file": str(log_file.relative_to(base_dir).as_posix()) if log_file.is_relative_to(base_dir) else str(log_file),
            "timestamp": started_at,
        }
    )

    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"
    if os.name != "nt":
        tmp_dir = base_dir / ".cache" / "tmp"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        env.setdefault("TMPDIR", str(tmp_dir))
    env.setdefault("PYTORCH_ALLOC_CONF", "expandable_segments:True")
    if gpu_slot is not None:
        env["CUDA_VISIBLE_DEVICES"] = gpu_slot
    custom_env = item.get("env")
    if isinstance(custom_env, dict):
        for k, v in custom_env.items():
            if v is None or v == "":
                env.pop(str(k), None)
            else:
                env[str(k)] = str(v)

    results_dir = log_dir.parent
    pre_snap = _snapshot_results_mtime(results_dir) if single_worker else None

    t0 = time.monotonic()
    with log_file.open("ab") as lf:
        header = f"\n=== [ResearchFlow run_matrix] {cid} | start={started_at} | gpu={gpu_slot} | commit={git_sha} ===\n"
        lf.write(header.encode("utf-8"))
        lf.flush()
        proc = subprocess.run(
            cmd,
            shell=True,
            cwd=str(base_dir),
            env=env,
            stdout=lf,
            stderr=subprocess.STDOUT,
            check=False,
        )
    wall_sec = round(time.monotonic() - t0, 3)

    metrics_data: dict[str, Any] | None = None
    metrics_err = ""
    if proc.returncode == 0 and metrics_rel:
        m_path = (base_dir / metrics_rel).resolve()
        if not m_path.is_file():
            metrics_err = f"Declared metrics_file missing after exit 0: {metrics_rel}"
        else:
            try:
                metrics_data = json.loads(m_path.read_text(encoding="utf-8"))
            except Exception as exc:
                metrics_err = f"Failed to parse metrics_file {metrics_rel}: {exc}"

    final_status = "completed" if (proc.returncode == 0 and not metrics_err) else "failed"
    artifact_hashes = (
        collect_condition_artifacts(item, base_dir, results_dir, pre_snap, single_worker=single_worker)
        if final_status == "completed"
        else {}
    )
    rec: dict[str, Any] = {
        "condition_id": cid,
        "status": final_status,
        "exit_code": proc.returncode,
        "wall_sec": wall_sec,
        "gpu": gpu_slot if gpu_slot is not None else "",
        "git_commit": git_sha,
        "evaluator_sha256": eval_sha,
        "method": item.get("method", ""),
        "benchmark": item.get("benchmark", ""),
        "seed": item.get("seed"),
        "tier": item.get("tier", "main"),
        "metrics_file": metrics_rel,
        "artifact_hashes": artifact_hashes,
        "metrics": metrics_data,
        "error": metrics_err,
        "timestamp": utc_now_iso(),
    }
    writer.append(rec)
    return rec


def cmd_run(args: argparse.Namespace) -> dict[str, Any]:
    manifest_path = Path(args.manifest).resolve()
    base_dir = Path(args.workdir).resolve() if args.workdir else manifest_path.parent
    ledger_path = (base_dir / args.ledger).resolve() if not Path(args.ledger).is_absolute() else Path(args.ledger).resolve()
    progress_path = (base_dir / args.progress).resolve() if args.progress else ledger_path.parent / "progress.json"
    log_dir = ledger_path.parent / "logs"

    manifest = load_manifest(manifest_path)
    _, eval_sha = verify_evaluator_lock(manifest, base_dir)
    lock_used, startup_runtime_hashes = verify_audit_lock(
        manifest,
        base_dir,
        require_lock=bool(getattr(args, "require_audit_lock", False)),
        lock_override=str(getattr(args, "audit_lock", "") or ""),
    )
    git_sha = args.commit or current_git_commit(base_dir)

    existing_states = resolve_effective_states(load_ledger_records(ledger_path))
    only_filter = set(args.only or ())
    tier_filter = {t.strip() for t in str(getattr(args, "tier", "") or "").split(",") if t.strip()}
    wave_filter = {w.strip() for w in str(getattr(args, "wave", "") or "").split(",") if w.strip()}
    canary_only = bool(getattr(args, "canary", False))
    canary_ids = select_canary_condition_ids(manifest["runs"]) if canary_only else set()

    pending_items: list[dict[str, Any]] = []
    skipped_completed = 0
    for item in manifest["runs"]:
        cid = str(item["condition_id"]).strip()
        if only_filter and cid not in only_filter:
            continue
        if tier_filter and str(item.get("tier", "main")) not in tier_filter:
            continue
        item_wave = str(item.get("wave") or item.get("tier") or "main")
        if wave_filter and item_wave not in wave_filter:
            continue
        if canary_only and cid not in canary_ids:
            continue
        st = existing_states.get(cid)
        if st and st.get("status") == "completed" and not args.force:
            skipped_completed += 1
            continue
        pending_items.append(item)

    writer = LedgerWriter(ledger_path, progress_path, total_runs=len(manifest["runs"]))
    if not pending_items:
        return {
            "status": "ok",
            "executed": 0,
            "skipped_completed": skipped_completed,
            "completed_now": 0,
            "failed_now": 0,
            "canary_mode": canary_only,
            "audit_lock": str(lock_used) if lock_used else None,
        }

    gpu_list = [g.strip() for g in (args.gpus or "").split(",") if g.strip()]
    num_workers = len(gpu_list) if gpu_list else max(1, int(args.workers))
    slot_queue: queue.Queue[str | None] = queue.Queue()
    if gpu_list:
        for g in gpu_list:
            slot_queue.put(g)
    else:
        for _ in range(num_workers):
            slot_queue.put(None)

    def worker_task(run_item: dict[str, Any]) -> dict[str, Any]:
        slot = slot_queue.get()
        try:
            return execute_one_condition(
                run_item,
                base_dir,
                log_dir,
                slot,
                writer,
                git_sha,
                eval_sha,
                frozen_runtime_hashes=startup_runtime_hashes,
                single_worker=(num_workers == 1),
            )
        finally:
            slot_queue.put(slot)

    completed_now = 0
    failed_now = 0
    failed_ids: list[str] = []
    with ThreadPoolExecutor(max_workers=num_workers) as pool:
        futures = [pool.submit(worker_task, it) for it in pending_items]
        for fut in as_completed(futures):
            res = fut.result()
            if res["status"] == "completed":
                completed_now += 1
            else:
                failed_now += 1
                failed_ids.append(str(res["condition_id"]))

    return {
        "status": "ok" if failed_now == 0 else "partial_failure",
        "executed": len(pending_items),
        "skipped_completed": skipped_completed,
        "completed_now": completed_now,
        "failed_now": failed_now,
        "failed_conditions": sorted(failed_ids),
        "ledger": str(ledger_path),
        "progress": str(progress_path),
    }


def cmd_invalidate(args: argparse.Namespace) -> dict[str, Any]:
    ledger_path = Path(args.ledger).resolve()
    records = load_ledger_records(ledger_path)
    states = resolve_effective_states(records)
    regex = re.compile(args.pattern)
    matched: list[str] = []

    writer = LedgerWriter(ledger_path, progress_path=None, total_runs=len(states))
    now = utc_now_iso()
    for cid, st in sorted(states.items()):
        if st.get("status") == "invalidated":
            continue
        if regex.search(cid):
            writer.append(
                {
                    "condition_id": cid,
                    "status": "invalidated",
                    "reason": args.reason,
                    "superseded_commit": st.get("git_commit", ""),
                    "timestamp": now,
                }
            )
            matched.append(cid)

    return {"status": "ok", "invalidated_count": len(matched), "invalidated_conditions": matched}


def cmd_summary(args: argparse.Namespace) -> dict[str, Any]:
    manifest = load_manifest(Path(args.manifest).resolve())
    ledger_path = Path(args.ledger).resolve()
    states = resolve_effective_states(load_ledger_records(ledger_path))

    buckets: dict[str, list[str]] = {"completed": [], "failed": [], "running": [], "invalidated": [], "pending": []}
    for item in manifest["runs"]:
        cid = str(item["condition_id"]).strip()
        st = states.get(cid)
        if not st:
            buckets["pending"].append(cid)
        else:
            s = str(st.get("status", ""))
            if s == "started":
                buckets["running"].append(cid)
            elif s in buckets:
                buckets[s].append(cid)
            else:
                buckets["pending"].append(cid)

    return {
        "total_planned": len(manifest["runs"]),
        "counts": {k: len(v) for k, v in buckets.items()},
        "failed_conditions": buckets["failed"],
        "invalidated_conditions": buckets["invalidated"],
        "pending_conditions": buckets["pending"],
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="ResearchFlow multi-GPU experiment queue & append-only ledger CLI.")
    sub = parser.add_subparsers(dest="subcommand", required=True)

    p_run = sub.add_parser("run", help="Execute pending/failed/invalidated runs across 1..N GPUs.")
    p_run.add_argument("--manifest", required=True, help="Path to `exp_manifest.json`.")
    p_run.add_argument("--ledger", default="results/ledger.jsonl", help="Path to append-only `ledger.jsonl`.")
    p_run.add_argument("--progress", default="", help="Optional path to atomic `progress.json`.")
    p_run.add_argument("--workdir", default="", help="Working directory for run commands (defaults to manifest dir).")
    p_run.add_argument("--gpus", default="", help="Comma-separated GPU IDs, e.g. `0` or `0,1,2,3`.")
    p_run.add_argument("--workers", type=int, default=1, help="Worker count when `--gpus` is omitted (CPU/API runs).")
    p_run.add_argument("--tier", default="", help="Optional comma-separated tier filter (e.g. `prep,main`, `ablation`).")
    p_run.add_argument("--wave", default="", help="Optional comma-separated wave filter (matches `wave` or `tier`).")
    p_run.add_argument(
        "--canary",
        action="store_true",
        help="Run only prep + breadth-first 1st-seed (`seed_0`) canary conditions across primary benchmarks.",
    )
    p_run.add_argument("--only", action="append", default=[], help="Run only specific `condition_id`(s).")
    p_run.add_argument("--commit", default="", help="Explicit git commit tag when running on synced remote dir.")
    p_run.add_argument("--audit-lock", default="", help="Optional path to `audit_lock.json` (auto-checked if present).")
    p_run.add_argument("--require-audit-lock", action="store_true", help="Fail if a valid `audit_lock.json` is not present.")
    p_run.add_argument("--force", action="store_true", help="Re-run even already `completed` conditions.")

    p_est = sub.add_parser(
        "estimate",
        help="Deterministically multiply Gate 2 empirical timings across manifest runs and audit condition granularity.",
    )
    p_est.add_argument("--manifest", required=True, help="Path to `exp_manifest.json`.")
    p_est.add_argument("--timing-profile", default="", help="Optional JSON file with Gate 2 measured timings.")
    p_est.add_argument("--gpus", default="", help="Comma-separated GPU IDs (sets parallel worker count).")
    p_est.add_argument("--workers", type=int, default=1, help="Parallel worker count when `--gpus` is omitted.")
    p_est.add_argument("--budget-hours", type=float, default=0.0, help="Agreed wall-clock budget cap in hours.")
    p_est.add_argument("--max-condition-minutes", type=float, default=120.0, help="Max target minutes per atomic condition.")
    p_est.add_argument("--overrun-tolerance", type=float, default=0.25, help="Allowed overrun fraction before blocking (default: 0.25).")
    p_est.add_argument("--enforce-budget", action="store_true", help="Return non-zero exit code when over budget ceiling.")
    p_est.add_argument("--enforce-granularity", action="store_true", help="Return non-zero exit code on coarse monolithic conditions.")

    p_lock = sub.add_parser("lock", help="Sign or refresh `audit_lock.json` binding runtime `.py` SHA-256 hashes.")
    p_lock.add_argument("--manifest", required=True, help="Path to `exp_manifest.json`.")
    p_lock.add_argument("--workdir", default="", help="Experiment root directory (defaults to manifest dir).")
    p_lock.add_argument("--lock-file", default="", help="Output lock path (defaults to `audit_lock.json` in workdir).")
    p_lock.add_argument("--audit-report", default="", help="Path/reference to Gate 3 or incremental audit report.")
    p_lock.add_argument("--note", default="", help="Short audit scope note (e.g. 'Gate 3 full blind audit passed').")

    p_inv = sub.add_parser("invalidate", help="Mark matching ledger entries as `invalidated` after shared bugfixes.")
    p_inv.add_argument("--ledger", required=True, help="Path to `ledger.jsonl`.")
    p_inv.add_argument("--pattern", required=True, help="Regex matching `condition_id`s to invalidate.")
    p_inv.add_argument("--reason", required=True, help="Audit reason for invalidation (e.g. shared tokenizer fix).")

    p_sum = sub.add_parser("summary", help="Summarize manifest coverage against `ledger.jsonl`.")
    p_sum.add_argument("--manifest", required=True)
    p_sum.add_argument("--ledger", required=True)

    return parser


def cmd_lock(args: argparse.Namespace) -> dict[str, Any]:
    manifest_path = Path(args.manifest).resolve()
    base_dir = Path(args.workdir).resolve() if args.workdir else manifest_path.parent
    manifest = load_manifest(manifest_path)
    eval_rel, eval_sha = verify_evaluator_lock(manifest, base_dir)
    runtime_hashes, aux_hashes = collect_code_hashes(base_dir)
    lock_path = resolve_audit_lock_path(manifest, base_dir, lock_override=args.lock_file or "")

    payload = {
        "audit_status": "passed",
        "locked_at": utc_now_iso(),
        "git_commit": current_git_commit(base_dir),
        "audit_report": str(args.audit_report or "").strip(),
        "note": str(args.note or "").strip(),
        "manifest_sha256": sha256_file(manifest_path),
        "evaluator_path": eval_rel,
        "evaluator_sha256": eval_sha,
        "runtime_files": runtime_hashes,
        "aux_files": aux_hashes,
    }
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {
        "status": "ok",
        "lock_file": str(lock_path),
        "runtime_file_count": len(runtime_hashes),
        "aux_file_count": len(aux_hashes),
        "manifest_sha256": payload["manifest_sha256"],
    }


def cmd_estimate(args: argparse.Namespace) -> dict[str, Any]:
    manifest_path = Path(args.manifest).resolve()
    manifest = load_manifest(manifest_path)
    timing_profile: dict[str, Any] | None = None
    if args.timing_profile:
        tp_path = Path(args.timing_profile).resolve()
        timing_profile = json.loads(tp_path.read_text(encoding="utf-8"))
    gpu_list = [g.strip() for g in (args.gpus or "").split(",") if g.strip()]
    eff_workers = len(gpu_list) if gpu_list else max(1, int(args.workers))
    rep = estimate_manifest_runtime(
        manifest=manifest,
        timing_profile=timing_profile,
        workers=eff_workers,
        budget_hours=float(args.budget_hours or 0.0),
        max_condition_minutes=float(args.max_condition_minutes or 120.0),
        overrun_tolerance=float(args.overrun_tolerance if args.overrun_tolerance is not None else 0.25),
    )
    if args.enforce_budget and rep["over_budget"]:
        rep["status"] = "blocked_over_budget"
    elif args.enforce_granularity and rep["granularity_warnings"]:
        rep["status"] = "blocked_coarse_granularity"
    return rep


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    dispatch = {
        "run": cmd_run,
        "lock": cmd_lock,
        "estimate": cmd_estimate,
        "invalidate": cmd_invalidate,
        "summary": cmd_summary,
    }
    try:
        out = dispatch[args.subcommand](args)
        print(json.dumps(out, indent=2, ensure_ascii=False))
        st = str(out.get("status", "ok"))
        if st == "partial_failure":
            return 2
        if st.startswith("blocked_"):
            return 3
        return 0
    except Exception as exc:
        print(json.dumps({"status": "error", "error": str(exc)}, indent=2, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
