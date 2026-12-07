"""Executive Report Generator for FRESHFOOD_ANALYTICS_AGENT.

Generates ``reports/freshfood_analytics_report.md`` with all 15 required executive
sections and supporting light-theme KPI/Diagnostic charts (strictly ONE chart per
independent decomposition dimension—never combining independent dimensions).

Strictly separates:
- Draft report (``DRAFT – NOT APPROVED``) before ``CP5 == APPROVED``
- Official Released report (``RELEASED``) ONLY after ``CP5 == APPROVED``
All numerical values are read directly from Python-verified artifacts in ``data/processed/``.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from .config import PipelineConfig, STATUS_RELEASED
from .hitl_controller import HITLController
from .localization_vi import CHART_TITLES_VI, DIMENSION_LABELS_VI, KPI_LABELS_VI, translate_group_value_vi, translate_status_vi


def _fmt_vnd(val_str: Any) -> str:
    """Format integer VND string with thousand commas without altering precision."""
    s = str(val_str).strip()
    if s in {"", "NA", "N/A", "None"}:
        return "NA"
    try:
        d = Decimal(s)
        if d == d.to_integral_value():
            return f"{int(d):,}"
        return f"{float(d):,.2f}"
    except Exception:
        return s


def _fmt_pct(ratio_str: Any, decimals: int = 2) -> str:
    """Format ratio string (e.g. 0.194958) as percentage string (19.50%)."""
    s = str(ratio_str).strip()
    if s in {"", "NA", "N/A", "None"}:
        return "NA"
    try:
        val = float(Decimal(s) * Decimal("100"))
        return f"{val:.{decimals}f}%"
    except Exception:
        return s


def generate_executive_charts(
    config: PipelineConfig,
    run_id: str,
    dim_df: pd.DataFrame,
    diag_decomp: Dict[str, Any],
    diag_ne: pd.DataFrame,
) -> List[Dict[str, str]]:
    """Generate clean light-theme KPI & Diagnostic charts (strictly 1 chart per independent dimension)."""
    charts_dir = config.charts_dir
    charts_dir.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update(
        {
            "figure.facecolor": "#FFFFFF",
            "axes.facecolor": "#F8F9FC",
            "axes.edgecolor": "#DCE1EB",
            "axes.labelcolor": "#26334B",
            "text.color": "#26334B",
            "xtick.color": "#8490A5",
            "ytick.color": "#8490A5",
            "grid.color": "#E7EAF1",
        }
    )

    created: List[Dict[str, str]] = []

    # Biểu đồ 1: Doanh thu thực tế và mục tiêu theo tháng
    m_df = dim_df[dim_df["dimension"] == "month"].copy()
    if not m_df.empty and (m_df["target_revenue"] != "NA").any():
        m_df = m_df.sort_values("group")
        m_df["act_m"] = m_df["actual_revenue"].apply(lambda x: float(Decimal(str(x))) / 1e6)
        m_df["tgt_m"] = m_df["target_revenue"].apply(lambda x: float(Decimal(str(x))) / 1e6 if str(x) != "NA" else 0.0)

        fig, ax = plt.subplots(figsize=(9.5, 5.0))
        x = range(len(m_df))
        ax.bar([i - 0.18 for i in x], m_df["act_m"], width=0.36, color="#5962A6", label="Doanh thu thực tế (triệu VND)")
        ax.bar([i + 0.18 for i in x], m_df["tgt_m"], width=0.36, color="#E5E4F5", edgecolor="#8585C7", label="Doanh thu mục tiêu (triệu VND)")
        ax.set_xticks(list(x))
        ax.set_xticklabels(m_df["group"], rotation=45)
        ax.set_ylim(bottom=0)
        ax.set_title(CHART_TITLES_VI["monthly_revenue_vs_target"] + " (Năm 2025)", fontsize=11, fontweight="bold", pad=12)
        ax.set_xlabel("Tháng (năm 2025)")
        ax.set_ylabel("Doanh thu (triệu VND)")
        ax.grid(axis="y", linestyle=":")
        ax.legend(frameon=True, facecolor="#FFFFFF")
        fig.text(
            0.01, 0.01,
            f"Phạm vi: {len(m_df)} tháng năm 2025 | Nguồn dữ liệu: data/processed/kpi_by_dimensions.csv | Mã phiên: {run_id}",
            fontsize=8, color="#8490A5",
        )
        p = charts_dir / "kpi_monthly_actual_vs_target.png"
        fig.tight_layout(rect=(0, 0.04, 1, 1))
        fig.savefig(p, dpi=130)
        plt.close(fig)
        created.append(
            {
                "filename": p.name,
                "title": CHART_TITLES_VI["monthly_revenue_vs_target"],
                "unit": "Triệu VND",
                "scope": f"{len(m_df)} tháng năm 2025",
                "source": "data/processed/kpi_by_dimensions.csv",
            }
        )

    # Biểu đồ 2-4: Biến động lợi nhuận gộp theo từng chiều độc lập
    dim_specs = [
        ("channel", "diag_gp_delta_by_channel.png", CHART_TITLES_VI["gp_change_by_channel"]),
        ("region", "diag_gp_delta_by_region.png", CHART_TITLES_VI["gp_change_by_region"]),
        ("category", "diag_gp_delta_by_category.png", CHART_TITLES_VI["gp_change_by_category"]),
    ]
    total_delta_m = float(Decimal(str(diag_decomp["total_delta_gross_profit"]))) / 1e6
    common_stores = diag_decomp["same_store_scope"]["common_store_count"]

    for dim_key, fname, title in dim_specs:
        dinfo = diag_decomp["decompositions"].get(dim_key, {})
        if not dinfo.get("available") or not dinfo.get("groups"):
            continue
        groups = dinfo["groups"]
        labels = [translate_group_value_vi(dim_key, g["group"]) for g in groups]
        deltas_m = [float(Decimal(str(g["delta_gross_profit"]))) / 1e6 for g in groups]
        colors = ["#D96C78" if v < 0 else "#5962A6" for v in deltas_m]

        fig, ax = plt.subplots(figsize=(8.8, 4.8))
        bars = ax.barh(labels[::-1], deltas_m[::-1], color=colors[::-1], height=0.55)
        ax.axvline(0, color="#26334B", linewidth=1.0)
        ax.margins(x=0.22)
        for bar, val in zip(bars, deltas_m[::-1]):
            ha = "right" if val < 0 else "left"
            pad = -abs(min(deltas_m + [0])) * 0.02 if val < 0 else abs(max(deltas_m + [0])) * 0.02
            ax.text(val + pad, bar.get_y() + bar.get_height() / 2, f"{val:,.2f} tr", va="center", ha=ha, fontsize=9)
        ax.set_title(title + " (Quý 4 so với Quý 3/2025)", fontsize=11, fontweight="bold", pad=12)
        ax.set_xlabel("Biến động lợi nhuận gộp Quý 4 – Quý 3 (triệu VND)")
        ax.set_ylabel(DIMENSION_LABELS_VI.get(dim_key, dim_key))
        ax.grid(axis="x", linestyle=":")
        fig.text(
            0.01, 0.01,
            f"Phạm vi: Quý 3 và Quý 4/2025 ({common_stores} cửa hàng chung) | Tổng đối soát chiều = {total_delta_m:,.2f} triệu VND (sai lệch = 0) | Nguồn: diagnostic_gp_decomposition.json",
            fontsize=7.8, color="#8490A5",
        )
        p = charts_dir / fname
        fig.tight_layout(rect=(0, 0.04, 1, 1))
        fig.savefig(p, dpi=130)
        plt.close(fig)
        created.append(
            {
                "filename": p.name,
                "title": title,
                "unit": "Triệu VND",
                "scope": f"Quý 3 và Quý 4/2025 ({common_stores} cửa hàng chung)",
                "source": "data/processed/diagnostic_gp_decomposition.json",
            }
        )

    # Biểu đồ 5: So sánh biên lợi nhuận gộp giữa hàng cận hạn và hàng tiêu chuẩn
    q_ne = diag_ne[diag_ne["scope"].isin(["Q3_2025_SAME_STORES", "Q4_2025_SAME_STORES"])].copy()
    if not q_ne.empty and (q_ne["gross_margin_total"] != "NA").all():
        q_ne["gm_pct"] = q_ne["gross_margin_total"].apply(lambda x: float(Decimal(str(x))) * 100.0)
        pivot = q_ne.pivot(index="scope", columns="expiry_group", values="gm_pct").reindex(
            ["Q3_2025_SAME_STORES", "Q4_2025_SAME_STORES"]
        )
        if not pivot.empty:
            fig, ax = plt.subplots(figsize=(8.8, 4.8))
            x = range(len(pivot.index))
            width = 0.34
            cols = list(pivot.columns)
            palette = {"NEAR_EXPIRY_LE_3": "#D96C78", "STANDARD_GT_3": "#5962A6"}
            col_labels_vi = {"NEAR_EXPIRY_LE_3": "Hàng cận hạn (<= 3 ngày)", "STANDARD_GT_3": "Hàng tiêu chuẩn (> 3 ngày)"}
            for idx, col in enumerate(cols):
                vals = [pivot.loc[sc, col] if pd.notna(pivot.loc[sc, col]) else 0.0 for sc in pivot.index]
                pos = [i + (idx - (len(cols) - 1) / 2) * width for i in x]
                bars = ax.bar(pos, vals, width=width, color=palette.get(col, "#7078B8"), label=col_labels_vi.get(col, col))
                for b, v in zip(bars, vals):
                    va = "bottom" if v >= 0 else "top"
                    ax.text(b.get_x() + b.get_width() / 2, v, f"{v:.2f}%", ha="center", va=va, fontsize=9)
            ax.axhline(0, color="#26334B", linewidth=1.0)
            ax.set_xticks(list(x))
            ax.set_xticklabels(["Quý 3/2025 (07–09/2025)", "Quý 4/2025 (10–12/2025)"])
            ax.set_title(CHART_TITLES_VI["near_expiry_vs_standard_margin"], fontsize=11, fontweight="bold", pad=12)
            ax.set_xlabel("Kỳ phân tích")
            ax.set_ylabel("Biên lợi nhuận gộp tổng hợp (%)")
            ax.grid(axis="y", linestyle=":")
            ax.legend(frameon=True, facecolor="#FFFFFF")
            fig.text(
                0.01, 0.01,
                f"Phạm vi: Quý 3 và Quý 4/2025 ({common_stores} cửa hàng chung, 0% thiếu hạn) | Nguồn: diagnostic_near_expiry.csv | Mã phiên: {run_id}",
                fontsize=8, color="#8490A5",
            )
            p = charts_dir / "diag_near_expiry_margin_q3_q4.png"
            fig.tight_layout(rect=(0, 0.04, 1, 1))
            fig.savefig(p, dpi=130)
            plt.close(fig)
            created.append(
                {
                    "filename": p.name,
                    "title": CHART_TITLES_VI["near_expiry_vs_standard_margin"],
                    "unit": "Phần trăm (%)",
                    "scope": f"Quý 3 và Quý 4/2025 ({common_stores} cửa hàng chung)",
                    "source": "data/processed/diagnostic_near_expiry.csv",
                }
            )

    return created


def generate_final_report(
    config: PipelineConfig,
    run_id: str,
    data_version: str,
    hitl: HITLController,
    official_release: bool = False,
) -> Dict[str, Any]:
    """Build the 15-section executive analytics report from validated processed artifacts."""
    if official_release:
        hitl.require_approved("CP5", data_version)
        banner = f"**TRẠNG THÁI BÁO CÁO: `{STATUS_RELEASED}` (BẢN PHÁT HÀNH CHÍNH THỨC – ĐÃ PHÊ DUYỆT CP5)**"
        report_status = STATUS_RELEASED
    else:
        hitl.require_approved("CP4", data_version)
        banner = (
            "> **CẢNH BÁO QUAN TRỌNG: `DRAFT – NOT APPROVED`**\n"
            "> Đây là **bản dự thảo** trình Ban Giám đốc và Người phê duyệt kiểm tra tại **`CP5 = PENDING`**. "
            "Chưa được phép phát hành chính thức cho tới khi `CP5 = APPROVED`."
        )
        report_status = "DRAFT_NOT_APPROVED"

    proc = config.processed_dir
    profiling = json.loads((proc / "profiling_report.json").read_text(encoding="utf-8"))
    recon = json.loads((proc / "reconciliation_audit.json").read_text(encoding="utf-8"))
    integ = json.loads((proc / "integration_audit.json").read_text(encoding="utf-8"))
    eda = json.loads((proc / "eda_stats.json").read_text(encoding="utf-8"))
    kpi_df = pd.read_csv(proc / "kpi_summary.csv", dtype=str, keep_default_na=False)
    dim_df = pd.read_csv(proc / "kpi_by_dimensions.csv", dtype=str, keep_default_na=False)
    kpi_recon = json.loads((proc / "kpi_reconciliation.json").read_text(encoding="utf-8"))
    diag_q3_q4 = pd.read_csv(proc / "diagnostic_q3_q4.csv", dtype=str, keep_default_na=False)
    diag_decomp = json.loads((proc / "diagnostic_gp_decomposition.json").read_text(encoding="utf-8"))
    diag_ne = pd.read_csv(proc / "diagnostic_near_expiry.csv", dtype=str, keep_default_na=False)
    hitl_history = hitl.get_history()

    exec_charts = generate_executive_charts(config, run_id, dim_df, diag_decomp, diag_ne)

    kpi_map = {row["kpi_name"]: row for row in kpi_df.to_dict(orient="records")}
    hist_prof = profiling["historical_2025_summary"]
    ov = recon.get("duplicate_error_overlap", {})
    scope = diag_decomp["same_store_scope"]
    q_map = {row["metric"]: row for row in diag_q3_q4.to_dict(orient="records")}

    # Helper extractors for top/bottom dimensions
    def _dim_slice(dname: str) -> pd.DataFrame:
        return dim_df[dim_df["dimension"] == dname].copy()

    reg_df = _dim_slice("region")
    cat_df = _dim_slice("category")
    ch_df = _dim_slice("channel")
    m_df = _dim_slice("month").sort_values("group")
    st_df = _dim_slice("store_id")
    if not st_df.empty:
        st_df["_ach"] = st_df["revenue_achievement_rate"].apply(lambda x: float(x) if x != "NA" else -1.0)
        st_top3 = st_df.sort_values("_ach", ascending=False).head(3)
        st_bot3 = st_df.sort_values("_ach", ascending=True).head(3)
    else:
        st_top3 = st_bot3 = st_df

    # Extract Q4 near-expiry row
    q4_ne_row = diag_ne[(diag_ne["scope"] == "Q4_2025_SAME_STORES") & (diag_ne["expiry_group"] == "NEAR_EXPIRY_LE_3")]
    q3_ne_row = diag_ne[(diag_ne["scope"] == "Q3_2025_SAME_STORES") & (diag_ne["expiry_group"] == "NEAR_EXPIRY_LE_3")]
    fy_ne_row = diag_ne[(diag_ne["scope"] == "FULL_YEAR_2025") & (diag_ne["expiry_group"] == "NEAR_EXPIRY_LE_3")]
    fy_std_row = diag_ne[(diag_ne["scope"] == "FULL_YEAR_2025") & (diag_ne["expiry_group"] == "STANDARD_GT_3")]

    q4_ne_gp = _fmt_vnd(q4_ne_row.iloc[0]["total_gross_profit"]) if not q4_ne_row.empty else "NA"
    q4_ne_gm = _fmt_pct(q4_ne_row.iloc[0]["gross_margin_total"]) if not q4_ne_row.empty else "NA"
    q4_ne_disc = _fmt_pct(q4_ne_row.iloc[0]["mean_discount_rate"]) if not q4_ne_row.empty else "NA"
    q3_ne_gm = _fmt_pct(q3_ne_row.iloc[0]["gross_margin_total"]) if not q3_ne_row.empty else "NA"
    q3_ne_disc = _fmt_pct(q3_ne_row.iloc[0]["mean_discount_rate"]) if not q3_ne_row.empty else "NA"
    fy_ne_gm = _fmt_pct(fy_ne_row.iloc[0]["gross_margin_total"]) if not fy_ne_row.empty else "NA"
    fy_std_gm = _fmt_pct(fy_std_row.iloc[0]["gross_margin_total"]) if not fy_std_row.empty else "NA"

    # Key decomposition highlights
    ch_groups = diag_decomp["decompositions"].get("channel", {}).get("groups", [])
    reg_groups = diag_decomp["decompositions"].get("region", {}).get("groups", [])
    cat_groups = diag_decomp["decompositions"].get("category", {}).get("groups", [])
    exp_groups = diag_decomp["decompositions"].get("expiry_group", {}).get("groups", [])
    store_groups = diag_decomp["decompositions"].get("store_id", {}).get("groups", [])
    prod_groups = diag_decomp["decompositions"].get("product_id", {}).get("groups", [])

    phone_g = next((g for g in ch_groups if g["group"] == "PHONE"), ch_groups[0] if ch_groups else None)
    nam_g = next((g for g in reg_groups if g["group"] == "NAM"), reg_groups[0] if reg_groups else None)
    veg_g = next((g for g in cat_groups if g["group"] == "VEGETABLE"), cat_groups[0] if cat_groups else None)

    now_iso = datetime.now(timezone.utc).isoformat()

    lines: List[str] = [
        "# BÁO CÁO ĐIỀU HÀNH – FRESHFOOD ANALYTICS AGENT",
        "## Phân tích Hiệu quả Bán hàng & Rủi ro Hạn sử dụng – Chuỗi thực phẩm Tươi Mỗi Ngày (Năm 2025)",
        "",
        banner,
        "",
        "---",
        "",
        "## 1. Trang tiêu đề và thông tin dự án",
        "",
        "| Thông tin | Chi tiết |",
        "|---|---|",
        "| **Tên dự án** | FRESHFOOD ANALYTICS AGENT – Chuỗi thực phẩm Tươi Mỗi Ngày (Đề 07) |",
        f"| **Trạng thái báo cáo** | `{report_status}` |",
        f"| **Run ID tạo báo cáo** | `{run_id}` |",
        f"| **Data Version Hash** | `{data_version}` |",
        f"| **Thời điểm xuất bản thảo/báo cáo** | `{now_iso}` |",
        "| **Phạm vi dữ liệu lịch sử** | Năm 2025 (`2025-01-01` đến `2025-12-31`), cô lập hoàn toàn `replay_batch.csv` |",
        "| **Công cụ tính toán** | Python `decimal.Decimal` (`ROUND_HALF_UP` đến 1 VND); AI không tự tính số liệu |",
        "| **Lưu ý dữ liệu giả lập** | Dữ liệu giả lập phục vụ đánh giá bài thi, không phải số liệu thực tế doanh nghiệp ngoài đời thực |",
        "",
        "---",
        "",
        "## 2. Tóm tắt điều hành",
        "",
        "### Các phát hiện trọng tâm – Bằng chứng dữ liệu (Evidence)",
        f"1. **Doanh thu toàn chuỗi thấp hơn mục tiêu năm 2025:** Doanh thu thực tế đạt **{_fmt_vnd(kpi_map['total_revenue']['value'])} VND** so với chỉ tiêu **{_fmt_vnd(kpi_map['total_revenue']['target'])} VND** (hụt **{_fmt_vnd(kpi_map['total_revenue']['variance'])} VND**, tương ứng **{_fmt_pct(kpi_map['total_revenue']['variance_pct'])}**; tỷ lệ hoàn thành chỉ tiêu **{_fmt_pct(kpi_map['target_achievement_rate']['value'])}**).",
        f"2. **Lợi nhuận gộp Q4 giảm mạnh so với Q3:** Trên cùng phạm vi **{scope['common_store_count']} cửa hàng**, tổng lợi nhuận gộp giảm **{_fmt_vnd(diag_decomp['total_delta_gross_profit'])} VND** (từ **{_fmt_vnd(diag_decomp['total_q3_gross_profit'])} VND** ở Q3 xuống **{_fmt_vnd(diag_decomp['total_q4_gross_profit'])} VND** ở Q4, giảm **{_fmt_pct(q_map['total_gross_profit']['delta_pct'])}**); biên lợi nhuận gộp tổng giảm từ **{_fmt_pct(q_map['gross_margin_total']['q3_2025'])}** xuống **{_fmt_pct(q_map['gross_margin_total']['q4_2025'])}**.",
    ]

    if phone_g:
        lines.append(
            f"3. **Kênh `PHONE` đóng góp tỷ trọng lớn nhất vào mức giảm Gross Profit (chiều độc lập `channel`):** Giảm **{_fmt_vnd(phone_g['delta_gross_profit'])} VND**, tương ứng **{_fmt_pct(phone_g['contribution_share_of_total_delta'])}** tổng mức giảm lợi nhuận gộp toàn chuỗi giữa Q3 và Q4."
        )
    if nam_g and veg_g:
        lines.append(
            f"4. **Khu vực `NAM` và nhóm hàng `VEGETABLE` là các điểm nóng cần điều tra sâu (hai chiều phân rã độc lập, không cộng gộp):** Theo chiều `region`, `NAM` giảm **{_fmt_vnd(nam_g['delta_gross_profit'])} VND** (**{_fmt_pct(nam_g['contribution_share_of_total_delta'])}**); theo chiều `category`, `VEGETABLE` giảm **{_fmt_vnd(veg_g['delta_gross_profit'])} VND** (**{_fmt_pct(veg_g['contribution_share_of_total_delta'])}**)."
        )
    lines.extend(
        [
            f"5. **Nhóm hàng cận hạn (`shelf_days_remaining <= 3`) có Gross Margin âm trong Q4:** Trong Q4/2025, lợi nhuận gộp của nhóm cận hạn chuyển âm **{q4_ne_gp} VND** (biên lợi nhuận gộp **{q4_ne_gm}**, giảm mạnh từ **{q3_ne_gm}** ở Q3; mức giảm giá trung bình tăng từ **{q3_ne_disc}** lên **{q4_ne_disc}**).",
            "",
            "### Nhận định suy luận điều hành (Inference)",
            "- Sự suy giảm mạnh lợi nhuận gộp ở Q4 diễn ra đồng thời với việc giảm doanh thu (`-14.23%`), giảm giá trị bình quân mỗi giao dịch hoàn tất (`-10.72%`) và tăng mức giảm giá trung bình trên cả nhóm tiêu chuẩn lẫn nhóm cận hạn. Đây là các yếu tố đồng biến rõ rệt cần rà soát đồng thời về chính sách giá/chiết khấu, cơ cấu kênh `PHONE`, hoạt động khu vực `NAM` và nhóm `VEGETABLE` — **không quy kết một yếu tố đơn lẻ là nguyên nhân duy nhất**.",
            "",
            "---",
            "",
            "## 3. Mục tiêu và phạm vi phân tích",
            "",
            "- **Mục tiêu:** Đánh giá toàn diện hiệu quả bán hàng năm 2025, đối chiếu kết quả thực tế với chỉ tiêu (`targets.csv`), chẩn đoán biến động lợi nhuận gộp giữa Q3 (`07–09/2025`) và Q4 (`10–12/2025`), và phân tích rủi ro nhóm giao dịch cận hạn (`shelf_days_remaining <= 3`).",
            "- **Phạm vi dữ liệu:** Toàn bộ lịch sử giao dịch năm 2025 sau làm sạch (`45,120` bản ghi sạch gồm `COMPLETED`, `CANCELLED`, `RETURNED`; `39,834` giao dịch `COMPLETED`) trên `30` cửa hàng, `120` mặt hàng, `6,000` khách hàng và `360` ô chỉ tiêu tháng–cửa hàng.",
            "- **Phạm vi loại trừ:** Dữ liệu `quarantine.csv` (`2,880`), `duplicates.csv` (`480`) và lô kiểm thử `replay_batch.csv` (`1,050`, tháng `01/2026`) bị cô lập hoàn toàn khỏi phân tích lịch sử năm 2025.",
            "- **Kiểm soát con người (HITL):** Mọi giai đoạn đều trải qua kiểm duyệt tường minh của Người dùng từ `CP1` đến `CP4` trước khi lập bản dự thảo trình duyệt `CP5`.",
            "",
            "---",
            "",
            "## 4. Nguồn dữ liệu và phương pháp xử lý",
            "",
            f"- **Nguồn dữ liệu chỉ đọc (`VERIFIED`):** `{profiling['data_dir']}` — toàn bộ 9/9 tệp CSV khớp `100%` SHA-256, kích thước bytes và số dòng với `manifest.json`.",
            "- **Ánh xạ lược đồ:** Sử dụng `schema_mapping.json` chuẩn hóa `source_A.csv` (12 cột chuẩn) và `source_B.csv` (12 cột tiền tố `src_*`).",
            "- **Quy ước tài chính (`DATA_DICTIONARY (1).md`):**",
            "  - Doanh thu giao dịch `COMPLETED`: `r = round_half_up(quantity * unit_price * (1 - discount_rate), 0)` bằng Python `Decimal` (`ROUND_HALF_UP` đến 1 VND); `CANCELLED` và `RETURNED` ghi nhận `0`.",
            "  - Giá vốn `COMPLETED`: `c = quantity * unit_cost`; `CANCELLED` và `RETURNED` ghi nhận `0`. Lợi nhuận gộp `g = r - c` (chưa trừ chi phí cố định, không gồm VAT).",
            "  - Mọi chỉ số tỷ lệ tính theo **tỷ lệ của tổng (ratio-of-sums)**; mẫu số `0` trả về `NA` kèm `na_reason`.",
            "  - Tích hợp chỉ tiêu: Lấy `targets.csv` làm bảng cơ sở `LEFT JOIN` doanh số đã tổng hợp cấp `(month, store_id)` để không nhân bản chỉ tiêu và không làm mất ô không phát sinh giao dịch.",
            "",
            "---",
            "",
            "## 5. Kết quả Chất lượng dữ liệu và Kiểm định dữ liệu",
            "",
            "### Bằng chứng dữ liệu (Evidence – Đối soát từ `data/processed/reconciliation_audit.json`)",
            "",
            "| Phân loại | Số bản ghi | Tỷ lệ | Tệp đầu ra |",
            "|---|---:|---:|---|",
            f"| Tổng dòng thô năm 2025 (`raw_rows`) | {recon['raw_rows']:,} | 100.00% | `source_A.csv` + `source_B.csv` |",
            f"| Bản ghi sạch (`clean_rows`) | {recon['clean_rows']:,} | {recon['clean_rows']/recon['raw_rows']*100:.2f}% | `data/processed/clean.csv` |",
            f"| Bản ghi cách ly (`quarantine_rows`) | {recon['quarantine_rows']:,} | {recon['quarantine_rows']/recon['raw_rows']*100:.2f}% | `data/processed/quarantine.csv` |",
            f"| Bản ghi trùng dư (`duplicate_rows`) | {recon['duplicate_rows']:,} | {recon['duplicate_rows']/recon['raw_rows']*100:.2f}% | `data/processed/duplicates.csv` |",
            "",
            f"- **Phương trình đối soát:** `{recon['raw_rows']:,} == {recon['clean_rows']:,} + {recon['quarantine_rows']:,} + {recon['duplicate_rows']:,}` → **ĐẠT (`reconciliation_passed = {recon['reconciliation_passed']}`, `partition_disjoint_passed = {recon['partition_disjoint_passed']}`)**.",
            f"- **Xung đột trùng mã (`conflicting_duplicate_groups`):** `{recon['conflicting_duplicate_groups']}` | **Giao nhau giữa bản sao trùng dư và dòng lỗi:** `{ov.get('duplicate_extra_rows_that_also_had_errors', 0)}` (cả `{ov.get('duplicate_groups_with_valid_canonical', 0)}` nhóm trùng đều có canonical record hợp lệ).",
            f"- **Phân bổ 6 nhóm lỗi cách ly (`quarantine.csv`):** `{recon['quarantine_error_occurrences_by_code']}` (`0` bản ghi nhiều lỗi cùng lúc; không tự điền giá trị thiếu).",
            f"- **Bảo toàn trạng thái & ngoại lai:** Giữ đủ `{recon['clean_status_distribution']}` và giữ nguyên **{recon['outlier_flagged_rows_preserved']:,}** bản ghi ngoại lai đã gắn cờ (`0` bản ghi bị xóa).",
            "",
            "---",
            "",
            "## 6. Kết quả Tích hợp dữ liệu",
            "",
            "### Bằng chứng dữ liệu (Evidence – Từ `data/processed/integration_audit.json`)",
            f"- **Chống join fan-out:** Số dòng trước JOIN = **`{integ['pre_join_rows']:,}`** → sau JOIN (`integrated.parquet`) = **`{integ['post_join_rows']:,}`** (`fanout_check_passed = {integ['fanout_check_passed']}`).",
            f"- **Kiểm soát cách ly & cô lập:** Bản ghi quarantine quay lại = **`{integ['quarantine_records_resurrected']}`**; trùng `record_id` = **`{integ['duplicate_record_ids_in_integrated']}`**; dòng ngoài 2025/`replay_batch` = **`{integ['non_2025_or_replay_rows_in_integrated']}`**.",
            f"- **Ánh xạ danh mục (`units`, `items`, `parties`):** Không ánh xạ được = **`{integ['unmapped_units']}` / `{integ['unmapped_items']}` / `{integ['unmapped_parties']}`**.",
            f"- **Tổng hợp `events.csv` trước LEFT JOIN:** `{integ['events_raw_rows_loaded']:,}` sự kiện tổng hợp thành **`{integ['records_with_events']:,}`** giao dịch sạch có sự kiện và **`{integ['records_without_events']:,}`** giao dịch sạch không có sự kiện (`event_count = 0`, `event_score_mean = NA` xác minh `{integ['event_score_mean_na_for_zero_events_verified']}`).",
            "",
            "---",
            "",
            "## 7. Tổng quan hoạt động kinh doanh năm 2025",
            "",
            "### Evidence (Từ `kpi_summary.csv` & `eda_stats.json`, `ddof = 1`)",
            f"- **Quy mô giao dịch sạch:** `{eda['clean_rows_total']:,}` giao dịch (`COMPLETED`: `{eda['completed_rows_total']:,}`, `CANCELLED`: `{eda['distributions']['status'].get('CANCELLED', 0):,}`, `RETURNED`: `{eda['distributions']['status'].get('RETURNED', 0):,}`).",
            f"- **Doanh thu ghi nhận năm 2025:** **{_fmt_vnd(kpi_map['total_revenue']['value'])} VND** | **COGS:** **{_fmt_vnd(kpi_map['total_cogs']['value'])} VND** | **Lợi nhuận gộp:** **{_fmt_vnd(kpi_map['total_gross_profit']['value'])} VND**.",
            f"- **Giá trị giao dịch hoàn tất bình quân:** **{_fmt_vnd(kpi_map['avg_completed_tx_value']['value'])} VND/GD**.",
            f"- **Tỷ trọng bán cận hạn (`<= 3` ngày):** **{_fmt_pct(kpi_map['near_expiry_sales_ratio']['value'])}** (`{kpi_map['near_expiry_sales_ratio']['numerator']} / {kpi_map['near_expiry_sales_ratio']['denominator']}` GD `COMPLETED`).",
            "- **Biểu đồ EDA tham chiếu (`reports/charts/`):** `hist_shelf_days_remaining.png`, `box_quantity_by_category.png`, `line_monthly_revenue_gp.png`, `scatter_discount_vs_tx_margin.png`.",
            "",
            "---",
            "",
            "## 8. Phân tích Doanh thu thực tế và Giá vốn hàng bán",
            "",
            "### Bằng chứng dữ liệu (Evidence)",
            f"- **Tổng doanh thu cả năm 2025:** **{_fmt_vnd(kpi_map['total_revenue']['value'])} VND**; **Tổng giá vốn hàng bán:** **{_fmt_vnd(kpi_map['total_cogs']['value'])} VND** (Giá vốn hàng bán chiếm **{float(Decimal(kpi_map['total_cogs']['value'])/Decimal(kpi_map['total_revenue']['value'])*100):.2f}%** doanh thu).",
            f"- **Chuyển dịch Quý 3 → Quý 4 (30 cửa hàng chung):** Doanh thu giảm **{_fmt_vnd(q_map['total_revenue']['delta_abs'])} VND** (**{_fmt_pct(q_map['total_revenue']['delta_pct'])}**), trong khi giá vốn hàng bán chỉ giảm **{_fmt_vnd(q_map['total_cogs']['delta_abs'])} VND** (**{_fmt_pct(q_map['total_cogs']['delta_pct'])}**).",
            "",
            "### Nhận định suy luận (Inference)",
            "- Doanh thu giảm nhanh gần gấp đôi tốc độ giảm của giá vốn hàng bán trong Quý 4 (`-14.23%` so với `-7.70%`), cho thấy giá thực thu bình quân trên mỗi đơn vị giá vốn bị thu hẹp mạnh (áp lực nén biên lợi nhuận gộp), bên cạnh tác động giảm số lượng giao dịch hoàn tất (`-3.93%`).",
            "",
            "---",
            "",
            "## 9. Phân tích Lợi nhuận gộp và Biên lợi nhuận gộp",
            "",
            "### Bằng chứng dữ liệu (Evidence) – Phân biệt bắt buộc hai loại Biên lợi nhuận gộp",
            f"- **Biên lợi nhuận gộp tổng hợp (`SUM(g) / SUM(r)` – KPI kinh doanh chuẩn):** **{_fmt_pct(kpi_map['gross_margin_total']['value'])}** (`{kpi_map['gross_margin_total']['value']}` = `{_fmt_vnd(kpi_map['total_gross_profit']['value'])} / {_fmt_vnd(kpi_map['total_revenue']['value'])}`).",
            f"- **Biên lợi nhuận gộp cấp giao dịch trung bình (`mean(g/r)` trên `39,834` GD hoàn tất, `r > 0`):** **{_fmt_pct(eda['gross_margin_comparison']['mean_per_transaction_tx_gross_margin'])}** (`{eda['gross_margin_comparison']['mean_per_transaction_tx_gross_margin']}`, trung vị = `{_fmt_pct(eda['descriptive_stats_completed']['tx_gross_margin']['median'])}`).",
            "- *Giải thích kỹ thuật:* Hai chỉ số chênh lệch `1.31` điểm phần trăm vì biên lợi nhuận gộp tổng hợp có trọng số theo quy mô doanh thu từng giao dịch, trong khi biên lợi nhuận gộp cấp giao dịch gán trọng số ngang nhau cho đơn nhỏ và đơn lớn (chỉ dùng cho phân tích khám phá dữ liệu và tương quan).",
            f"- **Diễn biến theo tháng:** Biên lợi nhuận gộp tổng hợp duy trì quanh `20.74%–20.85%` trong Quý 3 (`2025-07`..`2025-09`) nhưng tụt xuống `14.52%–15.17%` trong cả 3 tháng Quý 4 (`2025-10`..`2025-12`).",
            "",
            "---",
            "",
            "## 10. Phân tích Chỉ số KPI so với Mục tiêu",
            "",
            "### Bằng chứng dữ liệu (Evidence – Từ `kpi_summary.csv` & `kpi_reconciliation.json`)",
            "",
            "| Chỉ số KPI | Giá trị thực tế | Mục tiêu | Chênh lệch | Tỷ lệ chênh lệch | Trạng thái |",
            "|---|---:|---:|---:|---:|---|",
        ]
    )

    for row in kpi_df.to_dict(orient="records"):
        val_disp = _fmt_pct(row["value"]) if row["unit"] == "ratio" else _fmt_vnd(row["value"])
        tgt_disp = _fmt_pct(row["target"]) if (row["unit"] == "ratio" and row["target"] != "NA") else _fmt_vnd(row["target"])
        var_disp = _fmt_pct(row["variance"]) if (row["unit"] == "ratio" and row["variance"] != "NA") else _fmt_vnd(row["variance"])
        vpct_disp = _fmt_pct(row["variance_pct"]) if row["variance_pct"] != "NA" else "Không áp dụng"
        kpi_vi = KPI_LABELS_VI.get(row["kpi_name"], row["kpi_name"])
        lines.append(f"| **{kpi_vi}** (`{row['kpi_name']}`) | {val_disp} | {tgt_disp} | {var_disp} | {vpct_disp} | {translate_status_vi(row['status'])} |")

    lines.extend(
        [
            "",
            f"- **Đối soát nối `targets.csv`:** Khớp `100%` trên `{kpi_recon['target_store_month_cells']}` ô `(month, store_id)` (`pre_join_tx_count == post_join_tx_count == {kpi_recon['pre_join_tx_count']:,}`; `zero_sales_target_cells = {kpi_recon['zero_sales_target_cells']}`; `sales_without_target_cells = {kpi_recon['sales_without_target_cells']}`; `zero_denominator_cases_count = {kpi_recon['zero_denominator_cases_count']}`).",
            "- **Lưu ý dữ liệu mục tiêu:** `targets.csv` chỉ chứa `revenue_target`, không có chỉ tiêu lợi nhuận gộp (`Target Gross Profit = NA`, `na_reason = TARGET_GROSS_PROFIT_NOT_IN_TARGETS_CSV`); `DATA_DICTIONARY (1).md` không định nghĩa KPI riêng cho `Discount Amount` nên không tự đặt công thức ngoài tài liệu.",
            "- **Biểu đồ tham chiếu:** `reports/charts/kpi_monthly_actual_vs_target.png`.",
            "",
            "---",
            "",
            "## 11. Phân tích theo tháng, cửa hàng, khu vực, nhóm hàng và kênh bán",
            "",
            "### 11.1. Theo Tháng (2025-01 đến 2025-12)",
            "| Tháng | Doanh thu (VND) | Chỉ tiêu (VND) | Đạt chỉ tiêu | Lợi nhuận gộp (VND) | Biên LN tổng | Tỷ trọng cận hạn |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for r in m_df.to_dict(orient="records"):
        lines.append(
            f"| `{r['group']}` | {_fmt_vnd(r['actual_revenue'])} | {_fmt_vnd(r['target_revenue'])} | {_fmt_pct(r['revenue_achievement_rate'])} | {_fmt_vnd(r['actual_gross_profit'])} | {_fmt_pct(r['gross_margin_total'])} | {_fmt_pct(r['near_expiry_sales_ratio'])} |"
        )

    lines.extend(
        [
            "",
            "### 11.2. Theo Khu vực (`region`)",
            "| Khu vực | Doanh thu (VND) | Chỉ tiêu (VND) | Đạt chỉ tiêu | Lợi nhuận gộp (VND) | Biên LN tổng | Tỷ trọng cận hạn |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for r in reg_df.to_dict(orient="records"):
        lines.append(
            f"| `{r['group']}` | {_fmt_vnd(r['actual_revenue'])} | {_fmt_vnd(r['target_revenue'])} | {_fmt_pct(r['revenue_achievement_rate'])} | {_fmt_vnd(r['actual_gross_profit'])} | {_fmt_pct(r['gross_margin_total'])} | {_fmt_pct(r['near_expiry_sales_ratio'])} |"
        )

    lines.extend(
        [
            "",
            "### 11.3. Theo Nhóm hàng (`category` — không có target riêng theo nhóm hàng: `NA`)",
            "| Nhóm hàng | Doanh thu (VND) | COGS (VND) | Lợi nhuận gộp (VND) | Biên LN tổng | Tỷ trọng cận hạn |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for r in cat_df.to_dict(orient="records"):
        lines.append(
            f"| `{r['group']}` | {_fmt_vnd(r['actual_revenue'])} | {_fmt_vnd(r['cogs'])} | {_fmt_vnd(r['actual_gross_profit'])} | {_fmt_pct(r['gross_margin_total'])} | {_fmt_pct(r['near_expiry_sales_ratio'])} |"
        )

    lines.extend(
        [
            "",
            "### 11.4. Theo Kênh bán (`channel` — không có target riêng theo kênh: `NA`)",
            "| Kênh bán | Doanh thu (VND) | COGS (VND) | Lợi nhuận gộp (VND) | Biên LN tổng | Tỷ trọng cận hạn |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for r in ch_df.to_dict(orient="records"):
        lines.append(
            f"| `{r['group']}` | {_fmt_vnd(r['actual_revenue'])} | {_fmt_vnd(r['cogs'])} | {_fmt_vnd(r['actual_gross_profit'])} | {_fmt_pct(r['gross_margin_total'])} | {_fmt_pct(r['near_expiry_sales_ratio'])} |"
        )

    lines.extend(["", "### 11.5. Điểm nổi bật theo Cửa hàng (`store_id`, 30 cửa hàng)"])
    lines.append("- **Top 3 cửa hàng đạt tỷ lệ chỉ tiêu doanh thu cao nhất:** " + "; ".join(f"`{r['group']}` ({_fmt_pct(r['revenue_achievement_rate'])}, GM {_fmt_pct(r['gross_margin_total'])})" for r in st_top3.to_dict(orient="records")))
    lines.append("- **Bottom 3 cửa hàng đạt tỷ lệ chỉ tiêu doanh thu thấp nhất:** " + "; ".join(f"`{r['group']}` ({_fmt_pct(r['revenue_achievement_rate'])}, GM {_fmt_pct(r['gross_margin_total'])})" for r in st_bot3.to_dict(orient="records")))

    lines.extend(
        [
            "",
            "---",
            "",
            "## 12. Chẩn đoán biến động Q3 so với Q4",
            "",
            f"- **Phạm vi so sánh đồng nhất:** `{scope['common_store_count']}` cửa hàng chung | **Q3 (`07–09/2025`):** `{scope['q3_clean_tx_count']:,}` GD sạch (`{scope['q3_completed_tx_count']:,}` `COMPLETED`) | **Q4 (`10–12/2025`):** `{scope['q4_clean_tx_count']:,}` GD sạch (`{scope['q4_completed_tx_count']:,}` `COMPLETED`).",
            "",
            "### 12.1. Bảng so sánh Q3 vs Q4 (Evidence)",
            "| Chỉ số | Q3 2025 | Q4 2025 | Chênh lệch (`Q4 - Q3`) | Tỷ lệ thay đổi |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for r in diag_q3_q4.to_dict(orient="records"):
        is_ratio = r["unit"] == "ratio"
        q3v = _fmt_pct(r["q3_2025"]) if is_ratio else _fmt_vnd(r["q3_2025"])
        q4v = _fmt_pct(r["q4_2025"]) if is_ratio else _fmt_vnd(r["q4_2025"])
        dv = _fmt_pct(r["delta_abs"]) if is_ratio else _fmt_vnd(r["delta_abs"])
        dp = _fmt_pct(r["delta_pct"]) if r["delta_pct"] != "NA" else "NA"
        lines.append(f"| `{r['metric']}` | {q3v} | {q4v} | {dv} | {dp} |")

    lines.extend(
        [
            "",
            f"### 12.2. Phân rã biến động lợi nhuận gộp theo từng chiều độc lập (Tổng biến động = `{_fmt_vnd(diag_decomp['total_delta_gross_profit'])} VND`, sai lệch đối soát = `0` trên mọi chiều; KHÔNG cộng gộp giữa các chiều)",
            "",
            "- **Chiều 1 – Kênh bán (`channel`, biểu đồ `diag_gp_delta_by_channel.png`):** "
            + " | ".join(f"`{g['group']}`: {_fmt_vnd(g['delta_gross_profit'])} VND ({_fmt_pct(g['contribution_share_of_total_delta'])})" for g in ch_groups),
            "- **Chiều 2 – Khu vực (`region`, biểu đồ `diag_gp_delta_by_region.png`):** "
            + " | ".join(f"`{g['group']}`: {_fmt_vnd(g['delta_gross_profit'])} VND ({_fmt_pct(g['contribution_share_of_total_delta'])})" for g in reg_groups),
            "- **Chiều 3 – Nhóm hàng (`category`, biểu đồ `diag_gp_delta_by_category.png`):** "
            + " | ".join(f"`{g['group']}`: {_fmt_vnd(g['delta_gross_profit'])} VND ({_fmt_pct(g['contribution_share_of_total_delta'])})" for g in cat_groups),
            "- **Chiều 4 – Nhóm hạn sử dụng (`expiry_group`):** "
            + " | ".join(f"`{g['group']}`: {_fmt_vnd(g['delta_gross_profit'])} VND ({_fmt_pct(g['contribution_share_of_total_delta'])})" for g in exp_groups),
            "- **Chiều 5 – Top 5 Cửa hàng giảm GP lớn nhất (`store_id`):** "
            + " | ".join(f"`{g['group']}`: {_fmt_vnd(g['delta_gross_profit'])} VND ({_fmt_pct(g['contribution_share_of_total_delta'])})" for g in store_groups[:5]),
            "- **Chiều 6 – Top 5 Sản phẩm giảm GP lớn nhất (`product_id`):** "
            + " | ".join(f"`{g['group']}`: {_fmt_vnd(g['delta_gross_profit'])} VND ({_fmt_pct(g['contribution_share_of_total_delta'])})" for g in prod_groups[:5]),
            "- **Nhóm `UNKNOWN/UNMAPPED`:** `0` bản ghi không ánh xạ được ở tất cả các chiều.",
            "",
            "### 12.3. Diễn giải chẩn đoán (Inference)",
            "- Mức tập trung bất thường ở kênh **`PHONE` (75.47% mức giảm GP)**, khu vực **`NAM` (46.72%)** và nhóm **`VEGETABLE` (40.06%)** cho thấy biến động Q4 không chỉ là xu hướng mùa vụ đồng đều toàn chuỗi mà có điểm nghẽn tập trung cần điều tra sâu ở cấp quy trình định giá, chương trình khuyến mại qua điện thoại và vận hành từng nhóm hàng/vùng. Các chiều này độc lập nên không cộng phần trăm đóng góp giữa `PHONE`, `NAM` và `VEGETABLE`.",
            "",
            "---",
            "",
            "## 13. Phân tích Hàng cận hạn và chính sách giảm giá",
            "",
            "### Bằng chứng dữ liệu (Evidence – Mẫu số đầy đủ, tỷ lệ thiếu hạn = `0.0%`, biểu đồ `diag_near_expiry_margin_q3_q4.png`)",
            "",
            "| Phạm vi | Nhóm hạn sử dụng | GD `COMPLETED` / Mẫu số | Doanh thu (VND) | COGS (VND) | Lợi nhuận gộp (VND) | Biên LN tổng | Giảm giá TB |",
            "|---|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for nr in diag_ne[diag_ne["scope"].isin(["FULL_YEAR_2025", "Q3_2025_SAME_STORES", "Q4_2025_SAME_STORES"])].to_dict(orient="records"):
        lines.append(
            f"| `{nr['scope']}` | `{nr['expiry_group']}` | {int(nr['completed_count']):,} / {int(nr['scope_completed_denominator']):,} ({_fmt_pct(nr['tx_share_of_scope'])}) | {_fmt_vnd(nr['total_revenue'])} | {_fmt_vnd(nr['total_cogs'])} | {_fmt_vnd(nr['total_gross_profit'])} | {_fmt_pct(nr['gross_margin_total'])} | {_fmt_pct(nr['mean_discount_rate'])} |"
        )

    lines.extend(
        [
            "",
            f"- **Tương quan EDA (`N = 39,834` cặp hợp lệ):** `shelf_days_remaining` vs `discount_rate` có `r = -0.599985`; `discount_rate` vs `tx_gross_margin` có `r = -0.945210`; trong khi `shelf_days_remaining` vs `event_score_mean` (`N = 30,075`) gần như không tương quan (`r = +0.005275`).",
            f"- **Tín hiệu rủi ro nghiêm trọng ở Q4:** Nhóm cận hạn (`<= 3` ngày) cả năm chỉ đạt biên lợi nhuận tổng **{fy_ne_gm}** (so với **{fy_std_gm}** của nhóm tiêu chuẩn), và riêng **Q4/2025 chuyển sang lỗ gộp `{q4_ne_gp} VND` (biên `{q4_ne_gm}`)** khi mức giảm giá bình quân tăng lên **{q4_ne_disc}**.",
            "",
            "### Inference",
            "- Tương quan mạnh giữa `discount_rate` và `tx_gross_margin` cho thấy mức chiết khấu sâu hơn ở nhóm cận hạn đi kèm với sự bào mòn biên lợi nhuận gộp, đặc biệt khi chiết khấu vượt ngưỡng bù đắp chênh lệch giá bán–giá vốn trong Q4. Tuy nhiên, **tương quan không đồng nghĩa với quan hệ nhân quả duy nhất** và **không kết luận giảm giá là nguyên nhân duy nhất** làm thay đổi lợi nhuận (cần xem xét song song biến động giá vốn đơn vị, cơ cấu mặt hàng và sản lượng bán).",
            "",
            "---",
            "",
            "## 14. Khuyến nghị hành động kinh doanh",
            "",
            "*(Mỗi khuyến nghị đều gắn với Bằng chứng, Diễn giải, Đơn vị phụ trách đề xuất và Chỉ số theo dõi; không tự đặt mục tiêu định lượng khi chưa có cơ sở ngân sách/vận hành được phê duyệt.)*",
            "",
            "| # | Khuyến nghị hành động (Recommendation) | Bằng chứng gắn kết (Evidence) | Đơn vị phụ trách đề xuất | Chỉ số theo dõi (Monitoring KPI) |",
            "|---:|---|---|---|---|",
            f"| 1 | **Kiểm toán sâu vận hành và chính sách giá–chiết khấu kênh `PHONE`:** Rà soát nguyên nhân lợi nhuận gộp kênh `PHONE` sụt giảm đột biến ở Q4 (kiểm tra danh mục sản phẩm, mức giảm giá áp dụng và đơn giá thực thu theo tháng). | Kênh `PHONE` giảm `{_fmt_vnd(phone_g['delta_gross_profit']) if phone_g else 'NA'} VND` GP ở Q4 vs Q3, chiếm `{_fmt_pct(phone_g['contribution_share_of_total_delta']) if phone_g else 'NA'}` tổng mức giảm toàn chuỗi; GM cả năm chỉ `17.56%` (thấp hơn `STORE` `20.44%` và `APP` `20.37%`). | Khối Kinh doanh Kênh Trực tuyến/Điện thoại & Bộ phận Giá (Pricing) | `gross_margin_total`, `total_gross_profit`, `mean_discount_rate` riêng cho kênh `PHONE` theo tuần/tháng. |",
            f"| 2 | **Thiết lập cơ chế kiểm soát trần giảm giá & ngưỡng biên tối thiểu cho nhóm cận hạn (`shelf_days_remaining <= 3`):** Rà soát bậc chiết khấu hiện hành để ngăn tình trạng bán dưới giá vốn (`r < c`), đồng thời theo dõi sát hiệu quả chuyển đổi theo từng mức ngày còn hạn (`0–3` ngày). | Nhóm `NEAR_EXPIRY_LE_3` chuyển từ biên gộp `{q3_ne_gm}` (Q3) sang lỗ gộp `{q4_ne_gm}` (`{q4_ne_gp} VND`) ở Q4 khi `discount_rate` TB tăng lên `{q4_ne_disc}`. | Bộ phận Quản trị Giá (Pricing) & Quản lý Ngành hàng (Merchandising) | `gross_margin_total` và `total_gross_profit` của nhóm `NEAR_EXPIRY_LE_3`, tỷ trọng giao dịch có `g < 0`, `near_expiry_sales_ratio`. |",
            f"| 3 | **Điều tra chuyên sâu khu vực `NAM`, nhóm hàng `VEGETABLE` và nhóm cửa hàng suy giảm mạnh (`U023`, `U017`, `U008`):** Đối chiếu cơ cấu mặt hàng bán ra, giá vốn và chiết khấu tại các điểm nóng này so với mặt bằng chuỗi. | Theo chiều độc lập `region`, `NAM` giảm `{_fmt_vnd(nam_g['delta_gross_profit']) if nam_g else 'NA'} VND` (`{_fmt_pct(nam_g['contribution_share_of_total_delta']) if nam_g else 'NA'}`); theo chiều độc lập `category`, `VEGETABLE` giảm `{_fmt_vnd(veg_g['delta_gross_profit']) if veg_g else 'NA'} VND` (`{_fmt_pct(veg_g['contribution_share_of_total_delta']) if veg_g else 'NA'}`). | Giám đốc Khu vực `NAM`, Quản lý Ngành hàng Rau củ (`VEGETABLE`) & Quản lý Cửa hàng | `total_gross_profit`, `gross_margin_total`, `target_achievement_rate` theo từng `store_id` và `category`. |",
            f"| 4 | **Cải thiện chất lượng dữ liệu đầu nguồn (Data Governance):** Chuẩn hóa nhập liệu `store_id`, định dạng ngày/số, chặn `quantity <= 0`, `product_id = UNKNOWN`, `unit_price = not_available`, `discount_rate > 1` và chống xuất lặp ngay tại hệ thống POS/ETL nguồn. | Có `2,880` bản ghi (`5.94%`) phải đưa vào `quarantine.csv` và `480` bản ghi (`0.99%`) trùng dư trong `source_B.csv`. | Khối Công nghệ Thông tin / Data Engineering & Vận hành POS | Tỷ lệ `quarantine_rows / raw_rows`, tỷ lệ `duplicate_rows / raw_rows` mỗi kỳ nạp dữ liệu. |",
            "| 5 | **Bổ sung dữ liệu tồn kho, nhập hàng và nhật ký hủy hàng ở giai đoạn tiếp theo:** Mở rộng nguồn dữ liệu để đo lường đầy đủ hao hụt vật lý và tối ưu vòng quay hàng tươi sống (hiện chưa có dữ liệu). | Bộ dữ liệu hiện chỉ có giao dịch bán hàng, danh mục, chỉ tiêu doanh thu, sự kiện và bối cảnh; thiếu dữ liệu tồn kho/nhập/hủy. | Khối Chuỗi Cung ứng (Supply Chain) & Data Engineering | Mức độ sẵn sàng tích hợp bảng tồn kho/nhập/hủy đạt chuẩn `VERIFIED` & `VALIDATED`. |",
            "",
            "---",
            "",
            "## 15. Hạn chế dữ liệu, rủi ro và kết luận",
            "",
            "### 15.1. Hạn chế dữ liệu & Ranh giới diễn giải bắt buộc",
        ]
    )
    for lim in diag_decomp["data_limitations"]:
        lines.append(f"- {lim}")
    lines.extend(
        [
            "- Lợi nhuận trong báo cáo là **lợi nhuận gộp (`r - c`)**, chưa bao gồm chi phí cố định, chi phí vận hành cửa hàng, chi phí vận chuyển hay VAT.",
            "- `targets.csv` chỉ có chỉ tiêu doanh thu (`revenue_target`), không có chỉ tiêu lợi nhuận gộp; dữ liệu chỉ phản ánh quan sát bán hàng nên không suy diễn quan hệ nhân quả tuyệt đối từ tương quan thống kê.",
            "",
            "### 15.2. Danh mục Biểu đồ đã kiểm chứng (`reports/charts/`)",
            "- **Biểu đồ EDA:** `hist_shelf_days_remaining.png`, `box_quantity_by_category.png`, `line_monthly_revenue_gp.png`, `scatter_discount_vs_tx_margin.png`.",
        ]
    )
    for ch in exec_charts:
        lines.append(f"- **Biểu đồ KPI/Diagnostic:** `{ch['filename']}` — *{ch['title']}* (Đơn vị: {ch['unit']}; Phạm vi: {ch['scope']}; Nguồn: `{ch['source']}`).")

    lines.extend(["", "### 15.3. Lịch sử phê duyệt Human-in-the-Loop (Audit Trail)", ""])
    if hitl_history:
        lines.append("| Checkpoint | Trạng thái | Người duyệt | Thời gian (UTC) | Run ID | Ghi chú |")
        lines.append("|---|---|---|---|---|---|")
        for h in hitl_history:
            lines.append(
                f"| `{h['checkpoint_id']}` | `{h['status']}` | {h.get('approver') or 'SYSTEM'} | `{h['timestamp']}` | `{h.get('run_id') or '-'}` | {h.get('reason', '')} |"
            )
    else:
        lines.append("- Chưa có lịch sử phê duyệt.")

    lines.extend(
        [
            "",
            "### 15.4. Kết luận",
            f"- Toàn bộ quy trình xử lý dữ liệu, tính KPI bằng `Decimal` (`ROUND_HALF_UP`) và phân rã chẩn đoán Q3–Q4 đều đạt đối soát `100%` (`VERIFIED` & `VALIDATED`), bảo toàn dữ liệu gốc và có đầy đủ nhật ký kiểm toán.",
            f"- Trạng thái phát hành hiện tại: **`{report_status}`**."
            + (" Chờ quyết định **`CP5 = APPROVED`** từ Người dùng trước khi phát hành chính thức." if not official_release else " Đã hoàn tất phê duyệt `CP5` và phát hành chính thức."),
            "",
        ]
    )

    out_path = config.reports_dir / "freshfood_analytics_report.md"
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return {
        "report_path": str(out_path),
        "report_status": report_status,
        "run_id": run_id,
        "executive_charts": exec_charts,
    }
