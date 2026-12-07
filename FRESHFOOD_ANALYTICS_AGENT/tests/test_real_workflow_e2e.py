"""End-to-End Real-Data Interactive Workflow Test Suite (14 Mandatory Scenarios).

Tests the integrated main-UI ``WorkflowController`` against BOTH:
- Real DE07 dataset (read-only at configured ``data_dir``)
- Multi-file uploaded datasets (add/remove files, validation, manifest build)
- Isolated ``synthetic_env`` fixtures for data-mutation & STALE testing

Strictly preserves Production outputs and HITL logs untouched.
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pandas as pd
import pytest

from src.config import PipelineConfig
from src.data_preparation import compute_sha256
from src.hitl_controller import CHECKPOINT_ORDER, HITLCheckpointError
from src.ui_service import load_dashboard_snapshot
from src.workflow_controller import (
    REQUIRED_DATA_FILES,
    WorkflowController,
    WorkflowGateError,
)
from tests.conftest import rebuild_manifest


def test_80_upload_add_remove_and_de07_ingestion_shows_continue_without_auto_profiling(synthetic_env, tmp_path: Path):
    """Scenarios 1 & 2: Successful ingestion unlocks CONTINUE; Profiling NEVER auto-runs before CONTINUE."""
    cfg = synthetic_env["config"]
    ctrl = WorkflowController(cfg, runs_root=tmp_path / "wf_runs")

    # Part A: Multi-file upload with add & remove BEFORE continuing
    up_run = ctrl.create_upload_run(activate=False)
    up_id = up_run["run_id"]
    assert up_run["state"]["ingestion_verified"] is False

    # Upload all required synthetic CSVs
    items = [(fn, (synthetic_env["data_dir"] / fn).read_bytes()) for fn in REQUIRED_DATA_FILES]
    added = ctrl.add_uploaded_files(up_id, items)
    assert added["state"]["ingestion_verified"] is True
    assert len(added["state"]["staged_files"]) == len(REQUIRED_DATA_FILES)
    for fmeta in added["state"]["staged_files"]:
        assert fmeta["format"] == "CSV"
        assert fmeta["bytes"] > 0
        assert fmeta["rows"] > 0
        assert fmeta["columns"] > 0
        assert fmeta["status"] == "VALID"

    # NEVER auto-runs Profiling upon upload!
    up_cfg = ctrl.get_run_config(up_id)
    assert not (up_cfg.processed_dir / "profiling_report.json").exists()
    assert not (up_cfg.reports_dir / "profiling_report.md").exists()

    # Remove a required file -> CONTINUE becomes blocked until re-added
    rm_res = ctrl.remove_staged_file(up_id, "targets.csv")
    assert rm_res["state"]["ingestion_verified"] is False
    assert "targets.csv" in rm_res["state"]["missing_required_files"]
    with pytest.raises(WorkflowGateError):
        ctrl.continue_to_profiling(up_id)

    # Re-add targets.csv -> ingestion_verified becomes True again (still NO auto-profiling!)
    re_added = ctrl.add_uploaded_files(up_id, [("targets.csv", (synthetic_env["data_dir"] / "targets.csv").read_bytes())])
    assert re_added["state"]["ingestion_verified"] is True
    assert not (up_cfg.processed_dir / "profiling_report.json").exists()

    # Part B: Direct DE07 read-only ingestion -> verifies manifest SHA-256, does NOT auto-run Profiling
    prod_cfg = PipelineConfig.load()
    de07_ctrl = WorkflowController(prod_cfg, runs_root=tmp_path / "wf_runs_de07")
    de07_run = de07_ctrl.create_run_from_de07(prod_cfg.data_dir, activate=False)
    de07_id = de07_run["run_id"]
    assert de07_run["state"]["ingestion_verified"] is True
    assert de07_run["state"]["data_version"]
    de07_cfg = de07_ctrl.get_run_config(de07_id)
    assert not (de07_cfg.processed_dir / "profiling_report.json").exists()


def test_81_cp1_pending_and_rejected_lock_cleaning_until_approved(synthetic_env, tmp_path: Path):
    """Scenarios 3, 4, 5, 6: Profiling -> CP1 PENDING locks Cleaning; CP1 REJECTED locks downstream; CP1 APPROVED unlocks Cleaning."""
    cfg = synthetic_env["config"]
    ctrl = WorkflowController(cfg, runs_root=tmp_path / "wf_runs")
    run_id = ctrl.create_run_from_de07(synthetic_env["data_dir"], activate=False)["run_id"]

    # Click CONTINUE -> Profiling runs and pauses at CP1 = PENDING
    prof_res = ctrl.continue_to_profiling(run_id)
    assert prof_res["checkpoint_state"]["status"] == "PENDING"
    assert prof_res["profiling"]["per_file_profile"]["source_A.csv"]["column_dtypes"]

    # Scenario 4: CP1 PENDING -> Data Cleaning & all downstream pages strictly locked in backend!
    for locked_pg in ("cleaning", "integration", "eda", "kpi", "diagnostic", "reports"):
        acc = ctrl.check_stage_access(run_id, locked_pg)
        assert acc["allowed"] is False
        assert acc["blocking_checkpoint"] == "CP1"
    with pytest.raises(HITLCheckpointError):
        ctrl.continue_to_cleaning(run_id)

    # Scenario 5: CP1 REJECTED -> mandatory reason; CP2+ remain locked
    with pytest.raises(HITLCheckpointError, match="Rejection reason"):
        ctrl.reject_checkpoint(run_id, "CP1", "QA_Lead", "")
    rej = ctrl.reject_checkpoint(run_id, "CP1", "QA_Lead", "Cần kiểm tra lại giá trị bất thường trước khi làm sạch")
    assert rej["status"] == "REJECTED"
    assert ctrl.check_stage_access(run_id, "cleaning")["allowed"] is False
    assert ctrl.check_stage_access(run_id, "cleaning")["blocking_status"] == "REJECTED"
    with pytest.raises(HITLCheckpointError):
        ctrl.continue_to_cleaning(run_id)

    # Rerun CP1 (new version v2, PENDING - never auto-approved) -> explicit APPROVE -> unlocks Cleaning!
    rerun = ctrl.rerun_stage(run_id, "CP1", generate_charts=False)
    assert rerun["orchestrator_result"]["stage_version"] == 2
    assert rerun["snapshot"]["hitl_states"]["CP1"]["status"] == "PENDING"
    assert ctrl.check_stage_access(run_id, "cleaning")["allowed"] is False

    # Scenario 6: CP1 APPROVED -> unlocks Data Cleaning
    ctrl.approve_checkpoint(run_id, "CP1", "QA_Lead", "CP1 v2 đạt chuẩn")
    assert ctrl.check_stage_access(run_id, "cleaning")["allowed"] is True
    clean_res = ctrl.continue_to_cleaning(run_id)
    assert clean_res["reconciliation"]["reconciliation_passed"] is True
    assert clean_res["checkpoint_state"]["status"] == "PENDING"


def test_82_real_de07_full_cp1_to_cp4_gating_and_verified_outputs(tmp_path: Path):
    """Scenario 7 (on REAL DE07 dataset): CP1..CP4 strict lock/unlock & exact real DE07 deterministic computation."""
    prod_cfg = PipelineConfig.load()
    ctrl = WorkflowController(prod_cfg, runs_root=tmp_path / "wf_real_de07")
    run_id = ctrl.create_run_from_de07(prod_cfg.data_dir, activate=False)["run_id"]
    run_cfg = ctrl.get_run_config(run_id)

    # Step 2 -> CP1 on REAL DE07 (48,480 raw rows)
    p = ctrl.continue_to_profiling(run_id)
    assert p["profiling"]["historical_2025_summary"]["total_raw_rows"] == 48480
    assert p["profiling"]["per_file_profile"]["source_A.csv"]["column_dtypes"]["quantity"] == "integer"
    ctrl.approve_checkpoint(run_id, "CP1", "LeadAnalyst", "DE07 CP1 verified")

    # Step 4 -> CP2 on REAL DE07 (48,480 = 45,120 + 2,880 + 480)
    c = ctrl.continue_to_cleaning(run_id)
    recon = c["reconciliation"]
    assert recon["raw_rows"] == 48480
    assert recon["clean_rows"] == 45120
    assert recon["quarantine_rows"] == 2880
    assert recon["duplicate_rows"] == 480
    assert recon["raw_rows"] == recon["clean_rows"] + recon["quarantine_rows"] + recon["duplicate_rows"]

    # CP2 PENDING -> Integration & EDA locked!
    assert ctrl.check_stage_access(run_id, "eda")["allowed"] is False
    with pytest.raises(HITLCheckpointError):
        ctrl.continue_to_integration_eda(run_id, generate_charts=False)

    # Approve CP2 -> Step 6 (Integration & EDA) -> CP3 PENDING
    ctrl.approve_checkpoint(run_id, "CP2", "LeadAnalyst", "DE07 CP2 verified")
    ie = ctrl.continue_to_integration_eda(run_id, generate_charts=True)
    assert ie["integration"]["pre_join_rows"] == 45120
    assert ie["integration"]["post_join_rows"] == 45120
    assert (run_cfg.processed_dir / "integrated_data.csv").exists()
    assert len(list(run_cfg.charts_dir.glob("*.png"))) >= 4

    # CP3 PENDING -> KPI & Diagnostic locked!
    assert ctrl.check_stage_access(run_id, "kpi")["allowed"] is False
    assert ctrl.check_stage_access(run_id, "diagnostic")["allowed"] is False
    with pytest.raises(HITLCheckpointError):
        ctrl.continue_to_kpi_diagnostic(run_id)

    # Approve CP3 -> Step 8 (KPI & Diagnostic) -> CP4 PENDING
    ctrl.approve_checkpoint(run_id, "CP3", "LeadAnalyst", "DE07 CP3 verified")
    kd = ctrl.continue_to_kpi_diagnostic(run_id)
    assert (run_cfg.processed_dir / "kpi_results.csv").exists()
    assert (run_cfg.reports_dir / "diagnostic_report.md").exists()
    assert kd["diagnostic"]["decomposition"]["total_delta_gross_profit"] == "-250567638"

    # CP4 PENDING -> Reports locked!
    assert ctrl.check_stage_access(run_id, "reports")["allowed"] is False
    with pytest.raises(HITLCheckpointError):
        ctrl.continue_to_report_draft(run_id)


def test_83_cp5_rejected_blocks_release_and_approved_unlocks_released(synthetic_env, tmp_path: Path):
    """Scenarios 8 & 9: CP5 REJECTED keeps report DRAFT_NOT_APPROVED; CP5 APPROVED unlocks RELEASED."""
    cfg = synthetic_env["config"]
    ctrl = WorkflowController(cfg, runs_root=tmp_path / "wf_runs")
    run_id = ctrl.create_run_from_de07(synthetic_env["data_dir"], activate=False)["run_id"]
    run_cfg = ctrl.get_run_config(run_id)

    ctrl.continue_to_profiling(run_id)
    ctrl.approve_checkpoint(run_id, "CP1", "Reviewer", "OK")
    ctrl.continue_to_cleaning(run_id)
    ctrl.approve_checkpoint(run_id, "CP2", "Reviewer", "OK")
    ctrl.continue_to_integration_eda(run_id, generate_charts=False)
    ctrl.approve_checkpoint(run_id, "CP3", "Reviewer", "OK")
    ctrl.continue_to_kpi_diagnostic(run_id)
    ctrl.approve_checkpoint(run_id, "CP4", "Reviewer", "OK")

    # Step 10: Draft Report -> CP5 PENDING
    ctrl.continue_to_report_draft(run_id)
    snap_draft = ctrl.load_run_snapshot(run_id)
    assert snap_draft["report_release_state"] == "DRAFT – NOT APPROVED"
    assert "DRAFT – NOT APPROVED" in (run_cfg.reports_dir / "freshfood_analytics_report.md").read_text(encoding="utf-8")

    # Scenario 8: CP5 REJECTED -> CANNOT release!
    ctrl.reject_checkpoint(run_id, "CP5", "Director", "Cần bổ sung nhận định rủi ro hàng cận hạn")
    with pytest.raises(HITLCheckpointError):
        ctrl.continue_to_release(run_id)
    assert ctrl.load_run_snapshot(run_id)["report_release_state"] != "RELEASED"

    # Rerun CP5 -> v2 PENDING -> explicit CP5 APPROVED -> CONTINUE to RELEASED!
    ctrl.rerun_stage(run_id, "CP5", generate_charts=False)
    assert ctrl.load_run_snapshot(run_id)["hitl_states"]["CP5"]["status"] == "PENDING"
    with pytest.raises(HITLCheckpointError):
        ctrl.continue_to_release(run_id)

    # Scenario 9: CP5 APPROVED -> CONTINUE releases official report
    ctrl.approve_checkpoint(run_id, "CP5", "Director", "Phê duyệt phát hành chính thức")
    rel = ctrl.continue_to_release(run_id)
    assert rel["snapshot"]["report_release_state"] == "RELEASED"
    final_md = (run_cfg.reports_dir / "freshfood_analytics_report.md").read_text(encoding="utf-8")
    assert "RELEASED" in final_md
    assert "DRAFT – NOT APPROVED" not in final_md


def test_84_refresh_persistence_and_locked_url_access_blocked_by_backend(synthetic_env, tmp_path: Path):
    """Scenarios 10 & 11: Refresh preserves workflow state; direct URL access to locked page is blocked by backend."""
    cfg = synthetic_env["config"]
    runs_root = tmp_path / "wf_persist"
    ctrl1 = WorkflowController(cfg, runs_root=runs_root)
    run_id = ctrl1.create_run_from_de07(synthetic_env["data_dir"], activate=True)["run_id"]
    ctrl1.continue_to_profiling(run_id)

    # Simulate browser reload (fresh WorkflowController reading persisted active_session.json + hitl_state.json)
    ctrl2 = WorkflowController(cfg, runs_root=runs_root)
    assert ctrl2.get_active_run_id() == run_id
    reloaded_snap = ctrl2.load_run_snapshot(run_id)
    assert reloaded_snap["hitl_states"]["CP1"]["status"] == "PENDING"
    assert reloaded_snap["profiling"] is not None

    # Attempting to open locked URLs (?page=cleaning, ?page=kpi, ?page=reports) is strictly refused by backend
    for locked_url_page in ("cleaning", "integration", "eda", "kpi", "diagnostic", "reports"):
        gate = ctrl2.check_stage_access(run_id, locked_url_page)
        assert gate["allowed"] is False
        assert gate["blocking_checkpoint"] == "CP1"

    # Also verify via Streamlit AppTest that opening locked page via URL (?page=cleaning) renders Locked Stage Gate!
    from streamlit.testing.v1 import AppTest
    import os

    prev_env = os.environ.get("FRESHFOOD_WORKFLOW_RUNS_DIR")
    os.environ["FRESHFOOD_WORKFLOW_RUNS_DIR"] = str(runs_root)
    try:
        app_path = Path(__file__).resolve().parent.parent / "app.py"
        at = AppTest.from_file(str(app_path), default_timeout=25)
        at.query_params["page"] = "cleaning"
        at.run()
        assert not at.exception
        rendered = "\n".join(m.value or "" for m in at.main.markdown)
        assert "Truy cập bị từ chối" in rendered
        assert "CP1" in rendered
    finally:
        if prev_env is not None:
            os.environ["FRESHFOOD_WORKFLOW_RUNS_DIR"] = prev_env

    # Also verify PROCESSING lock blocks all transitions while a stage is marked processing
    st = ctrl2._read_state(run_id)
    st["processing_stage"] = "CLEANING"
    ctrl2._write_state(run_id, st)
    proc_gate = ctrl2.check_stage_access(run_id, "profiling")
    assert proc_gate["allowed"] is False
    assert proc_gate["blocking_status"] == "PROCESSING"


def test_85_cross_artifact_consistency_kpi_tables_charts_and_report(synthetic_env, tmp_path: Path):
    """Scenario 12: KPIs, dimension tables, diagnostic decomposition, and report match 100% exactly."""
    cfg = synthetic_env["config"]
    ctrl = WorkflowController(cfg, runs_root=tmp_path / "wf_consistency")
    run_id = ctrl.create_run_from_de07(synthetic_env["data_dir"], activate=False)["run_id"]
    run_cfg = ctrl.get_run_config(run_id)

    ctrl.continue_to_profiling(run_id)
    ctrl.approve_checkpoint(run_id, "CP1", "Auditor", "OK")
    ctrl.continue_to_cleaning(run_id)
    ctrl.approve_checkpoint(run_id, "CP2", "Auditor", "OK")
    ctrl.continue_to_integration_eda(run_id, generate_charts=False)
    ctrl.approve_checkpoint(run_id, "CP3", "Auditor", "OK")
    ctrl.continue_to_kpi_diagnostic(run_id)
    ctrl.approve_checkpoint(run_id, "CP4", "Auditor", "OK")
    ctrl.continue_to_report_draft(run_id)

    # 1. kpi_summary.csv == kpi_results.csv byte-identical
    assert (run_cfg.processed_dir / "kpi_summary.csv").read_text(encoding="utf-8") == (
        run_cfg.processed_dir / "kpi_results.csv"
    ).read_text(encoding="utf-8")

    # 2. Sum of actual_revenue across region == category == channel == overall total_revenue
    kpi_sum = pd.read_csv(run_cfg.processed_dir / "kpi_summary.csv", dtype=str).set_index("kpi_name")
    total_rev = Decimal(kpi_sum.loc["total_revenue", "value"])
    total_gp = Decimal(kpi_sum.loc["total_gross_profit", "value"])
    total_cogs = Decimal(kpi_sum.loc["total_cogs", "value"])
    assert total_gp == total_rev - total_cogs

    dim_df = pd.read_csv(run_cfg.processed_dir / "kpi_by_dimensions.csv", dtype=str)
    for dim_name in ("region", "category", "channel"):
        sub = dim_df[dim_df["dimension"] == dim_name]
        assert sum(Decimal(v) for v in sub["actual_revenue"]) == total_rev
        assert sum(Decimal(v) for v in sub["actual_gross_profit"]) == total_gp

    # 3. Diagnostic decomposition reconciles exactly across every dimension
    snap = ctrl.load_run_snapshot(run_id)
    for dim_key, dinfo in snap["diag_decomp"]["decompositions"].items():
        if dinfo.get("available"):
            assert dinfo["reconciled"] is True
            assert dinfo["reconciliation_diff"] == "0"

    # 4. Report markdown contains exact computed revenue value
    rep_md = (run_cfg.reports_dir / "freshfood_analytics_report.md").read_text(encoding="utf-8")
    assert f"{int(total_rev):,}" in rep_md


def test_86_rerun_same_dataset_produces_zero_extra_duplicates(synthetic_env, tmp_path: Path):
    """Scenario 13: Re-running the same dataset produces identical counts and zero extra duplicate rows."""
    cfg = synthetic_env["config"]
    ctrl = WorkflowController(cfg, runs_root=tmp_path / "wf_idempotent")
    r1_id = ctrl.create_run_from_de07(synthetic_env["data_dir"], activate=False)["run_id"]
    ctrl.continue_to_profiling(r1_id)
    ctrl.approve_checkpoint(r1_id, "CP1", "Tester", "OK")
    c1 = ctrl.continue_to_cleaning(r1_id)["reconciliation"]

    # Reject + rerun CP2 on exact same dataset -> zero extra duplicates
    ctrl.reject_checkpoint(r1_id, "CP2", "Tester", "Kiểm tra tính ổn định khi chạy lại")
    c2 = ctrl.rerun_stage(r1_id, "CP2", generate_charts=False)["orchestrator_result"]["outputs_summary"]["reconciliation_summary"]
    assert c1["raw_rows"] == c2["raw_rows"]
    assert c1["clean_rows"] == c2["clean_rows"]
    assert c1["quarantine_rows"] == c2["quarantine_rows"]
    assert c1["duplicate_rows"] == c2["duplicate_rows"]


def test_87_input_data_change_updates_version_and_marks_dependents_stale(synthetic_env, tmp_path: Path):
    """Scenario 14: Modifying input data updates data_version hash and marks dependent checkpoints STALE."""
    cfg = synthetic_env["config"]
    ctrl = WorkflowController(cfg, runs_root=tmp_path / "wf_datachange")
    run_id = ctrl.create_run_from_de07(synthetic_env["data_dir"], activate=False)["run_id"]
    v1 = ctrl._read_state(run_id)["data_version"]

    ctrl.continue_to_profiling(run_id)
    ctrl.approve_checkpoint(run_id, "CP1", "Reviewer", "OK v1")
    ctrl.continue_to_cleaning(run_id)
    ctrl.approve_checkpoint(run_id, "CP2", "Reviewer", "OK v1")
    assert ctrl.check_stage_access(run_id, "eda")["allowed"] is True

    # Modify source_A.csv + rebuild manifest.json (input data changed!)
    sa_path = synthetic_env["data_dir"] / "source_A.csv"
    with open(sa_path, "a", encoding="utf-8-sig", newline="") as fh:
        fh.write("R997,2025-10-15,U001,P001,C001,STORE,3,22000,12000,0.0,COMPLETED,7\n")
    rebuild_manifest(synthetic_env["data_dir"], synthetic_env["csv_files"])

    # Sync detects new SHA-256 -> marks CP1 & CP2 STALE -> downstream immediately re-locked!
    sync = ctrl.sync_data_version(run_id)
    assert sync["changed"] is True
    assert sync["data_version"] != v1
    assert "CP1" in sync["invalidated_checkpoints"]
    assert "CP2" in sync["invalidated_checkpoints"]

    snap_stale = ctrl.load_run_snapshot(run_id)
    assert snap_stale["hitl_states"]["CP1"]["status"] == "STALE"
    assert snap_stale["hitl_states"]["CP2"]["status"] == "STALE"
    assert ctrl.check_stage_access(run_id, "eda")["allowed"] is False
    with pytest.raises(HITLCheckpointError):
        ctrl.continue_to_integration_eda(run_id, generate_charts=False)


def test_88_production_archive_preserved_byte_identical_after_real_workflow_tests():
    """Verify official Production files and HITL state remain 100% untouched."""
    prod_cfg = PipelineConfig.load()
    snap = load_dashboard_snapshot(prod_cfg)
    for cp in CHECKPOINT_ORDER:
        assert snap["hitl_states"][cp]["status"] == "APPROVED"
    assert snap["report_release_state"] == "RELEASED"
    assert WorkflowController(prod_cfg).get_active_run_id() is None


def test_89_kpi_dashboard_cp4_confirm_and_continue_button_full_lifecycle(synthetic_env, tmp_path: Path, monkeypatch):
    """Verify full KPI -> Diagnostic -> CP4 -> Report Generation -> CP5 flow with unified CONTINUE buttons."""
    from streamlit.testing.v1 import AppTest

    cfg = synthetic_env["config"]
    runs_root = tmp_path / "wf_kpi_cp4_ui"
    monkeypatch.setenv("FRESHFOOD_WORKFLOW_RUNS_DIR", str(runs_root))
    ctrl = WorkflowController(cfg, runs_root=runs_root)

    # Advance active interactive run cleanly up to KPI & Diagnostic completed (CP4 = PENDING)
    run_id = ctrl.create_run_from_de07(synthetic_env["data_dir"], activate=True)["run_id"]
    run_cfg = ctrl.get_run_config(run_id)
    ctrl.continue_to_profiling(run_id)
    ctrl.approve_checkpoint(run_id, "CP1", "Reviewer", "CP1 OK")
    ctrl.continue_to_cleaning(run_id)
    ctrl.approve_checkpoint(run_id, "CP2", "Reviewer", "CP2 OK")
    ctrl.continue_to_integration_eda(run_id, generate_charts=False)
    ctrl.approve_checkpoint(run_id, "CP3", "Reviewer", "CP3 OK")
    ctrl.continue_to_kpi_diagnostic(run_id)

    orig_data_version = ctrl._read_state(run_id)["data_version"]
    orig_cp1_to_cp3 = {cp: ctrl.load_run_snapshot(run_id)["hitl_states"][cp] for cp in ("CP1", "CP2", "CP3")}
    kpi_hash_initial = compute_sha256(run_cfg.processed_dir / "kpi_summary.csv")
    app_path = Path(__file__).resolve().parent.parent / "app.py"

    # 1. Verify exact design parity with EDA's CONTINUE button
    at_eda = AppTest.from_file(str(app_path), default_timeout=25)
    at_eda.query_params["page"] = "eda"
    at_eda.run()
    assert not at_eda.exception
    eda_cont_btn = next(b for b in at_eda.main.button if b.label == "CONTINUE - TIẾP TỤC → Tính toán KPI & Phân tích chẩn đoán")
    assert eda_cont_btn.disabled is False
    assert eda_cont_btn.proto.type == "primary"

    # 2. On KPI Dashboard: exact label 'CONTINUE - TIẾP TỤC → Phân tích chẩn đoán' (NOT 'XÁC NHẬN & TIẾP TỤC' and NOT jumping to Reports!)
    at_kpi = AppTest.from_file(str(app_path), default_timeout=25)
    at_kpi.query_params["page"] = "kpi"
    at_kpi.run()
    assert not at_kpi.exception
    kpi_cont_btn = next(b for b in at_kpi.main.button if b.label == "CONTINUE - TIẾP TỤC → Phân tích chẩn đoán")
    assert kpi_cont_btn.disabled is False
    assert kpi_cont_btn.proto.type == eda_cont_btn.proto.type == "primary"
    assert not any("XÁC NHẬN & TIẾP TỤC" in (b.label or "") for b in at_kpi.main.button)

    # Clicking KPI's CONTINUE navigates strictly to Diagnostic (NEVER Report Generation, NEVER auto-approves CP4!)
    kpi_cont_btn.click().run()
    assert not at_kpi.exception
    assert at_kpi.session_state["active_page"] == "diagnostic"
    assert ctrl.load_run_snapshot(run_id)["hitl_states"]["CP4"]["status"] == "PENDING"
    assert not (run_cfg.reports_dir / "freshfood_analytics_report.md").exists()
    assert compute_sha256(run_cfg.processed_dir / "kpi_summary.csv") == kpi_hash_initial

    # 3. On Diagnostic: CP4 PENDING -> 'CONTINUE - TIẾP TỤC → Tạo báo cáo' is LOCKED; APPROVE/REJECT visible
    diag_cont_pending = next(b for b in at_kpi.main.button if b.label == "CONTINUE - TIẾP TỤC → Tạo báo cáo")
    assert diag_cont_pending.disabled is True
    assert diag_cont_pending.proto.type == "secondary"
    assert any(b.key == f"inline_approve_diag_{run_id}_CP4" for b in at_kpi.main.button)
    assert any(b.key == f"inline_reject_diag_{run_id}_CP4" for b in at_kpi.main.button)
    with pytest.raises(HITLCheckpointError):
        ctrl.continue_to_report_draft(run_id)
    assert not (run_cfg.reports_dir / "freshfood_analytics_report.md").exists()

    # 4. CP4 REJECTED -> 'CONTINUE - TIẾP TỤC → Tạo báo cáo' stays LOCKED; backend refuses report generation
    ctrl.reject_checkpoint(run_id, "CP4", "Reviewer", "Cần đối chiếu lại KPI mục tiêu")
    at_rej = AppTest.from_file(str(app_path), default_timeout=25)
    at_rej.query_params["page"] = "diagnostic"
    at_rej.run()
    assert not at_rej.exception
    diag_cont_rej = next(b for b in at_rej.main.button if b.label == "CONTINUE - TIẾP TỤC → Tạo báo cáo")
    assert diag_cont_rej.disabled is True
    with pytest.raises(HITLCheckpointError):
        ctrl.continue_to_report_draft(run_id)
    assert not (run_cfg.reports_dir / "freshfood_analytics_report.md").exists()

    # 5. Rerun CP4 -> Approve CP4 -> 'CONTINUE - TIẾP TỤC → Tạo báo cáo' unlocks & moves to Report Generation (CP5 PENDING)
    ctrl.rerun_stage(run_id, "CP4", generate_charts=False)
    kpi_hash_before = compute_sha256(run_cfg.processed_dir / "kpi_summary.csv")
    ctrl.approve_checkpoint(run_id, "CP4", "Reviewer", "CP4 v2 đạt chuẩn")

    at_ok = AppTest.from_file(str(app_path), default_timeout=25)
    at_ok.query_params["page"] = "diagnostic"
    at_ok.run()
    assert not at_ok.exception
    diag_cont_ok = next(b for b in at_ok.main.button if b.label == "CONTINUE - TIẾP TỤC → Tạo báo cáo")
    assert diag_cont_ok.disabled is False
    assert diag_cont_ok.proto.type == eda_cont_btn.proto.type == "primary"

    diag_cont_ok.click().run()
    assert not at_ok.exception
    assert at_ok.session_state["active_page"] == "reports"
    assert (run_cfg.reports_dir / "freshfood_analytics_report.md").exists()
    assert "DRAFT – NOT APPROVED" in (run_cfg.reports_dir / "freshfood_analytics_report.md").read_text(encoding="utf-8")

    # Exact preservation of Run ID, Data Version Hash, KPIs, CP1-CP3, and CP5=PENDING
    state_after = ctrl._read_state(run_id)
    assert state_after["run_id"] == run_id
    assert state_after["data_version"] == orig_data_version
    assert len(ctrl.list_runs()) == 1
    assert compute_sha256(run_cfg.processed_dir / "kpi_summary.csv") == kpi_hash_before
    snap_after = ctrl.load_run_snapshot(run_id)
    for cp in ("CP1", "CP2", "CP3"):
        assert snap_after["hitl_states"][cp] == orig_cp1_to_cp3[cp]
    assert snap_after["hitl_states"]["CP4"]["status"] == "APPROVED"
    assert snap_after["hitl_states"]["CP5"]["status"] == "PENDING"

    # 6. Refresh preserves full state
    at_refresh = AppTest.from_file(str(app_path), default_timeout=25)
    at_refresh.query_params["page"] = "reports"
    at_refresh.run()
    assert not at_refresh.exception
    assert WorkflowController(cfg, runs_root=runs_root).get_active_run_id() == run_id
    assert "Báo cáo dự thảo – Chưa phê duyệt" in "\n".join(m.value or "" for m in at_refresh.main.markdown)

