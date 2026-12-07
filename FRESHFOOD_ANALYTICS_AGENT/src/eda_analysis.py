"""Exploratory Data Analysis (EDA) module for FRESHFOOD_ANALYTICS_AGENT.

Executes deterministic Python EDA on ``integrated.parquet`` strictly following
``skills/eda_analysis/SKILL.md`` and ``DATA_DICTIONARY (1).md``:
- Descriptive statistics with explicit, consistent ``ddof`` (default 1).
- Missing values, distributions across categories, stores, regions, channels, time.
- Pairwise Pearson correlation on COMPLETED rows reporting exact ``valid_pair_count_N``
  (returns ``NA`` if ``N < 2`` or zero variance).
- Clear separation of per-transaction ``tx_gross_margin = g/r`` (``r > 0``, else ``NA``)
  from aggregate ``gross_margin_total = SUM(g)/SUM(r)``.
- Outlier flagging inspection (NEVER deletes valid outliers).
- Near-expiry (``shelf_days_remaining <= 3``) analysis reporting denominator and missing rate.
- Generates 4 chart families (histogram, boxplot, line, scatter) in ``reports/charts/``.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .config import DataPathError, PipelineConfig, STATUS_VALIDATED
from .kpi_engine import compute_transaction_financials_df, safe_ratio
from .localization_vi import CHART_TITLES_VI, VARIABLE_LABELS_VI, translate_group_value_vi


def compute_pairwise_correlation(
    df_completed: pd.DataFrame,
    col_x: str,
    col_y: str,
) -> Dict[str, Any]:
    """Compute Pearson correlation on valid non-null COMPLETED pairs, returning NA if invalid."""
    valid = df_completed[[col_x, col_y]].dropna()
    n_pairs = len(valid)
    if n_pairs < 2:
        return {
            "var_x": col_x,
            "var_y": col_y,
            "valid_pair_count_N": n_pairs,
            "pearson_r": "NA",
            "na_reason": "INSUFFICIENT_VALID_PAIRS_LT_2",
        }
    x = valid[col_x].astype(float).to_numpy()
    y = valid[col_y].astype(float).to_numpy()
    if np.std(x, ddof=1) == 0.0 or np.std(y, ddof=1) == 0.0:
        return {
            "var_x": col_x,
            "var_y": col_y,
            "valid_pair_count_N": n_pairs,
            "pearson_r": "NA",
            "na_reason": "ZERO_VARIANCE_IN_VARIABLE",
        }
    corr = float(np.corrcoef(x, y)[0, 1])
    return {
        "var_x": col_x,
        "var_y": col_y,
        "valid_pair_count_N": n_pairs,
        "pearson_r": round(corr, 6),
        "na_reason": "",
    }


def _describe_series(series: pd.Series, ddof: int) -> Dict[str, Any]:
    """Compute descriptive stats with explicitly recorded ddof."""
    non_null = series.dropna().astype(float)
    n = len(non_null)
    missing = int(series.isna().sum())
    if n == 0:
        return {
            "count": 0,
            "missing_count": missing,
            "ddof": ddof,
            "mean": "NA",
            "std": "NA",
            "min": "NA",
            "q25": "NA",
            "median": "NA",
            "q75": "NA",
            "max": "NA",
        }
    std_val: Any = round(float(non_null.std(ddof=ddof)), 6) if n > ddof else "NA"
    return {
        "count": n,
        "missing_count": missing,
        "ddof": ddof,
        "mean": round(float(non_null.mean()), 6),
        "std": std_val,
        "min": round(float(non_null.min()), 6),
        "q25": round(float(non_null.quantile(0.25)), 6),
        "median": round(float(non_null.median()), 6),
        "q75": round(float(non_null.quantile(0.75)), 6),
        "max": round(float(non_null.max()), 6),
    }


def _generate_eda_charts(
    df_completed: pd.DataFrame,
    charts_dir: Path,
    near_expiry_threshold: int,
    run_id: str,
) -> List[Dict[str, str]]:
    """Generate 4 Soft Blue & Lavender EDA charts with standardized Vietnamese titles, units, scope, and interpretation."""
    charts_dir.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update(
        {
            "figure.facecolor": "#FFFFFF",
            "axes.facecolor": "#F8F9FC",
            "axes.edgecolor": "#E4E8F1",
            "axes.labelcolor": "#26334B",
            "text.color": "#26334B",
            "xtick.color": "#556178",
            "ytick.color": "#556178",
            "grid.color": "#E4E8F1",
        }
    )
    created: List[Dict[str, str]] = []
    if df_completed.empty:
        return created

    n_comp = len(df_completed)
    min_m = str(df_completed["month"].min())
    max_m = str(df_completed["month"].max())
    scope_label = f"Phạm vi: {n_comp:,} giao dịch hoàn tất ({min_m} đến {max_m}) | Nguồn dữ liệu: integrated.parquet | Mã phiên: {run_id}"

    # 1. Histogram: shelf_days_remaining
    ne_cnt = int((df_completed["shelf_days_remaining"] <= near_expiry_threshold).sum())
    ne_pct = ne_cnt / n_comp * 100.0
    med_shelf = float(df_completed["shelf_days_remaining"].median())
    fig, ax = plt.subplots(figsize=(8.8, 5.0))
    ax.hist(df_completed["shelf_days_remaining"], bins=20, color="#5962A6", edgecolor="#FFFFFF", alpha=0.90)
    ax.axvline(
        near_expiry_threshold + 0.5,
        color="#D9536F",
        linestyle="--",
        linewidth=1.6,
        label=f"Ngưỡng hàng cận hạn ≤ {near_expiry_threshold} ngày ({ne_cnt:,} giao dịch = {ne_pct:.2f}%)",
    )
    ax.set_title(
        f"{CHART_TITLES_VI['transaction_distribution']} theo số ngày còn hạn sử dụng",
        fontsize=11,
        fontweight="bold",
        pad=12,
    )
    ax.set_xlabel("Số ngày còn hạn sử dụng (ngày)")
    ax.set_ylabel("Số lượng giao dịch (giao dịch)")
    ax.grid(axis="y", linestyle=":")
    ax.legend(frameon=True, facecolor="#FFFFFF", edgecolor="#E4E8F1")
    fig.text(0.01, 0.01, scope_label, fontsize=8, color="#556178")
    p1 = charts_dir / "hist_shelf_days_remaining.png"
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(p1, dpi=130)
    plt.close(fig)
    created.append(
        {
            "file": str(p1),
            "filename": p1.name,
            "chart_type": "Biểu đồ tần suất (Histogram)",
            "title": f"{CHART_TITLES_VI['transaction_distribution']} theo số ngày còn hạn sử dụng",
            "unit": "Trục X: ngày; Trục Y: giao dịch",
            "scope": f"{n_comp:,} giao dịch hoàn tất ({min_m}..{max_m})",
            "interpretation": f"Trung vị số ngày còn hạn sử dụng là {med_shelf:.1f} ngày; nhóm hàng cận hạn (≤ {near_expiry_threshold} ngày) chiếm {ne_cnt:,} giao dịch ({ne_pct:.2f}%).",
        }
    )

    # 2. Boxplot: quantity by category (outlier visibility without deletion)
    if "category" in df_completed.columns:
        cats = sorted(df_completed["category"].dropna().unique())
        if cats:
            out_cnt = int(df_completed["is_outlier_flagged"].sum()) if "is_outlier_flagged" in df_completed.columns else 0
            max_q = int(df_completed["quantity"].max())
            fig, ax = plt.subplots(figsize=(8.8, 5.0))
            data = [df_completed.loc[df_completed["category"] == c, "quantity"].astype(float) for c in cats]
            cat_labels_vi = [translate_group_value_vi("category", c) for c in cats]
            ax.boxplot(
                data,
                tick_labels=cat_labels_vi,
                patch_artist=True,
                boxprops={"facecolor": "#E5E4F5", "color": "#5962A6"},
                medianprops={"color": "#454C8C", "linewidth": 2},
                flierprops={"marker": "o", "markerfacecolor": "#D9822B", "markersize": 4, "alpha": 0.65},
            )
            ax.set_title(
                f"{CHART_TITLES_VI['quantity_by_category']} (hiển thị giá trị ngoại lai)",
                fontsize=11,
                fontweight="bold",
                pad=12,
            )
            ax.set_xlabel("Nhóm hàng")
            ax.set_ylabel("Số lượng sản phẩm mỗi giao dịch (đơn vị)")
            ax.grid(axis="y", linestyle=":")
            fig.text(0.01, 0.01, f"{scope_label} | Giá trị ngoại lai giữ nguyên: {out_cnt:,}", fontsize=8, color="#556178")
            p2 = charts_dir / "box_quantity_by_category.png"
            fig.tight_layout(rect=(0, 0.04, 1, 1))
            fig.savefig(p2, dpi=130)
            plt.close(fig)
            created.append(
                {
                    "file": str(p2),
                    "filename": p2.name,
                    "chart_type": "Biểu đồ hộp (Boxplot)",
                    "title": CHART_TITLES_VI["quantity_by_category"],
                    "unit": "Trục X: nhóm hàng; Trục Y: đơn vị sản phẩm/giao dịch",
                    "scope": f"{n_comp:,} giao dịch hoàn tất trên {len(cats)} nhóm hàng ({min_m}..{max_m})",
                    "interpretation": f"Số lượng lớn nhất đạt {max_q} đơn vị; có {out_cnt:,} giao dịch hoàn tất được gắn cờ giá trị ngoại lai và giữ nguyên 100% (không xóa).",
                }
            )

    # 3. Line chart: monthly revenue & gross profit trend
    monthly = (
        df_completed.groupby("month", as_index=False)
        .agg(revenue=("revenue_num", "sum"), gross_profit=("gross_profit_num", "sum"))
        .sort_values("month")
    )
    if not monthly.empty:
        peak_row = monthly.loc[monthly["revenue"].idxmax()]
        low_row = monthly.loc[monthly["revenue"].idxmin()]
        fig, ax = plt.subplots(figsize=(9.2, 5.0))
        ax.plot(monthly["month"], monthly["revenue"] / 1e6, marker="o", color="#5962A6", linewidth=2.2, label="Doanh thu (triệu VND)")
        ax.plot(monthly["month"], monthly["gross_profit"] / 1e6, marker="s", color="#8585C7", linestyle="--", linewidth=2.0, label="Lợi nhuận gộp (triệu VND)")
        ax.set_title(
            f"{CHART_TITLES_VI['monthly_revenue_trend']} & {CHART_TITLES_VI['gross_profit_by_month']} năm 2025",
            fontsize=11,
            fontweight="bold",
            pad=12,
        )
        ax.set_xlabel("Tháng (YYYY-MM)")
        ax.set_ylabel("Giá trị (triệu VND)")
        ax.tick_params(axis="x", rotation=45)
        ax.grid(True, linestyle=":")
        ax.legend(frameon=True, facecolor="#FFFFFF", edgecolor="#E4E8F1")
        fig.text(0.01, 0.01, scope_label, fontsize=8, color="#556178")
        p3 = charts_dir / "line_monthly_revenue_gp.png"
        fig.tight_layout(rect=(0, 0.04, 1, 1))
        fig.savefig(p3, dpi=130)
        plt.close(fig)
        created.append(
            {
                "file": str(p3),
                "filename": p3.name,
                "chart_type": "Biểu đồ đường (Line Chart)",
                "title": f"{CHART_TITLES_VI['monthly_revenue_trend']} & {CHART_TITLES_VI['gross_profit_by_month']}",
                "unit": "Trục X: tháng (YYYY-MM); Trục Y: triệu VND",
                "scope": f"{len(monthly)} tháng ({min_m}..{max_m}), {n_comp:,} giao dịch hoàn tất",
                "interpretation": f"Doanh thu cao nhất vào tháng {peak_row['month']} ({peak_row['revenue']/1e6:,.2f} triệu VND) và thấp nhất vào tháng {low_row['month']} ({low_row['revenue']/1e6:,.2f} triệu VND).",
            }
        )

    # 4. Scatter plot: discount_rate vs per-transaction gross_margin
    valid_sc = df_completed[["discount_rate_num", "tx_gross_margin"]].dropna()
    if not valid_sc.empty:
        n_pairs = len(valid_sc)
        r_val = float(np.corrcoef(valid_sc["discount_rate_num"], valid_sc["tx_gross_margin"])[0, 1]) if n_pairs >= 2 and np.std(valid_sc["discount_rate_num"], ddof=1) > 0 and np.std(valid_sc["tx_gross_margin"], ddof=1) > 0 else float("nan")
        r_text = f"r = {r_val:.4f}" if not np.isnan(r_val) else "r = NA"
        sample_sc = valid_sc.iloc[:: max(1, n_pairs // 3000)]
        fig, ax = plt.subplots(figsize=(8.8, 5.0))
        ax.scatter(sample_sc["discount_rate_num"], sample_sc["tx_gross_margin"], alpha=0.40, s=14, color="#5962A6")
        ax.set_title(
            f"{CHART_TITLES_VI['discount_vs_gross_margin']} ({r_text})",
            fontsize=11,
            fontweight="bold",
            pad=12,
        )
        ax.set_xlabel("Tỷ lệ giảm giá (0–1)")
        ax.set_ylabel("Biên lợi nhuận gộp cấp giao dịch (g/r)")
        ax.grid(True, linestyle=":")
        fig.text(0.01, 0.01, f"Phạm vi: N = {n_pairs:,} cặp giao dịch hoàn tất hợp lệ (r > 0) | Hiển thị {len(sample_sc):,} điểm | Mã phiên: {run_id}", fontsize=8, color="#556178")
        p4 = charts_dir / "scatter_discount_vs_tx_margin.png"
        fig.tight_layout(rect=(0, 0.04, 1, 1))
        fig.savefig(p4, dpi=130)
        plt.close(fig)
        created.append(
            {
                "file": str(p4),
                "filename": p4.name,
                "chart_type": "Biểu đồ phân tán (Scatter Plot)",
                "title": CHART_TITLES_VI["discount_vs_gross_margin"],
                "unit": "Trục X: tỷ lệ 0–1; Trục Y: tỷ lệ (g/r cấp giao dịch)",
                "scope": f"N = {n_pairs:,} giao dịch hoàn tất có r > 0 ({min_m}..{max_m})",
                "interpretation": f"Hệ số tương quan Pearson {r_text} trên {n_pairs:,} cặp hợp lệ (phân biệt rõ với biên lợi nhuận gộp tổng hợp SUM(g)/SUM(r)).",
            }
        )

    return created


def run_eda_analysis(
    config: PipelineConfig,
    run_id: str,
    dq_logger: Optional[logging.Logger] = None,
    processed_dir_override: Optional[Path] = None,
    reports_dir_override: Optional[Path] = None,
    charts_dir_override: Optional[Path] = None,
    generate_charts: bool = True,
) -> Dict[str, Any]:
    """Execute Stage 6 (EDA) on ``integrated.parquet`` and output stats, correlations, charts, report."""
    out_dir = processed_dir_override or config.processed_dir
    rep_dir = reports_dir_override or config.reports_dir
    ch_dir = charts_dir_override or config.charts_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    rep_dir.mkdir(parents=True, exist_ok=True)

    integrated_path = out_dir / "integrated.parquet"
    if not integrated_path.exists():
        raise DataPathError(f"integrated.parquet not found at '{integrated_path}'. Run integration first.")

    df = pd.read_parquet(integrated_path)
    df = compute_transaction_financials_df(df)

    df["revenue_num"] = df["revenue_dec"].apply(float)
    df["cost_num"] = df["cost_dec"].apply(float)
    df["gross_profit_num"] = df["gross_profit_dec"].apply(float)
    df["unit_price_num"] = df["unit_price"].astype(float)
    df["unit_cost_num"] = df["unit_cost"].astype(float)
    df["discount_rate_num"] = df["discount_rate"].astype(float)

    # Per-transaction gross margin: g / r when r > 0, else NA (distinct from SUM(g)/SUM(r)!)
    tx_gm: List[Optional[float]] = []
    zero_rev_completed = 0
    for status, r_dec, g_dec in zip(df["status"], df["revenue_dec"], df["gross_profit_dec"]):
        if status == "COMPLETED" and r_dec > Decimal("0"):
            tx_gm.append(float(g_dec / r_dec))
        else:
            if status == "COMPLETED" and r_dec == Decimal("0"):
                zero_rev_completed += 1
            tx_gm.append(np.nan)
    df["tx_gross_margin"] = tx_gm

    completed = df[df["status"] == "COMPLETED"].copy()
    ddof = config.std_ddof

    # Aggregate GM (SUM(g)/SUM(r)) vs mean per-transaction GM
    total_r = sum(completed["revenue_dec"], Decimal("0"))
    total_g = sum(completed["gross_profit_dec"], Decimal("0"))
    agg_gm_dec, agg_gm_na = safe_ratio(total_g, total_r, "ZERO_REVENUE_DENOMINATOR")

    # Descriptive stats on COMPLETED
    desc_cols = [
        "quantity",
        "unit_price_num",
        "unit_cost_num",
        "discount_rate_num",
        "shelf_days_remaining",
        "revenue_num",
        "gross_profit_num",
        "tx_gross_margin",
        "event_count",
        "event_score_mean",
    ]
    descriptive_stats = {col: _describe_series(completed[col], ddof=ddof) for col in desc_cols}

    # Missing value analysis across all clean integrated columns
    missing_values = {
        col: {
            "missing_count": int(df[col].isna().sum()),
            "missing_rate": round(float(df[col].isna().mean()), 6) if len(df) > 0 else 0.0,
        }
        for col in df.columns
        if not col.endswith("_dec") and not col.endswith("_num")
    }

    # Correlations on COMPLETED valid pairs
    corr_pairs: List[Tuple[str, str]] = [
        ("shelf_days_remaining", "discount_rate_num"),
        ("shelf_days_remaining", "tx_gross_margin"),
        ("shelf_days_remaining", "event_score_mean"),
        ("discount_rate_num", "tx_gross_margin"),
        ("discount_rate_num", "quantity"),
        ("event_score_mean", "tx_gross_margin"),
    ]
    correlations = [compute_pairwise_correlation(completed, cx, cy) for cx, cy in corr_pairs]

    # Outlier investigation (preserved, NEVER deleted)
    outlier_total = int(df["is_outlier_flagged"].sum()) if "is_outlier_flagged" in df.columns else 0
    outlier_completed = int(completed["is_outlier_flagged"].sum()) if "is_outlier_flagged" in completed.columns else 0
    outlier_by_cat = (
        completed[completed["is_outlier_flagged"]].groupby("category").size().to_dict()
        if "is_outlier_flagged" in completed.columns and "category" in completed.columns
        else {}
    )

    # Near-expiry analysis with explicit denominator & missing rate
    ne_threshold = config.near_expiry_days_threshold
    comp_total = len(completed)
    comp_shelf_missing = int(completed["shelf_days_remaining"].isna().sum())
    comp_shelf_valid = comp_total - comp_shelf_missing
    ne_mask = completed["shelf_days_remaining"] <= ne_threshold
    ne_count = int(ne_mask.sum())
    ne_ratio_dec, ne_ratio_na = safe_ratio(Decimal(ne_count), Decimal(comp_shelf_valid), "ZERO_VALID_COMPLETED_DENOMINATOR")

    near_expiry_summary = {
        "threshold_days_inclusive": ne_threshold,
        "completed_total_rows": comp_total,
        "shelf_days_missing_count": comp_shelf_missing,
        "shelf_days_missing_rate": round(comp_shelf_missing / comp_total, 6) if comp_total > 0 else "NA",
        "valid_denominator_count": comp_shelf_valid,
        "near_expiry_completed_count": ne_count,
        "near_expiry_ratio": round(float(ne_ratio_dec), 6) if ne_ratio_dec is not None else "NA",
        "near_expiry_na_reason": ne_ratio_na,
        "near_expiry_mean_discount": _describe_series(completed.loc[ne_mask, "discount_rate_num"], ddof)["mean"],
        "standard_mean_discount": _describe_series(completed.loc[~ne_mask, "discount_rate_num"], ddof)["mean"],
    }

    # Distributions across dimensions
    distributions = {
        "status": df["status"].value_counts().to_dict(),
        "category": completed["category"].value_counts().to_dict() if "category" in completed.columns else {},
        "channel": completed["channel"].value_counts().to_dict(),
        "region": completed["region"].value_counts().to_dict() if "region" in completed.columns else {},
        "segment": completed["segment"].value_counts().to_dict() if "segment" in completed.columns else {},
        "monthly_completed_tx": completed.groupby("month").size().to_dict(),
        "top_5_stores_by_completed_tx": completed["store_id"].value_counts().head(5).to_dict(),
    }

    charts_created = _generate_eda_charts(completed, ch_dir, ne_threshold, run_id=run_id) if generate_charts else []

    eda_payload: Dict[str, Any] = {
        "run_id": run_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "validation_status": STATUS_VALIDATED,
        "source_artifact": str(integrated_path),
        "std_ddof_convention": ddof,
        "clean_rows_total": len(df),
        "completed_rows_total": comp_total,
        "zero_revenue_completed_tx_count": zero_rev_completed,
        "gross_margin_comparison": {
            "aggregate_gross_margin_SUM_g_div_SUM_r": round(float(agg_gm_dec), 6) if agg_gm_dec is not None else "NA",
            "aggregate_gm_na_reason": agg_gm_na,
            "mean_per_transaction_tx_gross_margin": descriptive_stats["tx_gross_margin"]["mean"],
            "note": "tx_gross_margin (g/r từng giao dịch) chỉ dùng cho EDA/tương quan; biên lợi nhuận kinh doanh chuẩn là SUM(g)/SUM(r).",
        },
        "descriptive_stats_completed": descriptive_stats,
        "missing_values_summary": missing_values,
        "distributions": distributions,
        "correlations": correlations,
        "outlier_investigation": {
            "total_flagged_clean_rows": outlier_total,
            "flagged_completed_rows": outlier_completed,
            "outliers_deleted": 0,
            "flagged_completed_by_category": outlier_by_cat,
        },
        "near_expiry_analysis": near_expiry_summary,
        "charts_generated": charts_created,
    }

    with open(out_dir / "eda_stats.json", "w", encoding="utf-8") as fh:
        json.dump(eda_payload, fh, ensure_ascii=False, indent=2)
    pd.DataFrame(correlations).to_csv(out_dir / "eda_correlations.csv", index=False, encoding="utf-8")

    _write_eda_markdown(eda_payload, rep_dir / "eda_report.md")

    if dq_logger:
        dq_logger.info(
            "EDA Analysis %s: completed=%d, outliers_flagged=%d (deleted=0), near_expiry=%d, charts=%d",
            STATUS_VALIDATED,
            comp_total,
            outlier_total,
            ne_count,
            len(charts_created),
        )
    return eda_payload


def _write_eda_markdown(eda: Dict[str, Any], out_path: Path) -> None:
    """Write human-readable EDA report with verifiable evidence and testable hypotheses for CP3."""
    gm = eda["gross_margin_comparison"]
    ne = eda["near_expiry_analysis"]
    out_inv = eda["outlier_investigation"]

    lines = [
        "# BÁO CÁO PHÂN TÍCH KHÁM PHÁ DỮ LIỆU (EDA – ĐIỂM KIỂM DUYỆT CP3)",
        "",
        f"- **Mã phiên:** `{eda['run_id']}`",
        f"- **Nguồn dữ liệu:** `{eda['source_artifact']}`",
        f"- **Quy ước độ lệch chuẩn (`ddof`):** `{eda['std_ddof_convention']}` (nhất quán toàn bộ báo cáo)",
        f"- **Dữ liệu sạch tích hợp:** `{eda['clean_rows_total']:,}` dòng | **Giao dịch hoàn tất (`COMPLETED`):** `{eda['completed_rows_total']:,}`",
        "",
        "## 1. Thống kê mô tả chính (Trên tập giao dịch hoàn tất)",
        "",
        "| Biến phân tích | Số quan sát hợp lệ | Giá trị thiếu | Trung bình | Độ lệch chuẩn (ddof=1) | Nhỏ nhất | Q25 | Trung vị | Q75 | Lớn nhất |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for col, st in eda["descriptive_stats_completed"].items():
        var_vi = VARIABLE_LABELS_VI.get(col, col)
        lines.append(
            f"| {var_vi} (`{col}`) | {st['count']:,} | {st['missing_count']:,} | {st['mean']} | {st['std']} | {st['min']} | {st['q25']} | {st['median']} | {st['q75']} | {st['max']} |"
        )

    lines.extend(
        [
            "",
            "## 2. Phân biệt Biên lợi nhuận gộp tổng hợp và Biên lợi nhuận gộp cấp giao dịch",
            f"- **Biên lợi nhuận gộp tổng hợp (`SUM(g) / SUM(r)`):** `{gm['aggregate_gross_margin_SUM_g_div_SUM_r']}`",
            f"- **Trung bình biên lợi nhuận gộp cấp giao dịch (`tx_gross_margin = g / r`, `r > 0`):** `{gm['mean_per_transaction_tx_gross_margin']}`",
            f"- *Ghi chú:* {gm['note']}",
            "",
            "## 3. Phân bố giao dịch theo Trạng thái, Nhóm hàng, Khu vực, Kênh bán và Phân khúc",
            f"- **Trạng thái giao dịch (`status` trên dữ liệu sạch):** `{eda['distributions']['status']}`",
            f"- **Nhóm hàng (`category` – hoàn tất):** `{eda['distributions']['category']}`",
            f"- **Khu vực (`region` – hoàn tất):** `{eda['distributions']['region']}`",
            f"- **Kênh bán (`channel` – hoàn tất):** `{eda['distributions']['channel']}`",
            f"- **Phân khúc khách hàng (`segment` – hoàn tất):** `{eda['distributions']['segment']}`",
            "",
            "## 4. Phân tích giao dịch hàng cận hạn (`shelf_days_remaining <= 3`)",
            f"- **Mẫu số hợp lệ (giao dịch hoàn tất có `shelf_days_remaining`):** `{ne['valid_denominator_count']:,}` (tỷ lệ giá trị thiếu: `{ne['shelf_days_missing_rate']}`)",
            f"- **Số giao dịch có hàng cận hạn (≤ 3 ngày):** `{ne['near_expiry_completed_count']:,}`",
            f"- **Tỷ lệ giao dịch có hàng cận hạn:** `{ne['near_expiry_ratio']}`",
            f"- **Tỷ lệ giảm giá trung bình (hàng cận hạn so với hàng tiêu chuẩn):** `{ne['near_expiry_mean_discount']}` so với `{ne['standard_mean_discount']}`",
            "",
            "## 5. Phân tích tương quan (Trên các cặp giao dịch hoàn tất hợp lệ)",
            "",
            "| Biến X | Biến Y | Số cặp hợp lệ (N) | Hệ số tương quan Pearson (r) | Lý do NA |",
            "|---|---|---:|---:|---|",
        ]
    )
    for c in eda["correlations"]:
        vx_vi = VARIABLE_LABELS_VI.get(c["var_x"], c["var_x"])
        vy_vi = VARIABLE_LABELS_VI.get(c["var_y"], c["var_y"])
        lines.append(
            f"| {vx_vi} (`{c['var_x']}`) | {vy_vi} (`{c['var_y']}`) | {c['valid_pair_count_N']:,} | `{c['pearson_r']}` | {c['na_reason']} |"
        )

    lines.extend(
        [
            "",
            "## 6. Kiểm tra giá trị ngoại lai (Không tự động xóa)",
            f"- **Tổng giao dịch sạch được gắn cờ giá trị ngoại lai:** `{out_inv['total_flagged_clean_rows']:,}` (hoàn tất: `{out_inv['flagged_completed_rows']:,}`)",
            f"- **Số giá trị ngoại lai bị xóa tự động:** `{out_inv['outliers_deleted']}` (giữ nguyên 100% theo Quy tắc 4)",
            f"- **Phân bổ giá trị ngoại lai theo nhóm hàng:** `{out_inv['flagged_completed_by_category']}`",
            "",
            "## 7. Danh mục biểu đồ Phân tích khám phá dữ liệu (`reports/charts/`)",
            "",
        ]
    )
    if eda["charts_generated"]:
        lines.append("| Loại biểu đồ | Tệp | Tiêu đề | Đơn vị | Phạm vi dữ liệu | Diễn giải ngắn |")
        lines.append("|---|---|---|---|---|---|")
        for ch in eda["charts_generated"]:
            lines.append(
                f"| {ch['chart_type']} | `{ch['filename']}` | {ch['title']} | {ch['unit']} | {ch['scope']} | {ch['interpretation']} |"
            )
    else:
        lines.append("- Chưa tạo biểu đồ trong phiên chạy này.")

    lines.extend(
        [
            "",
            "## 8. Giả thuyết kiểm chứng cho giai đoạn Phân tích chẩn đoán Q3–Q4",
            "1. **H1 (Hàng cận hạn & Tỷ lệ giảm giá):** Giao dịch có hàng cận hạn (`shelf_days_remaining <= 3`) có tỷ lệ giảm giá cao hơn và biên lợi nhuận gộp thấp hơn so với nhóm hàng tiêu chuẩn (`> 3` ngày).",
            "2. **H2 (Biến động lợi nhuận gộp Q3 so với Q4):** Chênh lệch lợi nhuận gộp giữa Q3 và Q4 năm 2025 phân bổ không đồng đều giữa các nhóm hàng, khu vực, kênh bán và một số cửa hàng cụ thể.",
            "3. **H3 (Điểm phản hồi & Hàng cận hạn):** Điểm sự kiện trung bình (`event_score_mean`, chỉ tính trên giao dịch có sự kiện) có sự khác biệt giữa nhóm hàng cận hạn và hàng tiêu chuẩn.",
            "",
            "*Giới hạn dữ liệu: Không đặt giả thuyết về tỷ lệ hủy hàng hay vòng quay tồn kho do không có dữ liệu tồn kho, nhập hàng và hủy hàng; `event_score` không dùng đánh giá chất lượng nhân viên.*",
            "",
        ]
    )
    out_path.write_text("\n".join(lines), encoding="utf-8")
