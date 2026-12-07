"""Diagnostic Analysis module (Q3 vs Q4 2025 & Near-Expiry) for FRESHFOOD_ANALYTICS_AGENT.

Strictly enforces ``DATA_DICTIONARY (1).md`` Section 5 and ``skills/diagnostic_analysis/SKILL.md``:
- Compares Q3 (Jul-Sep 2025) vs Q4 (Oct-Dec 2025) on identical store scope (same-store).
- Independent Gross Profit Decomposition (Delta GP = Q4 - Q3) per dimension:
  ``store_id``, ``category``, ``product_id``, ``region``, ``channel``, ``segment``, ``expiry_group``.
- Preserves an explicit ``UNKNOWN/UNMAPPED`` bucket for any unmapped dimension values (never dropped).
- Exact Decimal reconciliation check: ``sum(group_deltas) == total_delta`` per dimension
  (raises ``DecompositionReconciliationError`` on mismatch).
- Explicitly separates **Evidence** from **Inference**.
- Prohibits conclusions on inventory turnover, spoilage/waste rate, or employee quality.
- Treats ``promo_index`` strictly as a context variable (never ``discount_rate``).
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

from .config import DataPathError, PipelineConfig, STATUS_VALIDATED
from .kpi_engine import compute_transaction_financials_df, safe_ratio
from .localization_vi import DIMENSION_LABELS_VI, VARIABLE_LABELS_VI, translate_group_value_vi


class DecompositionReconciliationError(Exception):
    """Raised when the sum of group GP deltas does not equal total GP delta."""


def _fmt_dec(val: Optional[Decimal], places: int = 0) -> str:
    if val is None:
        return "NA"
    if places == 0:
        return str(val.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    q = Decimal("1." + "0" * places)
    return str(val.quantize(q, rounding=ROUND_HALF_UP))


def decompose_gross_profit_by_dimension(
    q3_df: pd.DataFrame,
    q4_df: pd.DataFrame,
    dimension: str,
    total_delta_gp: Decimal,
) -> Dict[str, Any]:
    """Compute exact additive GP decomposition along one independent dimension."""
    if dimension not in q3_df.columns or dimension not in q4_df.columns:
        return {
            "dimension": dimension,
            "available": False,
            "reason": f"Column '{dimension}' not present in integrated dataset.",
            "groups": [],
            "reconciled": False,
        }

    q3_series = q3_df[dimension].fillna("UNKNOWN/UNMAPPED").replace("", "UNKNOWN/UNMAPPED").astype(str)
    q4_series = q4_df[dimension].fillna("UNKNOWN/UNMAPPED").replace("", "UNKNOWN/UNMAPPED").astype(str)

    q3_sums: Dict[str, Decimal] = {}
    for val, gp in zip(q3_series, q3_df["gross_profit_dec"]):
        q3_sums[val] = q3_sums.get(val, Decimal("0")) + gp

    q4_sums: Dict[str, Decimal] = {}
    for val, gp in zip(q4_series, q4_df["gross_profit_dec"]):
        q4_sums[val] = q4_sums.get(val, Decimal("0")) + gp

    all_groups = sorted(set(q3_sums.keys()) | set(q4_sums.keys()))
    group_rows: List[Dict[str, Any]] = []
    sum_group_deltas = Decimal("0")

    for grp in all_groups:
        g3 = q3_sums.get(grp, Decimal("0"))
        g4 = q4_sums.get(grp, Decimal("0"))
        delta = g4 - g3
        sum_group_deltas += delta
        pct_change, pct_na = safe_ratio(delta, g3, "ZERO_Q3_BASELINE")
        share_of_delta, share_na = safe_ratio(delta, total_delta_gp, "ZERO_TOTAL_DELTA_GP")
        group_rows.append(
            {
                "group": grp,
                "q3_gross_profit": _fmt_dec(g3, 0),
                "q4_gross_profit": _fmt_dec(g4, 0),
                "delta_gross_profit": _fmt_dec(delta, 0),
                "delta_pct": _fmt_dec(pct_change, 6),
                "delta_pct_na_reason": pct_na,
                "contribution_share_of_total_delta": _fmt_dec(share_of_delta, 6),
                "contribution_na_reason": share_na,
            }
        )

    reconciliation_diff = sum_group_deltas - total_delta_gp
    if reconciliation_diff != Decimal("0"):
        raise DecompositionReconciliationError(
            f"Gross Profit decomposition mismatch on dimension '{dimension}': "
            f"sum_group_deltas={sum_group_deltas}, total_delta_gp={total_delta_gp}, diff={reconciliation_diff}"
        )

    # Sort descending by absolute delta for clear executive readability
    group_rows.sort(key=lambda r: abs(Decimal(r["delta_gross_profit"])), reverse=True)

    return {
        "dimension": dimension,
        "available": True,
        "group_count": len(group_rows),
        "sum_group_deltas": _fmt_dec(sum_group_deltas, 0),
        "total_delta_gp": _fmt_dec(total_delta_gp, 0),
        "reconciliation_diff": "0",
        "reconciled": True,
        "groups": group_rows,
    }


def _quarter_metrics(df_q: pd.DataFrame, near_expiry_threshold: int) -> Dict[str, Any]:
    rev = sum(df_q["revenue_dec"], Decimal("0"))
    cost = sum(df_q["cost_dec"], Decimal("0"))
    gp = sum(df_q["gross_profit_dec"], Decimal("0"))
    comp_mask = df_q["status"] == "COMPLETED"
    comp_cnt = int(comp_mask.sum())
    ne_cnt = int((comp_mask & (df_q["shelf_days_remaining"] <= near_expiry_threshold)).sum())
    gm, gm_na = safe_ratio(gp, rev, "ZERO_REVENUE_DENOMINATOR")
    avg_tx, avg_na = safe_ratio(rev, Decimal(comp_cnt), "ZERO_COMPLETED_TRANSACTIONS")
    ne_ratio, ne_na = safe_ratio(Decimal(ne_cnt), Decimal(comp_cnt), "ZERO_COMPLETED_TRANSACTIONS")
    return {
        "tx_count": len(df_q),
        "completed_count": comp_cnt,
        "near_expiry_completed_count": ne_cnt,
        "revenue": rev,
        "cost": cost,
        "gross_profit": gp,
        "gross_margin": gm,
        "gross_margin_na": gm_na,
        "avg_tx_value": avg_tx,
        "avg_tx_na": avg_na,
        "near_expiry_ratio": ne_ratio,
        "near_expiry_na": ne_na,
    }


def run_diagnostic_analysis(
    config: PipelineConfig,
    run_id: str,
    dq_logger: Optional[logging.Logger] = None,
    processed_dir_override: Optional[Path] = None,
    reports_dir_override: Optional[Path] = None,
) -> Dict[str, Any]:
    """Execute Stage 8 (Diagnostic Analysis: Q3 vs Q4 2025, GP Decomposition, Near-Expiry)."""
    out_dir = processed_dir_override or config.processed_dir
    rep_dir = reports_dir_override or config.reports_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    rep_dir.mkdir(parents=True, exist_ok=True)

    integrated_path = out_dir / "integrated.parquet"
    if not integrated_path.exists():
        raise DataPathError(f"integrated.parquet not found at '{integrated_path}'. Run integration first.")

    df = pd.read_parquet(integrated_path)
    df = compute_transaction_financials_df(df)
    ne_th = config.near_expiry_days_threshold

    # Create expiry_group column preserving UNKNOWN/UNMAPPED if shelf_days_remaining is null
    def _expiry_bucket(val: Any) -> str:
        if pd.isna(val):
            return "UNKNOWN/UNMAPPED"
        return f"NEAR_EXPIRY_LE_{ne_th}" if int(val) <= ne_th else f"STANDARD_GT_{ne_th}"

    df["expiry_group"] = df["shelf_days_remaining"].apply(_expiry_bucket)

    q3_raw = df[df["month"].isin(config.q3_months)].copy()
    q4_raw = df[df["month"].isin(config.q4_months)].copy()

    # Enforce identical store scope between Q3 and Q4 (Section 5.4 & Data Dictionary Section 5)
    q3_stores = set(q3_raw["store_id"].unique())
    q4_stores = set(q4_raw["store_id"].unique())
    common_stores = sorted(q3_stores & q4_stores)
    q3_only_stores = sorted(q3_stores - q4_stores)
    q4_only_stores = sorted(q4_stores - q3_stores)

    q3_df = q3_raw[q3_raw["store_id"].isin(common_stores)].copy()
    q4_df = q4_raw[q4_raw["store_id"].isin(common_stores)].copy()

    m3 = _quarter_metrics(q3_df, ne_th)
    m4 = _quarter_metrics(q4_df, ne_th)

    delta_rev = m4["revenue"] - m3["revenue"]
    delta_cost = m4["cost"] - m3["cost"]
    delta_gp = m4["gross_profit"] - m3["gross_profit"]
    delta_rev_pct, delta_rev_na = safe_ratio(delta_rev, m3["revenue"], "ZERO_Q3_REVENUE")
    delta_gp_pct, delta_gp_na = safe_ratio(delta_gp, m3["gross_profit"], "ZERO_Q3_GROSS_PROFIT")
    delta_gm = (m4["gross_margin"] - m3["gross_margin"]) if (m4["gross_margin"] is not None and m3["gross_margin"] is not None) else None
    delta_ne = (m4["near_expiry_ratio"] - m3["near_expiry_ratio"]) if (m4["near_expiry_ratio"] is not None and m3["near_expiry_ratio"] is not None) else None
    delta_avg = (m4["avg_tx_value"] - m3["avg_tx_value"]) if (m4["avg_tx_value"] is not None and m3["avg_tx_value"] is not None) else None

    comparison_rows = [
        {
            "metric": "clean_tx_count",
            "q3_2025": str(m3["tx_count"]),
            "q4_2025": str(m4["tx_count"]),
            "delta_abs": str(m4["tx_count"] - m3["tx_count"]),
            "delta_pct": _fmt_dec(safe_ratio(Decimal(m4["tx_count"] - m3["tx_count"]), Decimal(m3["tx_count"]), "ZERO_Q3_TX")[0], 6),
            "na_reason": safe_ratio(Decimal(m4["tx_count"] - m3["tx_count"]), Decimal(m3["tx_count"]), "ZERO_Q3_TX")[1],
            "unit": "transactions",
        },
        {
            "metric": "completed_tx_count",
            "q3_2025": str(m3["completed_count"]),
            "q4_2025": str(m4["completed_count"]),
            "delta_abs": str(m4["completed_count"] - m3["completed_count"]),
            "delta_pct": _fmt_dec(safe_ratio(Decimal(m4["completed_count"] - m3["completed_count"]), Decimal(m3["completed_count"]), "ZERO_Q3_COMPLETED")[0], 6),
            "na_reason": safe_ratio(Decimal(m4["completed_count"] - m3["completed_count"]), Decimal(m3["completed_count"]), "ZERO_Q3_COMPLETED")[1],
            "unit": "transactions",
        },
        {
            "metric": "total_revenue",
            "q3_2025": _fmt_dec(m3["revenue"], 0),
            "q4_2025": _fmt_dec(m4["revenue"], 0),
            "delta_abs": _fmt_dec(delta_rev, 0),
            "delta_pct": _fmt_dec(delta_rev_pct, 6),
            "na_reason": delta_rev_na,
            "unit": "VND",
        },
        {
            "metric": "total_cogs",
            "q3_2025": _fmt_dec(m3["cost"], 0),
            "q4_2025": _fmt_dec(m4["cost"], 0),
            "delta_abs": _fmt_dec(delta_cost, 0),
            "delta_pct": _fmt_dec(safe_ratio(delta_cost, m3["cost"], "ZERO_Q3_COST")[0], 6),
            "na_reason": safe_ratio(delta_cost, m3["cost"], "ZERO_Q3_COST")[1],
            "unit": "VND",
        },
        {
            "metric": "total_gross_profit",
            "q3_2025": _fmt_dec(m3["gross_profit"], 0),
            "q4_2025": _fmt_dec(m4["gross_profit"], 0),
            "delta_abs": _fmt_dec(delta_gp, 0),
            "delta_pct": _fmt_dec(delta_gp_pct, 6),
            "na_reason": delta_gp_na,
            "unit": "VND",
        },
        {
            "metric": "gross_margin_total",
            "q3_2025": _fmt_dec(m3["gross_margin"], 6),
            "q4_2025": _fmt_dec(m4["gross_margin"], 6),
            "delta_abs": _fmt_dec(delta_gm, 6),
            "delta_pct": "NA",
            "na_reason": "RATIO_DIFF_REPORTED_IN_DELTA_ABS",
            "unit": "ratio",
        },
        {
            "metric": "avg_completed_tx_value",
            "q3_2025": _fmt_dec(m3["avg_tx_value"], 2),
            "q4_2025": _fmt_dec(m4["avg_tx_value"], 2),
            "delta_abs": _fmt_dec(delta_avg, 2),
            "delta_pct": _fmt_dec(safe_ratio(delta_avg, m3["avg_tx_value"], "ZERO_Q3_AVG_TX")[0], 6) if (delta_avg is not None and m3["avg_tx_value"] is not None) else "NA",
            "na_reason": "",
            "unit": "VND/transaction",
        },
        {
            "metric": "near_expiry_sales_ratio",
            "q3_2025": _fmt_dec(m3["near_expiry_ratio"], 6),
            "q4_2025": _fmt_dec(m4["near_expiry_ratio"], 6),
            "delta_abs": _fmt_dec(delta_ne, 6),
            "delta_pct": "NA",
            "na_reason": "RATIO_DIFF_REPORTED_IN_DELTA_ABS",
            "unit": "ratio",
        },
    ]

    # Independent Gross Profit Decomposition along each dimension (NEVER cross-sum dimensions!)
    dimensions_to_decompose = ["store_id", "category", "product_id", "region", "channel", "segment", "expiry_group"]
    decompositions: Dict[str, Any] = {}
    for dim in dimensions_to_decompose:
        decompositions[dim] = decompose_gross_profit_by_dimension(q3_df, q4_df, dim, delta_gp)

    # Near-expiry deep profile across Full Year 2025, Q3 2025, Q4 2025, and by Category
    comp_all = df[df["status"] == "COMPLETED"].copy()
    comp_all["discount_rate_num"] = comp_all["discount_rate"].astype(float)
    near_expiry_rows: List[Dict[str, Any]] = []

    def _append_near_expiry_scope(scope_label: str, sub_df: pd.DataFrame) -> None:
        denom_completed = len(sub_df)
        shelf_missing = int(sub_df["shelf_days_remaining"].isna().sum()) if denom_completed > 0 else 0
        missing_rate = round(shelf_missing / denom_completed, 6) if denom_completed > 0 else "NA"
        for bucket, grp in sub_df.groupby("expiry_group", sort=True):
            rev = sum(grp["revenue_dec"], Decimal("0"))
            cost = sum(grp["cost_dec"], Decimal("0"))
            gp = sum(grp["gross_profit_dec"], Decimal("0"))
            gm, gm_na = safe_ratio(gp, rev, "ZERO_REVENUE")
            share, share_na = safe_ratio(Decimal(len(grp)), Decimal(denom_completed), "ZERO_COMPLETED_DENOMINATOR")
            ev_valid = grp["event_score_mean"].dropna()
            near_expiry_rows.append(
                {
                    "scope": scope_label,
                    "expiry_group": bucket,
                    "completed_count": len(grp),
                    "scope_completed_denominator": denom_completed,
                    "shelf_days_missing_rate": missing_rate,
                    "tx_share_of_scope": _fmt_dec(share, 6),
                    "tx_share_na_reason": share_na,
                    "total_revenue": _fmt_dec(rev, 0),
                    "total_cogs": _fmt_dec(cost, 0),
                    "total_gross_profit": _fmt_dec(gp, 0),
                    "gross_margin_total": _fmt_dec(gm, 6),
                    "gross_margin_na_reason": gm_na,
                    "mean_discount_rate": round(float(grp["discount_rate_num"].mean()), 6) if len(grp) > 0 else "NA",
                    "tx_with_events_count": len(ev_valid),
                    "mean_event_score_on_valid": round(float(ev_valid.mean()), 6) if len(ev_valid) > 0 else "NA",
                }
            )

    _append_near_expiry_scope("FULL_YEAR_2025", comp_all)
    _append_near_expiry_scope("Q3_2025_SAME_STORES", q3_df[q3_df["status"] == "COMPLETED"].assign(discount_rate_num=lambda x: x["discount_rate"].astype(float)))
    _append_near_expiry_scope("Q4_2025_SAME_STORES", q4_df[q4_df["status"] == "COMPLETED"].assign(discount_rate_num=lambda x: x["discount_rate"].astype(float)))
    if "category" in comp_all.columns:
        for cat, cat_df in comp_all.groupby("category", sort=True):
            _append_near_expiry_scope(f"CATEGORY:{cat}", cat_df)

    pd.DataFrame(comparison_rows).to_csv(out_dir / "diagnostic_q3_q4.csv", index=False, encoding="utf-8")
    pd.DataFrame(near_expiry_rows).to_csv(out_dir / "diagnostic_near_expiry.csv", index=False, encoding="utf-8")

    decomp_payload = {
        "run_id": run_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "validation_status": STATUS_VALIDATED,
        "same_store_scope": {
            "common_store_count": len(common_stores),
            "common_stores": common_stores,
            "q3_only_stores": q3_only_stores,
            "q4_only_stores": q4_only_stores,
            "q3_clean_tx_count": m3["tx_count"],
            "q3_completed_tx_count": m3["completed_count"],
            "q4_clean_tx_count": m4["tx_count"],
            "q4_completed_tx_count": m4["completed_count"],
        },
        "total_q3_gross_profit": _fmt_dec(m3["gross_profit"], 0),
        "total_q4_gross_profit": _fmt_dec(m4["gross_profit"], 0),
        "total_delta_gross_profit": _fmt_dec(delta_gp, 0),
        "cross_dimension_summation_prohibited": True,
        "decompositions": decompositions,
        "data_limitations": [
            "Không có dữ liệu tồn kho (inventory), đơn nhập hàng (purchasing) hoặc nhật ký hủy hàng (spoilage/waste) -> không đủ dữ liệu để kết luận tỷ lệ hủy hàng hay vòng quay kho.",
            "event_score là điểm phản hồi giả lập, không dùng để đánh giá chất lượng nhân viên.",
            "promo_index trong context.csv chỉ là biến bối cảnh (0-10), không phải discount_rate.",
        ],
    }
    with open(out_dir / "diagnostic_gp_decomposition.json", "w", encoding="utf-8") as fh:
        json.dump(decomp_payload, fh, ensure_ascii=False, indent=2)

    _write_diagnostic_markdown(comparison_rows, decomp_payload, near_expiry_rows, rep_dir / "diagnostic_summary.md")
    _write_diagnostic_markdown(comparison_rows, decomp_payload, near_expiry_rows, rep_dir / "diagnostic_report.md")

    if dq_logger:
        dq_logger.info(
            "Diagnostic Analysis %s: common_stores=%d, delta_gp=%s, all_dimensions_reconciled=True",
            STATUS_VALIDATED,
            len(common_stores),
            _fmt_dec(delta_gp, 0),
        )

    return {
        "comparison": comparison_rows,
        "decomposition": decomp_payload,
        "near_expiry": near_expiry_rows,
    }


def _write_diagnostic_markdown(
    comparison_rows: List[Dict[str, Any]],
    decomp_payload: Dict[str, Any],
    near_expiry_rows: List[Dict[str, Any]],
    out_path: Path,
) -> None:
    """Write diagnostic_summary.md explicitly separating Evidence from Inference."""
    scope = decomp_payload["same_store_scope"]
    lines = [
        "# BÁO CÁO PHÂN TÍCH CHẨN ĐOÁN Q3 SO VỚI Q4 NĂM 2025 (ĐIỂM KIỂM DUYỆT CP4)",
        "",
        f"- **Mã phiên:** `{decomp_payload['run_id']}`",
        f"- **Phạm vi cửa hàng đồng nhất (`same_store_scope`):** `{scope['common_store_count']}` cửa hàng chung giữa Q3 (`07-09/2025`) và Q4 (`10-12/2025`).",
        f"- **Biến động lợi nhuận gộp tổng (`Q4 - Q3`):** `{decomp_payload['total_delta_gross_profit']} VND`",
        "",
        "## 1. Bằng chứng dữ liệu (Evidence) – So sánh Q3 và Q4 năm 2025",
        "",
        "| Chỉ số KPI | Q3 2025 | Q4 2025 | Chênh lệch (`Q4 - Q3`) | Tỷ lệ thay đổi | Đơn vị |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for r in comparison_rows:
        metric_vi = VARIABLE_LABELS_VI.get(r["metric"], r["metric"])
        lines.append(
            f"| {metric_vi} (`{r['metric']}`) | {r['q3_2025']} | {r['q4_2025']} | {r['delta_abs']} | {r['delta_pct']} | {r['unit']} |"
        )

    lines.extend(["", "## 2. Bằng chứng dữ liệu (Evidence) – Phân rã biến động lợi nhuận gộp theo từng chiều độc lập", ""])
    lines.append("*Lưu ý: Mỗi chiều dưới đây được đối soát dữ liệu độc lập khớp tuyệt đối với chênh lệch tổng; tuyệt đối không cộng gộp hai chiều khác nhau.*")
    lines.append("")

    for dim, dinfo in decomp_payload["decompositions"].items():
        dim_vi = DIMENSION_LABELS_VI.get(dim, dim)
        if not dinfo.get("available"):
            lines.append(f"### Chiều {dim_vi} (`{dim}`): Không khả dụng ({dinfo.get('reason')})")
            continue
        lines.append(
            f"### Chiều {dim_vi} (`{dim}`) — Đối soát dữ liệu: tổng nhóm = `{dinfo['sum_group_deltas']}` so với tổng = `{dinfo['total_delta_gp']}`, sai lệch = `{dinfo['reconciliation_diff']}`"
        )
        lines.append("| Nhóm phân tích | Lợi nhuận gộp Q3 (VND) | Lợi nhuận gộp Q4 (VND) | Biến động lợi nhuận gộp (VND) | Tỷ trọng đóng góp |")
        lines.append("|---|---:|---:|---:|---:|")
        for g in dinfo["groups"][:10]:
            grp_vi = translate_group_value_vi(dim, g["group"])
            lines.append(
                f"| {grp_vi} (`{g['group']}`) | {g['q3_gross_profit']} | {g['q4_gross_profit']} | {g['delta_gross_profit']} | {g['contribution_share_of_total_delta']} |"
            )
        lines.append("")

    lines.extend(["## 3. Bằng chứng dữ liệu (Evidence) – So sánh biên lợi nhuận gộp giữa hàng cận hạn và hàng tiêu chuẩn (`shelf_days_remaining <= 3`)", ""])
    lines.append("| Phạm vi | Nhóm hạn sử dụng | Giao dịch hoàn tất / Mẫu số | Tỷ lệ thiếu hạn | Doanh thu (VND) | Giá vốn hàng bán (VND) | Lợi nhuận gộp (VND) | Biên lợi nhuận gộp tổng hợp | Tỷ lệ giảm giá trung bình | Điểm sự kiện TB (N có sự kiện) |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for nr in near_expiry_rows:
        scope_vi = translate_group_value_vi("scope", nr["scope"])
        exp_vi = translate_group_value_vi("expiry_group", nr["expiry_group"])
        lines.append(
            f"| {scope_vi} | {exp_vi} | {nr['completed_count']:,} / {nr['scope_completed_denominator']:,} ({nr['tx_share_of_scope']}) | {nr['shelf_days_missing_rate']} | {nr['total_revenue']} | {nr['total_cogs']} | {nr['total_gross_profit']} | {nr['gross_margin_total']} | {nr['mean_discount_rate']} | {nr['mean_event_score_on_valid']} ({nr['tx_with_events_count']:,}) |"
        )

    # Extract top category & region drivers for structured Evidence vs Inference
    cat_top = decomp_payload["decompositions"].get("category", {}).get("groups", [])
    reg_top = decomp_payload["decompositions"].get("region", {}).get("groups", [])
    exp_top = decomp_payload["decompositions"].get("expiry_group", {}).get("groups", [])
    cat_lead = (
        f"{translate_group_value_vi('category', cat_top[0]['group'])} (`{cat_top[0]['group']}`, Δ lợi nhuận gộp = `{cat_top[0]['delta_gross_profit']} VND`, đóng góp `{cat_top[0]['contribution_share_of_total_delta']}`)"
        if cat_top
        else "NA"
    )
    reg_lead = (
        f"{translate_group_value_vi('region', reg_top[0]['group'])} (`{reg_top[0]['group']}`, Δ lợi nhuận gộp = `{reg_top[0]['delta_gross_profit']} VND`, đóng góp `{reg_top[0]['contribution_share_of_total_delta']}`)"
        if reg_top
        else "NA"
    )
    exp_lead = (
        f"{translate_group_value_vi('expiry_group', exp_top[0]['group'])} (`{exp_top[0]['group']}`, Δ lợi nhuận gộp = `{exp_top[0]['delta_gross_profit']} VND`, đóng góp `{exp_top[0]['contribution_share_of_total_delta']}`)"
        if exp_top
        else "NA"
    )

    lines.extend(
        [
            "",
            "## 4. Tổng hợp phát hiện Phân tích chẩn đoán (Phân tách bắt buộc Bằng chứng dữ liệu và Nhận định suy luận)",
            "",
            "### Phát hiện 1: Biến động lợi nhuận gộp Q4 so với Q3 năm 2025",
            f"- **Evidence:** (Bằng chứng dữ liệu) Trên cùng phạm vi `{scope['common_store_count']}` cửa hàng (Q3: `{scope['q3_completed_tx_count']:,}` giao dịch hoàn tất; Q4: `{scope['q4_completed_tx_count']:,}` giao dịch hoàn tất), tổng lợi nhuận gộp thay đổi `{decomp_payload['total_delta_gross_profit']} VND` (Q3: `{decomp_payload['total_q3_gross_profit']} VND` → Q4: `{decomp_payload['total_q4_gross_profit']} VND`). Chiều nhóm hàng dẫn đầu bởi {cat_lead}; chiều khu vực dẫn đầu bởi {reg_lead}; chiều nhóm hạn sử dụng dẫn đầu bởi {exp_lead}.",
            "- **Inference:** (Nhận định suy luận) Biến động lợi nhuận gộp phân bổ không đồng đều giữa các nhóm hàng, khu vực và nhóm hạn sử dụng, gợi ý cần kiểm tra đồng thời cơ cấu sản lượng, giá bán–giá vốn hàng bán và tỷ lệ giảm giá tại các nhóm đóng góp lớn nhất (không quy kết tỷ lệ giảm giá là nguyên nhân duy nhất).",
            "",
            "### Phát hiện 2: So sánh biên lợi nhuận gộp giữa hàng cận hạn và hàng tiêu chuẩn (`shelf_days_remaining <= 3`)",
            "- **Evidence:** (Bằng chứng dữ liệu) Bảng Mục 3 thể hiện chi tiết số giao dịch, doanh thu, giá vốn hàng bán, lợi nhuận gộp, biên lợi nhuận gộp tổng hợp và tỷ lệ giảm giá trung bình của nhóm hàng cận hạn (`NEAR_EXPIRY_LE_3`) so với hàng tiêu chuẩn (`STANDARD_GT_3`) trên toàn năm 2025, Q3, Q4 và từng nhóm hàng (công bố rõ mẫu số và tỷ lệ thiếu `shelf_days_remaining`).",
            "- **Inference:** (Nhận định suy luận) Tỷ lệ giảm giá trung bình cao hơn và biên lợi nhuận gộp tổng hợp thấp hơn ở nhóm hàng cận hạn là mối tương quan quan sát được trong dữ liệu bán hàng; **không kết luận tỷ lệ giảm giá là nguyên nhân duy nhất** làm thay đổi lợi nhuận và không suy diễn tỷ lệ hủy hàng vật lý do thiếu dữ liệu tồn kho/nhập–hủy hàng.",
            "",
            "### Phát hiện 3: Tín hiệu điểm sự kiện & Bối cảnh khuyến mại",
            "- **Evidence:** (Bằng chứng dữ liệu) `event_score_mean` được tính riêng trên các giao dịch có sự kiện (`event_count > 0`, công bố rõ N), còn `promo_index` trong `context.csv` là chỉ số quy ước 0–10 ở cấp tháng–cửa hàng.",
            "- **Inference:** (Nhận định suy luận) `promo_index` chỉ đóng vai trò biến bối cảnh (không phải tỷ lệ giảm giá `discount_rate`), và `event_score` là điểm phản hồi giả lập nên tuyệt đối không suy diễn chất lượng nhân viên.",
            "",
            "## 5. Giới hạn dữ liệu bắt buộc công bố",
        ]
    )
    for lim in decomp_payload["data_limitations"]:
        lines.append(f"- {lim}")
    lines.append("")

    out_path.write_text("\n".join(lines), encoding="utf-8")
