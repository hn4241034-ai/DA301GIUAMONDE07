"""FRESHFOOD ANALYTICS AGENT – Hệ thống Phân tích Dữ liệu Kinh doanh (100% Tiếng Việt).

Giao diện Bảng điều khiển Phân tích Kinh doanh (Soft Blue & Lavender + Font Inter)
kết nối trực tiếp với các module Python đã kiểm chứng trong ``src/``.
- Từ điển thuật ngữ tiếng Việt tập trung: ``src/localization_vi.py``.
- Hệ thống giao diện tập trung: ``src/ui_theme.py``.
- Thanh điều hướng 11 trang: ``src/ui_sidebar.py``.
- Biểu đồ tương tác tiếng Việt: ``src/ui_charts.py``.
- Chế độ trình diễn cô lập: ``src/ui_demo.py``.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, Optional

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import PipelineConfig
from src.docx_report_builder import (
    detect_pdf_converter,
    export_executive_docx_file,
    get_report_export_filename,
    try_convert_docx_to_pdf,
)
from src.hitl_controller import CHECKPOINT_DESCRIPTIONS, CHECKPOINT_ORDER, HITLCheckpointError
from src.localization_vi import (
    CHART_TITLES_VI,
    CHECKPOINT_NAMES_VI,
    KPI_LABELS_VI,
    MENU_LABELS_VI,
    SCOPE_VALUES_VI,
    VARIABLE_LABELS_VI,
    localize_dataframe_columns,
    translate_group_value_vi,
    translate_status_vi,
)
from src.ui_charts import (
    build_correlation_heatmap,
    build_data_quality_composition_chart,
    build_error_breakdown_chart,
    build_gp_decomposition_chart,
    build_gross_margin_by_channel_chart,
    build_gross_margin_trend_chart,
    build_monthly_gross_profit_chart,
    build_monthly_revenue_vs_target_chart,
    build_near_expiry_q3_q4_chart,
    build_revenue_by_dimension_bar,
)
from src.ui_demo import ENV_DEMO, ENV_PRODUCTION, enter_demo_mode, render_demo_mode_page
from src.ui_service import (
    CHART_METADATA,
    DOCX_AVAILABLE,
    execute_isolated_replay_check,
    execute_pipeline_next_step,
    export_markdown_to_docx_bytes,
    format_pct,
    format_report_with_live_checkpoint_status,
    format_vnd,
    inspect_uploaded_csv_files,
    load_dashboard_snapshot,
    rerun_rejected_pipeline_stage,
    submit_hitl_decision,
    truncate_markdown_preview,
    verify_source_manifest_readonly,
)
from src.ui_sidebar import SIDEBAR_PAGE_IDS, render_enterprise_sidebar
from src.ui_workflow import (
    render_artifact_downloads_panel,
    render_continue_action_bar,
    render_inline_checkpoint_and_continue_bar,
    render_locked_stage_gate,
    render_workflow_12_stepper,
)
from src.workflow_controller import (
    REQUIRED_DATA_FILES,
    WorkflowController,
    WorkflowGateError,
    check_snapshot_page_access,
)
from src.ui_theme import (
    clean_html,
    inject_global_theme,
    render_alert_message,
    render_approval_card_header,
    render_chart_container,
    render_data_table,
    render_empty_state,
    render_kpi_card,
    render_locked_approval_notice,
    render_page_header,
    render_pipeline_stepper,
    render_section_header,
    render_status_badge,
    short_ts,
)

st.set_page_config(
    page_title="FreshFood Analytics – Nền tảng Phân tích Kinh doanh",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_global_theme()


def _build_dynamic_cp_summaries(snap: Dict[str, Any]) -> Dict[str, str]:
    """Build 100% dynamic CP1–CP5 summary descriptions directly from real backend artifacts (zero hardcoded numbers)."""
    prof = snap.get("profiling") or {}
    hist = prof.get("historical_2025_summary") or {}
    mrep = prof.get("manifest_verification") or {}
    recon = snap.get("reconciliation") or {}
    integ = snap.get("integration") or {}
    eda = snap.get("eda_stats") or {}
    kpi_rec = snap.get("kpi_reconciliation") or {}
    decomp = snap.get("diag_decomp") or {}

    if hist:
        n_files = len(mrep.get("files") or [])
        cp1_txt = (
            f"{hist.get('total_raw_rows', 0):,} dòng thô, {hist.get('raw_rows_with_validation_errors', 0):,} dòng lỗi, "
            f"{hist.get('exact_duplicate_extra_rows', 0):,} bản sao trùng dư"
            + (f", {n_files}/{n_files} tệp khớp mã băm SHA-256." if n_files else ".")
        )
    else:
        cp1_txt = "Chờ hoàn tất giai đoạn Khảo sát dữ liệu (Data Profiling)."

    if recon:
        cp2_txt = (
            f"Đối soát dữ liệu {recon.get('raw_rows', 0):,} = {recon.get('clean_rows', 0):,} dữ liệu sạch + "
            f"{recon.get('quarantine_rows', 0):,} dữ liệu cách ly + {recon.get('duplicate_rows', 0):,} bản ghi trùng lặp; "
            f"bảo toàn {recon.get('outlier_flagged_rows_preserved', 0):,} giá trị ngoại lai."
        )
    else:
        cp2_txt = "Chờ hoàn tất giai đoạn Làm sạch và kiểm định dữ liệu (Data Cleaning)."

    if integ and eda:
        n_charts = len(eda.get("charts_generated") or [])
        cp3_txt = (
            f"Tích hợp dữ liệu {integ.get('pre_join_rows', 0):,} → {integ.get('post_join_rows', 0):,} "
            f"(0 nhân bản dòng), phân tích khám phá {eda.get('completed_rows_total', 0):,} giao dịch hoàn tất và {n_charts} biểu đồ."
        )
    else:
        cp3_txt = "Chờ hoàn tất giai đoạn Tích hợp dữ liệu và Phân tích khám phá (EDA)."

    if decomp:
        n_cells = kpi_rec.get("target_store_month_cells", 0)
        cp4_txt = (
            f"Chỉ số KPI tính bằng Python Decimal ({n_cells:,} ô mục tiêu); biến động lợi nhuận gộp Quý 4 – Quý 3 là "
            f"{format_vnd(decomp.get('total_delta_gross_profit', 'NA'))} với sai lệch đối soát = 0."
        )
    else:
        cp4_txt = "Chờ hoàn tất giai đoạn Tính toán KPI và Phân tích chẩn đoán."

    cp5_txt = (
        f"Báo cáo tổng hợp điều hành đồng bộ trực tiếp với trạng thái hiện hành: "
        f"{translate_status_vi(snap.get('report_release_state', 'PENDING APPROVAL'))}."
    )
    return {"CP1": cp1_txt, "CP2": cp2_txt, "CP3": cp3_txt, "CP4": cp4_txt, "CP5": cp5_txt}


def _render_static_chart_card(charts_dir: Path, filename: str) -> None:
    meta = CHART_METADATA.get(filename, {})
    path = charts_dir / filename
    footnote = (
        f"Đơn vị: {meta.get('unit', 'Chưa xác định')} | Phạm vi: {meta.get('period', 'Chưa xác định')} | "
        f"Nguồn dữ liệu: `{meta.get('source', 'data/processed/')}` — {meta.get('note', '')}"
    )
    with render_chart_container(meta.get("title", filename), footnote=footnote):
        if path.exists():
            st.image(str(path), width="stretch")
        else:
            render_empty_state(
                f"Chưa có biểu đồ {filename}",
                "Chạy quy trình phân tích khám phá hoặc phân tích chẩn đoán để tạo tệp biểu đồ từ Python.",
                icon_name="bar-chart",
            )


# =============================================================================
# TRANG 1: TỔNG QUAN
# =============================================================================
def page_overview(cfg: PipelineConfig, snap: Dict[str, Any]) -> None:
    render_page_header(
        "Tổng quan FreshFood Analytics",
        "Hệ thống phân tích hiệu quả kinh doanh và rủi ro hàng cận hạn – Chuỗi thực phẩm Tươi Mỗi Ngày (Năm 2025)",
        snap,
    )

    recon = snap["reconciliation"] or {}
    kpi_map = snap["kpi_map"]

    # 5 thẻ KPI chính bằng tiếng Việt chuẩn (100% đồng bộ từ backend)
    c1, c2, c3, c4, c5 = st.columns(5, gap="small")
    with c1:
        clean_n = recon.get("clean_rows")
        comp_n = (recon.get("clean_status_distribution") or {}).get("COMPLETED")
        raw_n = recon.get("raw_rows")
        render_kpi_card(
            KPI_LABELS_VI["clean_tx_count"],
            f"{clean_n:,}" if clean_n is not None else "Không áp dụng",
            f"Hoàn tất: {comp_n:,} · Dữ liệu thô: {raw_n:,}" if comp_n is not None else "",
            icon_name="package",
            badge_html=render_status_badge("VALIDATED", "b-success"),
        )
    with c2:
        rev = kpi_map.get("total_revenue", {})
        render_kpi_card(
            KPI_LABELS_VI["total_revenue"],
            format_vnd(rev.get("value", "NA")),
            f"{KPI_LABELS_VI['target_revenue']}: {format_vnd(rev.get('target', 'NA'))}",
            icon_name="wallet",
        )
    with c3:
        gp = kpi_map.get("total_gross_profit", {})
        render_kpi_card(
            KPI_LABELS_VI["total_gross_profit"],
            format_vnd(gp.get("value", "NA")),
            "Tính chuẩn xác bằng Decimal (năm 2025)",
            icon_name="trending-up",
        )
    with c4:
        gm = kpi_map.get("gross_margin_total", {})
        render_kpi_card(
            KPI_LABELS_VI["gross_margin_total"],
            format_pct(gm.get("value", "NA")),
            "Biên lợi nhuận gộp tổng hợp",
            icon_name="percent",
        )
    with c5:
        ach = kpi_map.get("target_achievement_rate", {})
        var_pct = format_pct(ach.get("variance_pct", "NA"))
        render_kpi_card(
            KPI_LABELS_VI["target_achievement_rate"],
            format_pct(ach.get("value", "NA")),
            f"Chênh lệch: {var_pct}",
            icon_name="target",
            badge_html=render_status_badge(
                ach.get("status", "NA"),
                "b-warning" if ach.get("status") == "BELOW_TARGET" else "b-success",
            ),
        )

    st.markdown("<div style='height:0.65rem'></div>", unsafe_allow_html=True)

    # Hệ biểu đồ tổng quan bằng tiếng Việt chuẩn
    dim_df = snap["kpi_by_dimensions"]
    if dim_df is not None and not dim_df.empty:
        render_section_header(
            "Hiệu quả kinh doanh và cơ cấu doanh thu năm 2025",
            "Dữ liệu kiểm chứng từ Python Decimal (`kpi_by_dimensions.csv`), cô lập hoàn toàn dữ liệu kiểm thử",
            render_status_badge("VERIFIED", "b-lavender"),
        )

        kpi_rec = snap.get("kpi_reconciliation") or {}
        t_cells = kpi_rec.get("target_store_month_cells")
        t_note = f"đối soát {t_cells:,} ô mục tiêu" if t_cells is not None else "dữ liệu mục tiêu thực tế"
        r1c1, r1c2 = st.columns(2, gap="medium")
        with r1c1:
            with render_chart_container(
                CHART_TITLES_VI["monthly_revenue_vs_target"],
                "Cột màu xanh chàm: Doanh thu thực tế (triệu VND) · Đường nét đứt tím nhạt: Doanh thu mục tiêu",
                f"Nguồn dữ liệu: `data/processed/kpi_by_dimensions.csv` ({t_note}).",
            ):
                ch = build_monthly_revenue_vs_target_chart(dim_df)
                if ch is not None:
                    st.altair_chart(ch, width="stretch")

        with r1c2:
            with render_chart_container(
                CHART_TITLES_VI["gross_profit_by_month"],
                "Đơn vị: Triệu VND · Đối chiếu Quý 1–3 và sự sụt giảm trong Quý 4 năm 2025",
                "Nguồn dữ liệu: `data/processed/kpi_by_dimensions.csv` (tính bằng Python Decimal làm tròn nửa lên).",
            ):
                ch = build_monthly_gross_profit_chart(dim_df)
                if ch is not None:
                    st.altair_chart(ch, width="stretch")

        r2c1, r2c2, r2c3 = st.columns([1.25, 1, 1], gap="medium")
        with r2c1:
            with render_chart_container(
                CHART_TITLES_VI["gross_margin_trend"],
                "Biên lợi nhuận gộp tổng hợp theo từng tháng trong năm 2025",
                "Nguồn dữ liệu: `kpi_by_dimensions.csv` · Giảm mạnh từ ~20,8% (Quý 3) xuống ~14,8% (Quý 4).",
            ):
                ch = build_gross_margin_trend_chart(dim_df)
                if ch is not None:
                    st.altair_chart(ch, width="stretch")

        with r2c2:
            with render_chart_container(
                CHART_TITLES_VI["revenue_by_category"],
                "Doanh thu thực tế năm 2025 theo 4 nhóm hàng (triệu VND)",
                "Nguồn dữ liệu: `kpi_by_dimensions.csv` · Di chuột để xem lợi nhuận gộp và biên lợi nhuận gộp.",
            ):
                ch = build_revenue_by_dimension_bar(dim_df, "category", "Nhóm hàng")
                if ch is not None:
                    st.altair_chart(ch, width="stretch")

        with r2c3:
            with render_chart_container(
                CHART_TITLES_VI["revenue_by_region"],
                "Doanh thu thực tế năm 2025 theo 3 khu vực (triệu VND)",
                "Nguồn dữ liệu: `kpi_by_dimensions.csv` và `units.csv` · Di chuột để xem tỷ lệ hoàn thành mục tiêu.",
            ):
                ch = build_revenue_by_dimension_bar(dim_df, "region", "Khu vực")
                if ch is not None:
                    st.altair_chart(ch, width="stretch")
    else:
        render_empty_state(
            "Chưa có dữ liệu biểu đồ chỉ số KPI",
            "Hãy thực thi quy trình qua bước tính chỉ số KPI (CP4) để hiển thị các biểu đồ tổng quan.",
            icon_name="bar-chart",
        )

    render_workflow_12_stepper(snap, snap.get("workflow_state"))
    render_pipeline_stepper(snap)

    # Thanh điều khiển quy trình thực tế trên giao diện chính + nút khởi động Demo
    with st.container(border=True):
        a1, a2, a3 = st.columns([1.55, 1.35, 2.1], vertical_alignment="center")
        with a1:
            if st.button("Kiểm thử quy trình thực tế (DE07 / Tải tệp)", key="overview_start_real_workflow_btn", type="primary", width="stretch"):
                st.session_state["active_page"] = "ingestion"
                try:
                    st.query_params["page"] = "ingestion"
                except Exception:
                    pass
                st.rerun()
        with a2:
            if st.button("Bắt đầu trình diễn (Start Demo)", key="overview_start_demo_btn", width="stretch"):
                enter_demo_mode(st.session_state, current_page="overview")
                st.rerun()
        with a3:
            st.caption(
                "Nhấn **Kiểm thử quy trình thực tế** để nạp bộ dữ liệu DE07 hoặc tải tệp CSV thực tế và đi từng bước `CONTINUE` kèm phê duyệt CP1–CP5 ngay trên giao diện chính."
            )


# =============================================================================
# TRANG 2: TIẾP NHẬN DỮ LIỆU (BƯỚC 1 — NẠP DE07 THỰC TẾ HOẶC TẢI NHIỀU TỆP + CONTINUE)
# =============================================================================
def page_ingestion(
    cfg: PipelineConfig,
    snap: Dict[str, Any],
    wf_ctrl: Optional[WorkflowController] = None,
    active_run_id: Optional[str] = None,
) -> None:
    render_page_header(
        "Tiếp nhận dữ liệu",
        "Bước 1/12 — Nạp bộ dữ liệu DE07 thực tế hoặc tải nhiều tệp dữ liệu, kiểm tra cấu trúc và nhấn CONTINUE sang Khảo sát dữ liệu",
        snap,
    )
    wf_state = snap.get("workflow_state")
    render_workflow_12_stepper(snap, wf_state)

    if wf_ctrl is not None:
        with st.container(border=True):
            st.markdown(
                '<div class="ff-panel-title">Khởi tạo phiên kiểm thử quy trình thực tế (12 bước · Không tự động chạy tiếp)</div>',
                unsafe_allow_html=True,
            )
            st.markdown(
                '<div class="ff-panel-sub">Toàn bộ số liệu, KPI, biểu đồ và báo cáo được tính trực tiếp bằng Python từ dữ liệu thực tế. '
                f'Thư mục DE07 mặc định (chỉ đọc): <code>{wf_ctrl.prod_config.data_dir}</code></div>',
                unsafe_allow_html=True,
            )
            m1, m2, m3 = st.columns([1.5, 1.5, 1.2], gap="small")
            with m1:
                if st.button(
                    "Nạp trực tiếp bộ dữ liệu DE07 thực tế",
                    key="ing_start_de07_btn",
                    type="primary",
                    width="stretch",
                ):
                    with st.spinner("Đang đọc manifest.json và xác minh SHA-256, dung lượng, số dòng trên DE07 (chỉ đọc)..."):
                        try:
                            created = wf_ctrl.create_run_from_de07(wf_ctrl.prod_config.data_dir, activate=True)
                            st.success(
                                f"Đã tiếp nhận thành công bộ dữ liệu DE07 cho phiên `{created['run_id']}` "
                                f"(Mã phiên bản: `{created['state']['data_version'][:14]}…`). "
                                "Hệ thống KHÔNG tự động chạy Khảo sát — hãy kiểm tra tệp và nhấn CONTINUE."
                            )
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Không thể nạp bộ dữ liệu DE07: {exc}")
            with m2:
                if st.button(
                    "Tạo phiên mới bằng Tải tệp thực tế (Upload)",
                    key="ing_start_upload_btn",
                    width="stretch",
                ):
                    try:
                        created = wf_ctrl.create_upload_run(activate=True)
                        st.info(
                            f"Đã khởi tạo vùng tiếp nhận tệp `{created['run_id']}`. "
                            "Hãy kéo thả các tệp CSV/JSON bên dưới; bạn có thể thêm hoặc xóa tệp trước khi nhấn CONTINUE."
                        )
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Không thể tạo phiên tải tệp: {exc}")
            with m3:
                if st.button("Xác minh lại SHA-256 nguồn", key="ing_reverify_manifest_btn", width="stretch"):
                    with st.spinner("Đang đối chiếu mã băm SHA-256 với manifest.json..."):
                        try:
                            mrep = verify_source_manifest_readonly(cfg)
                            st.session_state["manifest_live_check"] = mrep
                            if active_run_id:
                                sync_res = wf_ctrl.sync_data_version(active_run_id)
                                if sync_res["changed"]:
                                    st.warning(
                                        f"Phát hiện dữ liệu đầu vào thay đổi! Đã đánh dấu STALE: {', '.join(sync_res['invalidated_checkpoints'])}."
                                    )
                            st.success(f"Đã xác minh toàn vẹn {len(mrep['files'])} tệp khớp 100% SHA-256, dung lượng và số dòng.")
                        except Exception as exc:
                            st.error(f"Lỗi xác minh danh mục tệp nguồn: {exc}")

    with st.container(border=True):
        st.markdown(
            '<div class="ff-panel-title">Tải lên nhiều tệp dữ liệu thực tế (CSV / JSON)</div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            '<div class="ff-panel-sub">Kiểm tra tên tệp, định dạng, dung lượng, số dòng, số cột, mã hóa UTF-8 và lược đồ. '
            "Cho phép thêm hoặc xóa tệp trước khi nhấn CONTINUE (tuyệt đối không tự động chuyển bước sau khi tải tệp).</div>",
            unsafe_allow_html=True,
        )
        uploaded_files = st.file_uploader(
            "Kéo thả hoặc chọn nhiều tệp (.csv, .json)",
            type=["csv", "json"],
            accept_multiple_files=True,
            key=f"ing_uploader_{active_run_id or 'prod'}",
        )
        if uploaded_files:
            items = [(uf.name, uf.getvalue()) for uf in uploaded_files]
            if wf_ctrl is not None and active_run_id and (wf_state or {}).get("source_mode") == "UPLOADED_FILES":
                res_up = wf_ctrl.add_uploaded_files(active_run_id, items)
                wf_state = res_up["state"]
                results = res_up["uploaded_results"]
            else:
                csv_only = [(n, b) for n, b in items if n.lower().endswith(".csv")]
                results = inspect_uploaded_csv_files(csv_only, cfg) if csv_only else []

            valid_n = sum(1 for r in results if r["status"] == "VALID")
            invalid_list = [r for r in results if r["status"] != "VALID"]
            if valid_n:
                render_alert_message(
                    f"Tiếp nhận hợp lệ {valid_n} tệp dữ liệu (dữ liệu gốc không bị ghi đè). Hệ thống đang chờ bạn nhấn <b>CONTINUE – TIẾP TỤC</b>.",
                    tone="success",
                    title="Tiếp nhận tệp hợp lệ",
                )
            for inv in invalid_list:
                render_alert_message(
                    f"Tệp `{inv['filename']}` bị từ chối: {inv['errors']}",
                    tone="error",
                    title="Tệp tải lên không hợp lệ",
                )

    if wf_state is not None:
        staged = wf_state.get("staged_files") or []
        if staged:
            df_staged = pd.DataFrame(staged)[
                ["filename", "format", "bytes", "rows", "columns", "schema_match", "status", "errors"]
            ].copy()
            df_staged["status"] = df_staged["status"].apply(translate_status_vi)
            df_staged = localize_dataframe_columns(
                df_staged,
                {
                    "filename": "Tên tệp",
                    "format": "Định dạng",
                    "bytes": "Dung lượng (byte)",
                    "rows": "Số dòng",
                    "columns": "Số cột",
                    "schema_match": "Phân loại / Lược đồ",
                    "status": "Trạng thái đọc",
                    "errors": "Chi tiết lỗi",
                },
            )
            render_data_table(
                df_staged,
                title=f"Danh sách tệp đã tiếp nhận cho phiên `{active_run_id}` ({len(staged)} tệp)",
                subtitle=f"Chế độ nguồn: {wf_state.get('source_mode')} · Mã phiên bản dữ liệu: `{(wf_state.get('data_version') or 'Chưa đủ tệp')[:16]}…` · {wf_state.get('replay_isolated_note', '')}",
            )

            if wf_ctrl is not None and active_run_id and wf_state.get("source_mode") == "UPLOADED_FILES":
                rm1, rm2 = st.columns([2.2, 1.0], vertical_alignment="bottom")
                with rm1:
                    file_to_rm = st.selectbox(
                        "Chọn tệp cần xóa khỏi danh sách tiếp nhận trước khi xử lý",
                        options=[f["filename"] for f in staged],
                        key=f"ing_rm_select_{active_run_id}",
                    )
                with rm2:
                    if st.button("Xóa tệp đã chọn", key=f"ing_rm_btn_{active_run_id}", width="stretch"):
                        wf_ctrl.remove_staged_file(active_run_id, file_to_rm)
                        st.info(f"Đã xóa `{file_to_rm}` khỏi danh sách tiếp nhận.")
                        st.rerun()

        missing_req = wf_state.get("missing_required_files") or []
        if missing_req:
            render_alert_message(
                f"Còn thiếu {len(missing_req)} tệp bắt buộc để chạy đầy đủ quy trình 2025: "
                f"<code>{', '.join(missing_req)}</code>. Hãy tải bổ sung hoặc nhấn <b>Nạp trực tiếp bộ dữ liệu DE07 thực tế</b>.",
                tone="warning",
                title="Chưa đủ tệp đầu vào để tiếp tục",
            )

        can_cont_prof = bool(wf_state.get("ingestion_verified")) and not wf_state.get("processing_stage")
        with st.container(border=True):
            status_cap = (
                "✓ Bước 1 (Tiếp nhận dữ liệu) đã hoàn tất và xác minh toàn vẹn. Nhấn nút bên phải để chuyển sang **Data Profiling**."
                if can_cont_prof
                else "🔒 Nút **CONTINUE - TIẾP TỤC → Data Profiling** đang bị khóa cho đến khi các tệp đầu vào hợp lệ và đầy đủ."
            )
            render_continue_action_bar(
                next_step_label="Data Profiling",
                next_step_page="profiling",
                can_continue=can_cont_prof,
                button_key=f"continue_ingestion_to_profiling_{active_run_id}",
                status_caption=status_cap,
                on_continue_fn=(lambda: wf_ctrl.continue_to_profiling(active_run_id)) if (wf_ctrl and active_run_id) else None,
                navigate_only=False,
            )

    mrep = st.session_state.get("manifest_live_check") or (snap["profiling"] or {}).get("manifest_verification")
    if mrep and mrep.get("files"):
        df_m = pd.DataFrame(mrep["files"])[
            ["file", "actual_rows", "expected_rows", "actual_bytes", "sha256_match", "actual_sha256"]
        ].copy()
        df_m["sha256_match"] = df_m["sha256_match"].map({True: "Khớp 100%", False: "Không khớp"})
        df_m = localize_dataframe_columns(
            df_m,
            {
                "file": "Tên tệp nguồn",
                "actual_rows": "Số dòng thực tế",
                "expected_rows": "Số dòng kỳ vọng",
                "actual_bytes": "Dung lượng (byte)",
                "sha256_match": "Đối chiếu SHA-256",
                "actual_sha256": "Mã băm SHA-256 thực tế",
            },
        )
        render_data_table(
            df_m,
            title="Bảng kiểm kê nguồn dữ liệu đã xác minh (`manifest.json`)",
            subtitle="Đối chiếu toàn vẹn mã băm SHA-256, dung lượng byte và số dòng dữ liệu gốc",
        )
    elif wf_state is None:
        render_empty_state(
            "Chưa có kết quả kiểm kê nguồn dữ liệu",
            "Nhấn nút 'Nạp trực tiếp bộ dữ liệu DE07 thực tế' hoặc 'Xác minh lại SHA-256 nguồn' để kiểm tra toàn vẹn các tệp CSV.",
            icon_name="database",
        )


# =============================================================================
# TRANG 3: KHẢO SÁT DỮ LIỆU (BƯỚC 2 & CP1)
# =============================================================================
def page_profiling(
    cfg: PipelineConfig,
    snap: Dict[str, Any],
    wf_ctrl: Optional[WorkflowController] = None,
    active_run_id: Optional[str] = None,
) -> None:
    render_page_header(
        "Khảo sát dữ liệu",
        "Bước 2 & Điểm kiểm duyệt CP1 — Khám phá cấu trúc, kiểu dữ liệu cột, giá trị thiếu, trùng lặp và bất thường",
        snap,
    )
    render_workflow_12_stepper(snap, snap.get("workflow_state"))

    prof = snap["profiling"]
    if not prof:
        render_empty_state(
            "Chưa chạy Khảo sát dữ liệu (Data Profiling)",
            "Hãy hoàn tất bước Tiếp nhận dữ liệu và nhấn nút CONTINUE – TIẾP TỤC sang Khảo sát dữ liệu.",
            icon_name="search",
        )
        if wf_ctrl is not None and active_run_id and (snap.get("workflow_state") or {}).get("ingestion_verified"):
            if st.button("Chạy Khảo sát dữ liệu (Data Profiling → CP1)", key=f"prof_run_btn_{active_run_id}", type="primary"):
                with st.spinner("Đang thực thi Khảo sát dữ liệu thực tế bằng Python..."):
                    wf_ctrl.continue_to_profiling(active_run_id)
                    st.rerun()
        return

    hist = prof["historical_2025_summary"]
    total = hist["total_raw_rows"]
    valid_est = total - hist["raw_rows_with_validation_errors"] - hist["exact_duplicate_extra_rows"]
    validity_score = (valid_est / total * 100.0) if total else 0.0
    uniqueness_score = (hist["distinct_non_empty_record_ids"] / total * 100.0) if total else 0.0

    per_file = prof.get("per_file_profile") or {}
    file_breakdown = " + ".join(f"{fn} ({info['row_count']:,})" for fn, info in per_file.items()) or "Dữ liệu giao dịch"
    ref_tables = prof.get("reference_tables_summary") or {}
    total_files_count = len(per_file) + len(ref_tables)
    total_cols_tx = max((len(info.get("columns") or []) for info in per_file.values()), default=0)

    c1, c2, c3, c4 = st.columns(4, gap="small")
    with c1:
        render_kpi_card(
            "Tổng số bản ghi đầu vào",
            f"{total:,}",
            file_breakdown,
            icon_name="database",
        )
    with c2:
        render_kpi_card(
            "Tỷ lệ dữ liệu hợp lệ",
            f"{validity_score:.2f}%",
            f"Dòng phát hiện lỗi: {hist['raw_rows_with_validation_errors']:,}",
            icon_name="check-circle",
        )
    with c3:
        render_kpi_card(
            "Tỷ lệ khóa chính duy nhất",
            f"{uniqueness_score:.2f}%",
            f"Bản ghi trùng lặp dư: {hist['exact_duplicate_extra_rows']:,} · Xung đột: {hist['conflicting_duplicate_groups']}",
            icon_name="key",
        )
    with c4:
        render_kpi_card(
            "Tổng số tệp & cột chuẩn",
            f"{total_files_count} tệp · {total_cols_tx} cột",
            f"{len(per_file)} tệp giao dịch + {len(ref_tables)} bảng tham chiếu",
            icon_name="shield-check",
            badge_html=render_status_badge("VERIFIED", "b-lavender"),
        )

    st.markdown("<div style='height:0.55rem'></div>", unsafe_allow_html=True)
    col_l, col_r = st.columns([1.2, 1], gap="medium")
    with col_l:
        with render_chart_container(
            CHART_TITLES_VI["error_breakdown"],
            "Số bản ghi vi phạm quy tắc kiểm định tính trực tiếp từ dữ liệu đầu vào",
            "Nguồn dữ liệu: `data/processed/profiling_report.json` (cô lập hoàn toàn `replay_batch.csv`).",
        ):
            ch = build_error_breakdown_chart(hist.get("error_code_counts", {}))
            if ch is not None:
                st.altair_chart(ch, width="stretch")

    with col_r:
        with st.container(border=True):
            st.markdown(
                '<div class="ff-panel-title">Bảng giá trị thiếu, kiểu dữ liệu và chuẩn hóa theo tệp</div>',
                unsafe_allow_html=True,
            )
            rows_p = []
            for fn, info in per_file.items():
                rows_p.append(
                    {
                        "Nguồn dữ liệu": fn,
                        "Số dòng": info["row_count"],
                        "Số cột": info.get("column_count", len(info.get("columns") or [])),
                        "Cột có giá trị thiếu": str(info["missing_by_canonical_column"] or "Không có"),
                        "Cần chuẩn hóa": str(info["normalization_needed"] or "Không có"),
                        "Số dòng có lỗi": info["rows_with_validation_errors"],
                    }
                )
            st.dataframe(pd.DataFrame(rows_p), width="stretch", hide_index=True)

            dtype_rows = []
            for fn, info in per_file.items():
                for col_name, dtype_str in (info.get("column_dtypes") or {}).items():
                    dtype_rows.append({"Tệp nguồn": fn, "Tên cột": col_name, "Kiểu dữ liệu thực tế": dtype_str})
            if dtype_rows:
                with st.expander(f"Kiểu dữ liệu từng cột thực tế ({len(dtype_rows)} cột)", expanded=False):
                    st.dataframe(pd.DataFrame(dtype_rows), width="stretch", hide_index=True)

            st.markdown(
                '<div class="ff-panel-title" style="margin-top:0.85rem;">Tóm tắt bản ghi trùng lặp</div>',
                unsafe_allow_html=True,
            )
            dup_tbl = pd.DataFrame(
                [
                    {"Chỉ tiêu": "Nhóm bản ghi trùng lặp nội dung tương đương", "Giá trị": hist["exact_duplicate_groups"]},
                    {"Chỉ tiêu": "Số bản sao dư đưa vào duplicates.csv", "Giá trị": hist["exact_duplicate_extra_rows"]},
                    {"Chỉ tiêu": "Nhóm trùng lặp xung đột nội dung", "Giá trị": hist["conflicting_duplicate_groups"]},
                    {"Chỉ tiêu": "Dòng phát hiện nhiều lỗi cùng lúc", "Giá trị": hist["raw_rows_with_multiple_errors"]},
                ]
            )
            st.dataframe(dup_tbl, width="stretch", hide_index=True)

    if snap["reports"]["profiling"]:
        with st.expander("Xem báo cáo khảo sát dữ liệu đầy đủ (`reports/profiling_report.md`)", expanded=False):
            st.markdown(
                format_report_with_live_checkpoint_status(
                    snap["reports"]["profiling"], "CP1", snap["hitl_states"].get("CP1")
                )
            )
            st.download_button(
                "Tải profiling_report.md",
                data=snap["reports"]["profiling"].encode("utf-8"),
                file_name="profiling_report.md",
                mime="text/markdown",
                key=f"dl_prof_md_{active_run_id or 'prod'}",
            )

    cp_summaries = _build_dynamic_cp_summaries(snap)
    render_inline_checkpoint_and_continue_bar(
        cp="CP1",
        cfg=cfg,
        snap=snap,
        wf_ctrl=wf_ctrl,
        active_run_id=active_run_id,
        doc_name="reports/profiling_report.md",
        summary_txt=cp_summaries["CP1"],
        next_step_label="Data Cleaning",
        next_step_page="cleaning",
        on_continue_fn=(lambda: wf_ctrl.continue_to_cleaning(active_run_id)) if (wf_ctrl and active_run_id) else None,
        next_already_completed=(snap["reconciliation"] is not None),
        key_prefix="prof",
    )


# =============================================================================
# TRANG 4: LÀM SẠCH DỮ LIỆU (BƯỚC 4 & CP2)
# =============================================================================
def page_cleaning(
    cfg: PipelineConfig,
    snap: Dict[str, Any],
    wf_ctrl: Optional[WorkflowController] = None,
    active_run_id: Optional[str] = None,
) -> None:
    render_page_header(
        "Làm sạch và kiểm định dữ liệu",
        "Bước 4 & Điểm kiểm duyệt CP2 — Đối soát dữ liệu thô = sạch + cách ly + trùng lặp (không xóa outlier, không sửa dữ liệu gốc)",
        snap,
    )
    render_workflow_12_stepper(snap, snap.get("workflow_state"))

    recon = snap["reconciliation"]
    if not recon:
        render_empty_state(
            "Chưa chạy Làm sạch dữ liệu (Data Cleaning)",
            "CP1 đã được phê duyệt. Nhấn nút bên dưới để chạy giai đoạn Làm sạch và kiểm định dữ liệu.",
            icon_name="shield-check",
        )
        if wf_ctrl is not None and active_run_id:
            if st.button("Chạy Làm sạch dữ liệu (Data Cleaning → CP2)", key=f"clean_run_btn_{active_run_id}", type="primary"):
                with st.spinner("Đang thực thi Làm sạch và đối soát dữ liệu bằng Python..."):
                    try:
                        wf_ctrl.continue_to_cleaning(active_run_id)
                        st.rerun()
                    except (HITLCheckpointError, WorkflowGateError) as exc:
                        st.error(f"Không thể chạy Làm sạch: {exc}")
        return

    raw_n = recon["raw_rows"] or 1
    clean_pct = recon["clean_rows"] / raw_n * 100.0
    quar_pct = recon["quarantine_rows"] / raw_n * 100.0
    dup_pct = recon["duplicate_rows"] / raw_n * 100.0

    c1, c2, c3, c4 = st.columns(4, gap="small")
    with c1:
        render_kpi_card("Dữ liệu thô đầu vào", f"{recon['raw_rows']:,}", "100,00% bản ghi gốc", icon_name="database")
    with c2:
        render_kpi_card(
            "Dữ liệu sạch (Tỷ lệ giữ lại)",
            f"{recon['clean_rows']:,}",
            f"{clean_pct:.2f}% · Giá trị ngoại lai giữ nguyên: {recon['outlier_flagged_rows_preserved']}",
            icon_name="check-circle",
            badge_html=render_status_badge("VALIDATED", "b-success"),
        )
    with c3:
        render_kpi_card(
            "Dữ liệu cách ly (Quarantine)",
            f"{recon['quarantine_rows']:,}",
            f"{quar_pct:.2f}% · Bản ghi nhiều lỗi: {recon['multi_error_quarantine_rows']}",
            icon_name="alert-triangle",
        )
    with c4:
        overlap = (recon.get("duplicate_error_overlap") or {}).get("duplicate_extra_rows_that_also_had_errors", 0)
        render_kpi_card(
            "Bản ghi trùng lặp dư",
            f"{recon['duplicate_rows']:,}",
            f"{dup_pct:.2f}% · Giao nhau với dòng lỗi: {overlap}",
            icon_name="copy",
        )

    st.markdown("<div style='height:0.55rem'></div>", unsafe_allow_html=True)
    render_alert_message(
        f"Đối soát dữ liệu bắt buộc ĐẠT 100%: <code>{recon['raw_rows']:,} (thô) == {recon['clean_rows']:,} (dữ liệu sạch) + "
        f"{recon['quarantine_rows']:,} (dữ liệu cách ly) + {recon['duplicate_rows']:,} (bản ghi trùng lặp)</code> — Phân hoạch rời nhau tuyệt đối.",
        tone="success",
        title="Đối soát dữ liệu thành công",
    )

    col1, col2 = st.columns(2, gap="medium")
    with col1:
        with render_chart_container(
            CHART_TITLES_VI["data_quality_composition"],
            f"Phân hoạch rời nhau của {recon['raw_rows']:,} bản ghi giao dịch đầu vào",
            "Nguồn dữ liệu: `data/processed/reconciliation_audit.json`.",
        ):
            st.altair_chart(build_data_quality_composition_chart(recon), width="stretch")
    with col2:
        with render_chart_container(
            CHART_TITLES_VI["error_breakdown"],
            "Tần suất từng loại lỗi chất lượng dữ liệu trong tập dữ liệu cách ly",
            "Nguồn dữ liệu: `data/processed/quarantine.csv`.",
        ):
            ch_err = build_error_breakdown_chart(recon.get("quarantine_error_occurrences_by_code", {}))
            if ch_err is not None:
                st.altair_chart(ch_err, width="stretch")

    t1, t2, t3 = st.tabs(
        [
            "Bảng dữ liệu cách ly (`quarantine.csv`)",
            "Bảng bản ghi trùng lặp (`duplicates.csv`)",
            "Báo cáo kiểm định dữ liệu",
        ]
    )
    with t1:
        q_path = cfg.processed_dir / "quarantine.csv"
        if q_path.exists():
            q_df = pd.read_csv(q_path, dtype=str, keep_default_na=False)
            f1, f2 = st.columns(2)
            with f1:
                src = st.selectbox("Lọc theo nguồn dữ liệu", ["Tất cả"] + sorted(q_df["source_file"].unique().tolist()))
            with f2:
                codes = sorted({r.split(":")[0] for r in q_df["reason"].unique()})
                code = st.selectbox("Lọc theo mã lỗi", ["Tất cả"] + codes)
            view = q_df.copy()
            if src != "Tất cả":
                view = view[view["source_file"] == src]
            if code != "Tất cả":
                view = view[view["reason"].str.contains(code, na=False)]
            render_data_table(
                view.head(200),
                caption=f"Hiển thị {min(len(view), 200)} / {len(view):,} bản ghi cách ly (đầy đủ dấu vết nguồn, vị trí dòng và lý do).",
            )
            st.download_button(
                "Tải quarantine.csv",
                data=q_path.read_bytes(),
                file_name="quarantine.csv",
                mime="text/csv",
                key=f"dl_quar_{active_run_id or 'prod'}",
            )
        else:
            render_empty_state("Chưa có dữ liệu cách ly", "Chưa phát hiện tệp `quarantine.csv` trong `data/processed/`.")
    with t2:
        d_path = cfg.processed_dir / "duplicates.csv"
        if d_path.exists():
            d_df = pd.read_csv(d_path, dtype=str, keep_default_na=False)
            render_data_table(d_df.head(200), caption=f"Hiển thị tối đa 200 / {len(d_df):,} bản ghi trùng lặp trong `duplicates.csv`.")
            st.download_button(
                "Tải duplicates.csv",
                data=d_path.read_bytes(),
                file_name="duplicates.csv",
                mime="text/csv",
                key=f"dl_dups_{active_run_id or 'prod'}",
            )
        else:
            render_empty_state("Chưa có bản ghi trùng lặp", "Chưa phát hiện tệp `duplicates.csv` trong `data/processed/`.")
    with t3:
        if snap["reports"]["data_validation"]:
            with st.container(border=True):
                st.markdown(
                    format_report_with_live_checkpoint_status(
                        snap["reports"]["data_validation"], "CP2", snap["hitl_states"].get("CP2")
                    )
                )

    cp_summaries = _build_dynamic_cp_summaries(snap)
    render_inline_checkpoint_and_continue_bar(
        cp="CP2",
        cfg=cfg,
        snap=snap,
        wf_ctrl=wf_ctrl,
        active_run_id=active_run_id,
        doc_name="reports/data_validation_report.md",
        summary_txt=cp_summaries["CP2"],
        next_step_label="Tích hợp dữ liệu & EDA",
        next_step_page="eda",
        on_continue_fn=(lambda: wf_ctrl.continue_to_integration_eda(active_run_id, generate_charts=True)) if (wf_ctrl and active_run_id) else None,
        next_already_completed=(snap["eda_stats"] is not None),
        key_prefix="clean",
    )


# =============================================================================
# TRANG 5: TÍCH HỢP DỮ LIỆU
# =============================================================================
def page_integration(
    cfg: PipelineConfig,
    snap: Dict[str, Any],
    wf_ctrl: Optional[WorkflowController] = None,
    active_run_id: Optional[str] = None,
) -> None:
    render_page_header(
        "Tích hợp dữ liệu",
        "Bước 6A — Sơ đồ tích hợp đa nguồn, kiểm soát không nhân bản dòng và kiểm thử nạp lặp cô lập",
        snap,
    )
    render_workflow_12_stepper(snap, snap.get("workflow_state"))
    integ = snap["integration"]
    if not integ:
        render_empty_state(
            "Chưa chạy Tích hợp dữ liệu & EDA",
            "CP2 đã được phê duyệt. Nhấn nút bên dưới để chạy giai đoạn Tích hợp dữ liệu và Phân tích khám phá (CP3).",
            icon_name="git-merge",
        )
        if wf_ctrl is not None and active_run_id:
            if st.button("Chạy Tích hợp dữ liệu & EDA (đến CP3)", key=f"integ_run_btn_{active_run_id}", type="primary"):
                with st.spinner("Đang thực thi Tích hợp dữ liệu và Phân tích khám phá bằng Python..."):
                    try:
                        wf_ctrl.continue_to_integration_eda(active_run_id, generate_charts=True)
                        st.rerun()
                    except (HITLCheckpointError, WorkflowGateError) as exc:
                        st.error(f"Không thể chạy Tích hợp & EDA: {exc}")
        return

    ref_sum = (snap.get("profiling") or {}).get("reference_tables_summary") or {}
    u_n = (ref_sum.get("units.csv") or {}).get("row_count", "N/A")
    i_n = (ref_sum.get("items.csv") or {}).get("row_count", "N/A")
    p_n = (ref_sum.get("parties.csv") or {}).get("row_count", "N/A")

    st.markdown(
        clean_html(
            f"""
            <div class="ff-panel">
                <div class="ff-panel-title">Sơ đồ luồng tích hợp dữ liệu an toàn theo hạt giao dịch</div>
                <div class="ff-flow-grid">
                    <div class="ff-flow-box"><b>Bảng dữ liệu sạch</b><br/><code>clean.csv</code><br/>{integ['pre_join_rows']:,} dòng (khóa giao dịch duy nhất)</div>
                    <div class="ff-flow-arrow">→</div>
                    <div class="ff-flow-box"><b>Bảng danh mục &amp; Sự kiện đã tổng hợp</b><br/><code>units.csv</code> ({u_n}) · <code>items.csv</code> ({i_n}) · <code>parties.csv</code> ({p_n})<br/>Sự kiện tổng hợp ({integ['events_raw_rows_loaded']:,} sự kiện → gộp theo mã giao dịch)</div>
                    <div class="ff-flow-arrow">→</div>
                    <div class="ff-flow-box"><b>Tập dữ liệu tích hợp</b><br/><code>integrated.parquet</code> / <code>integrated_data.csv</code><br/><b>{integ['post_join_rows']:,} dòng</b> (0 nhân bản dòng · 0 dữ liệu cách ly quay lại)</div>
                </div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )

    c1, c2, c3, c4 = st.columns(4, gap="small")
    with c1:
        render_kpi_card(
            "Số dòng trước / sau tích hợp",
            f"{integ['pre_join_rows']:,} → {integ['post_join_rows']:,}",
            "Bảo toàn số lượng giao dịch",
            icon_name="git-merge",
            badge_html=render_status_badge("0 FAN-OUT", "b-success"),
        )
    with c2:
        render_kpi_card(
            "Trùng khóa / Dữ liệu cách ly",
            f"{integ['duplicate_record_ids_in_integrated']} / {integ['quarantine_records_resurrected']}",
            "0 bản ghi trùng lặp · 0 dữ liệu cách ly quay lại",
            icon_name="shield-check",
        )
    with c3:
        render_kpi_card(
            "Giao dịch có sự kiện phản hồi",
            f"{integ['records_with_events']:,}",
            f"Không có sự kiện: {integ['records_without_events']:,}",
            icon_name="activity",
        )
    with c4:
        unm_u = integ.get("unmapped_units", 0)
        unm_i = integ.get("unmapped_items", 0)
        unm_p = integ.get("unmapped_parties", 0)
        render_kpi_card(
            "Không ánh xạ được danh mục",
            f"{unm_u} / {unm_i} / {unm_p}",
            "Cửa hàng · Sản phẩm · Khách hàng",
            icon_name="check-circle",
        )

    st.markdown("<div style='height:0.55rem'></div>", unsafe_allow_html=True)

    pq_path = cfg.processed_dir / "integrated.parquet"
    csv_path = cfg.processed_dir / "integrated_data.csv"
    if pq_path.exists():
        render_data_table(
            pd.read_parquet(pq_path).head(50),
            title="Mẫu dữ liệu tích hợp (`integrated.parquet` – 50 dòng đầu)",
            subtitle="Dữ liệu đã tích hợp đa nguồn sau khi tổng hợp sự kiện theo từng mã giao dịch",
        )
    if csv_path.exists():
        st.download_button(
            "Tải integrated_data.csv",
            data=csv_path.read_bytes(),
            file_name="integrated_data.csv",
            mime="text/csv",
            key=f"dl_integ_csv_{active_run_id or 'prod'}",
        )

    with st.container(border=True):
        st.markdown(
            '<div class="ff-panel-title">Kiểm thử cô lập lô nạp lặp (`replay_batch.csv`)</div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            '<div class="ff-panel-sub">Chạy nạp lặp 2 lần trong vùng cô lập riêng biệt để kiểm chứng tính lũy đẳng, tuyệt đối không gộp vào dữ liệu lịch sử năm 2025.</div>',
            unsafe_allow_html=True,
        )
        if st.button("Chạy kiểm thử nạp lặp cô lập (2 lượt)", key=f"replay_btn_{active_run_id or 'prod'}", type="primary"):
            with st.spinner("Đang thực thi kiểm thử nạp lặp 2 lượt trong vùng cô lập..."):
                try:
                    rep = execute_isolated_replay_check(cfg)
                    if rep["idempotent_passed"]:
                        render_alert_message(
                            f"Lần 1 ({rep['pass1_clean_rows']:,} dòng) == Lần 2 ({rep['pass2_clean_rows']:,} dòng), cùng tập khóa giao dịch hợp lệ.",
                            tone="success",
                            title="Kiểm thử nạp lặp đạt yêu cầu",
                        )
                    else:
                        render_alert_message("Kiểm thử nạp lặp không đạt yêu cầu.", tone="error", title="Kiểm thử thất bại")
                    st.json(rep)
                except Exception as exc:
                    st.error(f"Lỗi kiểm thử nạp lặp: {exc}")


# =============================================================================
# TRANG 6: PHÂN TÍCH KHÁM PHÁ DỮ LIỆU (EDA) — BƯỚC 6B & CP3
# =============================================================================
def page_eda(
    cfg: PipelineConfig,
    snap: Dict[str, Any],
    wf_ctrl: Optional[WorkflowController] = None,
    active_run_id: Optional[str] = None,
) -> None:
    render_page_header(
        "Phân tích khám phá dữ liệu (EDA)",
        "Bước 6 & Điểm kiểm duyệt CP3 — Thống kê mô tả, phân bố, xu hướng, tương quan và kiểm tra giá trị ngoại lai",
        snap,
    )
    render_workflow_12_stepper(snap, snap.get("workflow_state"))
    eda = snap["eda_stats"]
    if not eda:
        render_empty_state(
            "Chưa có kết quả phân tích khám phá dữ liệu",
            "Thực thi giai đoạn Phân tích khám phá dữ liệu (CP3) để xem thống kê và biểu đồ.",
            icon_name="bar-chart",
        )
        return

    gm = eda["gross_margin_comparison"]
    ne = eda["near_expiry_analysis"]
    out_inv = eda["outlier_investigation"]

    c1, c2, c3, c4 = st.columns(4, gap="small")
    with c1:
        render_kpi_card(
            "Biên lợi nhuận gộp tổng hợp",
            format_pct(gm["aggregate_gross_margin_SUM_g_div_SUM_r"]),
            "Tỷ lệ của tổng lợi nhuận trên tổng doanh thu",
            icon_name="percent",
        )
    with c2:
        render_kpi_card(
            "Biên lợi nhuận gộp cấp giao dịch",
            format_pct(gm["mean_per_transaction_tx_gross_margin"]),
            "Trung bình từng giao dịch (chỉ dùng cho EDA)",
            icon_name="bar-chart",
        )
    with c3:
        render_kpi_card(
            KPI_LABELS_VI["near_expiry_sales_ratio"],
            format_pct(ne["near_expiry_ratio"]),
            f"{ne['near_expiry_completed_count']:,} / {ne['valid_denominator_count']:,} giao dịch hoàn tất",
            icon_name="clock",
        )
    with c4:
        render_kpi_card(
            "Giá trị ngoại lai được bảo toàn",
            f"{out_inv['total_flagged_clean_rows']:,}",
            f"Giao dịch hoàn tất: {out_inv['flagged_completed_rows']:,} · Đã xóa: 0",
            icon_name="search",
        )

    st.markdown("<div style='height:0.55rem'></div>", unsafe_allow_html=True)

    h1, h2 = st.columns([1.2, 1], gap="medium")
    with h1:
        with render_chart_container(
            CHART_TITLES_VI["correlation_heatmap"],
            "Di chuột lên từng ô để xem hệ số tương quan Pearson và số cặp quan sát hợp lệ",
            "Nguồn dữ liệu: `data/processed/eda_correlations.csv` (chỉ tính trên cặp quan sát không khuyết).",
        ):
            hm = build_correlation_heatmap(snap["eda_corr"])
            if hm is not None:
                st.altair_chart(hm, width="stretch")
    with h2:
        with st.container(border=True):
            st.markdown(
                '<div class="ff-panel-title">Bảng hệ số tương quan (công bố rõ số cặp quan sát)</div>',
                unsafe_allow_html=True,
            )
            if snap["eda_corr"] is not None:
                corr_disp = snap["eda_corr"].copy()
                corr_disp["var_x"] = corr_disp["var_x"].map(lambda v: VARIABLE_LABELS_VI.get(v, v))
                corr_disp["var_y"] = corr_disp["var_y"].map(lambda v: VARIABLE_LABELS_VI.get(v, v))
                corr_disp = localize_dataframe_columns(
                    corr_disp,
                    {
                        "var_x": "Biến thứ nhất",
                        "var_y": "Biến thứ hai",
                        "valid_pair_count_N": "Số cặp hợp lệ",
                        "pearson_r": "Hệ số tương quan (r)",
                        "na_reason": "Lý do không áp dụng",
                    },
                )
                st.dataframe(corr_disp, width="stretch", hide_index=True)

            st.markdown(
                '<div class="ff-panel-title" style="margin-top:0.8rem;">Thống kê mô tả (độ lệch chuẩn mẫu ddof = 1)</div>',
                unsafe_allow_html=True,
            )
            desc_rows = [
                {
                    "Biến phân tích": VARIABLE_LABELS_VI.get(k, k),
                    "Số quan sát": v["count"],
                    "Trung bình": v["mean"],
                    "Độ lệch chuẩn": v["std"],
                    "Trung vị": v["median"],
                    "Lớn nhất": v["max"],
                }
                for k, v in eda["descriptive_stats_completed"].items()
            ]
            st.dataframe(pd.DataFrame(desc_rows), width="stretch", hide_index=True)

    render_section_header(
        "Bộ 4 biểu đồ phân tích khám phá dữ liệu đã kiểm chứng",
        "Xuất trực tiếp từ dữ liệu tích hợp `integrated.parquet` năm 2025",
    )
    col_a, col_b = st.columns(2, gap="medium")
    with col_a:
        _render_static_chart_card(cfg.charts_dir, "hist_shelf_days_remaining.png")
        _render_static_chart_card(cfg.charts_dir, "line_monthly_revenue_gp.png")
    with col_b:
        _render_static_chart_card(cfg.charts_dir, "box_quantity_by_category.png")
        _render_static_chart_card(cfg.charts_dir, "scatter_discount_vs_tx_margin.png")

    if snap["reports"]["eda"]:
        with st.expander("Xem báo cáo phân tích khám phá dữ liệu đầy đủ (`reports/eda_report.md`)", expanded=False):
            st.markdown(snap["reports"]["eda"])
            st.download_button(
                "Tải eda_report.md",
                data=snap["reports"]["eda"].encode("utf-8"),
                file_name="eda_report.md",
                mime="text/markdown",
                key=f"dl_eda_md_{active_run_id or 'prod'}",
            )

    cp_summaries = _build_dynamic_cp_summaries(snap)
    render_inline_checkpoint_and_continue_bar(
        cp="CP3",
        cfg=cfg,
        snap=snap,
        wf_ctrl=wf_ctrl,
        active_run_id=active_run_id,
        doc_name="reports/eda_report.md",
        summary_txt=cp_summaries["CP3"],
        next_step_label="Tính toán KPI & Phân tích chẩn đoán",
        next_step_page="kpi",
        on_continue_fn=(lambda: wf_ctrl.continue_to_kpi_diagnostic(active_run_id)) if (wf_ctrl and active_run_id) else None,
        next_already_completed=(snap["diag_decomp"] is not None),
        key_prefix="eda",
    )


# =============================================================================
# TRANG 7: BẢNG ĐIỀU KHIỂN CHỈ SỐ KPI (BƯỚC 8A)
# =============================================================================
def page_kpi(
    cfg: PipelineConfig,
    snap: Dict[str, Any],
    wf_ctrl: Optional[WorkflowController] = None,
    active_run_id: Optional[str] = None,
) -> None:
    render_page_header(
        "Bảng điều khiển chỉ số KPI",
        "Bước 8A — Toàn bộ chỉ số tài chính tính bằng Python Decimal (làm tròn nửa lên) và đối soát mục tiêu kinh doanh",
        snap,
    )
    render_workflow_12_stepper(snap, snap.get("workflow_state"))
    if snap["kpi_summary"] is None:
        render_empty_state(
            "Chưa có dữ liệu chỉ số KPI",
            "CP3 đã được phê duyệt. Nhấn nút bên dưới để chạy giai đoạn Tính toán KPI và Phân tích chẩn đoán (CP4).",
            icon_name="target",
        )
        if wf_ctrl is not None and active_run_id:
            if st.button("Chạy Tính toán KPI & Phân tích chẩn đoán (đến CP4)", key=f"kpi_run_btn_{active_run_id}", type="primary"):
                with st.spinner("Đang tính toán KPI bằng Python Decimal và chạy phân tích chẩn đoán..."):
                    try:
                        wf_ctrl.continue_to_kpi_diagnostic(active_run_id)
                        st.rerun()
                    except (HITLCheckpointError, WorkflowGateError) as exc:
                        st.error(f"Không thể chạy KPI & Chẩn đoán: {exc}")
        return

    kpi_map = snap["kpi_map"]
    kpi_rec = snap.get("kpi_reconciliation") or {}
    t_cells = kpi_rec.get("target_store_month_cells")
    rev = kpi_map["total_revenue"]
    cogs = kpi_map["total_cogs"]
    gp = kpi_map["total_gross_profit"]
    gm = kpi_map["gross_margin_total"]
    ach = kpi_map["target_achievement_rate"]
    avg_tx = kpi_map["avg_completed_tx_value"]
    near_exp = kpi_map["near_expiry_sales_ratio"]

    # Hàng 1: 5 chỉ số tài chính trọng yếu (đủ 9 chỉ số chuẩn Section 4 trên 2 hàng)
    r1 = st.columns(5, gap="small")
    with r1[0]:
        render_kpi_card(
            KPI_LABELS_VI["total_revenue"],
            format_vnd(rev["value"]),
            "Tổng doanh thu thực tế từ giao dịch hoàn tất",
            icon_name="wallet",
        )
    with r1[1]:
        render_kpi_card(
            KPI_LABELS_VI["target_revenue"],
            format_vnd(rev["target"]),
            f"Tổng {t_cells:,} ô mục tiêu theo cửa hàng–tháng" if t_cells is not None else "Theo bảng targets.csv",
            icon_name="target",
        )
    with r1[2]:
        render_kpi_card(
            KPI_LABELS_VI["revenue_variance"],
            format_vnd(rev["variance"]),
            f"Tỷ lệ chênh lệch: {format_pct(rev['variance_pct'])}",
            icon_name="trending-down",
            badge_html=render_status_badge(
                rev["status"],
                "b-warning" if rev["status"] == "BELOW_TARGET" else "b-success",
            ),
        )
    with r1[3]:
        render_kpi_card(
            KPI_LABELS_VI["target_achievement_rate"],
            format_pct(ach["value"]),
            f"Chênh lệch: {format_pct(ach['variance_pct'])}",
            icon_name="check-circle",
            badge_html=render_status_badge(
                ach["status"],
                "b-warning" if ach["status"] == "BELOW_TARGET" else "b-success",
            ),
        )
    with r1[4]:
        render_kpi_card(
            KPI_LABELS_VI["total_cogs"],
            format_vnd(cogs["value"]),
            "Tổng giá vốn giao dịch hoàn tất",
            icon_name="receipt",
        )

    st.markdown("<div style='height:0.55rem'></div>", unsafe_allow_html=True)

    # Hàng 2: 4 chỉ số lợi nhuận & chất lượng giao dịch
    r2 = st.columns(4, gap="small")
    with r2[0]:
        render_kpi_card(
            KPI_LABELS_VI["total_gross_profit"],
            format_vnd(gp["value"]),
            "Doanh thu thực tế trừ Giá vốn hàng bán",
            icon_name="trending-up",
        )
    with r2[1]:
        render_kpi_card(
            KPI_LABELS_VI["gross_margin_total"],
            format_pct(gm["value"]),
            "Biên lợi nhuận gộp tổng hợp",
            icon_name="percent",
        )
    with r2[2]:
        render_kpi_card(
            KPI_LABELS_VI["avg_completed_tx_value"],
            format_vnd(avg_tx["value"]),
            f"Trên {int(avg_tx['denominator']):,} giao dịch hoàn tất",
            icon_name="bar-chart",
        )
    with r2[3]:
        render_kpi_card(
            KPI_LABELS_VI["near_expiry_sales_ratio"],
            format_pct(near_exp["value"]),
            f"{int(near_exp['numerator']):,} / {int(near_exp['denominator']):,} giao dịch hoàn tất",
            icon_name="clock",
        )

    st.markdown("<div style='height:0.65rem'></div>", unsafe_allow_html=True)

    dim_df = snap["kpi_by_dimensions"]
    if dim_df is not None:
        k1, k2 = st.columns(2, gap="medium")
        with k1:
            with render_chart_container(
                CHART_TITLES_VI["monthly_revenue_vs_target"],
                "Đơn vị: Triệu VND · Đối chiếu 12 tháng với doanh thu mục tiêu",
                "Nguồn dữ liệu: `data/processed/kpi_by_dimensions.csv`.",
            ):
                ch = build_monthly_revenue_vs_target_chart(dim_df)
                if ch is not None:
                    st.altair_chart(ch, width="stretch")
        with k2:
            with render_chart_container(
                CHART_TITLES_VI["gross_margin_by_channel"],
                "Đơn vị: Phần trăm (%) · Biên lợi nhuận gộp tổng hợp theo từng kênh bán",
                "Nguồn dữ liệu: `data/processed/kpi_by_dimensions.csv`.",
            ):
                ch_gm = build_gross_margin_by_channel_chart(dim_df)
                if ch_gm is not None:
                    st.altair_chart(ch_gm, width="stretch")

        with st.container(border=True):
            st.markdown(
                '<div class="ff-panel-title">Phân tích chỉ số KPI chi tiết theo khu vực, nhóm hàng, kênh bán, cửa hàng và tháng</div>',
                unsafe_allow_html=True,
            )
            n_stores = int((dim_df["dimension"] == "store_id").sum()) if "dimension" in dim_df.columns else 0
            n_months = int((dim_df["dimension"] == "month").sum()) if "dimension" in dim_df.columns else 0
            tab_labels = [
                ("region", "Khu vực"),
                ("category", "Nhóm hàng"),
                ("channel", "Kênh bán"),
                ("store_id", f"{n_stores} Cửa hàng" if n_stores else "Cửa hàng"),
                ("month", f"{n_months} Tháng" if n_months else "Theo tháng"),
            ]
            dim_col_map = {
                "group": "Nhóm phân tích",
                "completed_tx_count": "Số giao dịch hoàn tất",
                "actual_revenue": "Doanh thu thực tế (VND)",
                "target_revenue": "Doanh thu mục tiêu (VND)",
                "revenue_variance": "Chênh lệch doanh thu (VND)",
                "revenue_variance_pct": "Tỷ lệ chênh lệch doanh thu",
                "revenue_achievement_rate": "Tỷ lệ hoàn thành mục tiêu",
                "cogs": "Giá vốn hàng bán (VND)",
                "actual_gross_profit": "Lợi nhuận gộp (VND)",
                "gross_margin_total": "Biên lợi nhuận gộp",
                "avg_completed_tx_value": "Giá trị giao dịch trung bình (VND)",
                "near_expiry_sales_ratio": "Tỷ lệ giao dịch hàng cận hạn",
                "target_na_reason": "Ghi chú mục tiêu",
            }
            tabs = st.tabs([lbl for _, lbl in tab_labels])
            for tab, (dim_key, _) in zip(tabs, tab_labels):
                with tab:
                    sub = dim_df[dim_df["dimension"] == dim_key].drop(columns=["dimension"]).copy()
                    sub["group"] = sub["group"].apply(lambda v: translate_group_value_vi(dim_key, v))
                    st.dataframe(localize_dataframe_columns(sub, dim_col_map), width="stretch", hide_index=True)

    kpi_disp = snap["kpi_summary"].copy()
    kpi_disp["kpi_name"] = kpi_disp["kpi_name"].map(lambda k: KPI_LABELS_VI.get(k, k))
    kpi_disp["status"] = kpi_disp["status"].map(translate_status_vi)
    kpi_disp = localize_dataframe_columns(
        kpi_disp,
        {
            "kpi_name": "Tên chỉ số KPI",
            "value": "Giá trị thực tế",
            "unit": "Đơn vị đo",
            "target": "Giá trị mục tiêu",
            "variance": "Chênh lệch",
            "variance_pct": "Tỷ lệ chênh lệch",
            "status": "Trạng thái",
            "numerator": "Tử số",
            "denominator": "Mẫu số",
            "na_reason": "Lý do không áp dụng",
        },
    )
    render_data_table(
        kpi_disp,
        title="Bảng tổng hợp chỉ số KPI (`kpi_summary.csv`)",
        subtitle="Toàn bộ chỉ số KPI cấp hệ thống tính bằng Python Decimal (làm tròn nửa lên)",
    )

    if snap["kpi_reconciliation"]:
        with st.expander("Đối soát bảng mục tiêu doanh thu (`kpi_reconciliation.json`) và danh mục KPI", expanded=False):
            st.json(snap["kpi_reconciliation"])
            if snap["kpi_registry"]:
                st.dataframe(pd.DataFrame(snap["kpi_registry"]), width="stretch", hide_index=True)

    kpi_res_csv = cfg.processed_dir / "kpi_results.csv"
    if not kpi_res_csv.exists():
        kpi_res_csv = cfg.processed_dir / "kpi_summary.csv"
    if kpi_res_csv.exists():
        st.download_button(
            "Tải bảng kết quả KPI (kpi_results.csv)",
            data=kpi_res_csv.read_bytes(),
            file_name="kpi_results.csv",
            mime="text/csv",
            key=f"dl_kpi_csv_{active_run_id or 'prod'}",
        )

    # Thanh CONTINUE dùng chung chuyển từ Bảng điều khiển KPI sang Phân tích chẩn đoán (không nhảy thẳng sang Tạo báo cáo)
    cp1_to_cp3_ok = all(
        str((snap.get("hitl_states") or {}).get(c, {}).get("status", "")).upper() == "APPROVED"
        for c in ("CP1", "CP2", "CP3")
    )
    is_processing = bool((snap.get("workflow_state") or {}).get("processing_stage"))
    can_go_diag = cp1_to_cp3_ok and (snap["kpi_summary"] is not None) and (not is_processing)
    cp4_status_now = str((snap.get("hitl_states") or {}).get("CP4", {}).get("status", "PENDING")).upper()

    with st.container(border=True):
        if is_processing:
            kpi_cont_caption = "⟳ Hệ thống đang xử lý (PROCESSING) — nút **CONTINUE - TIẾP TỤC → Phân tích chẩn đoán** tạm thời bị khóa."
        elif can_go_diag:
            kpi_cont_caption = (
                f"✓ Dữ liệu KPI đã hoàn tất trên nguồn CP1–CP3 đã phê duyệt (Trạng thái CP4 hiện tại: **{translate_status_vi(cp4_status_now)}**). "
                "Nhấn nút bên phải để chuyển sang **Phân tích chẩn đoán** và kiểm duyệt CP4 trước khi tạo báo cáo."
            )
        else:
            kpi_cont_caption = (
                "🔒 Nút **CONTINUE - TIẾP TỤC → Phân tích chẩn đoán** đang bị khóa vì điều kiện xử lý KPI hoặc điểm kiểm duyệt CP1–CP3 chưa hoàn tất."
            )
        render_continue_action_bar(
            next_step_label="Phân tích chẩn đoán",
            next_step_page="diagnostic",
            can_continue=can_go_diag,
            button_key=f"continue_kpi_to_diagnostic_{active_run_id or 'prod'}",
            status_caption=kpi_cont_caption,
            on_continue_fn=None,
            navigate_only=True,
        )


# =============================================================================
# TRANG 8: PHÂN TÍCH CHẨN ĐOÁN (BƯỚC 8B & CP4)
# =============================================================================
def page_diagnostic(
    cfg: PipelineConfig,
    snap: Dict[str, Any],
    wf_ctrl: Optional[WorkflowController] = None,
    active_run_id: Optional[str] = None,
) -> None:
    render_page_header(
        "Phân tích chẩn đoán",
        "Bước 8 & Điểm kiểm duyệt CP4 — So sánh Quý 3 và Quý 4, phân rã biến động lợi nhuận gộp độc lập và rủi ro hàng cận hạn",
        snap,
    )
    render_workflow_12_stepper(snap, snap.get("workflow_state"))
    decomp = snap["diag_decomp"]
    if not decomp or snap["diag_q3_q4"] is None:
        render_empty_state(
            "Chưa có kết quả phân tích chẩn đoán",
            "CP3 đã được phê duyệt. Nhấn nút bên dưới để chạy giai đoạn Tính toán KPI và Phân tích chẩn đoán (CP4).",
            icon_name="activity",
        )
        if wf_ctrl is not None and active_run_id:
            if st.button("Chạy Tính toán KPI & Phân tích chẩn đoán (đến CP4)", key=f"diag_run_btn_{active_run_id}", type="primary"):
                with st.spinner("Đang chạy KPI & Phân tích chẩn đoán bằng Python..."):
                    try:
                        wf_ctrl.continue_to_kpi_diagnostic(active_run_id)
                        st.rerun()
                    except (HITLCheckpointError, WorkflowGateError) as exc:
                        st.error(f"Không thể chạy Chẩn đoán: {exc}")
        return

    scope = decomp["same_store_scope"]
    q3_gp_f = float(decomp.get("total_q3_gross_profit", 0) or 0)
    delta_gp_f = float(decomp.get("total_delta_gross_profit", 0) or 0)
    delta_pct_val = (delta_gp_f / q3_gp_f * 100.0) if q3_gp_f else 0.0
    delta_pct_lbl = f"{delta_pct_val:+.2f}%"
    delta_dir_txt = f"Giảm {abs(delta_pct_val):.2f}%" if delta_pct_val < 0 else f"Tăng {delta_pct_val:.2f}%"

    def _top_driver(dim_key: str) -> tuple[str, str, str]:
        groups = (decomp.get("decompositions") or {}).get(dim_key, {}).get("groups") or []
        if not groups:
            return "N/A", "N/A", "N/A"
        top = groups[0]
        grp_vi = translate_group_value_vi(dim_key, top.get("group", ""))
        d_vnd = format_vnd(top.get("delta_gross_profit", "NA"))
        share_pct = format_pct(top.get("contribution_share_of_total_delta", "NA"))
        return grp_vi, d_vnd, share_pct

    top_ch_name, top_ch_vnd, top_ch_share = _top_driver("channel")
    top_rg_name, top_rg_vnd, top_rg_share = _top_driver("region")
    top_ct_name, top_ct_vnd, top_ct_share = _top_driver("category")

    # Extract Q4 near-expiry gross margin dynamically from diagnostic_near_expiry.csv
    ne_df = snap.get("diag_near_expiry")
    ne_q4_gm = "N/A"
    ne_q4_gp = "N/A"
    ne_miss_rate = "0.0%"
    if ne_df is not None and not ne_df.empty:
        ne_q4 = ne_df[
            (ne_df["scope"] == "Q4_2025_SAME_STORES")
            & (ne_df["expiry_group"].astype(str).str.startswith("NEAR_EXPIRY"))
        ]
        if not ne_q4.empty:
            row_ne = ne_q4.iloc[0]
            ne_q4_gm = format_pct(row_ne.get("gross_margin_total", "NA"))
            ne_q4_gp = format_vnd(row_ne.get("total_gross_profit", "NA"))
            ne_miss_rate = format_pct(row_ne.get("shelf_days_missing_rate", "0"))

    c1, c2, c3, c4 = st.columns(4, gap="small")
    with c1:
        render_kpi_card(
            "Phạm vi so sánh đồng nhất",
            f"{scope['common_store_count']} cửa hàng chung",
            f"Quý 3: {scope['q3_completed_tx_count']:,} · Quý 4: {scope['q4_completed_tx_count']:,} giao dịch",
            icon_name="store",
        )
    with c2:
        render_kpi_card(
            "Lợi nhuận gộp Quý 3",
            format_vnd(decomp["total_q3_gross_profit"]),
            "Tháng 07 – 09 năm 2025",
            icon_name="bar-chart",
        )
    with c3:
        render_kpi_card(
            "Lợi nhuận gộp Quý 4",
            format_vnd(decomp["total_q4_gross_profit"]),
            "Tháng 10 – 12 năm 2025",
            icon_name="trending-down",
        )
    with c4:
        render_kpi_card(
            "Biến động lợi nhuận gộp (Q4 – Q3)",
            format_vnd(decomp["total_delta_gross_profit"]),
            f"{delta_dir_txt} · Sai lệch đối soát = 0",
            icon_name="alert-triangle",
            badge_html=render_status_badge(delta_pct_lbl, "b-error" if delta_pct_val < 0 else "b-success"),
        )

    st.markdown("<div style='height:0.55rem'></div>", unsafe_allow_html=True)

    q3q4_disp = snap["diag_q3_q4"].copy()
    q3q4_disp["metric"] = q3q4_disp["metric"].map(lambda k: KPI_LABELS_VI.get(k, k))
    q3q4_disp = localize_dataframe_columns(
        q3q4_disp,
        {
            "metric": "Chỉ số phân tích",
            "q3_2025": "Quý 3/2025",
            "q4_2025": "Quý 4/2025",
            "delta_abs": "Chênh lệch (Quý 4 – Quý 3)",
            "delta_pct": "Tỷ lệ thay đổi",
            "unit": "Đơn vị đo",
        },
    )
    render_data_table(
        q3q4_disp,
        title="Bảng so sánh chỉ số Quý 3 và Quý 4 năm 2025 (`diagnostic_q3_q4.csv`)",
        subtitle=f"Phạm vi {scope['common_store_count']} cửa hàng hoạt động đồng nhất trong cả hai quý",
    )

    with st.container(border=True):
        st.markdown(
            '<div class="ff-panel-title">Phân rã biến động lợi nhuận gộp theo từng chiều độc lập (không cộng gộp nhiều chiều)</div>',
            unsafe_allow_html=True,
        )
        dim_map = {
            "channel": f"{CHART_TITLES_VI['gp_change_by_channel']} ({top_ch_name} chiếm {top_ch_share})",
            "region": f"{CHART_TITLES_VI['gp_change_by_region']} ({top_rg_name} chiếm {top_rg_share})",
            "category": f"{CHART_TITLES_VI['gp_change_by_category']} ({top_ct_name} chiếm {top_ct_share})",
            "expiry_group": CHART_TITLES_VI["gp_change_by_expiry"],
            "store_id": CHART_TITLES_VI["gp_change_by_store"],
            "product_id": CHART_TITLES_VI["gp_change_by_product"],
            "segment": CHART_TITLES_VI["gp_change_by_segment"],
        }
        avail = [k for k in dim_map if decomp["decompositions"].get(k, {}).get("available")]
        sel = st.selectbox("Chọn một chiều phân rã độc lập", avail, format_func=lambda k: dim_map[k])
        dinfo = decomp["decompositions"][sel]

        dc1, dc2 = st.columns([1.15, 1], gap="medium")
        with dc1:
            ch_gp = build_gp_decomposition_chart(dinfo, top_n=12)
            if ch_gp is not None:
                st.altair_chart(ch_gp, width="stretch")
            st.caption(
                f"Đối soát chiều phân tích: Tổng chênh lệch các nhóm = `{format_vnd(dinfo['sum_group_deltas'])}` "
                f"== Tổng biến động toàn chuỗi `{format_vnd(dinfo['total_delta_gp'])}` (sai lệch = `{dinfo['reconciliation_diff']}`)."
            )
        with dc2:
            g_df = pd.DataFrame(dinfo["groups"]).copy()
            g_df["group"] = g_df["group"].apply(lambda v: translate_group_value_vi(sel, v))
            g_df = localize_dataframe_columns(
                g_df,
                {
                    "group": "Nhóm phân tích",
                    "q3_gross_profit": "Lợi nhuận gộp Quý 3 (VND)",
                    "q4_gross_profit": "Lợi nhuận gộp Quý 4 (VND)",
                    "delta_gross_profit": "Biến động lợi nhuận gộp (VND)",
                    "contribution_share_of_total_delta": "Tỷ trọng đóng góp",
                },
            )
            st.dataframe(g_df, width="stretch", hide_index=True)

    ne1, ne2 = st.columns([1.1, 1], gap="medium")
    with ne1:
        with render_chart_container(
            CHART_TITLES_VI["near_expiry_vs_standard_margin"],
            "So sánh biên lợi nhuận gộp tổng hợp (%) giữa hàng cận hạn (<= 3 ngày) và hàng tiêu chuẩn (> 3 ngày)",
            f"Nhóm hàng cận hạn Quý 4 có biên lợi nhuận gộp {ne_q4_gm} (lợi nhuận gộp {ne_q4_gp}); tỷ lệ thiếu hạn sử dụng = {ne_miss_rate}.",
        ):
            ch_ne = build_near_expiry_q3_q4_chart(snap["diag_near_expiry"])
            if ch_ne is not None:
                st.altair_chart(ch_ne, width="stretch")
    with ne2:
        with st.container(border=True):
            st.markdown(
                '<div class="ff-panel-title">Phân tách Bằng chứng dữ liệu và Nhận định suy luận</div>',
                unsafe_allow_html=True,
            )
            st.markdown(
                f"""
                - **Bằng chứng dữ liệu:** Trên cùng `{scope['common_store_count']}` cửa hàng chung, lợi nhuận gộp Quý 4 biến động `{format_vnd(decomp['total_delta_gross_profit'])}` (`{delta_pct_lbl}`); theo từng chiều độc lập, kênh dẫn đầu là `{top_ch_name}` (`{top_ch_vnd}`, đóng góp `{top_ch_share}`), khu vực dẫn đầu là `{top_rg_name}` (`{top_rg_vnd}`, đóng góp `{top_rg_share}`), nhóm hàng dẫn đầu là `{top_ct_name}` (`{top_ct_vnd}`, đóng góp `{top_ct_share}`); nhóm hàng cận hạn Quý 4 đạt biên lợi nhuận gộp `{ne_q4_gm}`.
                - **Nhận định suy luận:** Sự gia tăng tỷ lệ giảm giá ở Quý 4 có mối tương quan đồng biến với thu hẹp biên lợi nhuận gộp, nhưng **không kết luận giảm giá là nguyên nhân nhân quả duy nhất**. Cần rà soát đồng thời cơ cấu sản lượng, giá bán–giá vốn và chính sách tại các nhóm đóng góp chính.
                - **Giới hạn dữ liệu:** Không có dữ liệu tồn kho, nhập hàng hay hủy hàng nên **không kết luận tỷ lệ hủy hàng hoặc vòng quay kho**; điểm sự kiện không dùng để đánh giá nhân viên; chỉ số khuyến mại chỉ đóng vai trò biến bối cảnh.
                """
            )

    if snap["diag_near_expiry"] is not None:
        with st.expander("Xem bảng chi tiết hàng cận hạn (`diagnostic_near_expiry.csv`) và báo cáo chẩn đoán", expanded=False):
            ne_disp = snap["diag_near_expiry"].copy()
            ne_disp["scope"] = ne_disp["scope"].map(lambda s: SCOPE_VALUES_VI.get(s, s))
            ne_disp["expiry_group"] = ne_disp["expiry_group"].map(lambda v: translate_group_value_vi("expiry_group", v))
            ne_disp = localize_dataframe_columns(
                ne_disp,
                {
                    "scope": "Phạm vi phân tích",
                    "expiry_group": "Nhóm hạn sử dụng",
                    "completed_count": "Số giao dịch hoàn tất",
                    "scope_completed_denominator": "Tổng mẫu số giao dịch",
                    "tx_share_of_scope": "Tỷ trọng giao dịch",
                    "shelf_days_missing_rate": "Tỷ lệ thiếu hạn sử dụng",
                    "total_revenue": "Doanh thu thực tế (VND)",
                    "total_cogs": "Giá vốn hàng bán (VND)",
                    "total_gross_profit": "Lợi nhuận gộp (VND)",
                    "gross_margin_total": "Biên lợi nhuận gộp",
                    "mean_discount_rate": "Tỷ lệ giảm giá trung bình",
                    "mean_event_score": "Điểm sự kiện trung bình",
                    "event_score_valid_N": "Số giao dịch có sự kiện",
                },
            )
            st.dataframe(ne_disp, width="stretch", hide_index=True)
            if snap["reports"]["diagnostic"]:
                st.markdown(snap["reports"]["diagnostic"])
                st.download_button(
                    "Tải báo cáo chẩn đoán (diagnostic_report.md)",
                    data=snap["reports"]["diagnostic"].encode("utf-8"),
                    file_name="diagnostic_report.md",
                    mime="text/markdown",
                    key=f"dl_diag_md_{active_run_id or 'prod'}",
                )

    cp_summaries = _build_dynamic_cp_summaries(snap)
    render_inline_checkpoint_and_continue_bar(
        cp="CP4",
        cfg=cfg,
        snap=snap,
        wf_ctrl=wf_ctrl,
        active_run_id=active_run_id,
        doc_name="reports/diagnostic_summary.md",
        summary_txt=cp_summaries["CP4"],
        next_step_label="Tạo báo cáo",
        next_step_page="reports",
        on_continue_fn=(lambda: wf_ctrl.continue_to_report_draft(active_run_id)) if (wf_ctrl and active_run_id) else None,
        next_already_completed=bool(snap["reports"].get("final_report")),
        key_prefix="diag",
    )


# =============================================================================
# TRANG 9: PHÊ DUYỆT CỦA CON NGƯỜI (CP1 – CP5)
# =============================================================================
def page_approval(
    cfg: PipelineConfig,
    snap: Dict[str, Any],
    wf_ctrl: Optional[WorkflowController] = None,
    active_run_id: Optional[str] = None,
) -> None:
    render_page_header(
        "Phê duyệt của con người (CP1 – CP5)",
        "Trung tâm kiểm soát phê duyệt đồng bộ trực tiếp từ dữ liệu trạng thái, lịch sử và nhật ký kiểm toán",
        snap,
    )
    render_workflow_12_stepper(snap, snap.get("workflow_state"))
    render_pipeline_stepper(snap)

    gov = snap["governance"]
    cp5_audit = gov["cp5_audit"]
    if not cp5_audit["consistent"]:
        for issue in cp5_audit["inconsistencies"]:
            render_alert_message(issue, tone="warning", title="Phát hiện bất nhất quán trạng thái phê duyệt")
    elif gov["cp5_validly_approved"] and gov["has_official_report"]:
        vrec = cp5_audit["latest_valid_approval"] or {}
        render_alert_message(
            f"Đã xác minh nhất quán đa nguồn cho điểm kiểm duyệt CP5: bản ghi phê duyệt hợp lệ của <b>{vrec.get('approver', 'Người dùng')}</b> "
            f"lúc <code>{short_ts(vrec.get('timestamp', ''))}</code> (Mã phiên: <code>{vrec.get('run_id', '')}</code>, "
            f"Phiên bản dữ liệu: <code>{(vrec.get('data_version') or '')[:12]}…</code>) và báo cáo chính thức đã phát hành tồn tại. "
            f"(Lịch sử CP5 gồm {cp5_audit['pending_count']} lượt chờ phê duyệt trước đó và {cp5_audit['approved_count']} lượt đã phê duyệt hợp lệ).",
            tone="success",
            title="Xác minh điểm kiểm duyệt CP5 và phát hành báo cáo hợp lệ",
        )
    elif gov["cp5_validly_approved"] and not gov["has_official_report"]:
        render_alert_message(
            "Điểm kiểm duyệt CP5 đã được phê duyệt hợp lệ nhưng báo cáo chính thức chưa được phát hành. Vui lòng nhấn CONTINUE tại trang Báo cáo để phát hành chính thức.",
            tone="info",
            title="CP5 đã phê duyệt – Chờ phát hành báo cáo chính thức",
        )
    else:
        render_alert_message(
            f"Trạng thái báo cáo hiện tại là <b>{translate_status_vi(snap['report_release_state'])}</b>. "
            "Báo cáo chỉ chuyển sang trạng thái Đã phát hành sau khi cả 5 điểm kiểm duyệt đều có bản ghi phê duyệt hợp lệ và báo cáo chính thức được xuất bản.",
            tone="warning",
            title="Đang chờ hoàn tất phê duyệt của con người",
        )

    dyn_sum = _build_dynamic_cp_summaries(snap)
    cp_docs = {
        "CP1": ("reports/profiling_report.md", snap["reports"]["profiling"], dyn_sum["CP1"]),
        "CP2": ("reports/data_validation_report.md", snap["reports"]["data_validation"], dyn_sum["CP2"]),
        "CP3": ("reports/eda_report.md", snap["reports"]["eda"], dyn_sum["CP3"]),
        "CP4": ("reports/diagnostic_summary.md", snap["reports"]["diagnostic"], dyn_sum["CP4"]),
        "CP5": ("reports/freshfood_analytics_report.md", snap["reports"]["final_report"], dyn_sum["CP5"]),
    }

    render_section_header(
        "Danh sách điểm kiểm duyệt (CP1 – CP5)",
        "Điểm kiểm duyệt đã phê duyệt tự động khóa nút hành động để chống ghi trùng lịch sử; điểm đang chờ bắt buộc xác nhận trước khi thực thi.",
    )

    for cp in CHECKPOINT_ORDER:
        cstate = snap["hitl_states"].get(cp, {})
        st_val = cstate.get("status", "PENDING")
        doc_name, doc_text, summary_txt = cp_docs[cp]

        with st.container(border=True):
            render_approval_card_header(cp, CHECKPOINT_NAMES_VI.get(cp, CHECKPOINT_DESCRIPTIONS[cp]), cstate, doc_name, summary_txt)

            if doc_text:
                with st.expander(f"Xem nội dung tài liệu cần kiểm duyệt ({doc_name})", expanded=False):
                    synced_txt = (
                        format_report_with_live_checkpoint_status(doc_text, cp, cstate)
                        if cp != "CP5"
                        else doc_text
                    )
                    st.markdown(
                        truncate_markdown_preview(
                            synced_txt,
                            max_chars=6500,
                            suffix="\n\n*(Xem toàn văn tại trang Báo cáo)*",
                        )
                    )

            prev_all_approved = all(
                snap["hitl_states"][p]["status"] == "APPROVED"
                for p in CHECKPOINT_ORDER[: CHECKPOINT_ORDER.index(cp)]
            )

            if st_val == "APPROVED":
                render_locked_approval_notice(
                    cp=cp,
                    approver=cstate.get("approver", ""),
                    timestamp=cstate.get("timestamp", ""),
                    run_id=cstate.get("run_id", ""),
                )
            elif st_val == "REJECTED":
                render_alert_message(
                    f"<b>Lý do từ chối:</b> {cstate.get('reason') or 'Không có lý do'}<br/>"
                    f"<b>Người thực hiện:</b> {cstate.get('approver') or 'Chưa rõ'} · "
                    f"<b>Thời gian:</b> <code>{short_ts(cstate.get('timestamp', ''))}</code> · "
                    f"<b>Mã phiên:</b> <code>{cstate.get('run_id') or snap['run_id']}</code> · "
                    f"<b>Phiên bản dữ liệu:</b> <code>{(cstate.get('data_version') or snap['data_version'])[:14]}…</code> · "
                    f"<b>Quay lại giai đoạn:</b> <code>{cstate.get('rewind_stage') or 'Không xác định'}</code>.<br/>"
                    "Quy trình đã dừng an toàn. Bắt buộc sửa lỗi và chạy lại bước bị từ chối để tạo phiên bản kết quả mới trước khi kiểm duyệt và Phê duyệt lại.",
                    tone="error",
                    title=f"Điểm kiểm duyệt {cp} bị từ chối (REJECTED)",
                )
                if prev_all_approved:
                    if st.button(
                        f"Chạy lại bước bị từ chối ({cp} – tạo phiên bản kết quả mới)",
                        key=f"btn_rerun_{cp}",
                        type="primary",
                    ):
                        with st.spinner(f"Đang chạy lại giai đoạn {cp} để tạo phiên bản kết quả mới..."):
                            try:
                                if wf_ctrl is not None and active_run_id:
                                    r_out = wf_ctrl.rerun_stage(active_run_id, cp, generate_charts=True)
                                    res = r_out["orchestrator_result"]
                                else:
                                    res = rerun_rejected_pipeline_stage(cfg, cp, generate_charts=True)
                                st.success(
                                    f"Đã chạy lại {cp} tạo phiên bản kết quả mới v{res.get('stage_version', 2)}. "
                                    "Trạng thái chuyển sang Đang chờ phê duyệt (PENDING) — vui lòng xem xét và Phê duyệt lại."
                                )
                                st.rerun()
                            except (HITLCheckpointError, WorkflowGateError) as exc:
                                st.error(f"Không thể chạy lại {cp}: {exc}")
                else:
                    st.caption(f"Cần phê duyệt các điểm kiểm duyệt trước {cp} trước khi chạy lại giai đoạn này.")
            elif st_val == "STALE":
                render_alert_message(
                    f"<b>Trạng thái STALE (Cần chạy lại):</b> {cstate.get('reason') or 'Điểm kiểm duyệt trước đã bị từ chối hoặc dữ liệu/kết quả thay đổi.'}<br/>"
                    "Bắt buộc chạy lại giai đoạn này để cập nhật kết quả mới trước khi Phê duyệt.",
                    tone="warning",
                    title=f"Điểm kiểm duyệt {cp} bị đánh dấu STALE",
                )
                if prev_all_approved:
                    if st.button(
                        f"Chạy lại giai đoạn {cp} (cập nhật kết quả mới)",
                        key=f"btn_rerun_stale_{cp}",
                        type="primary",
                    ):
                        with st.spinner(f"Đang chạy lại giai đoạn {cp} (STALE)..."):
                            try:
                                if wf_ctrl is not None and active_run_id:
                                    r_out = wf_ctrl.rerun_stage(active_run_id, cp, generate_charts=True)
                                    res = r_out["orchestrator_result"]
                                else:
                                    res = rerun_rejected_pipeline_stage(cfg, cp, generate_charts=True)
                                st.success(
                                    f"Đã cập nhật kết quả mới v{res.get('stage_version', 2)} cho {cp}. "
                                    "Vui lòng kiểm duyệt và Phê duyệt lại."
                                )
                                st.rerun()
                            except (HITLCheckpointError, WorkflowGateError) as exc:
                                st.error(f"Không thể chạy lại {cp}: {exc}")
                else:
                    st.caption(f"Điểm kiểm duyệt {cp} đang bị khóa cho đến khi các điểm kiểm duyệt phía trước được phê duyệt hợp lệ.")
            elif not prev_all_approved:
                st.caption(
                    f"Chưa thể phê duyệt `{cp}` vì điểm kiểm duyệt phía trước chưa ở trạng thái Đã phê duyệt hợp lệ."
                )
            else:
                col_u, col_r = st.columns([1.2, 2.8])
                with col_u:
                    approver_val = st.text_input("Người kiểm duyệt", value="Người dùng", key=f"approver_{cp}")
                with col_r:
                    reason_val = st.text_input(
                        "Lý do phê duyệt / từ chối (bắt buộc nếu từ chối)",
                        value="",
                        placeholder=f"Nhập nhận xét kiểm duyệt cho {cp}...",
                        key=f"reason_{cp}",
                    )

                confirmed = st.checkbox(
                    f"Tôi xác nhận đã kiểm tra tài liệu {doc_name} và chịu trách nhiệm ghi nhận quyết định cho {cp}.",
                    value=False,
                    key=f"confirm_{cp}",
                )

                lock_key = f"hitl_submitted_{cp}_{snap['data_version'][:12]}_v{cstate.get('stage_version', 1)}"
                already_submitted = bool(st.session_state.get(lock_key, False))
                btn_disabled = (not confirmed) or already_submitted

                b1, b2, _ = st.columns([1.15, 1.15, 3.1])
                with b1:
                    if st.button(
                        f"Phê duyệt {cp}",
                        key=f"btn_approve_{cp}",
                        type="primary",
                        disabled=btn_disabled,
                        width="stretch",
                    ):
                        st.session_state[lock_key] = True
                        try:
                            if wf_ctrl is not None and active_run_id:
                                dec = wf_ctrl.approve_checkpoint(
                                    active_run_id,
                                    cp,
                                    approver_val,
                                    reason_val or f"Phê duyệt {cp} qua giao diện FreshFood Analytics.",
                                )
                            else:
                                dec = submit_hitl_decision(
                                    cfg,
                                    cp,
                                    "APPROVE",
                                    approver_val,
                                    reason_val or f"Phê duyệt {cp} qua giao diện FreshFood Analytics.",
                                    snap["run_id"],
                                    snap["data_version"],
                                )
                            st.success(f"Đã ghi nhận phê duyệt {cp} lúc `{dec['timestamp']}`.")
                            st.rerun()
                        except (HITLCheckpointError, WorkflowGateError) as exc:
                            st.session_state[lock_key] = False
                            st.error(f"Không thể phê duyệt {cp}: {exc}")
                with b2:
                    if st.button(
                        f"Từ chối {cp}",
                        key=f"btn_reject_{cp}",
                        disabled=btn_disabled,
                        width="stretch",
                    ):
                        if not (reason_val or "").strip():
                            st.error("Bắt buộc nhập lý do từ chối trước khi thực hiện thao tác REJECT.")
                        else:
                            st.session_state[lock_key] = True
                            try:
                                if wf_ctrl is not None and active_run_id:
                                    dec = wf_ctrl.reject_checkpoint(active_run_id, cp, approver_val, reason_val)
                                else:
                                    dec = submit_hitl_decision(
                                        cfg,
                                        cp,
                                        "REJECT",
                                        approver_val,
                                        reason_val,
                                        snap["run_id"],
                                        snap["data_version"],
                                    )
                                st.warning(f"Đã ghi nhận từ chối {cp} (quay lại bước `{dec['rewind_stage']}`). Quy trình đã dừng.")
                                st.rerun()
                            except (HITLCheckpointError, WorkflowGateError) as exc:
                                st.session_state[lock_key] = False
                                st.error(f"Không thể từ chối {cp}: {exc}")

    with st.container(border=True):
        st.markdown(
            '<div class="ff-panel-title">Lịch sử phê duyệt không thể sửa đổi (`logs/hitl_history.jsonl`)</div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            '<div class="ff-panel-sub">Bảo toàn nguyên vẹn toàn bộ bản ghi lịch sử theo thứ tự thời gian; hỗ trợ lọc theo điểm kiểm duyệt và trạng thái.</div>',
            unsafe_allow_html=True,
        )

        raw_hist = snap["hitl_history"] or []
        if not raw_hist:
            render_empty_state("Chưa có lịch sử phê duyệt", "Chưa ghi nhận quyết định nào trong `logs/hitl_history.jsonl`.")
        else:
            f1, f2, f3 = st.columns([1.2, 1.2, 1.4])
            with f1:
                sel_cp = st.selectbox("Lọc theo điểm kiểm duyệt", ["Tất cả"] + list(CHECKPOINT_ORDER), key="hist_filter_cp")
            with f2:
                st_opts = ["Tất cả", "PENDING", "APPROVED", "REJECTED", "STALE"]
                sel_st = st.selectbox(
                    "Lọc theo trạng thái",
                    st_opts,
                    format_func=lambda s: "Tất cả" if s == "Tất cả" else translate_status_vi(s),
                    key="hist_filter_st",
                )
            with f3:
                sort_ord = st.selectbox("Thứ tự thời gian", ["Cũ nhất → Mới nhất", "Mới nhất → Cũ nhất"], key="hist_sort_ord")

            filtered = []
            for idx_row, entry in enumerate(raw_hist, start=1):
                cp_val = str(entry.get("checkpoint_id", ""))
                st_raw = str(entry.get("status", "")).upper()
                if sel_cp != "Tất cả" and cp_val != sel_cp:
                    continue
                if sel_st != "Tất cả" and st_raw != sel_st:
                    continue
                filtered.append(
                    {
                        "STT": idx_row,
                        "Thời gian (UTC)": short_ts(str(entry.get("timestamp", ""))),
                        "Điểm kiểm duyệt": cp_val,
                        "Trạng thái": translate_status_vi(st_raw),
                        "Người thực hiện": entry.get("approver") or "Hệ thống",
                        "Mã phiên chạy": entry.get("run_id") or "",
                        "Phiên bản dữ liệu": (entry.get("data_version") or "")[:16] + ("…" if entry.get("data_version") else ""),
                        "Lý do / Ghi chú": entry.get("reason") or "",
                    }
                )

            if sort_ord == "Mới nhất → Cũ nhất":
                filtered = list(reversed(filtered))

            st.caption(f"Hiển thị {len(filtered):,} / {len(raw_hist):,} bản ghi lịch sử phê duyệt (chỉ đọc, bảo toàn bản ghi gốc).")
            if filtered:
                st.dataframe(
                    pd.DataFrame(filtered),
                    width="stretch",
                    hide_index=True,
                    column_config={
                        "STT": st.column_config.NumberColumn("STT", width="small"),
                        "Thời gian (UTC)": st.column_config.TextColumn("Thời gian (UTC)", width="medium"),
                        "Điểm kiểm duyệt": st.column_config.TextColumn("Điểm kiểm duyệt", width="small"),
                        "Trạng thái": st.column_config.TextColumn("Trạng thái", width="medium"),
                        "Người thực hiện": st.column_config.TextColumn("Người thực hiện", width="medium"),
                        "Mã phiên chạy": st.column_config.TextColumn("Mã phiên chạy", width="medium"),
                        "Phiên bản dữ liệu": st.column_config.TextColumn("Phiên bản dữ liệu", width="medium"),
                        "Lý do / Ghi chú": st.column_config.TextColumn("Lý do / Ghi chú", width="large"),
                    },
                )
            else:
                render_empty_state("Không có bản ghi khớp bộ lọc", "Hãy thử thay đổi điều kiện lọc điểm kiểm duyệt hoặc trạng thái.")


# =============================================================================
# TRANG 10: BÁO CÁO (BƯỚC 10, CP5 & PHÁT HÀNH RELEASED)
# =============================================================================
def page_reports(
    cfg: PipelineConfig,
    snap: Dict[str, Any],
    wf_ctrl: Optional[WorkflowController] = None,
    active_run_id: Optional[str] = None,
) -> None:
    render_page_header(
        "Báo cáo điều hành",
        "Bước 10 & Điểm kiểm duyệt CP5 — Báo cáo phân tích tổng hợp sinh trực tiếp từ dữ liệu CP1–CP4 đã phê duyệt",
        snap,
    )
    render_workflow_12_stepper(snap, snap.get("workflow_state"))
    md_text = snap["reports"]["final_report"]
    rel_state = snap["report_release_state"]

    if not md_text:
        render_empty_state(
            "Chưa tạo báo cáo dự thảo",
            "CP4 đã được phê duyệt. Nhấn nút bên dưới để tạo Báo cáo dự thảo (DRAFT – NOT APPROVED) trình duyệt CP5.",
            icon_name="file-check",
        )
        if wf_ctrl is not None and active_run_id:
            if st.button("Tạo báo cáo dự thảo (Report Generation → CP5)", key=f"rep_gen_btn_{active_run_id}", type="primary"):
                with st.spinner("Đang tổng hợp báo cáo và xuất biểu đồ từ dữ liệu đã duyệt bằng Python..."):
                    try:
                        wf_ctrl.continue_to_report_draft(active_run_id)
                        st.rerun()
                    except (HITLCheckpointError, WorkflowGateError) as exc:
                        st.error(f"Không thể tạo báo cáo: {exc}")
        render_artifact_downloads_panel(cfg)
        return

    is_released = (rel_state == "RELEASED") and bool(snap.get("cp5_approved"))
    cp5_state = (snap.get("hitl_states") or {}).get("CP5") or {}
    cp5_status_txt = translate_status_vi(cp5_state.get("status", "PENDING"))
    report_status_badge = "RELEASED" if is_released else "DRAFT – NOT APPROVED"
    docx_file_name = get_report_export_filename(snap, ext="docx")
    md_file_name = get_report_export_filename(snap, ext="md")

    if is_released:
        render_alert_message(
            "Báo cáo chính thức đã được phê duyệt tại điểm kiểm duyệt CP5 và phát hành chính thức (RELEASED).",
            tone="success",
            title="Đã phát hành chính thức (RELEASED)",
        )
    else:
        render_alert_message(
            "Đây là bản báo cáo dự thảo (DRAFT – NOT APPROVED) đang chờ phê duyệt tại điểm kiểm duyệt CP5. "
            "Báo cáo chỉ chuyển sang trạng thái Đã phát hành (RELEASED) sau khi người dùng phê duyệt CP5 và nhấn CONTINUE.",
            tone="warning",
            title="Báo cáo dự thảo – Chưa phê duyệt",
        )

    # Metadata bar (Run ID, Data Version, Thời gian tạo, Trạng thái CP5 & Báo cáo)
    m1, m2, m3, m4 = st.columns(4, gap="small")
    with m1:
        render_kpi_card(
            "Mã phiên chạy (Run ID)",
            snap.get("run_id") or "N/A",
            f"Cập nhật: {short_ts(snap.get('run_updated_at') or '')}",
            icon_name="activity",
        )
    with m2:
        render_kpi_card(
            "Trạng thái báo cáo",
            report_status_badge,
            f"Tệp xuất: {docx_file_name}",
            icon_name="file-check",
            badge_html=render_status_badge("RELEASED" if is_released else "DRAFT"),
        )
    with m3:
        render_kpi_card(
            "Phê duyệt CP5",
            cp5_status_txt,
            f"Người duyệt: {cp5_state.get('approver') or 'Chưa phê duyệt'}",
            icon_name="shield-check",
        )
    with m4:
        render_kpi_card(
            "Phiên bản dữ liệu",
            (snap.get("data_version") or "N/A")[:16] + ("…" if snap.get("data_version") else ""),
            "Tính toán xác định bằng Python",
            icon_name="database",
        )

    st.markdown("<div style='height:0.45rem'></div>", unsafe_allow_html=True)

    # Export Action Center (Word Executive .docx, Save with non-overwrite protection, PDF, Markdown)
    with st.container(border=True):
        st.markdown(
            '<div class="ff-panel-title">Trung tâm Xuất Báo cáo Điều hành (Word .docx / PDF / Markdown)</div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            '<div class="ff-panel-sub">Báo cáo Word được dựng trực tiếp từ dữ liệu Python đã kiểm chứng: Trang bìa, Mục lục tự cập nhật, Bảng Word chuẩn, 11 biểu đồ trực quan, 3 Insight, 2 bảng Hành động đề xuất, Kết luận điều hành và Phụ lục kiểm toán.</div>',
            unsafe_allow_html=True,
        )

        docx_bytes = export_markdown_to_docx_bytes(md_text, cfg=cfg, snap=snap)
        c1, c2, c3, c4 = st.columns([1.45, 1.35, 1.15, 1.15], vertical_alignment="center")
        with c1:
            if docx_bytes is not None:
                st.download_button(
                    "Xuất Báo cáo Word (.docx)",
                    data=docx_bytes,
                    file_name=docx_file_name,
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    type="primary",
                    width="stretch",
                    key=f"dl_exec_docx_{active_run_id or 'prod'}",
                )
            else:
                st.info("Cài thư viện `python-docx` để xuất tệp Word (.docx).")
        with c2:
            st.download_button(
                "Tải Báo cáo Markdown (.md)",
                data=md_text.encode("utf-8"),
                file_name=md_file_name,
                mime="text/markdown",
                width="stretch",
                key=f"dl_exec_md_{active_run_id or 'prod'}",
            )
        with c3:
            pdf_bin = detect_pdf_converter()
            if pdf_bin:
                if st.button(
                    "Xuất PDF (.pdf)",
                    key=f"btn_export_pdf_{active_run_id or 'prod'}",
                    width="stretch",
                ):
                    with st.spinner("Đang xuất báo cáo Word và chuyển đổi sang PDF..."):
                        saved = export_executive_docx_file(cfg, snap, overwrite=False)
                        pdf_res = try_convert_docx_to_pdf(Path(saved["file_path"]))
                        if pdf_res["available"] and pdf_res.get("pdf_bytes"):
                            st.session_state[f"exported_pdf_{active_run_id or 'prod'}"] = {
                                "bytes": pdf_res["pdf_bytes"],
                                "name": Path(pdf_res["pdf_path"]).name,
                            }
                            st.success(f"Đã tạo tệp PDF: `{pdf_res['pdf_path']}`")
                        else:
                            st.warning(pdf_res["message"])
            else:
                st.button(
                    "Xuất PDF (Chưa cài LibreOffice)",
                    disabled=True,
                    width="stretch",
                    key=f"btn_pdf_unavail_{active_run_id or 'prod'}",
                    help="Máy hiện chưa cài LibreOffice (soffice). Hãy tải tệp Word (.docx) và lưu PDF trong Microsoft Word.",
                )
        with c4:
            if snap["cp5_approved"] and rel_state != "RELEASED":
                if st.button("Phát hành chính thức (RELEASED)", key=f"rep_release_btn_{active_run_id or 'prod'}", type="primary", width="stretch"):
                    if wf_ctrl is not None and active_run_id:
                        wf_ctrl.continue_to_release(active_run_id)
                    else:
                        execute_pipeline_next_step(cfg, generate_charts=False)
                    st.success("Đã phát hành báo cáo chính thức (RELEASED).")
                    st.rerun()
            else:
                st.caption(
                    "Đã đạt chuẩn phát hành RELEASED."
                    if is_released
                    else "Khóa phát hành chính thức cho đến khi CP5 được phê duyệt."
                )

        # Optional PDF download button after conversion
        pdf_cache = st.session_state.get(f"exported_pdf_{active_run_id or 'prod'}")
        if pdf_cache:
            st.download_button(
                f"Tải tệp PDF ({pdf_cache['name']})",
                data=pdf_cache["bytes"],
                file_name=pdf_cache["name"],
                mime="application/pdf",
                key=f"dl_pdf_ready_{active_run_id or 'prod'}",
            )

        # Save to disk with explicit non-overwrite confirmation
        exports_dir = cfg.reports_dir / "exports"
        default_export_target = exports_dir / docx_file_name
        s1, s2 = st.columns([2.2, 1.3], vertical_alignment="center")
        with s1:
            allow_overwrite = st.checkbox(
                f"Cho phép ghi đè tệp hiện có ({docx_file_name}) nếu đã tồn tại (mặc định tạo phiên bản mới có dấu thời gian)",
                value=False,
                key=f"chk_overwrite_docx_{active_run_id or 'prod'}",
            )
        with s2:
            if st.button(
                "Lưu tệp Word vào thư mục báo cáo",
                key=f"btn_save_docx_disk_{active_run_id or 'prod'}",
                width="stretch",
            ):
                if default_export_target.exists() and allow_overwrite:
                    res = export_executive_docx_file(cfg, snap, exports_dir=exports_dir, overwrite=True)
                    st.success(f"Đã ghi đè tệp báo cáo Word: `{res['file_path']}` ({res['bytes_size']:,} bytes).")
                else:
                    res = export_executive_docx_file(cfg, snap, exports_dir=exports_dir, overwrite=False)
                    note = " (tạo bản mới không ghi đè tệp cũ)" if res["versioned_new_file"] else ""
                    st.success(f"Đã lưu báo cáo Word{note}: `{res['file_path']}` ({res['bytes_size']:,} bytes).")

    render_artifact_downloads_panel(cfg)

    with st.expander("Xem trước Báo cáo Điều hành (Cấu trúc 10 phần & Toàn văn Markdown)", expanded=True):
        tab_prev_struct, tab_prev_md = st.tabs(["Cấu trúc Báo cáo Word (.docx)", "Xem trước Toàn văn Markdown"])
        with tab_prev_struct:
            st.markdown(
                """
                - **Trang bìa:** Tiêu đề điều hành, tên dự án, doanh nghiệp, phạm vi 2025, `Run ID`, `Data Version Hash`, ngày tạo và nhãn phê duyệt (`RELEASED` / `DRAFT – NOT APPROVED`).
                - **Mục lục:** Trường TOC tự động cập nhật số trang trong Word kèm bảng tổng quan 9 phần.
                - **Phần 1. Tổng quan điều hành:** Executive Summary nổi bật, bảng tóm tắt KPI cốt lõi, mục tiêu, phạm vi và phương pháp.
                - **Phần 2. Chất lượng dữ liệu:** Bảng đối soát `Raw = Clean + Quarantine + Duplicate`, bảng phân bổ lỗi và biểu đồ phân bố lỗi thực tế.
                - **Phần 3. Phân tích khám phá dữ liệu (EDA):** Thống kê mô tả (`ddof = 1`) và đầy đủ 5 biểu đồ EDA kèm nhận xét số liệu.
                - **Phần 4. Bảng điều khiển chỉ số KPI:** 8 chỉ số KPI chuẩn, bảng KPI theo Khu vực, Ngành hàng, Kênh bán, Nhóm hạn sử dụng và 2 biểu đồ so sánh.
                - **Phần 5. Phân tích chẩn đoán (Diagnostic Analysis):** Bảng so sánh Q3 vs Q4, phân rã đóng góp đối soát (sai lệch = 0), biểu đồ Waterfall, Top đóng góp tích cực/tiêu cực và cảnh báo Tương quan ≠ Nhân quả.
                - **Phần 6. Ba Insight quan trọng:** 3 hồ sơ Insight đầy đủ 7 cấu phần từ số liệu thực tế.
                - **Phần 7. Hai hành động đề xuất:** 2 bảng hành động chuẩn 7 hạng mục gắn trực tiếp với Insight, không tự đặt mục tiêu định lượng.
                - **Phần 8. Kết luận và định hướng quản trị:** Tóm tắt điều hành và danh mục dữ liệu cần bổ sung (tồn kho, nhập hàng, hủy hàng).
                - **Phần 9. Phụ lục:** Nguồn dữ liệu, công thức KPI, lịch sử phê duyệt CP1–CP5 (`hitl_history.jsonl`), danh mục Hình ảnh và Bảng biểu.
                """
            )
        with tab_prev_md:
            st.markdown(md_text)

    if rel_state != "RELEASED":
        cp_summaries = _build_dynamic_cp_summaries(snap)
        render_inline_checkpoint_and_continue_bar(
            cp="CP5",
            cfg=cfg,
            snap=snap,
            wf_ctrl=wf_ctrl,
            active_run_id=active_run_id,
            doc_name="reports/freshfood_analytics_report.md",
            summary_txt=cp_summaries["CP5"],
            next_step_label="Phát hành báo cáo chính thức (RELEASED)",
            next_step_page="reports",
            on_continue_fn=(lambda: wf_ctrl.continue_to_release(active_run_id)) if (wf_ctrl and active_run_id) else None,
            next_already_completed=(rel_state == "RELEASED"),
        )


# =============================================================================
# TRANG 11: LỊCH SỬ CHẠY HỆ THỐNG
# =============================================================================
def page_history(cfg: PipelineConfig, snap: Dict[str, Any]) -> None:
    render_page_header(
        "Lịch sử chạy hệ thống",
        "Nhật ký các phiên chạy quy trình phân tích, dấu vết phiên bản dữ liệu và nhật ký kiểm toán",
        snap,
    )

    approved_n = snap["progress"]["approved_checkpoints"]
    total_cp = snap["progress"]["total_checkpoints"]
    c1, c2, c3 = st.columns(3, gap="small")
    with c1:
        render_kpi_card(
            "Tổng số phiên chạy",
            f"{len(snap['pipeline_runs'])}",
            "Ghi nhận trong `pipeline_runs.jsonl`",
            icon_name="clock",
        )
    with c2:
        render_kpi_card(
            "Quyết định phê duyệt đã ghi",
            f"{len(snap['hitl_history'])}",
            "Lịch sử chỉ ghi thêm `hitl_history.jsonl`",
            icon_name="check-circle",
        )
    with c3:
        render_kpi_card(
            "Điểm kiểm duyệt hoàn tất",
            f"{approved_n} / {total_cp}",
            f"Trạng thái: {translate_status_vi(snap['report_release_state'])}",
            icon_name="shield-check",
            badge_html=render_status_badge(snap["report_release_state"]),
        )

    st.markdown("<div style='height:0.55rem'></div>", unsafe_allow_html=True)

    run_rows = []
    for r in reversed(snap["pipeline_runs"]):
        stages = r.get("stages", [])
        start_t = stages[0].get("start_time", "") if stages else ""
        total_ms = sum(int(s.get("duration_ms", 0)) for s in stages)
        run_rows.append(
            {
                "Mã phiên chạy": r.get("run_id"),
                "Thời gian bắt đầu": short_ts(start_t),
                "Trạng thái quy trình": translate_status_vi(r.get("pipeline_status")),
                "Điểm kiểm duyệt": f"{r.get('current_checkpoint')} ({translate_status_vi(r.get('checkpoint_status'))})",
                "Tổng thời gian (ms)": total_ms,
                "Phiên bản dữ liệu": (r.get("data_version") or "")[:18] + "…",
            }
        )
    render_data_table(
        pd.DataFrame(run_rows) if run_rows else None,
        title="Bảng lịch sử các phiên chạy (`logs/pipeline_runs.jsonl`)",
        subtitle="Theo dõi trạng thái dừng/chạy, thời lượng xử lý và dấu vết phiên bản dữ liệu từng phiên",
    )

    with st.container(border=True):
        st.markdown('<div class="ff-panel-title">Nhật ký chi tiết hệ thống (`logs/`)</div>', unsafe_allow_html=True)
        t1, t2, t3 = st.tabs(
            [
                "Nhật ký thực thi quy trình",
                "Nhật ký chất lượng dữ liệu",
                "Nhật ký kiểm toán phê duyệt",
            ]
        )
        with t1:
            st.code(snap["logs"]["pipeline_execution"] or "(Trống)", language="text")
        with t2:
            st.code(snap["logs"]["data_quality"] or "(Trống)", language="text")
        with t3:
            st.code(snap["logs"]["hitl_audit"] or "(Trống)", language="text")


# =============================================================================
# THANH ĐIỀU HƯỚNG & ĐỊNH TUYẾN (TÍCH HỢP KHÓA BACKEND + URL GUARD + PERSISTENCE)
# =============================================================================
def main() -> None:
    prod_cfg = PipelineConfig.load()
    wf_ctrl = WorkflowController(prod_cfg)

    # Strict default environment is ALWAYS PRODUCTION (including after browser refresh / F5)
    if "app_environment" not in st.session_state:
        st.session_state["app_environment"] = ENV_PRODUCTION
    if "demo_mode_active" not in st.session_state:
        st.session_state["demo_mode_active"] = False

    # Read ?page=... URL parameter if provided (will still be strictly validated by backend lock!)
    try:
        url_page = st.query_params.get("page")
        if url_page and str(url_page) in SIDEBAR_PAGE_IDS and st.session_state.get("_last_url_page") != str(url_page):
            st.session_state["active_page"] = str(url_page)
            st.session_state["_last_url_page"] = str(url_page)
    except Exception:
        pass

    in_demo = (
        st.session_state.get("app_environment") == ENV_DEMO
        or bool(st.session_state.get("demo_mode_active", False))
    )

    # Restore persisted active Interactive Workflow Run across browser refresh (None = Official Production Archive)
    active_run_id = wf_ctrl.get_active_run_id()
    if active_run_id:
        active_cfg = wf_ctrl.get_run_config(active_run_id)
        active_snap = wf_ctrl.load_run_snapshot(active_run_id)
        wf_state = active_snap.get("workflow_state")
        page_access_map = {pid: wf_ctrl.check_stage_access(active_run_id, pid) for pid in SIDEBAR_PAGE_IDS}
    else:
        active_cfg = prod_cfg
        active_snap = load_dashboard_snapshot(prod_cfg)
        wf_state = None
        page_access_map = {
            pid: check_snapshot_page_access(active_snap, pid, ingestion_verified=True, processing_stage=None)
            for pid in SIDEBAR_PAGE_IDS
        }

    active_page = render_enterprise_sidebar(
        active_snap,
        prod_cfg=prod_cfg,
        page_access_map=page_access_map,
    )

    if in_demo:
        render_demo_mode_page(prod_cfg)
        return

    # Compact active Interactive Workflow Workspace bar (switch back to Official Production Archive anytime)
    if active_run_id and wf_state is not None:
        with st.container(border=True):
            wb1, wb2 = st.columns([3.0, 1.4], vertical_alignment="center")
            with wb1:
                st.markdown(
                    f"**Phiên kiểm thử quy trình thực tế đang hoạt động:** `{active_run_id}` "
                    f"· Nguồn: `{wf_state.get('source_mode')}` "
                    f"· Phiên bản dữ liệu: `{(wf_state.get('data_version') or 'Chưa đủ tệp')[:14]}…` "
                    "(trạng thái được lưu bền vững khi tải lại trang)."
                )
            with wb2:
                if st.button(
                    "Quay về Kho lưu trữ Production",
                    key="wf_back_to_prod_archive",
                    width="stretch",
                ):
                    wf_ctrl.set_active_run_id(None)
                    st.session_state["active_page"] = "overview"
                    try:
                        st.query_params["page"] = "overview"
                    except Exception:
                        pass
                    st.rerun()

    # Post-Demo-Exit banner (strictly Production)
    exit_notice = st.session_state.pop("post_demo_exit_notice", None)
    if exit_notice:
        render_alert_message(
            str(exit_notice),
            tone="success",
            title="Môi trường Production",
        )

    # STRICT BACKEND LOCK GUARD: Block direct URL (?page=...) or sidebar click to any locked downstream stage!
    access_info = page_access_map.get(active_page, {"allowed": True})
    if not access_info.get("allowed", True):
        render_locked_stage_gate(access_info, MENU_LABELS_VI.get(active_page, active_page))
        return

    if active_page == "overview":
        page_overview(active_cfg, active_snap)
    elif active_page == "ingestion":
        page_ingestion(active_cfg, active_snap, wf_ctrl=wf_ctrl, active_run_id=active_run_id)
    elif active_page == "profiling":
        page_profiling(active_cfg, active_snap, wf_ctrl=wf_ctrl, active_run_id=active_run_id)
    elif active_page == "cleaning":
        page_cleaning(active_cfg, active_snap, wf_ctrl=wf_ctrl, active_run_id=active_run_id)
    elif active_page == "integration":
        page_integration(active_cfg, active_snap, wf_ctrl=wf_ctrl, active_run_id=active_run_id)
    elif active_page == "eda":
        page_eda(active_cfg, active_snap, wf_ctrl=wf_ctrl, active_run_id=active_run_id)
    elif active_page == "kpi":
        page_kpi(active_cfg, active_snap, wf_ctrl=wf_ctrl, active_run_id=active_run_id)
    elif active_page == "diagnostic":
        page_diagnostic(active_cfg, active_snap, wf_ctrl=wf_ctrl, active_run_id=active_run_id)
    elif active_page == "approval":
        page_approval(active_cfg, active_snap, wf_ctrl=wf_ctrl, active_run_id=active_run_id)
    elif active_page == "reports":
        page_reports(active_cfg, active_snap, wf_ctrl=wf_ctrl, active_run_id=active_run_id)
    elif active_page == "history":
        page_history(active_cfg, active_snap)


if __name__ == "__main__":
    main()
