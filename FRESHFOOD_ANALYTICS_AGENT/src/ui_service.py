"""Backend-to-Frontend service layer for FRESHFOOD_ANALYTICS_AGENT Streamlit UI.

Connects ``app.py`` directly to verified Python backend modules and processed
artifacts without duplicating KPI formulas, fabricating numbers, modifying raw
source files, or auto-approving any HITL checkpoint.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import pandas as pd

from .config import CANONICAL_TRANSACTION_COLUMNS, PipelineConfig
from .data_preparation import (
    load_schema_mapping,
    run_replay_idempotency_test,
    verify_manifest_and_files,
)
from .hitl_controller import CHECKPOINT_DESCRIPTIONS, CHECKPOINT_ORDER, HITLController
from .logging_config import setup_loggers
from .pipeline_orchestrator import PipelineOrchestrator

try:
    from docx import Document as DocxDocument
    from docx.shared import Pt, RGBColor
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False


CHART_METADATA: Dict[str, Dict[str, str]] = {
    "hist_shelf_days_remaining.png": {
        "group": "EDA",
        "title": "Phân bố số ngày còn hạn sử dụng",
        "unit": "Trục X: số ngày còn hạn; Trục Y: số lượng giao dịch",
        "period": "Năm 2025 (01/2025 – 12/2025)",
        "source": "data/processed/integrated.parquet (39,834 giao dịch hoàn tất)",
        "note": "Đường nét đứt đỏ đánh dấu ngưỡng hàng cận hạn <= 3 ngày theo Từ điển dữ liệu.",
    },
    "box_quantity_by_category.png": {
        "group": "EDA",
        "title": "Số lượng sản phẩm theo nhóm hàng",
        "unit": "Trục X: nhóm hàng; Trục Y: số lượng sản phẩm trên mỗi giao dịch",
        "period": "Năm 2025 (01/2025 – 12/2025)",
        "source": "data/processed/integrated.parquet (39,834 giao dịch hoàn tất)",
        "note": "Toàn bộ giá trị ngoại lai hợp lệ (74 giao dịch hoàn tất / 87 giao dịch sạch) chỉ gắn cờ, tuyệt đối không xóa.",
    },
    "line_monthly_revenue_gp.png": {
        "group": "EDA",
        "title": "Xu hướng doanh thu theo tháng và lợi nhuận gộp theo tháng",
        "unit": "Trục X: tháng (năm 2025); Trục Y: triệu VND",
        "period": "12 tháng năm 2025 (01/2025 – 12/2025)",
        "source": "data/processed/integrated.parquet",
        "note": "Quan sát sự suy giảm rõ rệt của lợi nhuận gộp trong các tháng Quý 4 (10/2025 – 12/2025).",
    },
    "scatter_discount_vs_tx_margin.png": {
        "group": "EDA",
        "title": "Mối tương quan giữa tỷ lệ giảm giá và biên lợi nhuận gộp",
        "unit": "Trục X: tỷ lệ giảm giá (0–1); Trục Y: biên lợi nhuận gộp cấp giao dịch",
        "period": "Năm 2025 (01/2025 – 12/2025)",
        "source": "data/processed/integrated.parquet (39,834 cặp quan sát hợp lệ)",
        "note": "Phân biệt rõ biên lợi nhuận gộp cấp giao dịch với biên lợi nhuận gộp tổng hợp.",
    },
    "kpi_monthly_actual_vs_target.png": {
        "group": "KPI",
        "title": "Doanh thu thực tế và mục tiêu theo tháng",
        "unit": "Triệu VND",
        "period": "12 tháng năm 2025 (01/2025 – 12/2025)",
        "source": "data/processed/kpi_by_dimensions.csv (đối soát targets.csv)",
        "note": "Đối soát 100% với 360 ô mục tiêu theo tháng và cửa hàng, không nhân bản doanh thu mục tiêu.",
    },
    "diag_gp_delta_by_channel.png": {
        "group": "DIAGNOSTIC",
        "title": "Biến động lợi nhuận gộp theo kênh bán",
        "unit": "Triệu VND (Quý 4 – Quý 3)",
        "period": "Quý 3 (07–09/2025) so với Quý 4 (10–12/2025), 30 cửa hàng chung",
        "source": "data/processed/diagnostic_gp_decomposition.json",
        "note": "Chiều phân rã độc lập (sai lệch đối soát = 0); không cộng gộp với chiều khu vực hoặc nhóm hàng.",
    },
    "diag_gp_delta_by_region.png": {
        "group": "DIAGNOSTIC",
        "title": "Biến động lợi nhuận gộp theo khu vực",
        "unit": "Triệu VND (Quý 4 – Quý 3)",
        "period": "Quý 3 (07–09/2025) so với Quý 4 (10–12/2025), 30 cửa hàng chung",
        "source": "data/processed/diagnostic_gp_decomposition.json",
        "note": "Chiều phân rã độc lập (sai lệch đối soát = 0); khu vực Miền Nam cần điều tra chuyên sâu.",
    },
    "diag_gp_delta_by_category.png": {
        "group": "DIAGNOSTIC",
        "title": "Biến động lợi nhuận gộp theo nhóm hàng",
        "unit": "Triệu VND (Quý 4 – Quý 3)",
        "period": "Quý 3 (07–09/2025) so với Quý 4 (10–12/2025), 30 cửa hàng chung",
        "source": "data/processed/diagnostic_gp_decomposition.json",
        "note": "Chiều phân rã độc lập (sai lệch đối soát = 0); nhóm Rau củ đóng góp mức giảm lớn nhất.",
    },
    "diag_near_expiry_margin_q3_q4.png": {
        "group": "DIAGNOSTIC",
        "title": "So sánh biên lợi nhuận gộp giữa hàng cận hạn và hàng tiêu chuẩn",
        "unit": "Phần trăm (%)",
        "period": "Quý 3 (07–09/2025) so với Quý 4 (10–12/2025), 30 cửa hàng chung",
        "source": "data/processed/diagnostic_near_expiry.csv (0,0% giá trị thiếu hạn)",
        "note": "Nhóm hàng cận hạn chuyển sang biên lợi nhuận gộp âm trong Quý 4; không kết luận giảm giá là nguyên nhân duy nhất.",
    },
}


def _read_json_optional(path: Path) -> Optional[Dict[str, Any]]:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _read_jsonl_optional(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    out: List[Dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


def _read_csv_optional(path: Path) -> Optional[pd.DataFrame]:
    if not path.exists():
        return None
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def _read_text_optional(path: Path) -> Optional[str]:
    if not path.exists():
        return None
    return path.read_text(encoding="utf-8")


def format_vnd(value: Any) -> str:
    """Format a Decimal/numeric VND string with thousand commas."""
    s = str(value).strip()
    if s in {"", "NA", "N/A", "None"}:
        return "NA"
    try:
        d = Decimal(s)
        if d == d.to_integral_value():
            return f"{int(d):,} VND"
        return f"{float(d):,.2f} VND"
    except Exception:
        return s


def format_pct(value: Any, decimals: int = 2) -> str:
    """Format a ratio string (0..1) into percentage text."""
    s = str(value).strip()
    if s in {"", "NA", "N/A", "None"}:
        return "NA"
    try:
        return f"{float(Decimal(s) * Decimal('100')):.{decimals}f}%"
    except Exception:
        return s


def format_report_with_live_checkpoint_status(
    markdown_text: Optional[str],
    checkpoint_id: str,
    checkpoint_state: Optional[Dict[str, Any]],
) -> str:
    """Synchronize static stage report markdown with live HITLController checkpoint state.

    Clearly distinguishes:
    - Snapshot status at the time the report was generated (historical)
    - Live current checkpoint status from HITLController (canonical source of truth)

    Never mutates underlying files on disk; ensures a previously generated report
    containing ``Trạng thái checkpoint hiện tại: CP1 = PENDING`` never misleads
    the user into thinking an APPROVED checkpoint is still PENDING.
    """
    if not markdown_text:
        return ""
    cstate = checkpoint_state or {}
    live_status = str(cstate.get("status", "PENDING")).upper()
    approver = str(cstate.get("approver", "")).strip() or "Chưa phê duyệt"
    ts_raw = str(cstate.get("timestamp", "")).strip()
    ts_fmt = (ts_raw.replace("T", " ")[:19] + " UTC") if ts_raw else "Chưa cập nhật"
    run_id = str(cstate.get("run_id", "")).strip() or "N/A"

    if live_status == "APPROVED":
        header_note = (
            f"> **Đồng bộ trạng thái Checkpoint (Nguồn chuẩn: `HITLController`)**\n"
            f"> - **Trạng thái tại thời điểm tạo báo cáo (Snapshot):** `{checkpoint_id} = PENDING`\n"
            f"> - **Trạng thái hiện tại:** **`{checkpoint_id} = APPROVED`** "
            f"(Phê duyệt bởi **{approver}** lúc `{ts_fmt}`, Run: `{run_id}`)\n\n"
        )
    elif live_status == "REJECTED":
        header_note = (
            f"> **Đồng bộ trạng thái Checkpoint (Nguồn chuẩn: `HITLController`)**\n"
            f"> - **Trạng thái tại thời điểm tạo báo cáo (Snapshot):** `{checkpoint_id} = PENDING`\n"
            f"> - **Trạng thái hiện tại:** **`{checkpoint_id} = REJECTED`** "
            f"(Từ chối bởi **{approver}** lúc `{ts_fmt}` · Lý do: _{cstate.get('reason', '')}_)\n\n"
        )
    else:
        header_note = (
            f"> **Đồng bộ trạng thái Checkpoint (Nguồn chuẩn: `HITLController`)**\n"
            f"> - **Trạng thái tại thời điểm tạo báo cáo (Snapshot):** `{checkpoint_id} = PENDING`\n"
            f"> - **Trạng thái hiện tại:** **`{checkpoint_id} = PENDING`** (đang chờ người dùng kiểm duyệt)\n\n"
        )

    body = markdown_text
    if live_status != "PENDING":
        stale_exact = f"- Trạng thái checkpoint hiện tại: **`{checkpoint_id} = PENDING`**"
        synced_line = (
            f"- **Trạng thái tại thời điểm tạo báo cáo (Snapshot):** `{checkpoint_id} = PENDING` "
            f"→ **Trạng thái hiện tại (HITLController): `{checkpoint_id} = {live_status}`** "
            f"(bởi **{approver}** lúc `{ts_fmt}`)"
        )
        if stale_exact in body:
            body = body.replace(stale_exact, synced_line)
        else:
            body = body.replace(
                f"Trạng thái checkpoint hiện tại: **`{checkpoint_id} = PENDING`**",
                f"Trạng thái tại thời điểm tạo báo cáo (Snapshot): `{checkpoint_id} = PENDING` "
                f"— Trạng thái hiện tại: **`{checkpoint_id} = {live_status}`**",
            )
            body = body.replace(
                f"Pipeline đã dừng an toàn tại **`{checkpoint_id} = PENDING`**",
                f"Snapshot lúc tạo báo cáo: `{checkpoint_id} = PENDING` "
                f"— Trạng thái hiện tại (HITLController): **`{checkpoint_id} = {live_status}`**",
            )

    return header_note + body


def truncate_markdown_preview(
    markdown_text: str,
    max_chars: int = 6500,
    suffix: str = "\n\n*(Xem toàn văn tại tab/trang Báo cáo)*",
) -> str:
    """Safely truncate Markdown preview on a complete paragraph/line boundary.

    Never chops inside a heading (e.g. '## 5. Kết quả Chất lượng...'), word, or
    Markdown table row, and strips any dangling trailing heading or horizontal rule.
    """
    if not markdown_text or len(markdown_text) <= max_chars:
        return markdown_text or ""

    cut_idx = markdown_text.rfind("\n\n", 0, max_chars)
    if cut_idx < max_chars // 2:
        cut_idx = markdown_text.rfind("\n", 0, max_chars)
    if cut_idx <= 0:
        cut_idx = max_chars

    chunk = markdown_text[:cut_idx].rstrip()
    lines = chunk.splitlines()
    while lines:
        last = lines[-1].strip()
        if not last or last == "---" or last.startswith("#"):
            lines.pop()
        else:
            break
    cleaned = "\n".join(lines).rstrip()
    return cleaned + suffix


def _extract_selected_run_timestamp(latest_run: Optional[Dict[str, Any]]) -> str:
    """Extract updated timestamp strictly from the selected run in latest_run_state.json."""
    if not latest_run:
        return ""
    stages = latest_run.get("stages") or []
    for stg in reversed(stages):
        if stg.get("end_time"):
            return str(stg["end_time"])
        if stg.get("start_time"):
            return str(stg["start_time"])
    return ""


def verify_governance_state(
    hitl: HITLController,
    hitl_states: Dict[str, Dict[str, Any]],
    hitl_history: List[Dict[str, Any]],
    hitl_audit_log: str,
    latest_run: Optional[Dict[str, Any]],
    final_report_md: Optional[str],
    data_version: str,
) -> Dict[str, Any]:
    """Cross-verify hitl_state.json, hitl_history.jsonl, hitl_audit.log, latest_run_state.json, and report file.

    Returns a single canonical governance dict used by Header, Stepper, Checkpoint Cards, Sidebar, and Reports:
    - Never promotes PENDING to APPROVED or RELEASED.
    - Downgrades CP5 to PENDING if hitl_state claims APPROVED without a valid matching history record.
    - Allows RELEASED strictly when CP1-CP5 are validly APPROVED AND official non-draft report exists.
    """
    effective_states: Dict[str, Dict[str, Any]] = {}
    inconsistencies: List[str] = []

    for cp in CHECKPOINT_ORDER:
        raw_st = dict(hitl_states.get(cp, {}))
        st_status = str(raw_st.get("status", "PENDING")).upper()
        st_ver = str(raw_st.get("data_version", ""))
        st_approver = str(raw_st.get("approver", "")).strip()
        check_ver = data_version or st_ver
        history_valid = hitl.has_valid_history_approval(cp, check_ver) if check_ver else False

        if st_status == "APPROVED":
            if data_version and st_ver != data_version:
                raw_st["status"] = "PENDING"
                raw_st["verified_in_history"] = False
                inconsistencies.append(
                    f"{cp}: Data Version trong hitl_state.json không khớp phiên chạy hiện tại."
                )
            elif not st_approver or not history_valid:
                raw_st["status"] = "PENDING"
                raw_st["verified_in_history"] = False
                inconsistencies.append(
                    f"{cp}: Không tìm thấy bản ghi APPROVED hợp lệ tương ứng trong hitl_history.jsonl; giữ trạng thái PENDING."
                )
            else:
                raw_st["verified_in_history"] = True
        else:
            raw_st["verified_in_history"] = False
        effective_states[cp] = raw_st

    # CP5 history breakdown for transparent audit
    cp5_entries = [e for e in hitl_history if e.get("checkpoint_id") == "CP5"]
    cp5_pending_count = sum(1 for e in cp5_entries if str(e.get("status", "")).upper() == "PENDING")
    cp5_approved_entries = [
        e for e in cp5_entries
        if str(e.get("status", "")).upper() == "APPROVED"
        and str(e.get("approver", "")).strip()
        and not str(e.get("approver", "")).strip().upper().startswith("SYSTEM")
        and (not data_version or e.get("data_version") == data_version)
    ]
    cp5_rejected_count = sum(1 for e in cp5_entries if str(e.get("status", "")).upper() == "REJECTED")

    cp1_to_cp4_approved = all(effective_states[cp]["status"] == "APPROVED" for cp in CHECKPOINT_ORDER[:4])
    cp5_validly_approved = (
        cp1_to_cp4_approved
        and effective_states["CP5"]["status"] == "APPROVED"
        and bool(cp5_approved_entries)
    )
    if effective_states["CP5"]["status"] == "APPROVED" and not cp1_to_cp4_approved:
        effective_states["CP5"]["status"] = "PENDING"
        cp5_validly_approved = False
        inconsistencies.append("CP5 không thể ở trạng thái APPROVED khi CP1–CP4 chưa hoàn tất APPROVED.")

    md = final_report_md or ""
    has_official_report = bool(md) and ("RELEASED" in md) and ("DRAFT – NOT APPROVED" not in md)
    has_draft_report = bool(md) and ("DRAFT – NOT APPROVED" in md)
    latest_run_released = (
        (latest_run or {}).get("pipeline_status") == "RELEASED"
        or ((latest_run or {}).get("outputs_summary") or {}).get("official_report", {}).get("report_status") == "RELEASED"
    )
    audit_log_has_cp5_approved = ("checkpoint=CP5 | status=APPROVED" in (hitl_audit_log or ""))

    # Strictly ONE canonical report release badge value:
    # RELEASED | APPROVED | DRAFT – NOT APPROVED | PENDING APPROVAL
    if cp5_validly_approved and has_official_report:
        report_release_state = "RELEASED"
    elif cp5_validly_approved:
        report_release_state = "APPROVED"
    elif has_draft_report or md:
        report_release_state = "DRAFT – NOT APPROVED"
    else:
        report_release_state = "PENDING APPROVAL"

    if latest_run_released and not cp5_validly_approved:
        inconsistencies.append(
            "latest_run_state.json ghi nhận RELEASED nhưng CP5 chưa có bản ghi APPROVED hợp lệ; giao diện giữ trạng thái thực tế chưa phát hành."
        )

    latest_valid_cp5_approval = cp5_approved_entries[-1] if cp5_approved_entries else None

    rejected_checkpoints = [cp for cp in CHECKPOINT_ORDER if effective_states[cp]["status"] == "REJECTED"]
    stale_checkpoints = [cp for cp in CHECKPOINT_ORDER if effective_states[cp]["status"] == "STALE"]

    return {
        "effective_states": effective_states,
        "cp1_to_cp4_approved": cp1_to_cp4_approved,
        "cp5_validly_approved": cp5_validly_approved,
        "has_official_report": has_official_report,
        "has_draft_report": has_draft_report,
        "latest_run_released": latest_run_released,
        "audit_log_has_cp5_approved": audit_log_has_cp5_approved,
        "report_release_state": report_release_state,
        "rejected_checkpoints": rejected_checkpoints,
        "stale_checkpoints": stale_checkpoints,
        "cp5_audit": {
            "pending_count": cp5_pending_count,
            "approved_count": len(cp5_approved_entries),
            "rejected_count": cp5_rejected_count,
            "latest_valid_approval": latest_valid_cp5_approval,
            "consistent": len(inconsistencies) == 0,
            "inconsistencies": inconsistencies,
        },
    }


def compute_pipeline_progress(
    hitl_states: Dict[str, Dict[str, Any]],
    latest_run: Optional[Dict[str, Any]],
    report_release_state: Optional[str] = None,
) -> Dict[str, Any]:
    """Compute truthful, 100% HITL-synchronized pipeline progress.

    Guarantees CP5=PENDING/REJECTED/STALE is NEVER counted as approved and NEVER reports 100%.
    """
    approved_count = sum(1 for cp in CHECKPOINT_ORDER if hitl_states.get(cp, {}).get("status") == "APPROVED")
    cp5_status = hitl_states.get("CP5", {}).get("status", "PENDING")
    raw_status = (latest_run or {}).get("pipeline_status", "NOT_STARTED")
    first_rejected = next((cp for cp in CHECKPOINT_ORDER if hitl_states.get(cp, {}).get("status") == "REJECTED"), None)
    first_stale = next((cp for cp in CHECKPOINT_ORDER if hitl_states.get(cp, {}).get("status") == "STALE"), None)
    is_released = (
        cp5_status == "APPROVED"
        and approved_count == len(CHECKPOINT_ORDER)
        and (report_release_state == "RELEASED" if report_release_state is not None else raw_status == "RELEASED")
    )

    if is_released:
        pct = 100
        stage_label = "Đã hoàn tất và phát hành chính thức (5/5 điểm kiểm duyệt đã phê duyệt)"
        pipeline_status = "RELEASED"
    elif cp5_status == "APPROVED" and approved_count == len(CHECKPOINT_ORDER):
        pct = 95
        stage_label = "5/5 điểm kiểm duyệt đã phê duyệt · Sẵn sàng phát hành báo cáo chính thức"
        pipeline_status = "APPROVED_AWAITING_RELEASE"
    else:
        # Strictly proportional to human-approved checkpoints (4/5 = 80% when CP5=PENDING)
        pct = int(round((approved_count / len(CHECKPOINT_ORDER)) * 100))
        if pct >= 100:
            pct = 95
        if first_rejected:
            stage_label = f"{first_rejected} bị từ chối · Quy trình dừng chờ sửa lỗi và chạy lại"
            pipeline_status = f"STOPPED_AT_{first_rejected}"
        elif first_stale:
            stage_label = f"{first_stale} cần chạy lại (STALE) do kết quả bước trước thay đổi"
            pipeline_status = f"STOPPED_AT_{first_stale}"
        elif cp5_status == "PENDING" and approved_count == 4:
            stage_label = "4/5 điểm kiểm duyệt đã phê duyệt · Đang chờ phê duyệt CP5"
            pipeline_status = "STOPPED_AT_CP5"
        elif approved_count == 3:
            stage_label = "3/5 điểm kiểm duyệt đã phê duyệt · Đang chờ phê duyệt CP4"
            pipeline_status = raw_status if raw_status.startswith("STOPPED_AT") else "STOPPED_AT_CP4"
        elif approved_count == 2:
            stage_label = "2/5 điểm kiểm duyệt đã phê duyệt · Đang chờ phê duyệt CP3"
            pipeline_status = raw_status if raw_status.startswith("STOPPED_AT") else "STOPPED_AT_CP3"
        elif approved_count == 1:
            stage_label = "1/5 điểm kiểm duyệt đã phê duyệt · Đang chờ phê duyệt CP2"
            pipeline_status = raw_status if raw_status.startswith("STOPPED_AT") else "STOPPED_AT_CP2"
        else:
            stage_label = "0/5 điểm kiểm duyệt đã phê duyệt · Đang chờ phê duyệt CP1"
            pipeline_status = raw_status if raw_status != "NOT_STARTED" else "STOPPED_AT_CP1"

    return {
        "percent": pct,
        "approved_checkpoints": approved_count,
        "total_checkpoints": len(CHECKPOINT_ORDER),
        "stage_label": stage_label,
        "pipeline_status": pipeline_status,
    }


def load_dashboard_snapshot(config: PipelineConfig) -> Dict[str, Any]:
    """Load all real backend outputs, HITL states, and logs without mutating any state."""
    loggers = setup_loggers(config.logs_dir)
    hitl = HITLController(config.logs_dir, hitl_logger=loggers["hitl"])
    hitl_states = hitl.get_all_states()
    hitl_history = hitl.get_history()

    latest_run = _read_json_optional(config.logs_dir / "latest_run_state.json")
    pipeline_runs = _read_jsonl_optional(config.logs_dir / "pipeline_runs.jsonl")

    profiling = _read_json_optional(config.processed_dir / "profiling_report.json")
    reconciliation = _read_json_optional(config.processed_dir / "reconciliation_audit.json")
    integration = _read_json_optional(config.processed_dir / "integration_audit.json")
    eda_stats = _read_json_optional(config.processed_dir / "eda_stats.json")
    eda_corr = _read_csv_optional(config.processed_dir / "eda_correlations.csv")
    kpi_summary = _read_csv_optional(config.processed_dir / "kpi_summary.csv")
    kpi_monthly_store = _read_csv_optional(config.processed_dir / "kpi_monthly_store.csv")
    kpi_by_dimensions = _read_csv_optional(config.processed_dir / "kpi_by_dimensions.csv")
    kpi_registry = _read_json_optional(config.processed_dir / "kpi_registry.json")
    kpi_reconciliation = _read_json_optional(config.processed_dir / "kpi_reconciliation.json")
    diag_q3_q4 = _read_csv_optional(config.processed_dir / "diagnostic_q3_q4.csv")
    diag_decomp = _read_json_optional(config.processed_dir / "diagnostic_gp_decomposition.json")
    diag_near_expiry = _read_csv_optional(config.processed_dir / "diagnostic_near_expiry.csv")

    reports = {
        "data_integrity": _read_text_optional(config.reports_dir / "data_integrity_report.md"),
        "profiling": _read_text_optional(config.reports_dir / "profiling_report.md"),
        "data_validation": _read_text_optional(config.reports_dir / "data_validation_report.md"),
        "eda": _read_text_optional(config.reports_dir / "eda_report.md"),
        "diagnostic": _read_text_optional(config.reports_dir / "diagnostic_summary.md"),
        "final_report": _read_text_optional(config.reports_dir / "freshfood_analytics_report.md"),
    }

    logs = {
        "pipeline_execution": _read_text_optional(config.logs_dir / "pipeline_execution.log") or "",
        "data_quality": _read_text_optional(config.logs_dir / "data_quality.log") or "",
        "hitl_audit": _read_text_optional(config.logs_dir / "hitl_audit.log") or "",
    }

    kpi_map: Dict[str, Dict[str, Any]] = {}
    if kpi_summary is not None:
        kpi_map = {row["kpi_name"]: row for row in kpi_summary.to_dict(orient="records")}

    data_version = (
        (latest_run or {}).get("data_version")
        or (profiling or {}).get("data_version")
        or ""
    )
    run_id = (latest_run or {}).get("run_id") or ""
    run_updated_at = _extract_selected_run_timestamp(latest_run)

    governance = verify_governance_state(
        hitl=hitl,
        hitl_states=hitl_states,
        hitl_history=hitl_history,
        hitl_audit_log=logs["hitl_audit"],
        latest_run=latest_run,
        final_report_md=reports["final_report"],
        data_version=data_version,
    )
    effective_states = governance["effective_states"]
    report_release_state = governance["report_release_state"]
    cp5_approved = governance["cp5_validly_approved"]

    return {
        "run_id": run_id,
        "run_updated_at": run_updated_at,
        "data_version": data_version,
        "latest_run": latest_run,
        "pipeline_runs": pipeline_runs,
        "progress": compute_pipeline_progress(effective_states, latest_run, report_release_state),
        "hitl_states": effective_states,
        "raw_hitl_states": hitl_states,
        "hitl_history": hitl_history,
        "governance": governance,
        "profiling": profiling,
        "reconciliation": reconciliation,
        "integration": integration,
        "eda_stats": eda_stats,
        "eda_corr": eda_corr,
        "kpi_summary": kpi_summary,
        "kpi_map": kpi_map,
        "kpi_monthly_store": kpi_monthly_store,
        "kpi_by_dimensions": kpi_by_dimensions,
        "kpi_registry": kpi_registry,
        "kpi_reconciliation": kpi_reconciliation,
        "diag_q3_q4": diag_q3_q4,
        "diag_decomp": diag_decomp,
        "diag_near_expiry": diag_near_expiry,
        "reports": reports,
        "report_release_state": report_release_state,
        "cp5_approved": cp5_approved,
        "logs": logs,
    }


def verify_source_manifest_readonly(config: PipelineConfig) -> Dict[str, Any]:
    """Run read-only manifest & SHA-256 verification on configured source directory."""
    return verify_manifest_and_files(config, include_replay=True)


def inspect_uploaded_csv_files(
    uploaded_items: Sequence[Tuple[str, bytes]],
    config: PipelineConfig,
    staging_dir: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """Inspect multiple uploaded CSV files in an isolated staging folder without touching raw data.

    Checks empty files, UTF-8/CSV parse validity, row counts, byte size, SHA-256,
    and column compatibility against ``schema_mapping.json`` or reference schemas.
    """
    target_dir = staging_dir or (config.project_root / "data" / "uploads")
    target_dir.mkdir(parents=True, exist_ok=True)

    try:
        schema_map = load_schema_mapping(config)
    except Exception:
        schema_map = {}

    known_ref_schemas = {
        "units.csv": {"store_id", "unit_name", "region"},
        "items.csv": {"product_id", "item_name", "category", "standard_price", "sla_days"},
        "parties.csv": {"customer_id", "segment"},
        "events.csv": {"event_id", "record_id", "event_type", "event_date", "event_score"},
        "targets.csv": {"month", "store_id", "revenue_target"},
        "context.csv": {"month", "store_id", "promo_index", "operating_days"},
    }
    canonical_set = set(CANONICAL_TRANSACTION_COLUMNS)
    src_b_set = set(schema_map.get("source_B.csv", {}).keys())

    results: List[Dict[str, Any]] = []
    for raw_name, payload in uploaded_items:
        safe_name = Path(raw_name).name
        size_bytes = len(payload)
        sha = hashlib.sha256(payload).hexdigest()
        errors: List[str] = []
        columns: List[str] = []
        row_count = 0
        schema_match = "UNKNOWN"

        if not safe_name.lower().endswith(".csv"):
            errors.append("Định dạng không phải tệp CSV (.csv).")
        if size_bytes == 0:
            errors.append("Tệp rỗng (0 bytes).")
        else:
            try:
                text = payload.decode("utf-8-sig")
            except UnicodeDecodeError:
                errors.append("Không giải mã được UTF-8 / UTF-8-BOM.")
                text = ""

            if text:
                try:
                    reader = csv.reader(io.StringIO(text))
                    columns = next(reader, [])
                    if not columns or all(c.strip() == "" for c in columns):
                        errors.append("Thiếu dòng tiêu đề cột hợp lệ.")
                    else:
                        row_count = sum(1 for _ in reader)
                        if row_count == 0:
                            errors.append("Tệp CSV chỉ có tiêu đề, không có dòng dữ liệu.")

                        col_set = set(columns)
                        if canonical_set.issubset(col_set):
                            schema_match = "CANONICAL_SALES_12_COLS"
                        elif src_b_set and src_b_set.issubset(col_set):
                            schema_match = "SOURCE_B_MAPPED_12_COLS"
                        elif safe_name in known_ref_schemas and known_ref_schemas[safe_name].issubset(col_set):
                            schema_match = f"REFERENCE_TABLE ({safe_name})"
                        else:
                            schema_match = "UNRECOGNIZED_SCHEMA"
                            errors.append(
                                "Cấu trúc cột không khớp schema_mapping.json (12 cột giao dịch) hoặc bảng danh mục chuẩn."
                            )
                except csv.Error as exc:
                    errors.append(f"Lỗi cú pháp CSV: {exc}")

        status = "VALID" if not errors else "INVALID"
        saved_path = ""
        if status == "VALID":
            ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            out_file = target_dir / f"{ts}_{safe_name}"
            out_file.write_bytes(payload)
            saved_path = str(out_file)

        results.append(
            {
                "filename": safe_name,
                "bytes": size_bytes,
                "rows": row_count,
                "column_count": len(columns),
                "columns": ", ".join(columns[:6]) + (" ..." if len(columns) > 6 else ""),
                "schema_match": schema_match,
                "sha256": sha[:16] + "...",
                "status": status,
                "errors": "; ".join(errors),
                "staged_path": saved_path,
            }
        )
    return results


def submit_hitl_decision(
    config: PipelineConfig,
    checkpoint_id: str,
    action: str,
    approver: str,
    reason: str,
    run_id: str,
    data_version: str,
) -> Dict[str, Any]:
    """Delegate human APPROVE / REJECT directly to HITLController (never auto-approved)."""
    loggers = setup_loggers(config.logs_dir)
    hitl = HITLController(config.logs_dir, hitl_logger=loggers["hitl"])
    act = action.strip().upper()
    if act == "APPROVE":
        return hitl.approve(
            checkpoint_id=checkpoint_id,
            approver=approver,
            reason=reason,
            run_id=run_id,
            data_version=data_version,
        )
    if act == "REJECT":
        orch = PipelineOrchestrator(config)
        affected_ds = orch._existing_downstream_checkpoints(checkpoint_id)
        return hitl.reject(
            checkpoint_id=checkpoint_id,
            approver=approver,
            reason=reason,
            run_id=run_id,
            data_version=data_version,
            affected_downstream=affected_ds,
        )
    raise ValueError(f"Unsupported HITL action '{action}'. Expected APPROVE or REJECT.")


def rerun_rejected_pipeline_stage(
    config: PipelineConfig,
    checkpoint_id: str,
    generate_charts: bool = True,
) -> Dict[str, Any]:
    """Re-execute a REJECTED or STALE stage to create a new result version requiring fresh human APPROVE."""
    orch = PipelineOrchestrator(config)
    return orch.rerun_rejected_stage(checkpoint_id=checkpoint_id, generate_charts=generate_charts)


def execute_pipeline_next_step(config: PipelineConfig, generate_charts: bool = True) -> Dict[str, Any]:
    """Run PipelineOrchestrator up to the next unapproved checkpoint (never bypasses PENDING)."""
    orch = PipelineOrchestrator(config)
    return orch.run(generate_charts=generate_charts)


def execute_isolated_replay_check(config: PipelineConfig) -> Dict[str, Any]:
    """Run two-pass replay_batch.csv idempotency verification inside an isolated sandbox folder."""
    sandbox = config.project_root / "data" / "processed" / "replay_sandbox_test"
    loggers = setup_loggers(config.logs_dir)
    return run_replay_idempotency_test(
        config=config,
        run_id=f"UI-REPLAY-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}",
        sandbox_dir=sandbox,
        dq_logger=loggers["data_quality"],
    )


def export_markdown_to_docx_bytes(
    markdown_text: str,
    cfg: Optional[PipelineConfig] = None,
    snap: Optional[Dict[str, Any]] = None,
) -> Optional[bytes]:
    """Export the Executive Report to a publication-grade Microsoft Word (.docx) document.

    - When ``cfg`` and ``snap`` are provided, builds the full 10-part Executive Analytics
      Report directly from verified Python artifacts (cover page, updatable Word TOC,
      styled Word tables, real embedded Matplotlib/EDA/KPI/Waterfall charts, 3 Insights,
      2 structured 7-row Action tables, Executive Conclusion, and Audit Appendix).
    - When called with only ``markdown_text`` (backward compatibility), converts Markdown
      blocks including Markdown tables into real styled Word tables/lists with zero raw
      Markdown tokens.
    """
    if not DOCX_AVAILABLE:
        return None
    from .docx_report_builder import build_executive_docx_bytes, convert_markdown_to_docx_bytes

    if cfg is not None and snap is not None:
        return build_executive_docx_bytes(cfg, snap)
    if not markdown_text:
        return None
    return convert_markdown_to_docx_bytes(markdown_text)
