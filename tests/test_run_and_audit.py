from __future__ import annotations

import json
from pathlib import Path
import struct
import subprocess
import sys

import pytest

from scripts import audit_exp, exp_dashboard, remote_gpu, run_matrix


def _make_valid_png(path: Path, width: int = 640, height: int = 400) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    ihdr_data = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    header = b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + ihdr_data + b"\x00" * 300
    path.write_bytes(header)


def _make_valid_pdf(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"%PDF-1.4\n" + b"0" * 320 + b"\n%%EOF\n")


def test_run_matrix_idempotent_resume_and_invalidation(tmp_path: Path) -> None:
    exp_dir = tmp_path / "experiments"
    exp_dir.mkdir()
    eval_py = exp_dir / "eval_harness.py"
    eval_py.write_text("SCORE_SCALE = 1.0\n", encoding="utf-8")
    eval_sha = run_matrix.sha256_file(eval_py)

    worker_py = exp_dir / "toy_run.py"
    worker_py.write_text(
        "import json, pathlib, sys\n"
        "cid, val, out = sys.argv[1], float(sys.argv[2]), pathlib.Path(sys.argv[3])\n"
        "out.parent.mkdir(parents=True, exist_ok=True)\n"
        "out.write_text(json.dumps({'cid': cid, 'acc': val}), encoding='utf-8')\n",
        encoding="utf-8",
    )

    py_bin = f'"{sys.executable}"'
    manifest = {
        "evaluator_path": "eval_harness.py",
        "evaluator_sha256": eval_sha,
        "runs": [
            {
                "condition_id": "base_s42",
                "method": "baseline",
                "benchmark": "cl4",
                "seed": 42,
                "tier": "main",
                "command": f"{py_bin} toy_run.py base_s42 75.20 results/base_s42.json",
                "metrics_file": "results/base_s42.json",
            },
            {
                "condition_id": "ours_s42",
                "method": "ours",
                "benchmark": "cl4",
                "seed": 42,
                "tier": "main",
                "command": f"{py_bin} toy_run.py ours_s42 78.46 results/ours_s42.json",
                "metrics_file": "results/ours_s42.json",
            },
        ],
    }
    manifest_path = exp_dir / "exp_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    ledger_path = exp_dir / "results" / "ledger.jsonl"

    parser = run_matrix.build_parser()
    # First run on commit_v1: execute only base_s42
    res1 = run_matrix.cmd_run(
        parser.parse_args(
            [
                "run",
                "--manifest",
                str(manifest_path),
                "--ledger",
                str(ledger_path),
                "--only",
                "base_s42",
                "--commit",
                "commit_v1",
            ]
        )
    )
    assert res1["completed_now"] == 1

    # Coverage audit should fail right now because ours_s42 is still pending
    rep_incomplete = audit_exp.run_audit(manifest_path, ledger_path, exp_dir)
    assert not rep_incomplete.passed
    assert rep_incomplete.pending_count == 1

    # Second run on commit_v2: skips base_s42, executes ours_s42 -> triggers mixed-commit error!
    res2 = run_matrix.cmd_run(
        parser.parse_args(
            [
                "run",
                "--manifest",
                str(manifest_path),
                "--ledger",
                str(ledger_path),
                "--workers",
                "2",
                "--commit",
                "commit_v2",
            ]
        )
    )
    assert res2["skipped_completed"] == 1
    assert res2["completed_now"] == 1

    rep_mixed = audit_exp.run_audit(manifest_path, ledger_path, exp_dir)
    assert not rep_mixed.passed
    assert any("mix multiple git commits" in e for e in rep_mixed.errors)

    # Invalidate base_s42 (append-only) and re-run on commit_v2 -> clean single-commit audit PASS!
    inv = run_matrix.cmd_invalidate(
        parser.parse_args(
            [
                "invalidate",
                "--ledger",
                str(ledger_path),
                "--pattern",
                "^base_",
                "--reason",
                "Shared tokenizer bugfix in commit_v2",
            ]
        )
    )
    assert inv["invalidated_count"] == 1

    res3 = run_matrix.cmd_run(
        parser.parse_args(
            [
                "run",
                "--manifest",
                str(manifest_path),
                "--ledger",
                str(ledger_path),
                "--commit",
                "commit_v2",
            ]
        )
    )
    assert res3["executed"] == 1
    assert res3["completed_now"] == 1

    rep_clean = audit_exp.run_audit(manifest_path, ledger_path, exp_dir)
    assert rep_clean.passed
    assert rep_clean.commits_seen == ["commit_v2"]


def test_evaluator_tampering_blocks_execution(tmp_path: Path) -> None:
    eval_py = tmp_path / "eval_harness.py"
    eval_py.write_text("x = 1\n", encoding="utf-8")
    orig_sha = run_matrix.sha256_file(eval_py)
    eval_py.write_text("x = 999  # tampered!\n", encoding="utf-8")

    manifest_path = tmp_path / "exp_manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                "evaluator_path": "eval_harness.py",
                "evaluator_sha256": orig_sha,
                "runs": [{"condition_id": "c1", "command": "echo hi"}],
            }
        ),
        encoding="utf-8",
    )
    parser = run_matrix.build_parser()
    with pytest.raises(RuntimeError, match="Evaluator SHA-256 mismatch"):
        run_matrix.cmd_run(parser.parse_args(["run", "--manifest", str(manifest_path)]))


def test_audit_identical_metrics_warning_plot_ast_and_evidence(tmp_path: Path) -> None:
    exp_dir = tmp_path / "exp"
    plots_dir = exp_dir / "plots"
    figs_dir = exp_dir / "figures"
    res_dir = exp_dir / "results"
    plots_dir.mkdir(parents=True)
    res_dir.mkdir(parents=True)

    _make_valid_pdf(figs_dir / "fig_e1.pdf")
    _make_valid_png(figs_dir / "fig_e1.png")

    # Good plot script that loads JSON from disk
    (plots_dir / "plot_good.py").write_text(
        "import json, pathlib\n"
        "data = json.loads(pathlib.Path('results/summary.json').read_text())\n",
        encoding="utf-8",
    )
    (res_dir / "summary.json").write_text(json.dumps({"ours": {"aa": 78.46}}), encoding="utf-8")

    manifest_path = exp_dir / "exp_manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                "expected_figures": ["figures/fig_e1.pdf", "figures/fig_e1.png"],
                "runs": [
                    {"condition_id": "ours_full", "benchmark": "b1", "seed": 42, "command": "true"},
                    {"condition_id": "ours_ablation", "benchmark": "b1", "seed": 42, "command": "true"},
                ],
            }
        ),
        encoding="utf-8",
    )
    ledger_path = res_dir / "ledger.jsonl"
    ledger_lines = [
        {"condition_id": "ours_full", "status": "completed", "git_commit": "abc", "metrics": {"aa": 78.46, "bwt": -0.37}},
        {"condition_id": "ours_ablation", "status": "completed", "git_commit": "abc", "metrics": {"aa": 78.46, "bwt": -0.37}},
    ]
    ledger_path.write_text("\n".join(json.dumps(x) for x in ledger_lines) + "\n", encoding="utf-8")

    results_md = exp_dir / "07_exp_results.md"
    results_md.write_text("Main AA: 78.46% <!-- @evidence:results/summary.json#ours.aa -->\n", encoding="utf-8")

    rep = audit_exp.run_audit(manifest_path, ledger_path, exp_dir, plots_dir, figs_dir, results_md)
    assert rep.passed
    assert rep.checked_evidence_tags == 1
    assert any("INVESTIGATE_IDENTICAL_METRICS" in w for w in rep.warnings)

    # Inject bad hardcoded plot script -> audit must fail!
    (plots_dir / "plot_cheating.py").write_text(
        "scores = [71.2, 74.5, 76.8, 79.9]\nprint(scores)\n",
        encoding="utf-8",
    )
    rep_bad = audit_exp.run_audit(manifest_path, ledger_path, exp_dir, plots_dir, figs_dir, results_md)
    assert not rep_bad.passed
    assert any("plot_cheating.py" in e for e in rep_bad.errors)


def test_run_matrix_env_override_and_dashboard_snapshots(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ws = tmp_path / "ws"
    exp_dir = ws / "experiments"
    exp_dir.mkdir(parents=True)

    # Inherit PYTORCH_ALLOC_CONF in parent process; verify per-item env={"PYTORCH_ALLOC_CONF": ""} unsets it.
    monkeypatch.setenv("PYTORCH_ALLOC_CONF", "expandable_segments:True")

    worker_py = exp_dir / "env_probe.py"
    worker_py.write_text(
        "import json, os, pathlib, sys\n"
        "out = pathlib.Path(sys.argv[1])\n"
        "out.parent.mkdir(parents=True, exist_ok=True)\n"
        "has_alloc = 1.0 if 'PYTORCH_ALLOC_CONF' in os.environ else 0.0\n"
        "flag_val = 1.0 if os.environ.get('CUSTOM_MODE') == 'fast' else 0.0\n"
        "out.write_text(json.dumps({'has_alloc': has_alloc, 'flag_val': flag_val}), encoding='utf-8')\n",
        encoding="utf-8",
    )

    py = sys.executable
    manifest_path = exp_dir / "exp_manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                "runs": [
                    {
                        "condition_id": "b1__clean_env",
                        "batch": "Batch-1",
                        "tier": "core",
                        "command": [py, "env_probe.py", "results/b1__clean_env.json"],
                        "metrics_file": "results/b1__clean_env.json",
                        "env": {"PYTORCH_ALLOC_CONF": "", "CUSTOM_MODE": "fast"},
                    },
                    {
                        "condition_id": "b1__active_run",
                        "batch": "Batch-1",
                        "tier": "core",
                        "command": [py, "env_probe.py", "results/b1__active_run.json"],
                    },
                    {
                        "condition_id": "b2__failed_run",
                        "batch": "Batch-2",
                        "tier": "aux",
                        "command": [py, "env_probe.py", "results/b2__failed_run.json"],
                    },
                    {
                        "condition_id": "b2__pending_run",
                        "batch": "Batch-2",
                        "tier": "aux",
                        "command": [py, "env_probe.py", "results/b2__pending_run.json"],
                    },
                ]
            }
        ),
        encoding="utf-8",
    )

    parser = run_matrix.build_parser()
    res = run_matrix.cmd_run(parser.parse_args(["run", "--manifest", str(manifest_path), "--only", "b1__clean_env"]))
    assert res["completed_now"] == 1
    assert res["failed_now"] == 0

    probe_out = json.loads((exp_dir / "results" / "b1__clean_env.json").read_text(encoding="utf-8"))
    assert probe_out == {"has_alloc": 0.0, "flag_val": 1.0}

    # Seed active and failed records into ledger.jsonl + active log file to test local & remote dashboard snapshots
    logs_dir = exp_dir / "results" / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    (logs_dir / "b1__active_run.log").write_text("Epoch 1/3 loss=0.412\nEpoch 2/3 loss=0.219\n", encoding="utf-8")

    ledger_p = exp_dir / "results" / "ledger.jsonl"
    with ledger_p.open("a", encoding="utf-8") as fh:
        fh.write(
            json.dumps(
                {
                    "condition_id": "b1__active_run",
                    "status": "started",
                    "gpu": "0",
                    "timestamp": "2026-11-29T00:40:00+00:00",
                    "log_file": "results/logs/b1__active_run.log",
                }
            )
            + "\n"
        )
        fh.write(
            json.dumps(
                {
                    "condition_id": "b2__failed_run",
                    "status": "failed",
                    "exit_code": 1,
                    "error": "CUDA out of memory",
                    "timestamp": "2026-11-29T00:35:00+00:00",
                }
            )
            + "\n"
        )

    local_snap = exp_dashboard.collect_local_snapshot(ws)
    assert local_snap["mode"] == "local"
    assert local_snap["job_state"] == "RUNNING"
    assert local_snap["summary"]["counts"] == {
        "completed": 1,
        "running": 1,
        "failed": 1,
        "invalidated": 0,
        "pending": 1,
    }
    assert local_snap["summary"]["batches"]["Batch-1"]["completed"] == 1
    assert local_snap["summary"]["batches"]["Batch-1"]["running"] == 1
    assert local_snap["summary"]["batches"]["Batch-2"]["failed"] == 1
    assert local_snap["summary"]["batches"]["Batch-2"]["pending"] == 1
    assert "Epoch 2/3 loss=0.219" in local_snap["active_log_tail"]

    # Test remote snapshot with mocked SshRunner (falls back to local manifest when remote manifest is None)
    remote_gpu.save_profile(
        ws,
        remote_gpu.RemoteProfile(
            host="gpu.example.internal",
            port=2222,
            user="root",
            remote_dir="/root/autodl-tmp/exp",
        ),
    )
    remote_ledger = run_matrix.load_ledger_records(ledger_p)

    def fake_runner(
        profile: remote_gpu.RemoteProfile,
        remote_cmd: str,
        stdin_bytes: bytes | None,
        timeout: int,
    ) -> subprocess.CompletedProcess[bytes]:
        assert profile.host == "gpu.example.internal"
        assert "nvidia-smi" in remote_cmd
        payload = {
            "job_state": "RUNNING",
            "gpus": [
                {
                    "index": 0,
                    "name": "NVIDIA RTX 6000 Ada",
                    "gpu_util_pct": 99,
                    "vram_used_mb": 42500,
                    "vram_total_mb": 49140,
                    "temp_c": 68,
                }
            ],
            "ram_used_gb": 24.5,
            "ram_total_gb": 60.0,
            "disk_free_gb": 562.54,
            "manifest": None,
            "ledger": remote_ledger,
            "active_log_tail": "Task 5/15 AA=78.4%",
        }
        return subprocess.CompletedProcess(
            args=["ssh"],
            returncode=0,
            stdout=(json.dumps(payload) + "\n").encode("utf-8"),
            stderr=b"",
        )

    remote_snap = exp_dashboard.collect_remote_snapshot(ws, runner=fake_runner)
    assert remote_snap["mode"] == "remote"
    assert remote_snap["job_state"] == "RUNNING"
    assert remote_snap["gpus"][0]["gpu_util_pct"] == 99
    assert remote_snap["disk_free_gb"] == 562.54
    assert remote_snap["summary"]["total_planned"] == 4
    assert remote_snap["summary"]["counts"]["completed"] == 1
    assert "Task 5/15 AA=78.4%" in remote_snap["active_log_tail"]


def test_stateful_audit_lock_blast_radius_and_post_audit_check(tmp_path: Path) -> None:
    exp_dir = tmp_path / "experiments"
    (exp_dir / "methods").mkdir(parents=True)
    (exp_dir / "plots").mkdir(parents=True)

    eval_py = exp_dir / "eval_harness.py"
    eval_py.write_text("SCALE = 1.0\n", encoding="utf-8")
    runner_py = exp_dir / "runner.py"
    runner_py.write_text(
        "import json, pathlib, sys\n"
        "p = pathlib.Path(sys.argv[1])\n"
        "p.parent.mkdir(parents=True, exist_ok=True)\n"
        "p.write_text(json.dumps({'acc': 81.2}), encoding='utf-8')\n",
        encoding="utf-8",
    )
    ewc_py = exp_dir / "methods" / "ewc.py"
    ewc_py.write_text("FISHER_LAM = 100.0\n", encoding="utf-8")
    plot_py = exp_dir / "plots" / "plot_main.py"
    plot_py.write_text(
        "import json, pathlib\n"
        "d = json.loads(pathlib.Path('results/ewc.json').read_text())\n",
        encoding="utf-8",
    )

    manifest_path = exp_dir / "exp_manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                "evaluator_path": "eval_harness.py",
                "evaluator_sha256": run_matrix.sha256_file(eval_py),
                "runs": [
                    {
                        "condition_id": "ewc_s42",
                        "method": "ewc",
                        "benchmark": "b1",
                        "seed": 42,
                        "command": [sys.executable, "runner.py", "results/ewc.json"],
                        "metrics_file": "results/ewc.json",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    parser = run_matrix.build_parser()
    # 1. --require-audit-lock must block before audit_lock.json is signed
    with pytest.raises(RuntimeError, match="Audit lock required"):
        run_matrix.cmd_run(parser.parse_args(["run", "--manifest", str(manifest_path), "--require-audit-lock"]))

    # 2. Sign audit_lock.json via `lock` subcommand
    lock_res = run_matrix.cmd_lock(
        parser.parse_args(
            [
                "lock",
                "--manifest",
                str(manifest_path),
                "--audit-report",
                "search_logs/stage7a_code_audit.md",
                "--note",
                "Gate 3 passed",
            ]
        )
    )
    assert lock_res["runtime_file_count"] == 3  # eval_harness.py, runner.py, methods/ewc.py
    assert lock_res["aux_file_count"] == 1      # plots/plot_main.py

    # 3. Editing plots/*.py does NOT invalidate runtime audit lock (NONE runtime drift)
    plot_py.write_text(
        "import json, pathlib\n"
        "d = json.loads(pathlib.Path('results/ewc.json').read_text())\n"
        "TITLE = 'Updated Chart Title'\n",
        encoding="utf-8",
    )
    run_res = run_matrix.cmd_run(
        parser.parse_args(["run", "--manifest", str(manifest_path), "--require-audit-lock", "--commit", "c1"])
    )
    assert run_res["completed_now"] == 1

    # 4. Editing methods/ewc.py triggers ISOLATED_METHODS blast radius and blocks execution & post-audit
    ewc_py.write_text("FISHER_LAM = 50.0  # un-audited tweak\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match=r"ISOLATED_METHODS.*methods/ewc\.py"):
        run_matrix.cmd_run(parser.parse_args(["run", "--manifest", str(manifest_path), "--force"]))

    rep_drifted = audit_exp.run_audit(manifest_path, exp_dir / "results" / "ledger.jsonl", exp_dir, exp_dir / "plots")
    assert not rep_drifted.passed
    assert any("ISOLATED_METHODS" in e for e in rep_drifted.errors)

    # 5. Editing shared runner.py escalates blast radius to SHARED_CORE
    runner_py.write_text(runner_py.read_text(encoding="utf-8") + "# shared edit\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="SHARED_CORE"):
        run_matrix.cmd_run(parser.parse_args(["run", "--manifest", str(manifest_path), "--force"]))

    # 6. Re-signing lock after incremental audit restores clean execution and audit PASS
    run_matrix.cmd_lock(parser.parse_args(["lock", "--manifest", str(manifest_path), "--note", "Incremental re-audit"]))
    rep_clean = audit_exp.run_audit(manifest_path, exp_dir / "results" / "ledger.jsonl", exp_dir, exp_dir / "plots")
    assert rep_clean.passed


def test_canary_wave_selection_and_estimate_budget_guard(tmp_path: Path) -> None:
    exp_dir = tmp_path / "experiments"
    exp_dir.mkdir()
    worker = exp_dir / "w.py"
    worker.write_text(
        "import json, pathlib, sys\n"
        "p = pathlib.Path(sys.argv[1]); p.parent.mkdir(parents=True, exist_ok=True)\n"
        "p.write_text(json.dumps({'sr': float(sys.argv[2])}), encoding='utf-8')\n",
        encoding="utf-8",
    )
    py = sys.executable
    manifest = {
        "runs": [
            {
                "condition_id": "prep_base_cache",
                "tier": "prep",
                "benchmark": "ace",
                "command": [py, "w.py", "results/prep.json", "35.4"],
                "metrics_file": "results/prep.json",
                "estimated_minutes": 15.0,
            },
            {
                "condition_id": "ace_ours_s101",
                "tier": "main",
                "method": "ours",
                "benchmark": "ace",
                "seed": 101,
                "command": [py, "w.py", "results/ace_ours_s101.json", "42.1"],
                "metrics_file": "results/ace_ours_s101.json",
                "n_steps": 240,
                "n_holdout": 400,
            },
            {
                "condition_id": "ace_ours_s202",
                "tier": "main",
                "method": "ours",
                "benchmark": "ace",
                "seed": 202,
                "command": [py, "w.py", "results/ace_ours_s202.json", "41.8"],
                "metrics_file": "results/ace_ours_s202.json",
                "n_steps": 240,
                "n_holdout": 400,
            },
            {
                "condition_id": "alf_ours_s101",
                "tier": "main",
                "method": "ours",
                "benchmark": "alfworld",
                "seed": 101,
                "command": [py, "w.py", "results/alf_ours_s101.json", "68.0"],
                "metrics_file": "results/alf_ours_s101.json",
                "estimated_minutes": 45.0,
            },
            {
                "condition_id": "ablation_monolith",
                "tier": "ablation",
                "benchmark": "ace",
                "seed": 101,
                "n_methods": 9,
                "n_seeds": 8,
                "n_steps": 240,
                "n_holdout": 401,
                "command": [py, "w.py", "results/abl.json", "40.0"],
                "metrics_file": "results/abl.json",
            },
        ]
    }
    manifest_p = exp_dir / "exp_manifest.json"
    manifest_p.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    timing_p = exp_dir / "gate2_timing.json"
    timing_p.write_text(
        json.dumps({"benchmarks": {"ace": {"sec_per_step": 2.0, "sec_per_holdout": 1.8}}}),
        encoding="utf-8",
    )

    parser = run_matrix.build_parser()
    est = run_matrix.cmd_estimate(
        parser.parse_args(
            [
                "estimate",
                "--manifest",
                str(manifest_p),
                "--timing-profile",
                str(timing_p),
                "--budget-hours",
                "10.0",
                "--enforce-budget",
            ]
        )
    )
    assert est["over_budget"] is True
    assert est["status"] == "blocked_over_budget"
    assert any("ablation_monolith" in w for w in est["granularity_warnings"])
    assert est["canary_condition_count"] == 3  # prep_base_cache + ace_ours_s101 + alf_ours_s101

    # Run Canary Wave first: executes only the 3 canary items, leaving s202 & ablation untouched
    res_canary = run_matrix.cmd_run(parser.parse_args(["run", "--manifest", str(manifest_p), "--canary", "--commit", "v1"]))
    assert res_canary["executed"] == 3
    assert res_canary["completed_now"] == 3

    # Follow-up full run skips the 3 completed canary items and finishes the remaining 2
    res_full = run_matrix.cmd_run(parser.parse_args(["run", "--manifest", str(manifest_p), "--commit", "v1"]))
    assert res_full["skipped_completed"] == 3
    assert res_full["completed_now"] == 2


def test_dashboard_exclusive_port_rollover_and_live_heartbeat(tmp_path: Path) -> None:
    ws_a = tmp_path / "proj_alpha"
    ws_b = tmp_path / "proj_beta"
    (ws_a / "gate0_pilot" / "results").mkdir(parents=True)
    ws_b.mkdir(parents=True)

    (ws_a / "gate0_pilot" / "results" / "live_progress.json").write_text(
        json.dumps({"phase": "online_stream", "step": 60, "total_steps": 240, "metrics": {"ours_sr": 42.5}}),
        encoding="utf-8",
    )
    snap_a = exp_dashboard.collect_local_snapshot(ws_a, exp_subdir="gate0_pilot", job_id="gate0")
    assert snap_a["workspace"] == "proj_alpha"
    assert snap_a["job_state"] == "RUNNING"
    assert snap_a["live_progress"]["pct"] == 25.0
    assert snap_a["live_progress"]["metrics"]["ours_sr"] == 42.5

    class DummyHandler(exp_dashboard.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            self.send_response(200)
            self.end_headers()

        def log_message(self, format: str, *args) -> None:  # noqa: A002
            return

    srv1, port1 = exp_dashboard.bind_exclusive_dashboard_server("127.0.0.1", 18870, DummyHandler)
    try:
        # Strict mode on the already-bound port MUST fail (never silently reuse on Windows!)
        with pytest.raises((OSError, RuntimeError)):
            exp_dashboard.bind_exclusive_dashboard_server("127.0.0.1", port1, DummyHandler, strict_port=True)

        # Default mode automatically rolls over to the next free port!
        srv2, port2 = exp_dashboard.bind_exclusive_dashboard_server("127.0.0.1", port1, DummyHandler, strict_port=False)
        try:
            assert port2 > port1
        finally:
            srv2.server_close()
    finally:
        srv1.server_close()


def test_audit_four_anti_fabrication_locks(tmp_path: Path) -> None:
    exp_dir = tmp_path / "experiments"
    (exp_dir / "plots").mkdir(parents=True)
    figs_dir = tmp_path / "figures"
    figs_dir.mkdir(parents=True)

    worker = exp_dir / "run_one.py"
    worker.write_text(
        "import json, pathlib, sys\n"
        "out = pathlib.Path(sys.argv[1]); out.parent.mkdir(parents=True, exist_ok=True)\n"
        "out.write_text(json.dumps({'ours_aa': 78.46, 'base_aa': 75.20}), encoding='utf-8')\n",
        encoding="utf-8",
    )
    manifest_p = exp_dir / "exp_manifest.json"
    manifest_p.write_text(
        json.dumps(
            {
                "expected_figures": ["../figures/fig_e1.pdf", "../figures/fig_e1.png"],
                "runs": [
                    {
                        "condition_id": "main_s42",
                        "benchmark": "cl",
                        "seed": 42,
                        "command": [sys.executable, "run_one.py", "results/main_s42.json"],
                        "metrics_file": "results/main_s42.json",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    ledger_p = exp_dir / "results" / "ledger.jsonl"
    parser = run_matrix.build_parser()
    run_matrix.cmd_run(parser.parse_args(["run", "--manifest", str(manifest_p), "--commit", "c1"]))

    # 1. Lock A: Plot script reads valid JSON AND sneaks in hardcoded float series/dict -> MUST FAIL!
    sneaky_plot = exp_dir / "plots" / "plot_fig1.py"
    sneaky_plot.write_text(
        "import json, pathlib\n"
        "d = json.loads(pathlib.Path('results/main_s42.json').read_text())\n"
        "PALETTE = {'ours': (0.1, 0.5, 0.8)}\n"
        "y_fake_baseline = [70.1, 71.4, 72.8, 73.2]\n",
        encoding="utf-8",
    )
    assert any("hardcoded float literals" in e for e in audit_exp.scan_plot_script_ast(sneaky_plot))

    sneaky_dict = exp_dir / "plots" / "plot_dict.py"
    sneaky_dict.write_text(
        "import json, pathlib\n"
        "d = json.loads(pathlib.Path('results/main_s42.json').read_text())\n"
        "table_vals = {'ACE': 36.25, 'MemRL': 36.67, 'Ours': 38.52}\n",
        encoding="utf-8",
    )
    assert any("dictionary literal" in e for e in audit_exp.scan_plot_script_ast(sneaky_dict))
    sneaky_dict.unlink()

    # 2. Lock B: Plot script reads an unprovenanced fabricated JSON under results/ -> MUST FAIL!
    (exp_dir / "results" / "forged.json").write_text(json.dumps({"x": [1, 2], "y": [80.0, 90.0]}), encoding="utf-8")
    sneaky_plot.write_text(
        "import json, pathlib\n"
        "d = json.loads(pathlib.Path('results/forged.json').read_text())\n",
        encoding="utf-8",
    )
    _make_valid_pdf(figs_dir / "fig_e1.pdf")
    _make_valid_png(figs_dir / "fig_e1.png")
    rep_unprov = audit_exp.run_audit(manifest_p, ledger_p, exp_dir, exp_dir / "plots", figs_dir, strict_provenance=True)
    assert not rep_unprov.passed
    assert any("results/forged.json" in e for e in rep_unprov.errors)

    # 3. Lock C & D: Clean deterministic plot script (`--replot`) + full table `@evidence` enforcement
    sneaky_plot.write_text(
        "import json, pathlib, struct\n"
        "d = json.loads(pathlib.Path('results/main_s42.json').read_text())\n"
        "figsize = (6.8, 3.4)\n"
        "PALETTE = {'ours': (0.12, 0.46, 0.70)}\n"
        "fdir = pathlib.Path('../figures'); fdir.mkdir(parents=True, exist_ok=True)\n"
        "(fdir / 'fig_e1.pdf').write_bytes(b'%PDF-1.4\\n' + str(d['ours_aa']).encode() + b'0'*320 + b'\\n%%EOF\\n')\n"
        "ihdr = struct.pack('>IIBBBBB', 640, 400, 8, 2, 0, 0, 0)\n"
        "(fdir / 'fig_e1.png').write_bytes(b'\\x89PNG\\r\\n\\x1a\\n' + struct.pack('>I', 13) + b'IHDR' + ihdr + b'\\x00'*300)\n",
        encoding="utf-8",
    )
    results_md = tmp_path / "07_exp_results.md"
    results_md.write_text(
        "| Method | AA |\n| :--- | :---: |\n"
        "| Baseline | 75.20 |\n"
        "| Ours | 78.46 <!-- @evidence:experiments/results/main_s42.json#ours_aa --> |\n",
        encoding="utf-8",
    )
    rep_untagged = audit_exp.run_audit(
        manifest_p,
        ledger_p,
        exp_dir,
        exp_dir / "plots",
        figs_dir,
        results_md,
        replot=True,
        strict_provenance=True,
        require_table_evidence=True,
    )
    assert not rep_untagged.passed
    assert rep_untagged.untagged_table_rows == 1

    # Add @evidence to the untagged Baseline row -> full 4-lock PASS!
    results_md.write_text(
        "| Method | AA |\n| :--- | :---: |\n"
        "| Baseline | 75.20 <!-- @evidence:experiments/results/main_s42.json#base_aa --> |\n"
        "| Ours | **`78.46 ± 0.31%`** <!-- @evidence:experiments/results/main_s42.json#ours_aa --> |\n",
        encoding="utf-8",
    )
    rep_pass = audit_exp.run_audit(
        manifest_p,
        ledger_p,
        exp_dir,
        exp_dir / "plots",
        figs_dir,
        results_md,
        replot=True,
        strict_provenance=True,
        require_table_evidence=True,
    )
    assert rep_pass.passed
    assert rep_pass.replotted_scripts == 1
    assert rep_pass.checked_evidence_tags == 2

    # Post-run tampering of provenanced JSON must immediately fail SHA-256 artifact audit!
    (exp_dir / "results" / "main_s42.json").write_text(json.dumps({"ours_aa": 99.99, "base_aa": 75.20}), encoding="utf-8")
    rep_tampered = audit_exp.run_audit(manifest_p, ledger_p, exp_dir, exp_dir / "plots", figs_dir)
    assert not rep_tampered.passed
    assert any("tampered on disk" in e for e in rep_tampered.errors)
