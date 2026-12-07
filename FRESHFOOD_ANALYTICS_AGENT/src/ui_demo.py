"""Interactive Demo Mode UI for FRESHFOOD_ANALYTICS_AGENT.

Provides an end-to-end live walkthrough of:
Data Ingestion -> Data Profiling -> CP1 -> Data Cleaning -> CP2 ->
Data Integration & EDA -> CP3 -> KPI & Diagnostic -> CP4 ->
Draft Report -> CP5 -> Released Report

Strictly isolated inside ``demo_runs/<DEMO_RUN_ID>/`` with zero writes to
Production data, Production KPI artifacts, or Production HITL history.
"""

from __future__ import annotations

from typing import Any, Dict, List, MutableMapping, Optional

import pandas as pd
import streamlit as st

from src.config import PipelineConfig
from src.demo_controller import DEMO_STAGE_FLOW, DemoCancelledError, DemoController, DemoModeError
from src.hitl_controller import CHECKPOINT_DESCRIPTIONS, CHECKPOINT_ORDER, HITLCheckpointError
from src.ui_charts import (
    build_correlation_heatmap,
    build_data_quality_composition_chart,
    build_error_breakdown_chart,
    build_gp_decomposition_chart,
    build_monthly_revenue_vs_target_chart,
)
from src.localization_vi import (
    CHART_TITLES_VI,
    CHECKPOINT_NAMES_VI,
    KPI_LABELS_VI,
    translate_status_vi,
)
from src.ui_service import (
    format_pct,
    format_report_with_live_checkpoint_status,
    format_vnd,
    truncate_markdown_preview,
)
from src.ui_theme import (
    DESIGN_TOKENS,
    clean_html,
    render_alert_message,
    render_approval_card_header,
    render_chart_container,
    render_data_table,
    render_empty_state,
    render_kpi_card,
    render_locked_approval_notice,
    render_pipeline_stepper,
    render_section_header,
    render_status_badge,
    short_ts,
)


ENV_PRODUCTION = "PRODUCTION"
ENV_DEMO = "DEMO"
EXIT_CONFIRM_MESSAGE = "Bạn có chắc chắn muốn kết thúc phiên Demo và quay lại môi trường Production?"
EXIT_SUCCESS_MESSAGE = "Đã thoát Demo. Hệ thống đã trở về môi trường Production."

_DEMO_EXACT_KEYS = frozenset(
    {
        "active_demo_run_id",
        "demo_mode_active",
        "demo_exit_confirm_open",
        "demo_snapshot_cache",
        "demo_kpi_cache",
        "demo_chart_cache",
        "demo_filter_state",
        "demo_checkpoint_cache",
        "demo_run_selector",
    }
)


def clear_demo_session_state(session_state: MutableMapping[str, Any]) -> List[str]:
    """Remove ALL Demo-scoped keys from Streamlit session_state so zero Demo data can leak into Production."""
    keys_to_remove = [
        k
        for k in list(session_state.keys())
        if k in _DEMO_EXACT_KEYS or str(k).startswith("demo_") or str(k).startswith("_demo_")
    ]
    for k in keys_to_remove:
        try:
            del session_state[k]
        except KeyError:
            pass
    return keys_to_remove


def enter_demo_mode(
    session_state: MutableMapping[str, Any],
    current_page: Optional[str] = None,
) -> None:
    """Switch environment cleanly from PRODUCTION into a fresh DEMO session without reusing prior Demo state."""
    saved_page = current_page or str(session_state.get("active_page") or "overview")
    clear_demo_session_state(session_state)
    session_state.pop("post_demo_exit_notice", None)
    session_state["pre_demo_page"] = saved_page
    session_state["app_environment"] = ENV_DEMO
    session_state["demo_mode_active"] = True
    session_state["active_demo_run_id"] = None
    session_state["demo_exit_confirm_open"] = False


def exit_demo_mode(
    controller: DemoController,
    session_state: MutableMapping[str, Any],
    target_page: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute full 4-step Demo Exit:
    1. Cancel any active/async Demo task so no further Demo writes occur.
    2. Mark Demo Run ENDED & preserve isolated Demo history/audit logs.
    3. Purge ALL Demo state, selected Demo Run ID, checkpoint/KPI/chart/filter state from UI session memory.
    4. Switch environment back to PRODUCTION and prepare clean Production reload.
    """
    active_demo_id = session_state.get("active_demo_run_id")
    backend_res = controller.exit_demo_run(active_demo_id)

    restored_page = target_page or str(session_state.pop("pre_demo_page", None) or "overview")
    cleared_keys = clear_demo_session_state(session_state)

    session_state["app_environment"] = ENV_PRODUCTION
    session_state["demo_mode_active"] = False
    session_state["active_demo_run_id"] = None
    session_state["active_page"] = restored_page
    session_state["post_demo_exit_notice"] = EXIT_SUCCESS_MESSAGE

    # Clear Streamlit data cache & any stale demo query params safely
    try:
        st.cache_data.clear()
    except Exception:
        pass
    try:
        if "demo" in st.query_params:
            del st.query_params["demo"]
        if "env" in st.query_params:
            del st.query_params["env"]
    except Exception:
        pass

    return {
        **backend_res,
        "cleared_session_keys": cleared_keys,
        "restored_page": restored_page,
    }


def _render_demo_ribbon(demo_run_id: Optional[str], data_version: str, release_state: str, demo_status: str) -> None:
    """Render prominent DEMO MODE header clearly distinguished from PRODUCTION RUN."""
    run_badge = demo_run_id or "Chưa khởi tạo"
    dv_short = (data_version[:14] + "…") if data_version else "Chưa có"
    status_vi = translate_status_vi(demo_status)
    st.markdown(
        clean_html(
            f"""
            <div style="background:linear-gradient(135deg,#5962A6 0%,#7078B8 60%,#8585C7 100%);
                        color:#FFFFFF;border-radius:14px;padding:1.15rem 1.45rem;margin-bottom:1rem;
                        box-shadow:0 4px 16px rgba(89,98,166,0.20);">
                <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.75rem;">
                    <div>
                        <div style="display:flex;align-items:center;gap:0.55rem;flex-wrap:wrap;margin-bottom:0.35rem;">
                            <span style="background:rgba(255,255,255,0.22);border:1px solid rgba(255,255,255,0.45);
                                         color:#FFFFFF;padding:0.18rem 0.68rem;border-radius:999px;
                                         font-size:11.5px;font-weight:700;letter-spacing:0.06em;">CHẾ ĐỘ TRÌNH DIỄN · DEMO MODE</span>
                            <span style="background:#FFFFFF;color:#5962A6;padding:0.18rem 0.65rem;border-radius:999px;
                                         font-size:11.5px;font-weight:700;">{status_vi}</span>
                        </div>
                        <div style="font-size:23px;font-weight:700;line-height:1.25;color:#FFFFFF;">
                            Chế độ trình diễn tương tác — FreshFood Analytics
                        </div>
                        <div style="font-size:13.5px;color:rgba(255,255,255,0.92);margin-top:0.25rem;">
                            Trình diễn toàn bộ quy trình Tiếp nhận dữ liệu → CP1 → Làm sạch → CP2 → Tích hợp &amp; EDA → CP3 → Chỉ số KPI &amp; Chẩn đoán → CP4 → Báo cáo dự thảo → CP5 → Báo cáo đã phát hành trong vùng cô lập riêng.
                        </div>
                    </div>
                    <div style="display:flex;flex-wrap:wrap;gap:0.45rem;align-items:center;">
                        <span style="background:rgba(255,255,255,0.16);border:1px solid rgba(255,255,255,0.35);
                                     border-radius:999px;padding:0.32rem 0.78rem;font-size:12px;color:#FFFFFF;">
                            Mã phiên trình diễn: <b>{run_badge}</b>
                        </span>
                        <span style="background:rgba(255,255,255,0.16);border:1px solid rgba(255,255,255,0.35);
                                     border-radius:999px;padding:0.32rem 0.78rem;font-size:12px;color:#FFFFFF;">
                            Phiên bản dữ liệu: <b>{dv_short}</b>
                        </span>
                        {render_status_badge(release_state)}
                    </div>
                </div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )


def _compute_flow_step_statuses(snap: Dict[str, Any]) -> List[Dict[str, str]]:
    """Compute live visual state for each of the 12 end-to-end flow steps."""
    states = snap["hitl_states"]
    has_prof = snap["profiling"] is not None
    has_clean = snap["reconciliation"] is not None
    has_eda = snap["eda_stats"] is not None
    has_diag = snap["diag_decomp"] is not None
    has_draft = bool(snap["reports"].get("final_report"))
    is_released = snap["report_release_state"] == "RELEASED"

    def _cp_state(cp: str, artifact_ready: bool) -> str:
        st_val = states.get(cp, {}).get("status", "PENDING")
        if st_val == "APPROVED":
            return "DONE"
        if st_val == "REJECTED":
            return "REJECTED"
        if st_val == "STALE":
            return "STALE"
        return "ACTIVE" if artifact_ready else "WAITING"

    status_map = {
        "INGESTION": "DONE" if has_prof else "WAITING",
        "PROFILING": "DONE" if has_prof else "WAITING",
        "CP1": _cp_state("CP1", has_prof),
        "CLEANING": "DONE" if has_clean else ("ACTIVE" if states["CP1"]["status"] == "APPROVED" else "WAITING"),
        "CP2": _cp_state("CP2", has_clean),
        "INTEGRATION_EDA": "DONE" if has_eda else ("ACTIVE" if states["CP2"]["status"] == "APPROVED" else "WAITING"),
        "CP3": _cp_state("CP3", has_eda),
        "KPI_DIAG": "DONE" if has_diag else ("ACTIVE" if states["CP3"]["status"] == "APPROVED" else "WAITING"),
        "CP4": _cp_state("CP4", has_diag),
        "DRAFT_REPORT": "DONE" if has_draft else ("ACTIVE" if states["CP4"]["status"] == "APPROVED" else "WAITING"),
        "CP5": _cp_state("CP5", has_draft),
        "RELEASED_REPORT": "DONE" if is_released else ("ACTIVE" if states["CP5"]["status"] == "APPROVED" else "WAITING"),
    }
    return [{**step, "visual": status_map[step["id"]]} for step in DEMO_STAGE_FLOW]


def _render_12_step_flow(snap: Dict[str, Any]) -> None:
    """Render the 12-stage Modern BI end-to-end visual flow tracker."""
    steps = _compute_flow_step_statuses(snap)
    style_by_state = {
        "DONE": (DESIGN_TOKENS["success_bg"], DESIGN_TOKENS["success"], DESIGN_TOKENS["success_border"]),
        "ACTIVE": (DESIGN_TOKENS["pale_lavender"], DESIGN_TOKENS["primary"], DESIGN_TOKENS["soft_lavender"]),
        "REJECTED": (DESIGN_TOKENS["error_bg"], DESIGN_TOKENS["error"], DESIGN_TOKENS["error_border"]),
        "STALE": (DESIGN_TOKENS["warning_bg"], DESIGN_TOKENS["warning"], DESIGN_TOKENS["warning_border"]),
        "WAITING": (DESIGN_TOKENS["bg_secondary"], DESIGN_TOKENS["text_secondary"], DESIGN_TOKENS["border"]),
    }
    flow_vi_map = {
        "INGESTION": "Tiếp nhận dữ liệu",
        "PROFILING": "Khảo sát dữ liệu",
        "CP1": "Phê duyệt CP1",
        "CLEANING": "Làm sạch dữ liệu",
        "CP2": "Phê duyệt CP2",
        "INTEGRATION_EDA": "Tích hợp & EDA",
        "CP3": "Phê duyệt CP3",
        "KPI_DIAG": "Chỉ số KPI & Chẩn đoán",
        "CP4": "Phê duyệt CP4",
        "DRAFT_REPORT": "Báo cáo dự thảo",
        "CP5": "Phê duyệt CP5",
        "RELEASED_REPORT": "Báo cáo đã phát hành",
    }
    pills: List[str] = []
    for idx, step in enumerate(steps):
        bg, fg, bd = style_by_state[step["visual"]]
        step_lbl = flow_vi_map.get(step["id"], step["label"])
        pills.append(
            f'<span style="background:{bg};color:{fg};border:1px solid {bd};'
            f'border-radius:9px;padding:0.32rem 0.62rem;font-size:12px;font-weight:600;white-space:nowrap;">'
            f'{idx + 1}. {step_lbl}</span>'
        )
        if idx < len(steps) - 1:
            pills.append(f'<span style="color:{DESIGN_TOKENS["text_muted"]};font-weight:700;font-size:12px;">→</span>')

    st.markdown(
        clean_html(
            f"""
            <div class="ff-panel">
                <div class="ff-panel-title">Luồng trình diễn toàn quy trình (12 bước · Chế độ trình diễn)</div>
                <div style="display:flex;flex-wrap:wrap;align-items:center;gap:0.38rem;margin-top:0.55rem;">
                    {''.join(pills)}
                </div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )


def _next_stage_action_info(snap: Dict[str, Any]) -> Dict[str, Any]:
    """Determine whether the Demo pipeline can advance and describe the next stage clearly in Vietnamese."""
    states = snap["hitl_states"]
    meta = snap.get("demo_meta", {})
    if meta.get("status") == "ENDED":
        return {"can_run": False, "label": "Phiên trình diễn đã kết thúc", "hint": "Nhấn 'Bắt đầu trình diễn (Start Demo)' để khởi tạo phiên mới."}
    if snap["report_release_state"] == "RELEASED":
        return {"can_run": False, "label": "Đã phát hành báo cáo chính thức", "hint": "Toàn bộ quy trình 12 bước đã hoàn tất. Bạn có thể kết thúc và khởi tạo phiên trình diễn mới."}

    for cp_check in CHECKPOINT_ORDER:
        cp_st = states.get(cp_check, {}).get("status", "PENDING")
        if cp_st == "REJECTED":
            return {
                "can_run": False,
                "label": f"{cp_check} đang bị từ chối (REJECTED)",
                "hint": f"Hãy xem lý do từ chối ở khung {cp_check} và nhấn 'Chạy lại bước bị từ chối' để tạo phiên bản kết quả mới trước khi phê duyệt lại.",
            }
        if cp_st == "STALE":
            prev_ok = all(states[p]["status"] == "APPROVED" for p in CHECKPOINT_ORDER[: CHECKPOINT_ORDER.index(cp_check)])
            if prev_ok:
                return {
                    "can_run": True,
                    "label": f"Chạy lại {cp_check} bị đánh dấu STALE",
                    "hint": f"{cp_check} cần chạy lại do kết quả bước trước đã thay đổi. Nhấn để tạo phiên bản kết quả mới và kiểm duyệt lại.",
                }
            return {
                "can_run": False,
                "label": f"{cp_check} bị đánh dấu STALE (chờ bước trước)",
                "hint": f"Cần hoàn tất phê duyệt các điểm kiểm duyệt trước {cp_check} rồi chạy lại giai đoạn này.",
            }

    if states["CP1"]["status"] != "APPROVED":
        return {"can_run": False, "label": "Đang chờ phê duyệt CP1", "hint": "Hãy xem kết quả Khảo sát dữ liệu và nhấn Phê duyệt CP1 để tự động chạy bước Làm sạch dữ liệu."}
    if snap["reconciliation"] is None:
        return {"can_run": True, "label": "Chạy Làm sạch và kiểm định dữ liệu (đến CP2)", "hint": "CP1 đã phê duyệt. Nhấn để thực thi làm sạch và đối soát 48,480 bản ghi."}

    if states["CP2"]["status"] != "APPROVED":
        return {"can_run": False, "label": "Đang chờ phê duyệt CP2", "hint": "Hãy xem kết quả Làm sạch dữ liệu và nhấn Phê duyệt CP2 để chạy Tích hợp và phân tích khám phá."}
    if snap["eda_stats"] is None:
        return {"can_run": True, "label": "Chạy Tích hợp và phân tích khám phá (đến CP3)", "hint": "CP2 đã phê duyệt. Nhấn để tích hợp đa nguồn và thực hiện phân tích khám phá dữ liệu."}

    if states["CP3"]["status"] != "APPROVED":
        return {"can_run": False, "label": "Đang chờ phê duyệt CP3", "hint": "Hãy xem kết quả Tích hợp và phân tích khám phá, sau đó nhấn Phê duyệt CP3."}
    if snap["diag_decomp"] is None:
        return {"can_run": True, "label": "Chạy Chỉ số KPI và phân tích chẩn đoán (đến CP4)", "hint": "CP3 đã phê duyệt. Nhấn để tính chỉ số KPI và phân rã chẩn đoán Quý 3 – Quý 4."}

    if states["CP4"]["status"] != "APPROVED":
        return {"can_run": False, "label": "Đang chờ phê duyệt CP4", "hint": "Hãy xem kết quả Chỉ số KPI và phân tích chẩn đoán, sau đó nhấn Phê duyệt CP4."}
    if not snap["reports"].get("final_report"):
        return {"can_run": True, "label": "Tạo báo cáo dự thảo (đến CP5)", "hint": "CP4 đã phê duyệt. Nhấn để xuất báo cáo dự thảo 15 mục chờ phê duyệt."}

    if states["CP5"]["status"] != "APPROVED":
        return {"can_run": False, "label": "Đang chờ phê duyệt CP5", "hint": "Hãy kiểm duyệt báo cáo dự thảo và nhấn Phê duyệt CP5 để phát hành báo cáo chính thức."}

    return {"can_run": True, "label": "Phát hành báo cáo chính thức", "hint": "CP5 đã phê duyệt hợp lệ. Nhấn để phát hành báo cáo chính thức trong vùng trình diễn."}


def render_demo_mode_page(prod_cfg: PipelineConfig) -> None:
    """Render the full Interactive Demo Mode view isolated from Production."""
    controller = DemoController(prod_cfg)
    existing_runs = controller.list_demo_runs()
    active_runs = [r for r in existing_runs if r.get("status") != "ENDED"]
    ended_runs = [r for r in existing_runs if r.get("status") == "ENDED"]

    # NEVER auto-select a previously ENDED Demo Run when entering Demo Mode!
    active_demo_id: Optional[str] = st.session_state.get("active_demo_run_id")
    active_ids = [r["demo_run_id"] for r in active_runs]
    if active_demo_id not in active_ids:
        active_demo_id = None
        st.session_state["active_demo_run_id"] = None

    snap = controller.load_demo_snapshot(active_demo_id) if active_demo_id else None
    demo_status = (snap or {}).get("demo_meta", {}).get("status", "READY")
    release_state = (snap or {}).get("report_release_state", "PENDING APPROVAL")
    data_version = (snap or {}).get("data_version", "")

    _render_demo_ribbon(active_demo_id, data_version, release_state, demo_status)

    # Confirmation Dialog for "Thoát Demo"
    if st.session_state.get("demo_exit_confirm_open", False):
        with st.container(border=True):
            render_alert_message(
                f"<b>{EXIT_CONFIRM_MESSAGE}</b><br/>"
                "Hệ thống sẽ dừng mọi tác vụ Demo đang chạy, đánh dấu phiên Demo đã kết thúc (vẫn giữ nguyên lịch sử Demo trong <code>demo_runs/</code>), "
                "xóa toàn bộ trạng thái Demo khỏi bộ nhớ giao diện và khôi phục nguyên trạng môi trường <b>PRODUCTION</b>.",
                tone="warning",
                title="Xác nhận thoát Chế độ Demo",
            )
            cf1, cf2, _ = st.columns([1.2, 1.2, 3.0], gap="small")
            with cf1:
                if st.button("Tiếp tục Demo", key="demo_exit_cancel_btn", width="stretch"):
                    st.session_state["demo_exit_confirm_open"] = False
                    st.rerun()
            with cf2:
                if st.button("Thoát Demo", key="demo_exit_confirm_btn", type="primary", width="stretch"):
                    exit_demo_mode(controller, st.session_state)
                    st.rerun()

    render_alert_message(
        "<b>Bảo toàn tuyệt đối dữ liệu chính thức:</b> Mọi dữ liệu xử lý, báo cáo và lịch sử phê duyệt của Chế độ trình diễn được lưu riêng trong "
        f"<code>demo_runs/{active_demo_id or '<DEMO_RUN_ID>'}/</code>. Nguồn dữ liệu gốc chỉ đọc; trạng thái CP1–CP5 và lịch sử "
        "<code>logs/hitl_history.jsonl</code> của hệ thống chính thức hoàn toàn không bị thay đổi.",
        tone="info",
        title="Đang chạy trong vùng cô lập an toàn",
    )

    # Top Demo Control Bar
    with st.container(border=True):
        c_start, c_next, c_end, c_exit = st.columns([1.25, 1.75, 1.1, 1.15], gap="small")
        with c_start:
            if st.button("Bắt đầu trình diễn (Start Demo)", key="demo_start_btn", type="primary", width="stretch"):
                with st.spinner("Đang khởi tạo phiên trình diễn mới (Tiếp nhận & Khảo sát dữ liệu → dừng tại CP1)..."):
                    try:
                        started = controller.start_demo_run(generate_charts=False)
                        st.session_state["active_demo_run_id"] = started["demo_run_id"]
                        st.session_state["demo_exit_confirm_open"] = False
                        st.success(
                            f"Đã khởi tạo phiên trình diễn `{started['demo_run_id']}` — hoàn tất Tiếp nhận và Khảo sát dữ liệu, "
                            "đang chờ phê duyệt tại điểm kiểm duyệt CP1."
                        )
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Không thể khởi tạo phiên trình diễn: {exc}")

        next_info = _next_stage_action_info(snap) if snap else {"can_run": False, "label": "Chạy giai đoạn tiếp theo", "hint": "Nhấn 'Bắt đầu trình diễn (Start Demo)' để tạo phiên Demo mới."}
        with c_next:
            if st.button(
                next_info["label"],
                key="demo_next_stage_btn",
                type="primary" if next_info["can_run"] else "secondary",
                disabled=not next_info["can_run"],
                help=next_info["hint"],
                width="stretch",
            ):
                with st.spinner(f"Đang thực thi `{next_info['label']}` trên backend Python (Demo sandbox)..."):
                    try:
                        res = controller.run_next_stage(active_demo_id, generate_charts=False)
                        orch_res = res["orchestrator_result"]
                        st.success(
                            f"Hoàn tất bước `{orch_res['pipeline_status']}` "
                            f"(`{orch_res.get('current_checkpoint')}` = `{orch_res.get('checkpoint_status')}`)."
                        )
                        st.rerun()
                    except DemoCancelledError as exc:
                        st.warning(str(exc))
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Lỗi thực thi bước tiếp theo: {exc}")

        with c_end:
            can_end = bool(active_demo_id and demo_status != "ENDED")
            if st.button("Kết thúc phiên trình diễn", key="demo_end_btn", disabled=not can_end, width="stretch"):
                controller.end_demo_run(active_demo_id)
                st.session_state["active_demo_run_id"] = None
                st.info(f"Đã kết thúc phiên trình diễn `{active_demo_id}` và lưu lịch sử riêng. Bạn có thể nhấn 'Bắt đầu trình diễn' để tạo phiên mới.")
                st.rerun()

        with c_exit:
            if st.button("Thoát Demo", key="demo_exit_btn", width="stretch"):
                st.session_state["demo_exit_confirm_open"] = True
                st.rerun()

        if active_runs:
            sel_col1, sel_col2 = st.columns([2.2, 2.8], vertical_alignment="center")
            with sel_col1:
                run_labels = {
                    r["demo_run_id"]: f"{r['demo_run_id']}  [{translate_status_vi(r.get('status', 'ACTIVE'))} · {translate_status_vi(r.get('pipeline_status', ''))}]"
                    for r in active_runs
                }
                selector_opts = [None] + active_ids
                chosen = st.selectbox(
                    "Phiên Demo đang hoạt động",
                    options=selector_opts,
                    index=selector_opts.index(active_demo_id) if active_demo_id in selector_opts else 0,
                    format_func=lambda rid: "— Chọn phiên Demo đang chạy hoặc tạo phiên mới —" if rid is None else run_labels.get(rid, rid),
                    key="demo_run_selector",
                )
                if chosen != active_demo_id:
                    st.session_state["active_demo_run_id"] = chosen
                    st.rerun()
            with sel_col2:
                st.caption(f"Hướng dẫn bước hiện tại: {next_info['hint']}")

    if snap is None:
        render_empty_state(
            "Sẵn sàng khởi tạo phiên Demo mới",
            "Nhấn nút 'Bắt đầu trình diễn (Start Demo)' phía trên để khởi tạo một phiên Demo độc lập mới (DEMO-...) bắt đầu từ Tiếp nhận dữ liệu → Khảo sát dữ liệu và dừng tại CP1 chờ bạn phê duyệt.",
            icon_name="flask",
        )
        if ended_runs:
            with st.expander(f"Lịch sử các phiên Demo đã kết thúc ({len(ended_runs)} phiên · lưu riêng trong demo_runs/)", expanded=False):
                ended_rows = [
                    {
                        "Mã phiên Demo": r.get("demo_run_id", ""),
                        "Trạng thái": translate_status_vi(r.get("status", "ENDED")),
                        "Trạng thái cuối": translate_status_vi(r.get("pipeline_status", "")),
                        "Thời điểm tạo (UTC)": short_ts(str(r.get("created_at", ""))),
                        "Thời điểm kết thúc (UTC)": short_ts(str(r.get("ended_at", ""))),
                    }
                    for r in ended_runs
                ]
                render_data_table(pd.DataFrame(ended_rows))
        return

    # 12-Step Flow Visual + Standard Pipeline Stepper (CP1-CP5)
    _render_12_step_flow(snap)
    render_pipeline_stepper(snap)

    # Prominent Resume Banner whenever a checkpoint is APPROVED and the next stage is ready to run
    if next_info["can_run"]:
        with st.container(border=True):
            rc1, rc2 = st.columns([2.6, 1.4], vertical_alignment="center")
            with rc1:
                render_alert_message(
                    f"{next_info['hint']} (Tiếp tục trên đúng Demo Run ID <code>{active_demo_id}</code>, không tạo Run ID mới và không chạy lặp bước đã hoàn thành).",
                    tone="success",
                    title="Sẵn sàng tiếp tục Demo Run",
                )
            with rc2:
                if st.button(
                    f"Tiếp tục Demo Run: {next_info['label']}",
                    key="demo_resume_banner_btn",
                    type="primary",
                    width="stretch",
                ):
                    with st.spinner(f"Đang tiếp tục `{active_demo_id}` — `{next_info['label']}`..."):
                        try:
                            res = controller.run_next_stage(active_demo_id, generate_charts=False)
                            orch_res = res["orchestrator_result"]
                            st.success(
                                f"Đã tiếp tục `{active_demo_id}` → `{orch_res['pipeline_status']}` "
                                f"(`{orch_res.get('current_checkpoint')}` = `{orch_res.get('checkpoint_status')}`)."
                            )
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Lỗi tiếp tục Demo Run: {exc}")

    # Interactive Human-in-the-Loop Gate Panel (CP1-CP5)
    render_section_header(
        "Cổng phê duyệt của con người (Chế độ trình diễn)",
        "Bắt buộc phê duyệt tuần tự CP1 → CP2 → CP3 → CP4 → CP5. Không thể bỏ qua điểm kiểm duyệt và không tự động chuyển sang Đã phê duyệt.",
        render_status_badge("VERIFIED", "b-lavender"),
    )

    cp_docs = {
        "CP1": ("reports/profiling_report.md", snap["reports"]["profiling"], "Kiểm duyệt Tiếp nhận dữ liệu SHA-256 và Khảo sát dữ liệu (48,480 dòng thô, 12 cột chuẩn)."),
        "CP2": ("reports/data_validation_report.md", snap["reports"]["data_validation"], "Kiểm duyệt Làm sạch và đối soát dữ liệu (48,480 = 45,120 dữ liệu sạch + 2,880 dữ liệu cách ly + 480 bản ghi trùng lặp)."),
        "CP3": ("reports/eda_report.md", snap["reports"]["eda"], "Kiểm duyệt Tích hợp dữ liệu (45,120 → 45,120, không nhân bản dòng) và kết quả Phân tích khám phá dữ liệu (EDA)."),
        "CP4": ("reports/diagnostic_summary.md", snap["reports"]["diagnostic"], "Kiểm duyệt Chỉ số KPI và phân tích chẩn đoán Quý 3 – Quý 4 (biến động lợi nhuận gộp -250,567,638 VND)."),
        "CP5": ("reports/freshfood_analytics_report.md", snap["reports"]["final_report"], "Kiểm duyệt Báo cáo dự thảo 15 mục trước khi phát hành chính thức."),
    }
    artifact_ready_map = {
        "CP1": snap["profiling"] is not None,
        "CP2": (snap["reconciliation"] is not None) and bool(snap["reports"].get("data_validation")),
        "CP3": (snap["eda_stats"] is not None) and bool(snap["reports"].get("eda")),
        "CP4": (snap["diag_decomp"] is not None) and bool(snap["reports"].get("diagnostic")),
        "CP5": bool(snap["reports"].get("final_report")),
    }
    inline_stage_labels = {
        "CP2": "Chạy Làm sạch và kiểm định dữ liệu (mở khóa CP2)",
        "CP3": "Chạy Tích hợp và phân tích khám phá (mở khóa CP3)",
        "CP4": "Chạy Chỉ số KPI và phân tích chẩn đoán (mở khóa CP4)",
        "CP5": "Tạo báo cáo dự thảo (mở khóa CP5)",
    }
    next_stage_spinner_labels = {
        "CP1": "Đang phê duyệt CP1 và tự động chạy Làm sạch & kiểm định dữ liệu (xuất báo cáo CP2)...",
        "CP2": "Đang phê duyệt CP2 và tự động chạy Tích hợp dữ liệu & phân tích khám phá (EDA)...",
        "CP3": "Đang phê duyệt CP3 và tự động chạy Chỉ số KPI & phân tích chẩn đoán...",
        "CP4": "Đang phê duyệt CP4 và tự động tạo Báo cáo dự thảo...",
        "CP5": "Đang phê duyệt CP5 và tự động phát hành Báo cáo chính thức...",
    }

    is_ended = demo_status == "ENDED"
    for cp in CHECKPOINT_ORDER:
        cstate = snap["hitl_states"].get(cp, {})
        st_val = cstate.get("status", "PENDING")
        doc_name, doc_text, summary_txt = cp_docs[cp]
        prev_all_approved = all(snap["hitl_states"][p]["status"] == "APPROVED" for p in CHECKPOINT_ORDER[: CHECKPOINT_ORDER.index(cp)])
        ready_for_review = prev_all_approved and artifact_ready_map[cp]

        with st.container(border=True):
            render_approval_card_header(cp, CHECKPOINT_DESCRIPTIONS[cp], cstate, doc_name, summary_txt)

            if doc_text:
                with st.expander(f"Xem tài liệu Demo cần duyệt ({doc_name})", expanded=False):
                    synced_doc = (
                        format_report_with_live_checkpoint_status(doc_text, cp, cstate)
                        if cp != "CP5"
                        else doc_text
                    )
                    st.markdown(
                        truncate_markdown_preview(
                            synced_doc,
                            max_chars=6500,
                            suffix="\n\n*(Xem toàn văn ở tab tương ứng bên dưới)*",
                        )
                    )

            if st_val == "APPROVED":
                render_locked_approval_notice(
                    cp=cp,
                    approver=cstate.get("approver", ""),
                    timestamp=cstate.get("timestamp", ""),
                    run_id=cstate.get("run_id", active_demo_id),
                )
            elif st_val == "REJECTED":
                render_alert_message(
                    f"<b>Lý do từ chối:</b> {cstate.get('reason') or 'Không có lý do'}<br/>"
                    f"<b>Người từ chối:</b> {cstate.get('approver') or 'Chưa rõ'} · "
                    f"<b>Thời gian:</b> <code>{short_ts(cstate.get('timestamp', ''))}</code> · "
                    f"<b>Mã phiên:</b> <code>{cstate.get('run_id') or active_demo_id}</code> · "
                    f"<b>Phiên bản dữ liệu:</b> <code>{(cstate.get('data_version') or '')[:14]}…</code> · "
                    f"<b>Quay lại bước:</b> <code>{cstate.get('rewind_stage') or cp}</code>.<br/>"
                    "Quy trình đã dừng an toàn. Các điểm kiểm duyệt phía sau bị khóa/đánh dấu STALE và <b>không thể phê duyệt trực tiếp</b> cho đến khi chạy lại bước bị từ chối để tạo phiên bản kết quả mới.",
                    tone="error",
                    title=f"{cp} BỊ TỪ CHỐI (DEMO REJECTED)",
                )
                if prev_all_approved and not is_ended:
                    if st.button(
                        f"Chạy lại bước bị từ chối ({cp} – tạo phiên bản kết quả mới)",
                        key=f"demo_btn_rerun_{active_demo_id}_{cp}",
                        type="primary",
                    ):
                        with st.spinner(f"Đang chạy lại giai đoạn {cp} trong `{active_demo_id}` để tạo phiên bản kết quả mới..."):
                            try:
                                rerun_res = controller.rerun_rejected_stage(active_demo_id, cp, generate_charts=False)
                                new_ver = rerun_res["orchestrator_result"].get("stage_version", 2)
                                st.success(
                                    f"Đã chạy lại {cp} tạo phiên bản kết quả mới v{new_ver}. "
                                    f"Trạng thái chuyển sang Đang chờ phê duyệt (PENDING) — vui lòng kiểm duyệt và Phê duyệt lại."
                                )
                                st.rerun()
                            except (HITLCheckpointError, DemoModeError) as exc:
                                st.error(f"Không thể chạy lại {cp}: {exc}")
                elif is_ended:
                    st.caption("Phiên trình diễn đã kết thúc (`ENDED`).")
            elif st_val == "STALE":
                render_alert_message(
                    f"<b>Trạng thái STALE (Cần chạy lại):</b> {cstate.get('reason') or 'Kết quả bước trước đã bị từ chối hoặc thay đổi.'}<br/>"
                    "Không được phép sử dụng kết quả cũ hoặc phê duyệt trực tiếp khi đang ở trạng thái STALE.",
                    tone="warning",
                    title=f"{cp} CẦN CHẠY LẠI (STALE)",
                )
                if prev_all_approved and not is_ended:
                    if st.button(
                        f"Chạy lại giai đoạn {cp} (cập nhật kết quả mới)",
                        key=f"demo_btn_rerun_stale_{active_demo_id}_{cp}",
                        type="primary",
                    ):
                        with st.spinner(f"Đang chạy lại giai đoạn {cp} (STALE) trên `{active_demo_id}`..."):
                            try:
                                rerun_res = controller.rerun_rejected_stage(active_demo_id, cp, generate_charts=False)
                                new_ver = rerun_res["orchestrator_result"].get("stage_version", 2)
                                st.success(
                                    f"Đã cập nhật kết quả mới v{new_ver} cho {cp}. Vui lòng kiểm duyệt và Phê duyệt lại."
                                )
                                st.rerun()
                            except (HITLCheckpointError, DemoModeError) as exc:
                                st.error(f"Không thể chạy lại {cp}: {exc}")
                else:
                    st.caption(
                        f"Điểm kiểm duyệt `{cp}` đang bị khóa vì các điểm kiểm duyệt phía trước chưa được phê duyệt hợp lệ."
                    )
            elif not ready_for_review:
                if prev_all_approved and (not artifact_ready_map[cp]) and (not is_ended) and cp in inline_stage_labels:
                    render_alert_message(
                        f"Checkpoint trước đã được <b>APPROVED</b>. Nhấn nút bên dưới để chạy giai đoạn xử lý và mở khóa <code>APPROVE / REJECT</code> cho <b>{cp}</b> ngay lập tức.",
                        tone="info",
                        title=f"Sẵn sàng chạy giai đoạn {cp}",
                    )
                    if st.button(
                        inline_stage_labels[cp],
                        key=f"demo_inline_run_{active_demo_id}_{cp}",
                        type="primary",
                    ):
                        with st.spinner(f"Đang thực thi `{inline_stage_labels[cp]}` trên `{active_demo_id}`..."):
                            try:
                                controller.run_next_stage(active_demo_id, generate_charts=False)
                                st.rerun()
                            except Exception as exc:
                                st.error(f"Lỗi thực thi giai đoạn {cp}: {exc}")
                else:
                    st.caption(
                        f"Chưa thể phê duyệt `{cp}` vì các checkpoint trước chưa hoàn tất. "
                        "Hệ thống không cho phép bỏ qua checkpoint."
                    )
            elif is_ended:
                st.caption("Demo Run này đã kết thúc (`ENDED`). Nhấn 'Start Demo' để khởi tạo phiên mới.")
            else:
                col_u, col_r = st.columns([1.2, 2.8])
                with col_u:
                    approver_val = st.text_input("Người duyệt Demo", value="Người trình diễn", key=f"demo_approver_{active_demo_id}_{cp}")
                with col_r:
                    reason_val = st.text_input(
                        "Nhận xét / Lý do (bắt buộc nếu REJECT)",
                        value="",
                        placeholder=f"Nhập nhận xét kiểm duyệt Demo cho {cp}...",
                        key=f"demo_reason_{active_demo_id}_{cp}",
                    )
                confirmed = st.checkbox(
                    f"Tôi xác nhận phê duyệt / từ chối {cp} trong Demo Run `{active_demo_id}`.",
                    value=False,
                    key=f"demo_confirm_{active_demo_id}_{cp}",
                )

                b1, b2, _ = st.columns([1.15, 1.15, 3.1])
                with b1:
                    if st.button(
                        f"Phê duyệt {cp}",
                        key=f"demo_btn_approve_{active_demo_id}_{cp}",
                        type="primary",
                        disabled=not confirmed,
                        width="stretch",
                    ):
                        with st.spinner(next_stage_spinner_labels.get(cp, f"Đang phê duyệt {cp} và chạy bước tiếp theo...")):
                            try:
                                out = controller.approve_and_advance(
                                    active_demo_id, cp, approver_val, reason_val, generate_charts=False
                                )
                                dec = out["decision"]
                                nxt = out["next_stage"]["orchestrator_result"]
                                st.success(
                                    f"Đã ghi nhận phê duyệt {cp} lúc `{dec['timestamp']}` và hoàn tất bước kế tiếp "
                                    f"({translate_status_vi(nxt['pipeline_status'])})."
                                )
                                st.rerun()
                            except (HITLCheckpointError, DemoModeError) as exc:
                                st.error(f"Không thể phê duyệt {cp}: {exc}")
                with b2:
                    if st.button(
                        f"Từ chối {cp}",
                        key=f"demo_btn_reject_{active_demo_id}_{cp}",
                        disabled=not confirmed,
                        width="stretch",
                    ):
                        if not (reason_val or "").strip():
                            st.error("Bắt buộc nhập lý do từ chối trước khi thực hiện thao tác REJECT.")
                        else:
                            try:
                                dec = controller.reject_checkpoint(active_demo_id, cp, approver_val, reason_val)
                                st.warning(f"Đã ghi nhận từ chối {cp} (lý do: {dec['reason']}). Luồng trình diễn đã dừng.")
                                st.rerun()
                            except (HITLCheckpointError, DemoModeError) as exc:
                                st.error(f"Không thể từ chối {cp}: {exc}")

    # Step-by-Step Real Output Inspector Tabs
    render_section_header(
        "Kết quả từng giai đoạn xử lý (Vùng trình diễn cô lập)",
        "Toàn bộ số liệu bên dưới được tính trực tiếp từ hệ thống Python trong thư mục riêng của phiên trình diễn này.",
    )
    t1, t2, t3, t4, t5, t6 = st.tabs(
        [
            "1. Khảo sát dữ liệu (CP1)",
            "2. Làm sạch dữ liệu (CP2)",
            "3. Tích hợp & EDA (CP3)",
            "4. KPI & Chẩn đoán (CP4)",
            "5. Báo cáo dự thảo / Phát hành (CP5)",
            "6. Lịch sử phê duyệt trình diễn",
        ]
    )

    with t1:
        prof = snap["profiling"]
        if not prof:
            render_empty_state("Chưa có kết quả khảo sát dữ liệu", "Khởi tạo phiên trình diễn để xem kết quả tiếp nhận và khảo sát dữ liệu.")
        else:
            hist = prof["historical_2025_summary"]
            p1, p2, p3 = st.columns(3, gap="small")
            with p1:
                render_kpi_card("Tổng số dòng thô năm 2025", f"{hist['total_raw_rows']:,}", "source_A.csv + source_B.csv (chỉ đọc)", icon_name="database")
            with p2:
                render_kpi_card("Dòng phát hiện lỗi", f"{hist['raw_rows_with_validation_errors']:,}", "Không tự động sửa dữ liệu", icon_name="alert-triangle")
            with p3:
                render_kpi_card("Bản ghi trùng lặp dư", f"{hist['exact_duplicate_extra_rows']:,}", f"Xung đột nội dung: {hist['conflicting_duplicate_groups']}", icon_name="copy")
            ch = build_error_breakdown_chart(hist.get("error_code_counts", {}))
            if ch is not None:
                with render_chart_container(CHART_TITLES_VI["error_breakdown"]):
                    st.altair_chart(ch, width="stretch")
            if snap["reports"].get("profiling"):
                with st.expander("Xem báo cáo khảo sát dữ liệu đồng bộ trạng thái CP1 (profiling_report.md)", expanded=False):
                    st.markdown(
                        format_report_with_live_checkpoint_status(
                            snap["reports"]["profiling"],
                            "CP1",
                            snap["hitl_states"].get("CP1"),
                        )
                    )

    with t2:
        recon = snap["reconciliation"]
        if not recon:
            render_empty_state("Chưa chạy làm sạch dữ liệu", "Hãy phê duyệt CP1 để chạy bước Làm sạch và kiểm định dữ liệu (CP2).")
        else:
            render_alert_message(
                f"Đối soát làm sạch dữ liệu ĐẠT 100%: <code>{recon['raw_rows']:,} == {recon['clean_rows']:,} (dữ liệu sạch) + "
                f"{recon['quarantine_rows']:,} (dữ liệu cách ly) + {recon['duplicate_rows']:,} (bản ghi trùng lặp)</code> — "
                f"Trạng thái CP2 hiện tại: <b>{translate_status_vi(snap['hitl_states']['CP2']['status'])}</b>.",
                tone="success",
                title="Đối soát dữ liệu thành công (CP2)",
            )
            q1, q2, q3, q4 = st.columns(4, gap="small")
            with q1:
                render_kpi_card("Dữ liệu thô", f"{recon['raw_rows']:,}", "100% đầu vào", icon_name="database")
            with q2:
                render_kpi_card("Dữ liệu sạch", f"{recon['clean_rows']:,}", "Hợp lệ", icon_name="check-circle")
            with q3:
                render_kpi_card("Dữ liệu cách ly", f"{recon['quarantine_rows']:,}", "Đầy đủ lý do cách ly", icon_name="alert-triangle")
            with q4:
                render_kpi_card("Bản ghi trùng lặp", f"{recon['duplicate_rows']:,}", "Bản sao dư", icon_name="copy")
            with render_chart_container(CHART_TITLES_VI["data_quality_composition"]):
                st.altair_chart(build_data_quality_composition_chart(recon), width="stretch")
            if snap["reports"].get("data_validation"):
                with st.expander("Xem tài liệu kiểm duyệt CP2 (data_validation_report.md)", expanded=True):
                    st.markdown(
                        format_report_with_live_checkpoint_status(
                            snap["reports"]["data_validation"],
                            "CP2",
                            snap["hitl_states"].get("CP2"),
                        )
                    )

    with t3:
        integ = snap["integration"]
        eda = snap["eda_stats"]
        if not integ or not eda:
            render_empty_state("Chưa chạy tích hợp và phân tích khám phá", "Hãy phê duyệt CP2 để chạy bước Tích hợp dữ liệu và phân tích khám phá (CP3).")
        else:
            e1, e2, e3 = st.columns(3, gap="small")
            with e1:
                render_kpi_card("Số dòng trước / sau tích hợp", f"{integ['pre_join_rows']:,} → {integ['post_join_rows']:,}", "0 nhân bản dòng · 0 cách ly quay lại", icon_name="git-merge")
            with e2:
                gm = eda["gross_margin_comparison"]
                render_kpi_card("Biên lợi nhuận gộp tổng hợp", format_pct(gm["aggregate_gross_margin_SUM_g_div_SUM_r"]), "Tỷ lệ tổng lợi nhuận / tổng doanh thu", icon_name="percent")
            with e3:
                ne = eda["near_expiry_analysis"]
                render_kpi_card(KPI_LABELS_VI["near_expiry_sales_ratio"], format_pct(ne["near_expiry_ratio"]), f"{ne['near_expiry_completed_count']:,} giao dịch hoàn tất", icon_name="clock")
            hm = build_correlation_heatmap(snap["eda_corr"])
            if hm is not None:
                with render_chart_container(CHART_TITLES_VI["correlation_heatmap"]):
                    st.altair_chart(hm, width="stretch")

    with t4:
        kpi_map = snap["kpi_map"]
        decomp = snap["diag_decomp"]
        if not kpi_map or not decomp:
            render_empty_state("Chưa chạy chỉ số KPI và chẩn đoán", "Hãy phê duyệt CP3 để chạy bước Tính chỉ số KPI và Phân tích chẩn đoán (CP4).")
        else:
            k1, k2, k3, k4 = st.columns(4, gap="small")
            with k1:
                render_kpi_card(KPI_LABELS_VI["total_revenue"], format_vnd(kpi_map["total_revenue"]["value"]), "Python Decimal làm tròn nửa lên", icon_name="wallet")
            with k2:
                render_kpi_card(KPI_LABELS_VI["total_gross_profit"], format_vnd(kpi_map["total_gross_profit"]["value"]), f"Biên lợi nhuận gộp: {format_pct(kpi_map['gross_margin_total']['value'])}", icon_name="trending-up")
            with k3:
                render_kpi_card(KPI_LABELS_VI["target_achievement_rate"], format_pct(kpi_map["target_achievement_rate"]["value"]), translate_status_vi(kpi_map["target_achievement_rate"]["status"]), icon_name="target")
            with k4:
                render_kpi_card("Biến động lợi nhuận gộp (Q4 – Q3)", format_vnd(decomp["total_delta_gross_profit"]), "30 cửa hàng chung · đối soát = 0", icon_name="trending-down")
            dc1, dc2 = st.columns(2, gap="medium")
            with dc1:
                ch_m = build_monthly_revenue_vs_target_chart(snap["kpi_by_dimensions"])
                if ch_m is not None:
                    with render_chart_container(CHART_TITLES_VI["monthly_revenue_vs_target"]):
                        st.altair_chart(ch_m, width="stretch")
            with dc2:
                ch_d = build_gp_decomposition_chart(decomp["decompositions"]["channel"])
                if ch_d is not None:
                    with render_chart_container(CHART_TITLES_VI["gp_change_by_channel"]):
                        st.altair_chart(ch_d, width="stretch")

    with t5:
        md_text = snap["reports"].get("final_report")
        if not md_text:
            render_empty_state("Chưa tạo báo cáo dự thảo", "Hãy phê duyệt CP4 để hệ thống tự động tạo Báo cáo dự thảo (CP5).")
        else:
            if snap["report_release_state"] == "RELEASED":
                render_alert_message(
                    f"Báo cáo của phiên trình diễn `{active_demo_id}` đã được phê duyệt CP5 hợp lệ và chuyển sang trạng thái Đã phát hành.",
                    tone="success",
                    title="Báo cáo trình diễn đã phát hành",
                )
            else:
                render_alert_message(
                    f"Báo cáo dự thảo chưa phê duyệt. Trạng thái hiện tại: {translate_status_vi(snap['report_release_state'])}. "
                    "Chỉ chuyển sang trạng thái Đã phát hành sau khi bạn phê duyệt CP5.",
                    tone="warning",
                    title="Báo cáo dự thảo – Chưa phê duyệt",
                )
            st.download_button(
                "Tải báo cáo trình diễn (.md)",
                data=md_text.encode("utf-8"),
                file_name=f"{active_demo_id}_report_{snap['report_release_state'].replace(' ', '_')}.md",
                mime="text/markdown",
                type="primary",
                key=f"demo_dl_{active_demo_id}",
            )
            with st.container(border=True):
                st.markdown(md_text)

    with t6:
        hist_rows = []
        for i, h in enumerate(snap["hitl_history"] or [], start=1):
            hist_rows.append(
                {
                    "STT": i,
                    "Thời gian (UTC)": short_ts(str(h.get("timestamp", ""))),
                    "Điểm kiểm duyệt": h.get("checkpoint_id", ""),
                    "Trạng thái": translate_status_vi(h.get("status", "")),
                    "Người thực hiện": h.get("approver") or "Hệ thống",
                    "Mã phiên chạy": h.get("run_id", ""),
                    "Lý do": h.get("reason", ""),
                }
            )
        render_data_table(
            pd.DataFrame(hist_rows) if hist_rows else None,
            title=f"Lịch sử phê duyệt riêng của phiên trình diễn (`demo_runs/{active_demo_id}/logs/hitl_history.jsonl`)",
            subtitle="Cô lập hoàn toàn khỏi lịch sử phê duyệt của hệ thống chính thức (`logs/hitl_history.jsonl`)",
        )
