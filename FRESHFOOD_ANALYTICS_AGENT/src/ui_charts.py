"""Interactive Enterprise Altair Charts for FRESHFOOD_ANALYTICS_AGENT (100% Vietnamese).

Design Style: MODERN BI DASHBOARD – SOFT BLUE & LAVENDER.
All chart titles, axes, legends, series names, tooltips, and units pull from
``src/localization_vi.py`` for complete terminology consistency.
All numerical values are read strictly from verified Python backend artifacts.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict, List, Optional

import altair as alt
import pandas as pd

from src.localization_vi import (
    DIMENSION_LABELS_VI,
    VARIABLE_LABELS_VI,
    translate_group_value_vi,
)
from src.ui_theme import CHART_PALETTE, DESIGN_TOKENS

PRIMARY_INDIGO = DESIGN_TOKENS["primary"]            # #5962A6
SECONDARY_INDIGO = DESIGN_TOKENS["secondary_indigo"]  # #7078B8
LAVENDER = DESIGN_TOKENS["lavender"]                 # #8585C7
SOFT_LAVENDER = DESIGN_TOKENS["soft_lavender"]       # #B8B5E3
PALE_LAVENDER = DESIGN_TOKENS["pale_lavender"]       # #E5E4F5
MUTED_BLUE = DESIGN_TOKENS["info"]                   # #6677B9
NAVY = DESIGN_TOKENS["text_primary"]                 # #26334B
SLATE_TEXT = DESIGN_TOKENS["text_secondary"]         # #8490A5
GRID_COLOR = DESIGN_TOKENS["divider"]                # #E7EAF1
CHART_BG = DESIGN_TOKENS["bg_chart"]                 # #F8F9FC
STATUS_SUCCESS = DESIGN_TOKENS["success"]            # #2D9B78
STATUS_WARNING = DESIGN_TOKENS["warning"]            # #D69B45
STATUS_ERROR = DESIGN_TOKENS["error"]                # #D96C78
FONT_INTER = "Inter, Arial, sans-serif"


def _apply_bi_theme(chart: alt.Chart, height: int = 300) -> alt.Chart:
    return (
        chart.properties(height=height)
        .configure(background="transparent")
        .configure_view(strokeWidth=0, fill=CHART_BG, cornerRadius=10)
        .configure_axis(
            labelColor=SLATE_TEXT,
            titleColor=NAVY,
            gridColor=GRID_COLOR,
            gridDash=[3, 3],
            domainColor=DESIGN_TOKENS["border"],
            tickColor=DESIGN_TOKENS["border"],
            labelFont=FONT_INTER,
            titleFont=FONT_INTER,
            labelFontSize=11,
            titleFontSize=12,
            titleFontWeight=600,
        )
        .configure_legend(
            labelColor=NAVY,
            titleColor=NAVY,
            labelFont=FONT_INTER,
            titleFont=FONT_INTER,
            labelFontSize=11.5,
            orient="top",
            direction="horizontal",
        )
    )


def _to_float_m(val: Any) -> float:
    s = str(val).strip()
    if s in {"", "NA", "N/A", "None"}:
        return 0.0
    return float(Decimal(s)) / 1e6


def _to_pct(val: Any) -> float:
    s = str(val).strip()
    if s in {"", "NA", "N/A", "None"}:
        return 0.0
    return float(Decimal(s)) * 100.0


def build_monthly_revenue_vs_target_chart(dim_df: pd.DataFrame) -> Optional[alt.Chart]:
    """Biểu đồ: Doanh thu thực tế và mục tiêu theo tháng (Triệu VND)."""
    m = dim_df[dim_df["dimension"] == "month"].copy()
    if m.empty:
        return None
    m = m.sort_values("group")
    m["Tháng"] = m["group"]
    m["Doanh thu thực tế (triệu VND)"] = m["actual_revenue"].apply(_to_float_m)
    m["Doanh thu mục tiêu (triệu VND)"] = m["target_revenue"].apply(_to_float_m)
    m["Tỷ lệ hoàn thành mục tiêu doanh thu (%)"] = m["revenue_achievement_rate"].apply(_to_pct)
    m["Chuỗi thực tế"] = "Doanh thu thực tế"
    m["Chuỗi mục tiêu"] = "Doanh thu mục tiêu"

    bars = (
        alt.Chart(m)
        .mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6, size=18, opacity=0.92)
        .encode(
            x=alt.X("Tháng:O", title="Tháng (năm 2025)", axis=alt.Axis(labelAngle=-35)),
            y=alt.Y("Doanh thu thực tế (triệu VND):Q", title="Doanh thu (triệu VND)"),
            color=alt.Color(
                "Chuỗi thực tế:N",
                scale=alt.Scale(domain=["Doanh thu thực tế"], range=[PRIMARY_INDIGO]),
                legend=alt.Legend(title=None),
            ),
            tooltip=[
                alt.Tooltip("Tháng:O", title="Tháng"),
                alt.Tooltip("Doanh thu thực tế (triệu VND):Q", title="Doanh thu thực tế (triệu VND)", format=",.2f"),
                alt.Tooltip("Doanh thu mục tiêu (triệu VND):Q", title="Doanh thu mục tiêu (triệu VND)", format=",.2f"),
                alt.Tooltip("Tỷ lệ hoàn thành mục tiêu doanh thu (%):Q", title="Tỷ lệ hoàn thành mục tiêu (%)", format=".2f"),
            ],
        )
    )
    line = (
        alt.Chart(m)
        .mark_line(color=LAVENDER, strokeWidth=2.3, strokeDash=[5, 3], point=alt.OverlayMarkDef(color=NAVY, fill="#FFFFFF", strokeWidth=2, size=55))
        .encode(
            x="Tháng:O",
            y="Doanh thu mục tiêu (triệu VND):Q",
            tooltip=[
                alt.Tooltip("Tháng:O", title="Tháng"),
                alt.Tooltip("Doanh thu mục tiêu (triệu VND):Q", title="Doanh thu mục tiêu (triệu VND)", format=",.2f"),
                alt.Tooltip("Tỷ lệ hoàn thành mục tiêu doanh thu (%):Q", title="Tỷ lệ hoàn thành mục tiêu (%)", format=".2f"),
            ],
        )
    )
    return _apply_bi_theme(alt.layer(bars, line), height=300)


def build_monthly_gross_profit_chart(dim_df: pd.DataFrame) -> Optional[alt.Chart]:
    """Biểu đồ: Lợi nhuận gộp theo tháng (Triệu VND)."""
    m = dim_df[dim_df["dimension"] == "month"].copy()
    if m.empty:
        return None
    m = m.sort_values("group")
    m["Tháng"] = m["group"]
    m["Lợi nhuận gộp (triệu VND)"] = m["actual_gross_profit"].apply(_to_float_m)
    m["Biên lợi nhuận gộp (%)"] = m["gross_margin_total"].apply(_to_pct)
    m["Giai đoạn"] = m["Tháng"].apply(lambda x: "Quý 4 (tháng 10–12)" if x >= "2025-10" else "Quý 1–3 (tháng 01–09)")

    chart = (
        alt.Chart(m)
        .mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6, size=18)
        .encode(
            x=alt.X("Tháng:O", title="Tháng (năm 2025)", axis=alt.Axis(labelAngle=-35)),
            y=alt.Y("Lợi nhuận gộp (triệu VND):Q", title="Lợi nhuận gộp (triệu VND)"),
            color=alt.Color(
                "Giai đoạn:N",
                scale=alt.Scale(domain=["Quý 1–3 (tháng 01–09)", "Quý 4 (tháng 10–12)"], range=[PRIMARY_INDIGO, SOFT_LAVENDER]),
                legend=alt.Legend(title=None),
            ),
            tooltip=[
                alt.Tooltip("Tháng:O", title="Tháng"),
                alt.Tooltip("Lợi nhuận gộp (triệu VND):Q", title="Lợi nhuận gộp (triệu VND)", format=",.2f"),
                alt.Tooltip("Biên lợi nhuận gộp (%):Q", title="Biên lợi nhuận gộp tổng hợp (%)", format=".2f"),
            ],
        )
    )
    return _apply_bi_theme(chart, height=300)


def build_gross_margin_trend_chart(dim_df: pd.DataFrame) -> Optional[alt.Chart]:
    """Biểu đồ: Xu hướng biên lợi nhuận gộp theo tháng (%)."""
    m = dim_df[dim_df["dimension"] == "month"].copy()
    if m.empty:
        return None
    m = m.sort_values("group")
    m["Tháng"] = m["group"]
    m["Biên lợi nhuận gộp (%)"] = m["gross_margin_total"].apply(_to_pct)
    m["Tỷ lệ giao dịch có hàng cận hạn (%)"] = m["near_expiry_sales_ratio"].apply(_to_pct)

    area = (
        alt.Chart(m)
        .mark_area(
            interpolate="monotone",
            line={"color": PRIMARY_INDIGO, "strokeWidth": 2.4},
            color=alt.Gradient(
                gradient="linear",
                stops=[
                    alt.GradientStop(color=PALE_LAVENDER, offset=0),
                    alt.GradientStop(color=CHART_BG, offset=1),
                ],
                x1=1, x2=1, y1=0, y2=1,
            ),
            point=alt.OverlayMarkDef(color=PRIMARY_INDIGO, fill="#FFFFFF", strokeWidth=2, size=50),
        )
        .encode(
            x=alt.X("Tháng:O", title="Tháng (năm 2025)", axis=alt.Axis(labelAngle=-35)),
            y=alt.Y("Biên lợi nhuận gộp (%):Q", title="Biên lợi nhuận gộp (%)", scale=alt.Scale(domain=[0, 26])),
            tooltip=[
                alt.Tooltip("Tháng:O", title="Tháng"),
                alt.Tooltip("Biên lợi nhuận gộp (%):Q", title="Biên lợi nhuận gộp tổng hợp (%)", format=".2f"),
                alt.Tooltip("Tỷ lệ giao dịch có hàng cận hạn (%):Q", title="Tỷ lệ hàng cận hạn (%)", format=".2f"),
            ],
        )
    )
    return _apply_bi_theme(area, height=285)


def build_gross_margin_by_channel_chart(dim_df: pd.DataFrame) -> Optional[alt.Chart]:
    """Biểu đồ: Biên lợi nhuận gộp theo kênh bán (%)."""
    sub = dim_df[dim_df["dimension"] == "channel"].copy()
    if sub.empty:
        return None
    sub["Kênh bán"] = sub["group"].apply(lambda v: translate_group_value_vi("channel", v))
    sub["Biên lợi nhuận gộp (%)"] = sub["gross_margin_total"].apply(_to_pct)
    sub["Doanh thu thực tế (triệu VND)"] = sub["actual_revenue"].apply(_to_float_m)
    sub["Lợi nhuận gộp (triệu VND)"] = sub["actual_gross_profit"].apply(_to_float_m)

    bars = (
        alt.Chart(sub)
        .mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6, size=42)
        .encode(
            x=alt.X("Kênh bán:N", title="Kênh bán", axis=alt.Axis(labelAngle=0)),
            y=alt.Y("Biên lợi nhuận gộp (%):Q", title="Biên lợi nhuận gộp (%)", scale=alt.Scale(domain=[0, 26])),
            color=alt.Color("Kênh bán:N", scale=alt.Scale(range=CHART_PALETTE), legend=None),
            tooltip=[
                alt.Tooltip("Kênh bán:N", title="Kênh bán"),
                alt.Tooltip("Biên lợi nhuận gộp (%):Q", title="Biên lợi nhuận gộp (%)", format=".2f"),
                alt.Tooltip("Doanh thu thực tế (triệu VND):Q", title="Doanh thu thực tế (triệu VND)", format=",.2f"),
                alt.Tooltip("Lợi nhuận gộp (triệu VND):Q", title="Lợi nhuận gộp (triệu VND)", format=",.2f"),
            ],
        )
    )
    txt = (
        alt.Chart(sub)
        .mark_text(dy=-8, color=NAVY, fontSize=11.5, fontWeight=600, font=FONT_INTER)
        .encode(
            x="Kênh bán:N",
            y="Biên lợi nhuận gộp (%):Q",
            text=alt.Text("Biên lợi nhuận gộp (%):Q", format=".2f"),
        )
    )
    return _apply_bi_theme(alt.layer(bars, txt), height=265)


def build_revenue_by_dimension_bar(dim_df: pd.DataFrame, dimension: str, label_vn: str) -> Optional[alt.Chart]:
    """Biểu đồ ngang: Doanh thu theo khu vực / nhóm hàng / kênh bán (Triệu VND)."""
    sub = dim_df[dim_df["dimension"] == dimension].copy()
    if sub.empty:
        return None
    sub["Nhóm"] = sub["group"].apply(lambda v: translate_group_value_vi(dimension, v))
    sub["Doanh thu thực tế (triệu VND)"] = sub["actual_revenue"].apply(_to_float_m)
    sub["Lợi nhuận gộp (triệu VND)"] = sub["actual_gross_profit"].apply(_to_float_m)
    sub["Biên lợi nhuận gộp (%)"] = sub["gross_margin_total"].apply(_to_pct)
    sub["Hoàn thành mục tiêu"] = sub["revenue_achievement_rate"].apply(
        lambda x: f"{_to_pct(x):.2f}%" if str(x) != "NA" else "Không áp dụng"
    )

    bars = (
        alt.Chart(sub)
        .mark_bar(cornerRadiusTopRight=6, cornerRadiusBottomRight=6, size=24)
        .encode(
            y=alt.Y("Nhóm:N", sort="-x", title=label_vn),
            x=alt.X("Doanh thu thực tế (triệu VND):Q", title="Doanh thu thực tế (triệu VND)"),
            color=alt.Color("Nhóm:N", scale=alt.Scale(range=CHART_PALETTE), legend=None),
            tooltip=[
                alt.Tooltip("Nhóm:N", title=label_vn),
                alt.Tooltip("Doanh thu thực tế (triệu VND):Q", title="Doanh thu thực tế (triệu VND)", format=",.2f"),
                alt.Tooltip("Lợi nhuận gộp (triệu VND):Q", title="Lợi nhuận gộp (triệu VND)", format=",.2f"),
                alt.Tooltip("Biên lợi nhuận gộp (%):Q", title="Biên lợi nhuận gộp (%)", format=".2f"),
                alt.Tooltip("Hoàn thành mục tiêu:N", title="Tỷ lệ hoàn thành mục tiêu"),
            ],
        )
    )
    text = (
        alt.Chart(sub)
        .mark_text(align="left", baseline="middle", dx=6, color=NAVY, fontSize=11, fontWeight=600, font=FONT_INTER)
        .encode(
            y=alt.Y("Nhóm:N", sort="-x"),
            x="Doanh thu thực tế (triệu VND):Q",
            text=alt.Text("Doanh thu thực tế (triệu VND):Q", format=",.0f"),
        )
    )
    return _apply_bi_theme(alt.layer(bars, text), height=260)


def build_data_quality_composition_chart(recon: Dict[str, Any]) -> alt.Chart:
    """Biểu đồ: Phân bố dữ liệu sạch, dữ liệu cách ly và bản ghi trùng lặp."""
    df = pd.DataFrame(
        [
            {"Nhóm": "Dữ liệu sạch", "Số bản ghi": recon["clean_rows"], "Tỷ lệ (%)": recon["clean_rows"] / recon["raw_rows"] * 100},
            {"Nhóm": "Dữ liệu cách ly", "Số bản ghi": recon["quarantine_rows"], "Tỷ lệ (%)": recon["quarantine_rows"] / recon["raw_rows"] * 100},
            {"Nhóm": "Bản ghi trùng lặp", "Số bản ghi": recon["duplicate_rows"], "Tỷ lệ (%)": recon["duplicate_rows"] / recon["raw_rows"] * 100},
        ]
    )
    chart = (
        alt.Chart(df)
        .mark_bar(cornerRadiusTopRight=6, cornerRadiusBottomRight=6, size=28)
        .encode(
            y=alt.Y("Nhóm:N", sort="-x", title="Phân loại dữ liệu"),
            x=alt.X("Số bản ghi:Q", title="Số lượng bản ghi"),
            color=alt.Color(
                "Nhóm:N",
                scale=alt.Scale(
                    domain=["Dữ liệu sạch", "Dữ liệu cách ly", "Bản ghi trùng lặp"],
                    range=[PRIMARY_INDIGO, STATUS_ERROR, STATUS_WARNING],
                ),
                legend=None,
            ),
            tooltip=[
                alt.Tooltip("Nhóm:N", title="Phân loại"),
                alt.Tooltip("Số bản ghi:Q", title="Số bản ghi", format=","),
                alt.Tooltip("Tỷ lệ (%):Q", title="Tỷ lệ (%)", format=".2f"),
            ],
        )
    )
    return _apply_bi_theme(chart, height=220)


def build_error_breakdown_chart(error_counts: Dict[str, int]) -> Optional[alt.Chart]:
    """Biểu đồ: Phân bổ lỗi chất lượng dữ liệu."""
    labels_vn = {
        "INVALID_PRODUCT_FK": "Sai mã sản phẩm không tồn tại",
        "INVALID_UNIT_PRICE": "Đơn giá không hợp lệ",
        "OUT_OF_RANGE_DISCOUNT_RATE": "Tỷ lệ giảm giá ngoài khoảng [0, 1]",
        "MISSING_STORE_ID": "Thiếu mã cửa hàng",
        "INVALID_RECORD_DATE": "Ngày giao dịch không hợp lệ",
        "NON_POSITIVE_QUANTITY": "Số lượng sản phẩm <= 0",
    }
    if not error_counts:
        return None
    df = pd.DataFrame(
        [
            {"Mã lỗi": k, "Loại lỗi dữ liệu": labels_vn.get(k, k), "Số bản ghi": v}
            for k, v in error_counts.items()
        ]
    )
    chart = (
        alt.Chart(df)
        .mark_bar(cornerRadiusTopRight=6, cornerRadiusBottomRight=6, size=22, color=LAVENDER, opacity=0.92)
        .encode(
            y=alt.Y("Loại lỗi dữ liệu:N", sort="-x", title="Loại lỗi chất lượng dữ liệu"),
            x=alt.X("Số bản ghi:Q", title="Số bản ghi bị cách ly"),
            tooltip=[
                alt.Tooltip("Loại lỗi dữ liệu:N", title="Loại lỗi"),
                alt.Tooltip("Mã lỗi:N", title="Mã quy tắc"),
                alt.Tooltip("Số bản ghi:Q", title="Số bản ghi", format=","),
            ],
        )
    )
    return _apply_bi_theme(chart, height=260)


def build_correlation_heatmap(eda_corr: pd.DataFrame) -> Optional[alt.Chart]:
    """Biểu đồ: Bản đồ nhiệt tương quan giữa các biến số."""
    if eda_corr is None or eda_corr.empty:
        return None
    rows: List[Dict[str, Any]] = []
    vars_set = sorted(set(eda_corr["var_x"]).union(set(eda_corr["var_y"])))
    for v in vars_set:
        lbl = VARIABLE_LABELS_VI.get(v, v)
        rows.append({"Biến X": lbl, "Biến Y": lbl, "Hệ số tương quan": 1.0, "Số cặp hợp lệ": "Tự tương quan"})
    for rec in eda_corr.to_dict(orient="records"):
        r_str = str(rec["pearson_r"])
        if r_str == "NA":
            continue
        r_val = float(r_str)
        n_str = f"{int(rec['valid_pair_count_N']):,}"
        lx = VARIABLE_LABELS_VI.get(rec["var_x"], rec["var_x"])
        ly = VARIABLE_LABELS_VI.get(rec["var_y"], rec["var_y"])
        rows.append({"Biến X": lx, "Biến Y": ly, "Hệ số tương quan": r_val, "Số cặp hợp lệ": n_str})
        rows.append({"Biến X": ly, "Biến Y": lx, "Hệ số tương quan": r_val, "Số cặp hợp lệ": n_str})

    hdf = pd.DataFrame(rows)
    base = alt.Chart(hdf).encode(
        x=alt.X("Biến X:N", title="Biến phân tích", axis=alt.Axis(labelAngle=-28)),
        y=alt.Y("Biến Y:N", title="Biến phân tích"),
    )
    rect = base.mark_rect(cornerRadius=5, stroke="#FFFFFF", strokeWidth=2).encode(
        color=alt.Color(
            "Hệ số tương quan:Q",
            scale=alt.Scale(domain=[-1, 0, 1], range=[STATUS_ERROR, "#F8F9FC", PRIMARY_INDIGO]),
            legend=alt.Legend(title="Hệ số tương quan (r)"),
        ),
        tooltip=[
            alt.Tooltip("Biến X:N", title="Biến thứ nhất"),
            alt.Tooltip("Biến Y:N", title="Biến thứ hai"),
            alt.Tooltip("Hệ số tương quan:Q", title="Hệ số tương quan (r)", format=".4f"),
            alt.Tooltip("Số cặp hợp lệ:N", title="Số cặp quan sát hợp lệ"),
        ],
    )
    txt = base.mark_text(fontSize=11, fontWeight=600, font=FONT_INTER).encode(
        text=alt.Text("Hệ số tương quan:Q", format=".3f"),
        color=alt.condition(
            (alt.datum["Hệ số tương quan"] > 0.5) | (alt.datum["Hệ số tương quan"] < -0.5),
            alt.value("#FFFFFF"),
            alt.value(NAVY),
        ),
    )
    return _apply_bi_theme(alt.layer(rect, txt), height=325)


def build_gp_decomposition_chart(dinfo: Dict[str, Any], top_n: int = 12) -> Optional[alt.Chart]:
    """Biểu đồ: Biến động lợi nhuận gộp theo từng chiều độc lập (Quý 4 so với Quý 3)."""
    if not dinfo or not dinfo.get("available") or not dinfo.get("groups"):
        return None
    dim_key = dinfo["dimension"]
    dim_label = DIMENSION_LABELS_VI.get(dim_key, dim_key)
    groups = dinfo["groups"][:top_n]
    df = pd.DataFrame(
        [
            {
                "Nhóm": translate_group_value_vi(dim_key, g["group"]),
                "Biến động lợi nhuận gộp (triệu VND)": _to_float_m(g["delta_gross_profit"]),
                "Lợi nhuận gộp Quý 3 (triệu VND)": _to_float_m(g["q3_gross_profit"]),
                "Lợi nhuận gộp Quý 4 (triệu VND)": _to_float_m(g["q4_gross_profit"]),
                "Tỷ trọng đóng góp (%)": _to_pct(g["contribution_share_of_total_delta"]),
            }
            for g in groups
        ]
    )
    chart = (
        alt.Chart(df)
        .mark_bar(cornerRadiusTopLeft=5, cornerRadiusBottomLeft=5, size=22)
        .encode(
            y=alt.Y(
                "Nhóm:N",
                sort=alt.EncodingSortField(field="Biến động lợi nhuận gộp (triệu VND)", order="ascending"),
                title=dim_label,
            ),
            x=alt.X(
                "Biến động lợi nhuận gộp (triệu VND):Q",
                title="Biến động lợi nhuận gộp Quý 4 – Quý 3 (triệu VND)",
            ),
            color=alt.condition(
                alt.datum["Biến động lợi nhuận gộp (triệu VND)"] < 0,
                alt.value(STATUS_ERROR),
                alt.value(PRIMARY_INDIGO),
            ),
            tooltip=[
                alt.Tooltip("Nhóm:N", title=dim_label),
                alt.Tooltip("Lợi nhuận gộp Quý 3 (triệu VND):Q", title="Lợi nhuận gộp Quý 3 (triệu VND)", format=",.2f"),
                alt.Tooltip("Lợi nhuận gộp Quý 4 (triệu VND):Q", title="Lợi nhuận gộp Quý 4 (triệu VND)", format=",.2f"),
                alt.Tooltip("Biến động lợi nhuận gộp (triệu VND):Q", title="Biến động lợi nhuận gộp (triệu VND)", format=",.2f"),
                alt.Tooltip("Tỷ trọng đóng góp (%):Q", title="Tỷ trọng đóng góp (%)", format=".2f"),
            ],
        )
    )
    rule = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color=NAVY, strokeWidth=1.1).encode(x="x:Q")
    return _apply_bi_theme(alt.layer(chart, rule), height=max(240, min(420, len(groups) * 34)))


def build_near_expiry_q3_q4_chart(diag_ne: pd.DataFrame) -> Optional[alt.Chart]:
    """Biểu đồ: So sánh biên lợi nhuận gộp giữa hàng cận hạn và hàng tiêu chuẩn (Quý 3 và Quý 4/2025)."""
    sub = diag_ne[diag_ne["scope"].isin(["Q3_2025_SAME_STORES", "Q4_2025_SAME_STORES"])].copy()
    if sub.empty:
        return None
    sub["Kỳ so sánh"] = sub["scope"].map({"Q3_2025_SAME_STORES": "Quý 3/2025 (07–09)", "Q4_2025_SAME_STORES": "Quý 4/2025 (10–12)"})
    sub["Nhóm hàng"] = sub["expiry_group"].map({"NEAR_EXPIRY_LE_3": "Hàng cận hạn (<= 3 ngày)", "STANDARD_GT_3": "Hàng tiêu chuẩn (> 3 ngày)"})
    sub["Biên lợi nhuận gộp (%)"] = sub["gross_margin_total"].apply(_to_pct)
    sub["Tỷ lệ giảm giá trung bình (%)"] = sub["mean_discount_rate"].apply(_to_pct)
    sub["Lợi nhuận gộp (triệu VND)"] = sub["total_gross_profit"].apply(_to_float_m)

    chart = (
        alt.Chart(sub)
        .mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6, size=40)
        .encode(
            x=alt.X("Kỳ so sánh:N", title="Kỳ phân tích"),
            xOffset="Nhóm hàng:N",
            y=alt.Y("Biên lợi nhuận gộp (%):Q", title="Biên lợi nhuận gộp tổng hợp (%)"),
            color=alt.Color(
                "Nhóm hàng:N",
                scale=alt.Scale(
                    domain=["Hàng cận hạn (<= 3 ngày)", "Hàng tiêu chuẩn (> 3 ngày)"],
                    range=[STATUS_ERROR, PRIMARY_INDIGO],
                ),
                legend=alt.Legend(title="Nhóm hạn sử dụng"),
            ),
            tooltip=[
                alt.Tooltip("Kỳ so sánh:N", title="Kỳ phân tích"),
                alt.Tooltip("Nhóm hàng:N", title="Nhóm hạn sử dụng"),
                alt.Tooltip("Biên lợi nhuận gộp (%):Q", title="Biên lợi nhuận gộp (%)", format=".2f"),
                alt.Tooltip("Tỷ lệ giảm giá trung bình (%):Q", title="Tỷ lệ giảm giá trung bình (%)", format=".2f"),
                alt.Tooltip("Lợi nhuận gộp (triệu VND):Q", title="Lợi nhuận gộp (triệu VND)", format=",.2f"),
            ],
        )
    )
    zero_rule = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color=NAVY, strokeWidth=1.1).encode(y="y:Q")
    return _apply_bi_theme(alt.layer(chart, zero_rule), height=290)
