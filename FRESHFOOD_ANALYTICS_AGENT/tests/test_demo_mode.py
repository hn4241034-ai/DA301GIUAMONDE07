"""Pytest suite verifying Isolated Demo Mode (CP1-CP5), Production preservation, and UI integration."""

from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src.config import PipelineConfig
from src.data_preparation import compute_sha256
from src.demo_controller import DemoController, DemoModeError
from src.hitl_controller import HITLCheckpointError


def test_51_demo_run_strictly_isolated_from_production_data_and_hitl_history(tmp_path: Path):
    """Demo Run MUST NOT modify raw CSVs, Production KPI outputs, or Production HITL history."""
    prod_cfg = PipelineConfig.load()
    prod_files = [
        prod_cfg.logs_dir / "hitl_state.json",
        prod_cfg.logs_dir / "hitl_history.jsonl",
        prod_cfg.logs_dir / "hitl_audit.log",
        prod_cfg.logs_dir / "latest_run_state.json",
        prod_cfg.processed_dir / "kpi_summary.csv",
        prod_cfg.data_dir / "source_A.csv",
        prod_cfg.data_dir / "units.csv",
    ]
    before_hashes = {str(p): compute_sha256(p) for p in prod_files if p.exists()}

    demo_root = tmp_path / "isolated_demo_runs"
    ctrl = DemoController(prod_cfg, demo_root=demo_root)
    started = ctrl.start_demo_run(generate_charts=False)
    demo_id = started["demo_run_id"]

    assert demo_id.startswith("DEMO-")
    assert started["run_type"] == "DEMO"
    assert (demo_root / demo_id / "demo_meta.json").exists()
    assert (demo_root / demo_id / "logs" / "hitl_history.jsonl").exists()
    assert started["snapshot"]["hitl_states"]["CP1"]["status"] == "PENDING"
    assert started["snapshot"]["report_release_state"] == "PENDING APPROVAL"

    # Every Production file MUST remain 100% byte-identical
    after_hashes = {str(p): compute_sha256(p) for p in prod_files if p.exists()}
    assert after_hashes == before_hashes


def test_52_demo_cannot_skip_checkpoint_or_auto_approve_pending(synthetic_env, tmp_path: Path):
    """Demo Mode cannot bypass PENDING checkpoints, cannot skip CP1->CP2, and never auto-approves."""
    cfg = synthetic_env["config"]
    ctrl = DemoController(cfg, demo_root=tmp_path / "demo_runs")
    started = ctrl.start_demo_run(generate_charts=False)
    demo_id = started["demo_run_id"]
    demo_cfg = ctrl.get_demo_config(demo_id)

    assert started["orchestrator_result"]["pipeline_status"] == "STOPPED_AT_CP1"
    assert started["snapshot"]["hitl_states"]["CP1"]["status"] == "PENDING"
    assert not (demo_cfg.processed_dir / "clean.csv").exists()

    # Running next stage without approving CP1 MUST stay halted at CP1
    res_again = ctrl.run_next_stage(demo_id, generate_charts=False)
    assert res_again["orchestrator_result"]["pipeline_status"] == "STOPPED_AT_CP1"
    assert res_again["snapshot"]["hitl_states"]["CP1"]["status"] == "PENDING"
    assert not (demo_cfg.processed_dir / "clean.csv").exists()

    # Attempting to skip CP1 and approve CP2 MUST fail
    with pytest.raises(HITLCheckpointError):
        ctrl.approve_checkpoint(demo_id, "CP2", "Presenter", "Trying to skip CP1")


def test_53_demo_full_end_to_end_cp1_to_cp5_release_flow_and_cp5_gate(synthetic_env, tmp_path: Path):
    """Verify full 12-step Demo flow from Ingestion to Released Report with strict CP1-CP5 gating."""
    cfg = synthetic_env["config"]
    ctrl = DemoController(cfg, demo_root=tmp_path / "demo_runs")

    # 1. Start Demo -> Ingestion & Profiling -> stops at CP1 (PENDING)
    s1 = ctrl.start_demo_run(generate_charts=False)
    demo_id = s1["demo_run_id"]
    assert s1["orchestrator_result"]["pipeline_status"] == "STOPPED_AT_CP1"

    # 2. Approve CP1 -> Data Cleaning -> stops at CP2 (PENDING)
    ctrl.approve_checkpoint(demo_id, "CP1", "Presenter", "CP1 profiling verified")
    s2 = ctrl.run_next_stage(demo_id, generate_charts=False)
    assert s2["orchestrator_result"]["pipeline_status"] == "STOPPED_AT_CP2"
    assert s2["snapshot"]["reconciliation"] is not None

    # 3. Approve CP2 -> Integration & EDA -> stops at CP3 (PENDING)
    ctrl.approve_checkpoint(demo_id, "CP2", "Presenter", "CP2 cleaning verified")
    s3 = ctrl.run_next_stage(demo_id, generate_charts=False)
    assert s3["orchestrator_result"]["pipeline_status"] == "STOPPED_AT_CP3"
    assert s3["snapshot"]["eda_stats"] is not None

    # 4. Approve CP3 -> KPI & Diagnostic -> stops at CP4 (PENDING)
    ctrl.approve_checkpoint(demo_id, "CP3", "Presenter", "CP3 EDA verified")
    s4 = ctrl.run_next_stage(demo_id, generate_charts=False)
    assert s4["orchestrator_result"]["pipeline_status"] == "STOPPED_AT_CP4"
    assert s4["snapshot"]["diag_decomp"] is not None

    # 5. Approve CP4 -> Draft Report (DRAFT – NOT APPROVED) -> stops at CP5 (PENDING)
    ctrl.approve_checkpoint(demo_id, "CP4", "Presenter", "CP4 KPI & Diagnostic verified")
    s5 = ctrl.run_next_stage(demo_id, generate_charts=False)
    assert s5["orchestrator_result"]["pipeline_status"] == "STOPPED_AT_CP5"
    assert s5["snapshot"]["hitl_states"]["CP5"]["status"] == "PENDING"
    assert s5["snapshot"]["report_release_state"] == "DRAFT – NOT APPROVED"
    assert "DRAFT – NOT APPROVED" in s5["snapshot"]["reports"]["final_report"]

    # 6. Approve CP5 -> status becomes APPROVED (NOT yet RELEASED until release stage runs)
    ctrl.approve_checkpoint(demo_id, "CP5", "Presenter", "CP5 final report approved")
    snap_pre_release = ctrl.load_demo_snapshot(demo_id)
    assert snap_pre_release["hitl_states"]["CP5"]["status"] == "APPROVED"
    assert snap_pre_release["report_release_state"] == "APPROVED"

    # 7. Run release stage -> Official Report marked RELEASED
    s6 = ctrl.run_next_stage(demo_id, generate_charts=False)
    assert s6["orchestrator_result"]["pipeline_status"] == "RELEASED"
    assert s6["snapshot"]["report_release_state"] == "RELEASED"
    assert "DRAFT – NOT APPROVED" not in s6["snapshot"]["reports"]["final_report"]
    assert s6["meta"]["status"] == "COMPLETED"


def test_54_demo_reject_records_reason_halts_flow_and_resets_downstream(synthetic_env, tmp_path: Path):
    """Rejecting a checkpoint in Demo Mode requires a reason, halts flow, and blocks advancement."""
    cfg = synthetic_env["config"]
    ctrl = DemoController(cfg, demo_root=tmp_path / "demo_runs")
    s1 = ctrl.start_demo_run(generate_charts=False)
    demo_id = s1["demo_run_id"]
    ctrl.approve_checkpoint(demo_id, "CP1", "Presenter", "CP1 OK")
    ctrl.run_next_stage(demo_id, generate_charts=False)  # stops at CP2

    # Empty rejection reason MUST be refused
    with pytest.raises(HITLCheckpointError):
        ctrl.reject_checkpoint(demo_id, "CP2", "Presenter", "")

    dec = ctrl.reject_checkpoint(demo_id, "CP2", "Presenter", "Cần rà soát lại tỷ lệ quarantine")
    assert dec["status"] == "REJECTED"
    assert dec["reason"] == "Cần rà soát lại tỷ lệ quarantine"

    # Attempting to advance pipeline while CP2 is REJECTED MUST stay halted at CP2
    s_blocked = ctrl.run_next_stage(demo_id, generate_charts=False)
    assert s_blocked["orchestrator_result"]["pipeline_status"] == "STOPPED_AT_CP2"
    assert s_blocked["snapshot"]["hitl_states"]["CP2"]["status"] == "REJECTED"
    assert s_blocked["snapshot"]["eda_stats"] is None


def test_55_demo_can_end_and_start_fresh_demo_run_independently(synthetic_env, tmp_path: Path):
    """Ending a Demo Run locks it cleanly and allows starting a brand-new independent Demo Run."""
    cfg = synthetic_env["config"]
    ctrl = DemoController(cfg, demo_root=tmp_path / "demo_runs")

    r1 = ctrl.start_demo_run(generate_charts=False)
    id1 = r1["demo_run_id"]
    ended = ctrl.end_demo_run(id1)
    assert ended["status"] == "ENDED"

    with pytest.raises(DemoModeError):
        ctrl.run_next_stage(id1, generate_charts=False)

    r2 = ctrl.start_demo_run(generate_charts=False)
    id2 = r2["demo_run_id"]
    assert id2 != id1
    assert id2.startswith("DEMO-")
    assert r2["snapshot"]["hitl_states"]["CP1"]["status"] == "PENDING"

    listed_ids = [r["demo_run_id"] for r in ctrl.list_demo_runs()]
    assert id1 in listed_ids and id2 in listed_ids


def test_56_demo_mode_ui_apptest_opens_renders_and_returns_without_mutating_production():
    """Verify Start Demo button in Streamlit UI opens Demo Mode cleanly and never touches Production logs."""
    prod_cfg = PipelineConfig.load()
    tracked = [
        prod_cfg.logs_dir / "hitl_state.json",
        prod_cfg.logs_dir / "hitl_history.jsonl",
        prod_cfg.logs_dir / "hitl_audit.log",
    ]
    before_hashes = {p.name: compute_sha256(p) for p in tracked if p.exists()}

    app_path = Path(__file__).resolve().parent.parent / "app.py"
    at = AppTest.from_file(str(app_path), default_timeout=25)
    at.run()
    assert not at.exception

    # Click "Start Demo" button on Overview
    start_btn = next(b for b in at.main.button if b.key == "overview_start_demo_btn")
    start_btn.click().run()
    assert not at.exception
    assert at.session_state["demo_mode_active"] is True

    # Confirm DEMO MODE ribbon and Start Demo trigger button are rendered
    demo_md = "\n".join(m.value or "" for m in at.main.markdown)
    assert "DEMO MODE" in demo_md
    assert any(b.key == "demo_start_btn" for b in at.main.button)

    # Click Exit Demo -> confirmation dialog appears -> confirm "Thoát Demo"
    exit_btn = next(b for b in at.main.button if b.key == "demo_exit_btn")
    exit_btn.click().run()
    assert not at.exception
    confirm_md = "\n".join(m.value or "" for m in at.main.markdown)
    assert "Bạn có chắc chắn muốn kết thúc phiên Demo và quay lại môi trường Production?" in confirm_md
    assert any(b.key == "demo_exit_cancel_btn" for b in at.main.button)
    confirm_btn = next(b for b in at.main.button if b.key == "demo_exit_confirm_btn")
    confirm_btn.click().run()
    assert not at.exception
    assert at.session_state["demo_mode_active"] is False
    assert at.session_state["app_environment"] == "PRODUCTION"
    post_md = "\n".join(m.value or "" for m in at.main.markdown)
    assert "Đã thoát Demo. Hệ thống đã trở về môi trường Production." in post_md

    # Production HITL files remain byte-identical
    after_hashes = {p.name: compute_sha256(p) for p in tracked if p.exists()}
    assert after_hashes == before_hashes


def test_57_stale_profiling_report_pending_text_synced_when_cp1_approved_and_resume_reuses_run_id(synthetic_env, tmp_path: Path):
    """CP1 APPROVED must override stale report 'CP1 = PENDING' text in UI view, and Resume must reuse exact Demo Run ID without re-running Profiling."""
    from src.ui_service import format_report_with_live_checkpoint_status

    cfg = synthetic_env["config"]
    ctrl = DemoController(cfg, demo_root=tmp_path / "demo_runs")
    s1 = ctrl.start_demo_run(generate_charts=False)
    demo_id = s1["demo_run_id"]
    assert s1["orchestrator_result"]["run_id"] == demo_id

    # Simulate an older report file on disk that had the stale phrase 'Trạng thái checkpoint hiện tại: **`CP1 = PENDING`**'
    demo_cfg = ctrl.get_demo_config(demo_id)
    stale_md = (
        "# BÁO CÁO DATA PROFILING (TRÌNH DUYỆT CP1)\n\n"
        "- Trạng thái checkpoint hiện tại: **`CP1 = PENDING`** (chờ người dùng phê duyệt).\n"
    )
    (demo_cfg.reports_dir / "profiling_report.md").write_text(stale_md, encoding="utf-8")

    # Approve CP1 explicitly
    dec = ctrl.approve_checkpoint(demo_id, "CP1", "Người trình diễn", "CP1 hợp lệ")
    snap = ctrl.load_demo_snapshot(demo_id)
    assert snap["hitl_states"]["CP1"]["status"] == "APPROVED"

    # Rendered report MUST distinguish snapshot vs current live status and NOT show CP1=PENDING as current
    synced = format_report_with_live_checkpoint_status(
        snap["reports"]["profiling"], "CP1", snap["hitl_states"]["CP1"]
    )
    assert "Trạng thái tại thời điểm tạo báo cáo (Snapshot)" in synced
    assert "`CP1 = APPROVED`" in synced
    assert "Người trình diễn" in synced
    assert "Trạng thái checkpoint hiện tại: **`CP1 = PENDING`**" not in synced

    # Resume Demo Run -> MUST reuse exact Demo Run ID and MUST NOT re-run DATA_PROFILING
    s2 = ctrl.run_next_stage(demo_id, generate_charts=False)
    assert s2["orchestrator_result"]["run_id"] == demo_id
    executed = [st["stage"] for st in s2["orchestrator_result"]["stages"]]
    assert "DATA_PROFILING" not in executed
    assert "DATA_CLEANING_AND_VALIDATION" in executed
    assert s2["snapshot"]["hitl_states"]["CP1"]["timestamp"] == dec["timestamp"]
    assert s2["snapshot"]["hitl_states"]["CP2"]["status"] == "PENDING"


def test_58_cp2_cannot_be_approved_before_data_cleaning_completes(synthetic_env, tmp_path: Path):
    """CP2 MUST NOT be approvable after CP1=APPROVED until Data Cleaning & Validation outputs exist and pass."""
    cfg = synthetic_env["config"]
    ctrl = DemoController(cfg, demo_root=tmp_path / "demo_runs")
    s1 = ctrl.start_demo_run(generate_charts=False)
    demo_id = s1["demo_run_id"]

    # Approve CP1, but do NOT run Data Cleaning yet
    ctrl.approve_checkpoint(demo_id, "CP1", "Presenter", "CP1 OK")
    demo_cfg = ctrl.get_demo_config(demo_id)
    assert not (demo_cfg.processed_dir / "clean.csv").exists()

    # Approving CP2 before Data Cleaning MUST fail cleanly
    with pytest.raises(HITLCheckpointError, match="clean.csv"):
        ctrl.approve_checkpoint(demo_id, "CP2", "Presenter", "Premature CP2 approval")

    # After Data Cleaning completes, CP2 stays PENDING (not auto-approved) and becomes eligible
    s2 = ctrl.run_next_stage(demo_id, generate_charts=False)
    assert s2["orchestrator_result"]["pipeline_status"] == "STOPPED_AT_CP2"
    assert s2["snapshot"]["hitl_states"]["CP2"]["status"] == "PENDING"
    for fname in ("clean.csv", "quarantine.csv", "duplicates.csv", "reconciliation_audit.json"):
        assert (demo_cfg.processed_dir / fname).exists()
    assert (demo_cfg.reports_dir / "data_validation_report.md").exists()

    # Now explicit human CP2 approval succeeds
    dec2 = ctrl.approve_checkpoint(demo_id, "CP2", "Presenter", "CP2 verified after cleaning")
    assert dec2["status"] == "APPROVED"


def test_59_demo_approve_cp1_auto_runs_cleaning_and_unlocks_cp2_immediately(synthetic_env, tmp_path: Path):
    """Approving CP1 via approve_and_advance immediately runs Data Cleaning, emits data_validation_report.md, and unlocks CP2 (PENDING)."""
    cfg = synthetic_env["config"]
    ctrl = DemoController(cfg, demo_root=tmp_path / "demo_runs")
    s1 = ctrl.start_demo_run(generate_charts=False)
    demo_id = s1["demo_run_id"]
    demo_cfg = ctrl.get_demo_config(demo_id)
    assert not (demo_cfg.reports_dir / "data_validation_report.md").exists()

    out = ctrl.approve_and_advance(demo_id, "CP1", "Người trình diễn", "CP1 hợp lệ", generate_charts=False)
    assert out["decision"]["status"] == "APPROVED"
    nxt = out["next_stage"]
    assert nxt["orchestrator_result"]["run_id"] == demo_id
    assert nxt["orchestrator_result"]["pipeline_status"] == "STOPPED_AT_CP2"

    # Data Cleaning artifacts & CP2 report MUST now exist and CP2 MUST stay PENDING (ready for user APPROVE/REJECT)
    for fname in ("clean.csv", "quarantine.csv", "duplicates.csv", "reconciliation_audit.json"):
        assert (demo_cfg.processed_dir / fname).exists()
    assert (demo_cfg.reports_dir / "data_validation_report.md").exists()
    snap = nxt["snapshot"]
    assert snap["hitl_states"]["CP1"]["status"] == "APPROVED"
    assert snap["hitl_states"]["CP2"]["status"] == "PENDING"
    assert snap["reports"]["data_validation"] is not None
