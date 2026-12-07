"""Reusable Main-UI Workflow Components (12-Step Progress, Lock Gate, Inline HITL & CONTINUE).

Embedded directly inside the 11 main pages of ``app.py`` so users can test the
entire 12-step real-data pipeline interactively without a separate mock/demo page.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import pandas as pd
import streamlit as st

from src.config import PipelineConfig
from src.hitl_controller import CHECKPOINT_DESCRIPTIONS, CHECKPOINT_ORDER, HITLCheckpointError
from src.localization_vi import CHECKPOINT_NAMES_VI, translate_status_vi
from src.ui_theme import (
    DESIGN_TOKENS,
    clean_html,
    render_alert_message,
    render_approval_card_header,
    render_data_table,
    render_locked_approval_notice,
    render_lucide_svg,
    render_status_badge,
    short_ts,
)
from src.workflow_controller import WORKFLOW_12_STEPS, WorkflowController, WorkflowGateError


def compute_12_step_visual_states(
    snap: Dict[str, Any],
    wf_state: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, str]]:
    """Compute truthful visual state for all 12 steps directly from verified backend snapshot."""
    states = snap.get("hitl_states") or {}
    processing = (wf_state or {}).get("processing_stage")
    ing_ok = bool((wf_state or {}).get("ingestion_verified", snap.get("profiling") is not None))

    has_prof = snap.get("profiling") is not None
    has_clean = snap.get("reconciliation") is not None
    has_eda = snap.get("eda_stats") is not None
    has_diag = snap.get("diag_decomp") is not None
    has_draft = bool((snap.get("reports") or {}).get("final_report"))
    is_released = snap.get("report_release_state") == "RELEASED"

    def _cp_vis(cp: str, artifact_ready: bool, upstream_ok: bool) -> str:
        st_val = str((states.get(cp) or {}).get("status", "PENDING")).upper()
        if st_val == "APPROVED":
            return "DONE"
        if st_val == "REJECTED":
            return "REJECTED"
        if st_val == "STALE":
            return "STALE"
        if not upstream_ok:
            return "LOCKED"
        return "ACTIVE" if artifact_ready else "LOCKED"

    cp1_ok = str((states.get("CP1") or {}).get("status", "")).upper() == "APPROVED"
    cp2_ok = cp1_ok and str((states.get("CP2") or {}).get("status", "")).upper() == "APPROVED"
    cp3_ok = cp2_ok and str((states.get("CP3") or {}).get("status", "")).upper() == "APPROVED"
    cp4_ok = cp3_ok and str((states.get("CP4") or {}).get("status", "")).upper() == "APPROVED"
    cp5_ok = cp4_ok and str((states.get("CP5") or {}).get("status", "")).upper() == "APPROVED"

    vis_map = {
        "INGESTION": "DONE" if ing_ok else "ACTIVE",
        "PROFILING": "PROCESSING" if processing == "PROFILING" else ("DONE" if has_prof else ("ACTIVE" if ing_ok else "LOCKED")),
        "CP1": _cp_vis("CP1", has_prof, ing_ok),
        "CLEANING": "PROCESSING" if processing == "CLEANING" else ("DONE" if has_clean else ("ACTIVE" if cp1_ok else "LOCKED")),
        "CP2": _cp_vis("CP2", has_clean, cp1_ok),
        "INTEGRATION_EDA": "PROCESSING" if processing == "INTEGRATION_EDA" else ("DONE" if has_eda else ("ACTIVE" if cp2_ok else "LOCKED")),
        "CP3": _cp_vis("CP3", has_eda, cp2_ok),
        "KPI_DIAG": "PROCESSING" if processing == "KPI_DIAGNOSTIC" else ("DONE" if has_diag else ("ACTIVE" if cp3_ok else "LOCKED")),
        "CP4": _cp_vis("CP4", has_diag, cp3_ok),
        "REPORT_DRAFT": "PROCESSING" if processing == "REPORT_DRAFT" else ("DONE" if has_draft else ("ACTIVE" if cp4_ok else "LOCKED")),
        "CP5": _cp_vis("CP5", has_draft, cp4_ok),
        "RELEASED": "PROCESSING" if processing == "OFFICIAL_RELEASE" else ("DONE" if is_released else ("ACTIVE" if cp5_ok else "LOCKED")),
    }
    return [{**step, "visual": vis_map[step["id"]]} for step in WORKFLOW_12_STEPS]


def render_workflow_12_stepper(
    snap: Dict[str, Any],
    wf_state: Optional[Dict[str, Any]] = None,
) -> None:
    """Render the 12-step visual workflow tracker with explicit DONE / ACTIVE / PROCESSING / REJECTED / STALE / LOCKED indicators."""
    steps = compute_12_step_visual_states(snap, wf_state)
    style_map = {
        "DONE": (DESIGN_TOKENS["success_bg"], DESIGN_TOKENS["success"], DESIGN_TOKENS["success_border"], "✓"),
        "ACTIVE": (DESIGN_TOKENS["pale_lavender"], DESIGN_TOKENS["primary"], DESIGN_TOKENS["soft_lavender"], "●"),
        "PROCESSING": (DESIGN_TOKENS["info_bg"], DESIGN_TOKENS["info"], DESIGN_TOKENS["info_border"], "⟳"),
        "REJECTED": (DESIGN_TOKENS["error_bg"], DESIGN_TOKENS["error"], DESIGN_TOKENS["error_border"], "✕"),
        "STALE": (DESIGN_TOKENS["warning_bg"], DESIGN_TOKENS["warning"], DESIGN_TOKENS["warning_border"], "!"),
        "LOCKED": (DESIGN_TOKENS["bg_secondary"], DESIGN_TOKENS["text_muted"], DESIGN_TOKENS["border"], "🔒"),
    }
    pills: List[str] = []
    for idx, step in enumerate(steps):
        bg, fg, bd, glyph = style_map[step["visual"]]
        pills.append(
            f'<span style="background:{bg};color:{fg};border:1px solid {bd};'
            f'border-radius:9px;padding:0.30rem 0.58rem;font-size:11.8px;font-weight:600;white-space:nowrap;">'
            f'{glyph} {step["label"]}</span>'
        )
        if idx < len(steps) - 1:
            pills.append(f'<span style="color:{DESIGN_TOKENS["text_muted"]};font-weight:700;font-size:11px;">→</span>')

    mode_badge = (
        render_status_badge("PHIÊN KIỂM THỬ THỰC TẾ", "b-lavender")
        if wf_state
        else render_status_badge("PHIÊN CHẠY CHÍNH THỨC", "b-info")
    )
    st.markdown(
        clean_html(
            f"""
            <div class="ff-panel">
                <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.5rem;">
                    <div>
                        <div class="ff-panel-title">Thanh tiến trình nghiệp vụ 12 bước (Tiếp nhận → CP1–CP5 → Phát hành)</div>
                        <div class="ff-panel-sub" style="margin-bottom:0;">
                            ✓ Hoàn thành · ● Sẵn sàng/Hiện tại · ⟳ Đang xử lý · ✕ Bị từ chối · ! Cần chạy lại (STALE) · 🔒 Đang bị khóa
                        </div>
                    </div>
                    <div>{mode_badge}</div>
                </div>
                <div style="display:flex;flex-wrap:wrap;align-items:center;gap:0.35rem;margin-top:0.65rem;">
                    {''.join(pills)}
                </div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )


def render_locked_stage_gate(access_info: Dict[str, Any], page_title: str) -> None:
    """Render a backend-enforced lock screen when user attempts to access a locked stage via URL or click."""
    lock_svg = render_lucide_svg("lock", color=DESIGN_TOKENS["error"], size=26)
    blocking_cp = access_info.get("blocking_checkpoint")
    blocking_st = access_info.get("blocking_status") or "PENDING"
    suggested = access_info.get("suggested_page") or "ingestion"
    reason = access_info.get("reason") or "Giai đoạn này chưa đủ điều kiện mở khóa."

    st.markdown(
        clean_html(
            f"""
            <div class="ff-panel" style="border-left:4px solid {DESIGN_TOKENS['error']};padding:1.5rem;">
                <div style="display:flex;align-items:flex-start;gap:1rem;">
                    <div style="width:48px;height:48px;border-radius:50%;background:{DESIGN_TOKENS['error_bg']};
                                display:flex;align-items:center;justify-content:center;flex-shrink:0;">
                        {lock_svg}
                    </div>
                    <div>
                        <div style="font-size:18px;font-weight:700;color:{DESIGN_TOKENS['text_primary']};">
                            Truy cập bị từ chối — {page_title} đang bị khóa
                        </div>
                        <div style="font-size:14px;color:{DESIGN_TOKENS['text_primary']};margin-top:0.4rem;line-height:1.5;">
                            {reason}
                        </div>
                        <div style="font-size:12.5px;color:{DESIGN_TOKENS['text_secondary']};margin-top:0.45rem;">
                            Cơ chế bảo vệ phía máy chủ (Backend Checkpoint Guard) không cho phép bỏ qua điểm kiểm duyệt hoặc truy cập trực tiếp bằng đường dẫn URL khi checkpoint trước chưa được phê duyệt hợp lệ.
                        </div>
                    </div>
                </div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )

    c1, c2, _ = st.columns([1.4, 1.4, 2.5], gap="small")
    with c1:
        jump_lbl = f"Đi tới bước cần xử lý ({blocking_cp})" if blocking_cp else "Quay lại bước Tiếp nhận dữ liệu"
        if st.button(jump_lbl, key=f"locked_jump_{access_info.get('page_id')}", type="primary", width="stretch"):
            st.session_state["active_page"] = suggested
            try:
                st.query_params["page"] = suggested
            except Exception:
                pass
            st.rerun()
    with c2:
        if blocking_cp and st.button(
            "Mở trang Phê duyệt (CP1–CP5)",
            key=f"locked_approval_{access_info.get('page_id')}",
            width="stretch",
        ):
            st.session_state["active_page"] = "approval"
            try:
                st.query_params["page"] = "approval"
            except Exception:
                pass
            st.rerun()


def format_continue_button_label(next_step_label: str) -> str:
    """Standardized label format shared across all workflow CONTINUE buttons."""
    return f"CONTINUE - TIẾP TỤC → {next_step_label}"


def render_continue_action_bar(
    next_step_label: str,
    next_step_page: str,
    can_continue: bool,
    button_key: str,
    status_caption: str,
    on_continue_fn: Optional[Callable[[], Any]] = None,
    navigate_only: bool = False,
) -> None:
    """Single shared CONTINUE button component reused identically across all stages (Ingestion through CP5).

    Ensures 100% identical typography, font, background, text color, height, border-radius,
    spacing, hover, and disabled states across every step of the workflow.
    """
    btn_label = format_continue_button_label(next_step_label)
    st.markdown("<div style='height:0.45rem'></div>", unsafe_allow_html=True)
    c_msg, c_btn = st.columns([2.4, 1.6], vertical_alignment="center")
    with c_msg:
        st.caption(status_caption)
    with c_btn:
        if can_continue and navigate_only:
            if st.button(
                btn_label,
                key=button_key,
                type="primary",
                width="stretch",
            ):
                st.session_state["active_page"] = next_step_page
                try:
                    st.query_params["page"] = next_step_page
                except Exception:
                    pass
                st.rerun()
        else:
            if st.button(
                btn_label,
                key=button_key,
                type="primary" if can_continue else "secondary",
                disabled=not can_continue,
                width="stretch",
            ):
                if on_continue_fn is not None:
                    with st.spinner(f"Đang thực thi bước tiếp theo: {next_step_label} bằng Python..."):
                        try:
                            on_continue_fn()
                            st.session_state["active_page"] = next_step_page
                            try:
                                st.query_params["page"] = next_step_page
                            except Exception:
                                pass
                            st.rerun()
                        except (HITLCheckpointError, WorkflowGateError, Exception) as exc:
                            st.error(f"Không thể chuyển bước: {exc}")
                else:
                    st.session_state["active_page"] = next_step_page
                    try:
                        st.query_params["page"] = next_step_page
                    except Exception:
                        pass
                    st.rerun()


def render_inline_checkpoint_and_continue_bar(
    cp: str,
    cfg: PipelineConfig,
    snap: Dict[str, Any],
    wf_ctrl: Optional[WorkflowController],
    active_run_id: Optional[str],
    doc_name: str,
    summary_txt: str,
    next_step_label: str,
    next_step_page: str,
    on_continue_fn: Optional[Callable[[], Any]],
    next_already_completed: bool = False,
    key_prefix: str = "inline",
) -> None:
    """Render inline CP review gate (APPROVE / REJECT / Rerun) + standardized shared CONTINUE component."""
    cstate = (snap.get("hitl_states") or {}).get(cp, {})
    st_val = str(cstate.get("status", "PENDING")).upper()
    is_interactive = bool(wf_ctrl is not None and active_run_id)
    is_processing = bool((snap.get("workflow_state") or {}).get("processing_stage"))
    run_key = f"{key_prefix}_{active_run_id or 'PROD'}"
    btn_label = format_continue_button_label(next_step_label)

    st.markdown("<div style='height:0.65rem'></div>", unsafe_allow_html=True)
    with st.container(border=True):
        render_approval_card_header(
            cp,
            CHECKPOINT_NAMES_VI.get(cp, CHECKPOINT_DESCRIPTIONS[cp]),
            cstate,
            doc_name,
            summary_txt,
        )

        # Inline HITL controls (for interactive workflow OR any non-approved checkpoint)
        if st_val == "APPROVED":
            render_locked_approval_notice(
                cp=cp,
                approver=cstate.get("approver", ""),
                timestamp=cstate.get("timestamp", ""),
                run_id=cstate.get("run_id", run_key),
            )
        elif st_val == "REJECTED":
            render_alert_message(
                f"<b>Lý do từ chối:</b> {cstate.get('reason') or 'Không có lý do'} · "
                f"<b>Người thực hiện:</b> {cstate.get('approver') or 'Chưa rõ'} · "
                f"<b>Thời gian:</b> <code>{short_ts(cstate.get('timestamp', ''))}</code>.<br/>"
                "Các bước phía sau đang bị khóa. Hãy sửa dữ liệu/cấu hình và chạy lại bước này để tạo phiên bản kết quả mới trước khi phê duyệt lại.",
                tone="error",
                title=f"Điểm kiểm duyệt {cp} bị từ chối (REJECTED)",
            )
            if is_interactive and st.button(
                f"Chạy lại bước bị từ chối ({cp} – tạo phiên bản kết quả mới)",
                key=f"inline_rerun_{run_key}_{cp}",
                type="primary",
            ):
                with st.spinner(f"Đang chạy lại giai đoạn {cp} trên dữ liệu thực tế..."):
                    try:
                        res = wf_ctrl.rerun_stage(active_run_id, cp, generate_charts=True)
                        ver = res["orchestrator_result"].get("stage_version", 2)
                        st.success(f"Đã tạo phiên bản kết quả mới v{ver} cho {cp} (trạng thái PENDING — chờ phê duyệt lại).")
                        st.rerun()
                    except (HITLCheckpointError, WorkflowGateError) as exc:
                        st.error(f"Không thể chạy lại {cp}: {exc}")
        elif st_val == "STALE":
            render_alert_message(
                f"<b>Trạng thái STALE:</b> {cstate.get('reason') or 'Dữ liệu hoặc kết quả bước trước đã thay đổi.'} "
                "Bắt buộc chạy lại giai đoạn này và phê duyệt lại trước khi tiếp tục.",
                tone="warning",
                title=f"Điểm kiểm duyệt {cp} cần chạy lại (STALE)",
            )
            if is_interactive and st.button(
                f"Chạy lại giai đoạn {cp} (cập nhật kết quả mới)",
                key=f"inline_rerun_stale_{run_key}_{cp}",
                type="primary",
            ):
                with st.spinner(f"Đang chạy lại giai đoạn {cp} (STALE)..."):
                    try:
                        res = wf_ctrl.rerun_stage(active_run_id, cp, generate_charts=True)
                        ver = res["orchestrator_result"].get("stage_version", 2)
                        st.success(f"Đã cập nhật phiên bản mới v{ver} cho {cp}. Vui lòng kiểm tra và phê duyệt lại.")
                        st.rerun()
                    except (HITLCheckpointError, WorkflowGateError) as exc:
                        st.error(f"Không thể chạy lại {cp}: {exc}")
        elif is_interactive:
            col_u, col_r = st.columns([1.2, 2.8])
            with col_u:
                approver_val = st.text_input("Người kiểm duyệt", value="Người dùng", key=f"inline_approver_{run_key}_{cp}")
            with col_r:
                reason_val = st.text_input(
                    "Nhận xét / Lý do (bắt buộc nếu REJECT)",
                    value="",
                    placeholder=f"Nhập nhận xét phê duyệt hoặc lý do từ chối cho {cp}...",
                    key=f"inline_reason_{run_key}_{cp}",
                )
            confirmed = st.checkbox(
                f"Tôi đã kiểm tra kết quả thực tế của {cp} ({doc_name}) và xác nhận quyết định.",
                value=False,
                key=f"inline_confirm_{run_key}_{cp}",
            )
            b1, b2, _ = st.columns([1.2, 1.2, 3.0], gap="small")
            with b1:
                if st.button(
                    f"Phê duyệt {cp} (APPROVE)",
                    key=f"inline_approve_{run_key}_{cp}",
                    type="primary",
                    disabled=(not confirmed) or is_processing,
                    width="stretch",
                ):
                    try:
                        dec = wf_ctrl.approve_checkpoint(active_run_id, cp, approver_val, reason_val)
                        st.success(
                            f"Đã ghi nhận {cp} = APPROVED lúc `{dec['timestamp']}`. "
                            f"Nút **{btn_label}** đã được mở khóa!"
                        )
                        st.rerun()
                    except (HITLCheckpointError, WorkflowGateError) as exc:
                        st.error(f"Không thể phê duyệt {cp}: {exc}")
            with b2:
                if st.button(
                    f"Từ chối {cp} (REJECT)",
                    key=f"inline_reject_{run_key}_{cp}",
                    disabled=(not confirmed) or is_processing,
                    width="stretch",
                ):
                    if not (reason_val or "").strip():
                        st.error("Bắt buộc nhập lý do từ chối trước khi nhấn REJECT.")
                    else:
                        try:
                            dec = wf_ctrl.reject_checkpoint(active_run_id, cp, approver_val, reason_val)
                            st.warning(f"Đã ghi nhận {cp} = REJECTED (lý do: {dec['reason']}). Các bước phía sau đã bị khóa.")
                            st.rerun()
                        except (HITLCheckpointError, WorkflowGateError) as exc:
                            st.error(f"Không thể từ chối {cp}: {exc}")

        # Per-checkpoint audit history expander
        cp_hist = [h for h in (snap.get("hitl_history") or []) if h.get("checkpoint_id") == cp]
        if cp_hist:
            with st.expander(f"Lịch sử phê duyệt của {cp} ({len(cp_hist)} bản ghi)", expanded=False):
                hist_df = pd.DataFrame(
                    [
                        {
                            "Thời gian (UTC)": short_ts(str(h.get("timestamp", ""))),
                            "Trạng thái": translate_status_vi(h.get("status", "")),
                            "Người thực hiện": h.get("approver") or "Hệ thống",
                            "Phiên bản": f"v{h.get('stage_version', 1)}",
                            "Lý do": h.get("reason", ""),
                        }
                        for h in reversed(cp_hist)
                    ]
                )
                st.dataframe(hist_df, width="stretch", hide_index=True)

        # Unified shared CONTINUE action bar (strictly locked unless cp == APPROVED and not PROCESSING!)
        can_continue = (st_val == "APPROVED") and (not is_processing)
        if is_processing:
            status_caption = f"⟳ Hệ thống đang xử lý (PROCESSING) — nút **{btn_label}** tạm thời bị khóa."
        elif can_continue:
            status_caption = f"✓ Điểm kiểm duyệt **{cp}** đã được phê duyệt hợp lệ. Nhấn nút bên phải để chuyển sang **{next_step_label}**."
        else:
            status_caption = f"🔒 Nút **{btn_label}** đang bị khóa vì **{cp}** đang ở trạng thái **{translate_status_vi(st_val)}** (bắt buộc APPROVED)."

        nav_only = bool(can_continue and next_already_completed and not is_interactive)
        render_continue_action_bar(
            next_step_label=next_step_label,
            next_step_page=next_step_page,
            can_continue=can_continue,
            button_key=f"continue_{'nav' if nav_only else 'exec'}_{run_key}_{cp}",
            status_caption=status_caption,
            on_continue_fn=on_continue_fn,
            navigate_only=nav_only,
        )


def render_artifact_downloads_panel(cfg: PipelineConfig) -> None:
    """Display preview & download buttons for all real generated artifacts in the active workspace."""
    artifacts = [
        ("profiling_report.md", cfg.reports_dir / "profiling_report.md", "text/markdown", "Báo cáo Khảo sát dữ liệu (CP1)"),
        ("clean.csv", cfg.processed_dir / "clean.csv", "text/csv", "Dữ liệu sạch sau làm sạch (CP2)"),
        ("quarantine.csv", cfg.processed_dir / "quarantine.csv", "text/csv", "Dữ liệu cách ly kèm lý do lỗi (CP2)"),
        ("duplicates.csv", cfg.processed_dir / "duplicates.csv", "text/csv", "Danh sách bản ghi trùng lặp (CP2)"),
        ("reconciliation_audit.json", cfg.processed_dir / "reconciliation_audit.json", "application/json", "Biên bản đối soát làm sạch (CP2)"),
        ("integrated_data.csv", cfg.processed_dir / "integrated_data.csv", "text/csv", "Dữ liệu sau tích hợp đa nguồn (CP3)"),
        ("eda_report.md", cfg.reports_dir / "eda_report.md", "text/markdown", "Báo cáo Phân tích khám phá EDA (CP3)"),
        ("kpi_results.csv", cfg.processed_dir / "kpi_results.csv", "text/csv", "Bảng kết quả KPI chuẩn hóa (CP4)"),
        ("diagnostic_report.md", cfg.reports_dir / "diagnostic_report.md", "text/markdown", "Báo cáo Phân tích chẩn đoán (CP4)"),
        ("freshfood_analytics_report.md", cfg.reports_dir / "freshfood_analytics_report.md", "text/markdown", "Báo cáo tổng hợp điều hành (CP5)"),
    ]
    existing = [(fn, p, mime, desc) for fn, p, mime, desc in artifacts if p.exists()]
    if not existing:
        return
    with st.expander(f"Kho tệp đầu ra thực tế để tải xuống ({len(existing)} tệp đã sinh)", expanded=False):
        cols = st.columns(2, gap="small")
        for idx, (fn, path, mime, desc) in enumerate(existing):
            with cols[idx % 2]:
                size_kb = path.stat().st_size / 1024.0
                st.download_button(
                    f"Tải {fn} ({size_kb:,.1f} KB)",
                    data=path.read_bytes(),
                    file_name=fn,
                    mime=mime,
                    help=desc,
                    key=f"dl_artifact_{cfg.project_root.name}_{path.parent.name}_{fn}",
                    width="stretch",
                )
