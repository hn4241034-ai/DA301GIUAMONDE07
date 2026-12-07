"""Comprehensive REJECT workflow test suite across all checkpoints (CP1–CP5).

Strictly isolated inside ``tmp_path`` (Sandbox / Demo Mode) so Production data,
Production KPI outputs, and Production HITL history are NEVER modified.
Never auto-approves any checkpoint to pass a rejection test.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from src.config import PipelineConfig
from src.data_preparation import compute_sha256
from src.demo_controller import DemoController
from src.hitl_controller import CHECKPOINT_ORDER, HITLCheckpointError, HITLController
from src.pipeline_orchestrator import PipelineOrchestrator
from src.report_generator import generate_final_report
from src.ui_service import load_dashboard_snapshot
from tests.conftest import rebuild_manifest


def _advance_demo_to_cp(ctrl: DemoController, target_cp: str) -> tuple[str, dict]:
    """Start an isolated Demo Run and advance strictly via explicit reviewer steps up to ``target_cp`` (PENDING).

    Note: ``target_cp`` itself is NEVER approved — it stops at PENDING ready for REJECT testing.
    """
    res = ctrl.start_demo_run(generate_charts=False)
    demo_id = res["demo_run_id"]
    idx = CHECKPOINT_ORDER.index(target_cp)
    for cp in CHECKPOINT_ORDER[:idx]:
        ctrl.approve_checkpoint(demo_id, cp, "SandboxReviewer", f"Reviewed {cp} before testing {target_cp}")
        res = ctrl.run_next_stage(demo_id, generate_charts=False)
    return demo_id, res


def test_61_reject_without_reason_refused_for_all_cp1_to_cp5(synthetic_env, tmp_path: Path):
    """Trying to REJECT any checkpoint CP1–CP5 with empty/whitespace reason MUST be refused with zero history writes."""
    cfg = synthetic_env["config"]
    ctrl = DemoController(cfg, demo_root=tmp_path / "demo_runs")
    started = ctrl.start_demo_run(generate_charts=False)
    demo_id = started["demo_run_id"]
    demo_cfg = ctrl.get_demo_config(demo_id)
    hitl = HITLController(demo_cfg.logs_dir)
    hist_len_before = len(hitl.get_history())

    for cp in CHECKPOINT_ORDER:
        for bad_reason in ("", "   ", "\t\n"):
            with pytest.raises(HITLCheckpointError, match="Rejection reason"):
                ctrl.reject_checkpoint(demo_id, cp, "SandboxReviewer", bad_reason)
            with pytest.raises(HITLCheckpointError, match="Rejection reason"):
                hitl.reject(cp, "SandboxReviewer", bad_reason, demo_id, started["meta"]["data_version"])

    # No spurious REJECT records were appended
    assert len(HITLController(demo_cfg.logs_dir).get_history()) == hist_len_before
    assert HITLController(demo_cfg.logs_dir).get_state("CP1")["status"] == "PENDING"


def test_62_reject_cp1_locks_cp2_and_preserves_history(synthetic_env, tmp_path: Path):
    """REJECT CP1 records full metadata, appends history without overwriting, and locks CP2."""
    cfg = synthetic_env["config"]
    ctrl = DemoController(cfg, demo_root=tmp_path / "demo_runs")
    demo_id, started = _advance_demo_to_cp(ctrl, "CP1")
    demo_cfg = ctrl.get_demo_config(demo_id)
    data_ver = started["meta"]["data_version"]

    hist_before = HITLController(demo_cfg.logs_dir).get_history()
    reason_txt = "Phát hiện bất thường schema cần kiểm tra lại tại CP1"
    dec = ctrl.reject_checkpoint(demo_id, "CP1", "Reviewer_CP1", reason_txt)

    # Full metadata recorded
    assert dec["status"] == "REJECTED"
    assert dec["approver"] == "Reviewer_CP1"
    assert dec["reason"] == reason_txt
    assert dec["run_id"] == demo_id
    assert dec["data_version"] == data_ver
    assert dec["timestamp"]
    assert dec["rewind_stage"] == "DATA_PROFILING"

    # History is append-only (prior entries preserved intact)
    hist_after = HITLController(demo_cfg.logs_dir).get_history()
    assert len(hist_after) > len(hist_before)
    assert hist_after[: len(hist_before)] == hist_before
    assert any(h["checkpoint_id"] == "CP1" and h["status"] == "REJECTED" and h["reason"] == reason_txt for h in hist_after)
    assert "checkpoint=CP1 | status=REJECTED" in (demo_cfg.logs_dir / "hitl_audit.log").read_text(encoding="utf-8")

    # CP2 is strictly locked: pipeline cannot advance and clean.csv is never created
    blocked = ctrl.run_next_stage(demo_id, generate_charts=False)
    assert blocked["orchestrator_result"]["pipeline_status"] == "STOPPED_AT_CP1"
    assert blocked["snapshot"]["hitl_states"]["CP1"]["status"] == "REJECTED"
    assert not (demo_cfg.processed_dir / "clean.csv").exists()

    # Cannot approve CP2 while CP1 is REJECTED, and cannot approve CP1 directly before rerunning
    with pytest.raises(HITLCheckpointError):
        ctrl.approve_checkpoint(demo_id, "CP2", "Reviewer_CP1", "Trying to skip CP1")
    with pytest.raises(HITLCheckpointError, match="REJECTED"):
        ctrl.approve_checkpoint(demo_id, "CP1", "Reviewer_CP1", "Trying to approve without rerun")


def test_63_reject_cp2_blocks_cp3_from_using_invalid_cp2_results(synthetic_env, tmp_path: Path):
    """REJECT CP2 halts flow and prevents CP3 (Integration & EDA) from running with rejected CP2 outputs."""
    cfg = synthetic_env["config"]
    ctrl = DemoController(cfg, demo_root=tmp_path / "demo_runs")
    demo_id, _ = _advance_demo_to_cp(ctrl, "CP2")
    demo_cfg = ctrl.get_demo_config(demo_id)
    hist_before = HITLController(demo_cfg.logs_dir).get_history()

    reason_txt = "Tỷ lệ bản ghi cách ly cần kiểm tra lại trước khi tích hợp"
    dec = ctrl.reject_checkpoint(demo_id, "CP2", "Reviewer_CP2", reason_txt)
    assert dec["status"] == "REJECTED"
    assert dec["rewind_stage"] == "DATA_CLEANING"
    assert dec["reason"] == reason_txt

    # Pipeline MUST NOT run Integration / EDA using rejected CP2 results
    blocked = ctrl.run_next_stage(demo_id, generate_charts=False)
    assert blocked["orchestrator_result"]["pipeline_status"] == "STOPPED_AT_CP2"
    assert blocked["snapshot"]["hitl_states"]["CP2"]["status"] == "REJECTED"
    assert not (demo_cfg.processed_dir / "integrated.parquet").exists()
    assert not (demo_cfg.processed_dir / "eda_stats.json").exists()

    # Approving CP3 MUST fail
    with pytest.raises(HITLCheckpointError):
        ctrl.approve_checkpoint(demo_id, "CP3", "Reviewer_CP2", "Blocked CP3")

    # History preserved + audit log recorded
    hist_after = HITLController(demo_cfg.logs_dir).get_history()
    assert hist_after[: len(hist_before)] == hist_before
    assert any(h["checkpoint_id"] == "CP2" and h["status"] == "REJECTED" and h["reason"] == reason_txt for h in hist_after)


def test_64_reject_cp3_locks_cp4_and_blocks_kpi_diagnostic(synthetic_env, tmp_path: Path):
    """REJECT CP3 halts flow and keeps CP4 (KPI & Diagnostic) strictly locked."""
    cfg = synthetic_env["config"]
    ctrl = DemoController(cfg, demo_root=tmp_path / "demo_runs")
    demo_id, _ = _advance_demo_to_cp(ctrl, "CP3")
    demo_cfg = ctrl.get_demo_config(demo_id)

    reason_txt = "Cần kiểm tra lại hệ số tương quan giảm giá và biên lợi nhuận gộp"
    dec = ctrl.reject_checkpoint(demo_id, "CP3", "Reviewer_CP3", reason_txt)
    assert dec["status"] == "REJECTED"
    assert dec["rewind_stage"] == "EDA"

    blocked = ctrl.run_next_stage(demo_id, generate_charts=False)
    assert blocked["orchestrator_result"]["pipeline_status"] == "STOPPED_AT_CP3"
    assert blocked["snapshot"]["hitl_states"]["CP3"]["status"] == "REJECTED"
    assert not (demo_cfg.processed_dir / "kpi_summary.csv").exists()
    assert not (demo_cfg.processed_dir / "diagnostic_gp_decomposition.json").exists()

    with pytest.raises(HITLCheckpointError):
        ctrl.approve_checkpoint(demo_id, "CP4", "Reviewer_CP3", "Blocked CP4")


def test_65_reject_cp4_blocks_cp5_draft_and_release(synthetic_env, tmp_path: Path):
    """REJECT CP4 halts flow and prevents CP5 draft generation and report release."""
    cfg = synthetic_env["config"]
    ctrl = DemoController(cfg, demo_root=tmp_path / "demo_runs")
    demo_id, res4 = _advance_demo_to_cp(ctrl, "CP4")
    demo_cfg = ctrl.get_demo_config(demo_id)
    data_ver = res4["meta"]["data_version"]

    reason_txt = "Phân rã biến động lợi nhuận gộp Q4 cần đối chiếu bổ sung"
    dec = ctrl.reject_checkpoint(demo_id, "CP4", "Reviewer_CP4", reason_txt)
    assert dec["status"] == "REJECTED"
    assert dec["rewind_stage"] == "KPI_ENGINE"

    blocked = ctrl.run_next_stage(demo_id, generate_charts=False)
    assert blocked["orchestrator_result"]["pipeline_status"] == "STOPPED_AT_CP4"
    assert blocked["snapshot"]["hitl_states"]["CP4"]["status"] == "REJECTED"
    assert blocked["snapshot"]["report_release_state"] != "RELEASED"
    assert not (demo_cfg.reports_dir / "freshfood_analytics_report.md").exists()

    # CP5 cannot be approved or released
    with pytest.raises(HITLCheckpointError):
        ctrl.approve_checkpoint(demo_id, "CP5", "Reviewer_CP4", "Blocked CP5")
    with pytest.raises(HITLCheckpointError):
        generate_final_report(
            demo_cfg,
            run_id=demo_id,
            data_version=data_ver,
            hitl=HITLController(demo_cfg.logs_dir),
            official_release=True,
        )


def test_66_reject_cp5_prevents_report_release_and_blocks_official_output(synthetic_env, tmp_path: Path):
    """REJECT CP5 keeps report strictly NOT RELEASED (remains DRAFT – NOT APPROVED) and blocks official release."""
    cfg = synthetic_env["config"]
    ctrl = DemoController(cfg, demo_root=tmp_path / "demo_runs")
    demo_id, res5 = _advance_demo_to_cp(ctrl, "CP5")
    demo_cfg = ctrl.get_demo_config(demo_id)
    data_ver = res5["meta"]["data_version"]

    reason_txt = "Cần bổ sung rõ giới hạn dữ liệu tồn kho trong khuyến nghị điều hành"
    dec = ctrl.reject_checkpoint(demo_id, "CP5", "Reviewer_CP5", reason_txt)
    assert dec["status"] == "REJECTED"
    assert dec["rewind_stage"] == "REPORT_DRAFT"

    blocked = ctrl.run_next_stage(demo_id, generate_charts=False)
    assert blocked["orchestrator_result"]["pipeline_status"] == "STOPPED_AT_CP5"
    assert blocked["snapshot"]["hitl_states"]["CP5"]["status"] == "REJECTED"
    assert blocked["snapshot"]["report_release_state"] == "DRAFT – NOT APPROVED"
    assert blocked["snapshot"]["report_release_state"] != "RELEASED"

    report_text = (demo_cfg.reports_dir / "freshfood_analytics_report.md").read_text(encoding="utf-8")
    assert "DRAFT – NOT APPROVED" in report_text

    # Direct official release MUST raise HITLCheckpointError
    with pytest.raises(HITLCheckpointError):
        generate_final_report(
            demo_cfg,
            run_id=demo_id,
            data_version=data_ver,
            hitl=HITLController(demo_cfg.logs_dir),
            official_release=True,
        )
    # Direct CP5 approval without rerun MUST raise HITLCheckpointError
    with pytest.raises(HITLCheckpointError, match="REJECTED"):
        ctrl.approve_checkpoint(demo_id, "CP5", "Reviewer_CP5", "Cannot approve while rejected")


def test_67_rerun_rejected_stage_creates_new_version_never_auto_approves(synthetic_env, tmp_path: Path):
    """Re-running a rejected stage creates a new version (v2), archives v1, stays PENDING (never auto-approved), and preserves history."""
    cfg = synthetic_env["config"]
    ctrl = DemoController(cfg, demo_root=tmp_path / "demo_runs")
    demo_id, _ = _advance_demo_to_cp(ctrl, "CP2")
    demo_cfg = ctrl.get_demo_config(demo_id)

    # Reject CP2
    rej_reason = "Cần chạy lại làm sạch dữ liệu sau khi rà soát quy tắc kiểm định"
    ctrl.reject_checkpoint(demo_id, "CP2", "Reviewer_QA", rej_reason)
    assert ctrl.load_demo_snapshot(demo_id)["hitl_states"]["CP2"]["status"] == "REJECTED"

    # Re-run rejected CP2 stage -> generates v2 and transitions to PENDING (NOT APPROVED!)
    rerun_res = ctrl.rerun_rejected_stage(demo_id, "CP2", generate_charts=False)
    orch_out = rerun_res["orchestrator_result"]
    assert orch_out["rerun"] is True
    assert orch_out["stage_version"] == 2
    assert orch_out["pipeline_status"] == "STOPPED_AT_CP2"
    assert orch_out["checkpoint_status"] == "PENDING"

    # Backup of previous result version exists
    assert orch_out["outputs_summary"]["backup_processed_dir"] is not None
    assert Path(orch_out["outputs_summary"]["backup_processed_dir"]).exists()

    # CP2 is PENDING (NEVER auto-approved!) and CP3 is STILL blocked until human explicitly approves v2
    snap_v2 = rerun_res["snapshot"]
    assert snap_v2["hitl_states"]["CP2"]["status"] == "PENDING"
    assert snap_v2["hitl_states"]["CP2"]["stage_version"] == 2
    assert not (demo_cfg.processed_dir / "integrated.parquet").exists()

    with pytest.raises(HITLCheckpointError):
        ctrl.approve_checkpoint(demo_id, "CP3", "Reviewer_QA", "CP2 v2 still PENDING")

    # History contains BOTH the original REJECTED record AND the new SYSTEM_RERUN PENDING record
    hist = snap_v2["hitl_history"]
    assert any(h["checkpoint_id"] == "CP2" and h["status"] == "REJECTED" and h["reason"] == rej_reason for h in hist)
    assert any(
        h["checkpoint_id"] == "CP2"
        and h["status"] == "PENDING"
        and h["approver"] == "SYSTEM_RERUN"
        and h.get("stage_version") == 2
        for h in hist
    )


def test_68_reject_upstream_marks_affected_downstream_stale_and_data_change_marks_stale(synthetic_env, tmp_path: Path):
    """Rejecting an earlier checkpoint or changing source data marks affected downstream checkpoints STALE and blocks reuse."""
    cfg = synthetic_env["config"]
    ctrl = DemoController(cfg, demo_root=tmp_path / "demo_runs")
    # Advance all the way to CP5 (CP1..CP4 APPROVED, CP5 draft exists)
    demo_id, _ = _advance_demo_to_cp(ctrl, "CP5")
    demo_cfg = ctrl.get_demo_config(demo_id)

    snap_before = ctrl.load_demo_snapshot(demo_id)
    assert snap_before["hitl_states"]["CP3"]["status"] == "APPROVED"
    assert snap_before["hitl_states"]["CP4"]["status"] == "APPROVED"
    assert snap_before["hitl_states"]["CP5"]["status"] == "PENDING"

    # Now REJECT upstream CP2!
    ctrl.reject_checkpoint(demo_id, "CP2", "AuditLead", "Phát hiện lỗi làm sạch cần xử lý lại từ CP2")
    snap_after = ctrl.load_demo_snapshot(demo_id)
    assert snap_after["hitl_states"]["CP1"]["status"] == "APPROVED"
    assert snap_after["hitl_states"]["CP2"]["status"] == "REJECTED"
    # Affected downstream checkpoints CP3, CP4, CP5 MUST be marked STALE
    assert snap_after["hitl_states"]["CP3"]["status"] == "STALE"
    assert snap_after["hitl_states"]["CP4"]["status"] == "STALE"
    assert snap_after["hitl_states"]["CP5"]["status"] == "STALE"
    assert snap_after["report_release_state"] != "RELEASED"

    # Cannot approve STALE checkpoints without re-running!
    for stale_cp in ("CP3", "CP4", "CP5"):
        with pytest.raises(HITLCheckpointError, match="STALE"):
            ctrl.approve_checkpoint(demo_id, stale_cp, "AuditLead", f"Trying to approve stale {stale_cp}")

    # Re-run CP2 -> CP2 becomes PENDING v2 (NOT auto-approved), CP3..CP5 remain STALE!
    rerun2 = ctrl.rerun_rejected_stage(demo_id, "CP2", generate_charts=False)
    assert rerun2["snapshot"]["hitl_states"]["CP2"]["status"] == "PENDING"
    assert rerun2["snapshot"]["hitl_states"]["CP2"]["stage_version"] == 2
    assert rerun2["snapshot"]["hitl_states"]["CP3"]["status"] == "STALE"
    assert rerun2["snapshot"]["hitl_states"]["CP4"]["status"] == "STALE"
    assert rerun2["snapshot"]["hitl_states"]["CP5"]["status"] == "STALE"

    # Also verify source data hash change marks previously approved checkpoints STALE
    orch = PipelineOrchestrator(cfg)
    r1 = orch.run(generate_charts=False)
    ver1 = r1["data_version"]
    orch.hitl.approve("CP1", "Reviewer", "OK", r1["run_id"], ver1)
    r2 = orch.run(generate_charts=False)
    orch.hitl.approve("CP2", "Reviewer", "OK", r2["run_id"], ver1)

    sa_path = synthetic_env["data_dir"] / "source_A.csv"
    with open(sa_path, "a", encoding="utf-8-sig", newline="") as fh:
        fh.write("R998,2025-08-10,U001,P001,C001,STORE,2,25000,15000,0.0,COMPLETED,6\n")
    rebuild_manifest(synthetic_env["data_dir"], synthetic_env["csv_files"])

    r_changed = orch.run(generate_charts=False)
    assert r_changed["pipeline_status"] == "STOPPED_AT_CP1"
    assert "CP1" in r_changed["outputs_summary"]["invalidated_checkpoints"]
    assert "CP2" in r_changed["outputs_summary"]["invalidated_checkpoints"]
    # CP1 was re-profiled -> PENDING, while untouched downstream CP2 stays STALE until re-run!
    assert orch.hitl.get_state("CP1")["status"] == "PENDING"
    assert orch.hitl.get_state("CP2")["status"] == "STALE"


def test_69_all_reject_tests_preserve_production_data_and_hitl_state_byte_identical(synthetic_env, tmp_path: Path):
    """Running REJECT & rerun across CP1–CP5 in isolated Demo Mode MUST NEVER touch Production files or HITL state."""
    prod_cfg = PipelineConfig.load()
    tracked_files = [
        prod_cfg.logs_dir / "hitl_state.json",
        prod_cfg.logs_dir / "hitl_history.jsonl",
        prod_cfg.logs_dir / "hitl_audit.log",
        prod_cfg.logs_dir / "latest_run_state.json",
        prod_cfg.processed_dir / "clean.csv",
        prod_cfg.processed_dir / "kpi_summary.csv",
        prod_cfg.reports_dir / "freshfood_analytics_report.md",
    ]
    before_hashes = {p.name: compute_sha256(p) for p in tracked_files if p.exists()}
    before_snap = load_dashboard_snapshot(prod_cfg)

    ctrl = DemoController(synthetic_env["config"], demo_root=tmp_path / "demo_runs_isolation")
    demo_id, _ = _advance_demo_to_cp(ctrl, "CP2")
    ctrl.reject_checkpoint(demo_id, "CP2", "DemoTester", "Kiểm thử từ chối cô lập")
    ctrl.rerun_rejected_stage(demo_id, "CP2", generate_charts=False)

    after_hashes = {p.name: compute_sha256(p) for p in tracked_files if p.exists()}
    after_snap = load_dashboard_snapshot(prod_cfg)
    assert after_hashes == before_hashes
    assert after_snap["hitl_states"] == before_snap["hitl_states"]
    assert after_snap["report_release_state"] == before_snap["report_release_state"]
