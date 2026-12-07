"""Exact Decimal KPI calculation engine for FRESHFOOD_ANALYTICS_AGENT.

Strictly adheres to ``DATA_DICTIONARY (1).md`` Section 5 and ``skills/kpi_engine/SKILL.md``:
- Exact ``Decimal`` monetary arithmetic with ``ROUND_HALF_UP`` to nearest 1 VND.
- ``COMPLETED`` transactions recognize revenue ``r``, cost ``c``, gross profit ``g = r - c``.
- ``CANCELLED`` and ``RETURNED`` transactions recognize ``r = 0, c = 0, g = 0`` (no double deduction).
- All ratio KPIs use ratio-of-sums (never averages of sub-ratios).
- Zero denominators strictly return ``NA`` with an explicit ``na_reason`` (never converted to 0).
- Uses ``targets.csv`` as the base table for ``(month, store_id)`` LEFT JOIN of aggregated sales,
  preserving store-months with targets even if sales are zero and explicitly distinguishing
  ``ZERO_SALES`` from ``MISSING_OR_INCOMPLETE_DATA``.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from .config import DataPathError, PipelineConfig, STATUS_VALIDATED
from .data_preparation import JoinFanoutError, parse_decimal_strict, read_csv_with_lineage


class KPICalculationError(Exception):
    """Raised on KPI definition absence, join fanout, or reconciliation mismatch."""


def round_half_up_vnd(value: Decimal) -> Decimal:
    """Round a Decimal monetary value to the nearest 1 VND using ROUND_HALF_UP (10.5 -> 11)."""
    return value.quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def compute_transaction_revenue(
    status: str,
    quantity: int,
    unit_price: Decimal,
    discount_rate: Decimal,
) -> Decimal:
    """Compute exact recognized transaction revenue r per Data Dictionary Section 5."""
    if str(status).strip().upper() != "COMPLETED":
        return Decimal("0")
    gross = Decimal(quantity) * unit_price * (Decimal("1") - discount_rate)
    return round_half_up_vnd(gross)


def compute_transaction_cost(
    status: str,
    quantity: int,
    unit_cost: Decimal,
) -> Decimal:
    """Compute exact recognized transaction cost c per Data Dictionary Section 5."""
    if str(status).strip().upper() != "COMPLETED":
        return Decimal("0")
    return Decimal(quantity) * unit_cost


def safe_ratio(
    numerator: Decimal,
    denominator: Decimal,
    zero_reason: str,
) -> Tuple[Optional[Decimal], str]:
    """Compute ratio of Decimals, returning (None, zero_reason) when denominator == 0."""
    if denominator == Decimal("0"):
        return None, zero_reason
    return numerator / denominator, ""


def compute_transaction_financials_df(df: pd.DataFrame) -> pd.DataFrame:
    """Attach exact Decimal columns ``revenue_dec``, ``cost_dec``, ``gross_profit_dec``."""
    out = df.copy()
    revs: List[Decimal] = []
    costs: List[Decimal] = []
    gps: List[Decimal] = []

    for status, qty, up_str, uc_str, dr_str in zip(
        out["status"],
        out["quantity"],
        out["unit_price"],
        out["unit_cost"],
        out["discount_rate"],
    ):
        up = Decimal(str(up_str))
        uc = Decimal(str(uc_str))
        dr = Decimal(str(dr_str))
        r = compute_transaction_revenue(str(status), int(qty), up, dr)
        c = compute_transaction_cost(str(status), int(qty), uc)
        revs.append(r)
        costs.append(c)
        gps.append(r - c)

    out["revenue_dec"] = revs
    out["cost_dec"] = costs
    out["gross_profit_dec"] = gps
    return out


def build_kpi_registry(dictionary_path: Path) -> List[Dict[str, Any]]:
    """Build formal KPI Registry sourced strictly from DATA_DICTIONARY (1).md."""
    if not dictionary_path.exists():
        raise KPICalculationError(
            f"DATA_DICTIONARY file not found at '{dictionary_path}'. "
            "Cannot define or compute KPIs without official business definitions."
        )
    content = dictionary_path.read_text(encoding="utf-8")
    # Verify core terms exist in the dictionary
    for marker in ("ROUND_HALF_UP", "SUM(r)", "SUM(g)", "shelf_days_remaining <= 3"):
        if marker not in content:
            raise KPICalculationError(
                f"Expected KPI specification marker '{marker}' missing from '{dictionary_path}'."
            )

    src_doc = dictionary_path.name
    return [
        {
            "kpi_name": "total_revenue",
            "business_definition": "Tổng doanh thu ghi nhận trên các giao dịch COMPLETED (không gồm VAT); CANCELLED và RETURNED ghi nhận 0.",
            "formula": "SUM(r), trong đó r = round_half_up(quantity * unit_price * (1 - discount_rate), 0) nếu status == COMPLETED, ngược lại 0",
            "numerator": "SUM(r)",
            "denominator": "N/A (Additive sum)",
            "aggregation_level": "Overall / Month-Store / Dimension",
            "source_fields": ["status", "quantity", "unit_price", "discount_rate"],
            "target": "SUM(revenue_target) từ targets.csv",
            "unit": "VND",
            "rounding_rule": "Decimal ROUND_HALF_UP đến 1 VND trên từng giao dịch COMPLETED",
            "missing_data_handling": "Bản ghi thiếu trường số bị cách ly trước khi tính; store-month không có giao dịch ghi 0 doanh thu (phân biệt rõ ZERO_SALES).",
            "source_document": src_doc,
        },
        {
            "kpi_name": "total_gross_profit",
            "business_definition": "Tổng lợi nhuận gộp ghi nhận (chưa trừ chi phí cố định, không gồm VAT).",
            "formula": "SUM(g), trong đó g = r - c và c = quantity * unit_cost nếu COMPLETED, ngược lại 0",
            "numerator": "SUM(g)",
            "denominator": "N/A (Additive sum)",
            "aggregation_level": "Overall / Month-Store / Dimension",
            "source_fields": ["status", "quantity", "unit_price", "unit_cost", "discount_rate"],
            "target": "Không có chỉ tiêu riêng trong targets.csv",
            "unit": "VND",
            "rounding_rule": "Decimal chính xác (r đã làm tròn ROUND_HALF_UP đến 1 VND)",
            "missing_data_handling": "Không tự bù unit_cost hoặc unit_price.",
            "source_document": src_doc,
        },
        {
            "kpi_name": "gross_margin_total",
            "business_definition": "Biên lợi nhuận gộp tổng hợp (tỷ lệ của tổng; không lấy trung bình biên từng giao dịch).",
            "formula": "SUM(g) / SUM(r)",
            "numerator": "SUM(g)",
            "denominator": "SUM(r)",
            "aggregation_level": "Overall / Month-Store / Dimension",
            "source_fields": ["status", "quantity", "unit_price", "unit_cost", "discount_rate"],
            "target": "Không có chỉ tiêu riêng trong targets.csv",
            "unit": "ratio (0..1 / %)",
            "rounding_rule": "Decimal chính xác; hiển thị 6 chữ số thập phân (hoặc % 2 chữ số)",
            "missing_data_handling": "Mẫu số SUM(r) == 0 trả về NA kèm na_reason; không biến NA thành 0.",
            "source_document": src_doc,
        },
        {
            "kpi_name": "avg_completed_tx_value",
            "business_definition": "Giá trị giao dịch hoàn tất bình quân.",
            "formula": "SUM(r) / COUNT(COMPLETED)",
            "numerator": "SUM(r)",
            "denominator": "COUNT(status == 'COMPLETED')",
            "aggregation_level": "Overall / Month-Store / Dimension",
            "source_fields": ["status", "quantity", "unit_price", "discount_rate"],
            "target": "Không có chỉ tiêu riêng trong targets.csv",
            "unit": "VND / transaction",
            "rounding_rule": "Decimal chính xác; hiển thị 2 chữ số thập phân",
            "missing_data_handling": "Mẫu số COUNT(COMPLETED) == 0 trả về NA kèm na_reason.",
            "source_document": src_doc,
        },
        {
            "kpi_name": "target_achievement_rate",
            "business_definition": "Tỷ lệ hoàn thành chỉ tiêu doanh thu tại cùng cấp tháng–đơn vị hoặc tổng hợp hợp lệ (tỷ lệ của tổng).",
            "formula": "SUM(r) / SUM(revenue_target)",
            "numerator": "SUM(r)",
            "denominator": "SUM(revenue_target) từ targets.csv",
            "aggregation_level": "Month-Store (targets.csv làm bảng cơ sở LEFT JOIN) / Overall 2025",
            "source_fields": ["record_date", "store_id", "revenue_dec", "targets.revenue_target"],
            "target": "1.0 (100%)",
            "unit": "ratio (%)",
            "rounding_rule": "Decimal chính xác; không lấy trung bình các tỷ lệ tháng–đơn vị",
            "missing_data_handling": "Mẫu số SUM(revenue_target) == 0 hoặc kỳ không có chỉ tiêu (VD: 2026-01) trả về NA kèm na_reason.",
            "source_document": src_doc,
        },
        {
            "kpi_name": "near_expiry_sales_ratio",
            "business_definition": "KPI riêng Đề 07: Tỷ trọng giao dịch bán cận hạn (số ngày còn hạn <= 3) trong tổng giao dịch hoàn tất.",
            "formula": "COUNT(COMPLETED với shelf_days_remaining <= 3) / COUNT(COMPLETED)",
            "numerator": "COUNT(status == 'COMPLETED' AND shelf_days_remaining <= 3)",
            "denominator": "COUNT(status == 'COMPLETED')",
            "aggregation_level": "Overall / Month-Store / Dimension",
            "source_fields": ["status", "shelf_days_remaining"],
            "target": "Theo dõi rủi ro hạn sử dụng (không có ngưỡng cố định trong targets.csv)",
            "unit": "ratio (0..1 / %)",
            "rounding_rule": "Decimal chính xác",
            "missing_data_handling": "Mẫu số COUNT(COMPLETED) == 0 trả về NA kèm na_reason; công bố rõ số bản ghi thiếu shelf_days_remaining.",
            "source_document": src_doc,
        },
    ]


def _fmt_dec(val: Optional[Decimal], places: int = 6) -> str:
    if val is None:
        return "NA"
    if places == 0:
        return str(val.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    q = Decimal("1." + "0" * places)
    return str(val.quantize(q, rounding=ROUND_HALF_UP))


def run_kpi_engine(
    config: PipelineConfig,
    run_id: str,
    dq_logger: Optional[logging.Logger] = None,
    processed_dir_override: Optional[Path] = None,
) -> Dict[str, Any]:
    """Execute Stage 7 (KPI Calculation) strictly using Decimal + ROUND_HALF_UP."""
    out_dir = processed_dir_override or config.processed_dir
    integrated_path = out_dir / "integrated.parquet"
    if not integrated_path.exists():
        raise DataPathError(f"integrated.parquet not found at '{integrated_path}'. Run integration first.")

    dict_path = config.resolve_source_file(config.dictionary_filename, must_exist=True)
    registry = build_kpi_registry(dict_path)

    df = pd.read_parquet(integrated_path)
    df = compute_transaction_financials_df(df)

    # Pre-join baseline totals on integrated 2025 sales
    pre_join_tx_count = len(df)
    pre_join_completed_count = int((df["status"] == "COMPLETED").sum())
    pre_join_total_revenue: Decimal = sum(df["revenue_dec"], Decimal("0"))
    pre_join_total_cost: Decimal = sum(df["cost_dec"], Decimal("0"))
    pre_join_total_gp: Decimal = sum(df["gross_profit_dec"], Decimal("0"))
    near_expiry_count = int(
        ((df["status"] == "COMPLETED") & (df["shelf_days_remaining"] <= config.near_expiry_days_threshold)).sum()
    )

    # Aggregate sales at (month, store_id) BEFORE joining targets.csv / context.csv
    sales_by_ms: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for (month, store_id), grp in df.groupby(["month", "store_id"], sort=True):
        rev_sum = sum(grp["revenue_dec"], Decimal("0"))
        cost_sum = sum(grp["cost_dec"], Decimal("0"))
        gp_sum = sum(grp["gross_profit_dec"], Decimal("0"))
        comp_cnt = int((grp["status"] == "COMPLETED").sum())
        ne_cnt = int(
            ((grp["status"] == "COMPLETED") & (grp["shelf_days_remaining"] <= config.near_expiry_days_threshold)).sum()
        )
        sales_by_ms[(str(month), str(store_id))] = {
            "tx_count": len(grp),
            "completed_count": comp_cnt,
            "near_expiry_completed_count": ne_cnt,
            "sum_revenue": rev_sum,
            "sum_cost": cost_sum,
            "sum_gross_profit": gp_sum,
        }

    # Load targets.csv as BASE table (Section 5.3 requirement) and verify PK uniqueness
    targets_path = config.resolve_source_file(config.reference_files["targets"], must_exist=True)
    _, target_rows = read_csv_with_lineage(targets_path)
    targets_map: Dict[Tuple[str, str], Decimal] = {}
    for _, _, r in target_rows:
        key = (r["month"].strip(), r["store_id"].strip().upper())
        if key in targets_map:
            raise JoinFanoutError(f"Duplicate (month, store_id) key {key} in targets.csv.")
        tval, tst = parse_decimal_strict(r["revenue_target"])
        if tst != "ok" or tval is None or tval < 0:
            raise KPICalculationError(f"Invalid revenue_target '{r.get('revenue_target')}' for {key}.")
        targets_map[key] = tval

    # Load context.csv (optional context columns promo_index, operating_days)
    context_path = config.resolve_source_file(config.reference_files["context"], must_exist=True)
    _, context_rows = read_csv_with_lineage(context_path)
    context_map: Dict[Tuple[str, str], Dict[str, str]] = {}
    for _, _, r in context_rows:
        key = (r["month"].strip(), r["store_id"].strip().upper())
        if key in context_map:
            raise JoinFanoutError(f"Duplicate (month, store_id) key {key} in context.csv.")
        context_map[key] = {
            "promo_index": r["promo_index"].strip(),
            "operating_days": r["operating_days"].strip(),
        }

    # Verify whether any sales (month, store_id) fall outside targets.csv
    sales_without_target_keys = sorted(set(sales_by_ms.keys()) - set(targets_map.keys()))

    # LEFT JOIN aggregated sales onto targets.csv base table (preserving zero-sales store-months!)
    monthly_store_rows: List[Dict[str, Any]] = []
    post_join_tx_count = 0
    post_join_total_revenue = Decimal("0")
    total_target_sum = Decimal("0")
    zero_sales_target_cells = 0
    zero_denom_cells: List[Dict[str, str]] = []

    for key in sorted(targets_map.keys()):
        month, store_id = key
        target_val = targets_map[key]
        total_target_sum += target_val
        ctx = context_map.get(key, {})

        if key in sales_by_ms:
            s = sales_by_ms[key]
            sales_status = "HAS_SALES" if s["completed_count"] > 0 else "ZERO_COMPLETED_SALES"
            tx_cnt = s["tx_count"]
            comp_cnt = s["completed_count"]
            ne_cnt = s["near_expiry_completed_count"]
            rev = s["sum_revenue"]
            cost = s["sum_cost"]
            gp = s["sum_gross_profit"]
        else:
            # Target exists, zero transactions observed -> explicitly ZERO_SALES (not missing target!)
            zero_sales_target_cells += 1
            sales_status = "ZERO_SALES"
            tx_cnt = 0
            comp_cnt = 0
            ne_cnt = 0
            rev = Decimal("0")
            cost = Decimal("0")
            gp = Decimal("0")

        post_join_tx_count += tx_cnt
        post_join_total_revenue += rev

        gm, gm_na = safe_ratio(gp, rev, "ZERO_REVENUE_DENOMINATOR")
        avg_tx, avg_na = safe_ratio(rev, Decimal(comp_cnt), "ZERO_COMPLETED_TRANSACTIONS")
        ach, ach_na = safe_ratio(rev, target_val, "ZERO_REVENUE_TARGET_DENOMINATOR")
        ne_ratio, ne_na = safe_ratio(Decimal(ne_cnt), Decimal(comp_cnt), "ZERO_COMPLETED_TRANSACTIONS")

        for metric_name, reason in (
            ("gross_margin_total", gm_na),
            ("avg_completed_tx_value", avg_na),
            ("target_achievement_rate", ach_na),
            ("near_expiry_sales_ratio", ne_na),
        ):
            if reason:
                zero_denom_cells.append({"month": month, "store_id": store_id, "kpi": metric_name, "na_reason": reason})

        monthly_store_rows.append(
            {
                "month": month,
                "store_id": store_id,
                "sales_coverage_status": sales_status,
                "tx_count": tx_cnt,
                "completed_count": comp_cnt,
                "near_expiry_completed_count": ne_cnt,
                "total_revenue": _fmt_dec(rev, 0),
                "total_cost": _fmt_dec(cost, 0),
                "total_gross_profit": _fmt_dec(gp, 0),
                "revenue_target": _fmt_dec(target_val, 0),
                "revenue_variance_vs_target": _fmt_dec(rev - target_val, 0),
                "gross_margin_total": _fmt_dec(gm, 6),
                "gross_margin_na_reason": gm_na,
                "avg_completed_tx_value": _fmt_dec(avg_tx, 2),
                "avg_tx_na_reason": avg_na,
                "target_achievement_rate": _fmt_dec(ach, 6),
                "target_achievement_na_reason": ach_na,
                "near_expiry_sales_ratio": _fmt_dec(ne_ratio, 6),
                "near_expiry_na_reason": ne_na,
                "promo_index": ctx.get("promo_index", "NA"),
                "operating_days": ctx.get("operating_days", "NA"),
            }
        )

    # Include any out-of-target sales months (e.g., 2026-01 in replay) clearly marked MISSING_TARGET
    unmatched_tx_count = 0
    unmatched_rev = Decimal("0")
    for key in sales_without_target_keys:
        month, store_id = key
        s = sales_by_ms[key]
        unmatched_tx_count += s["tx_count"]
        unmatched_rev += s["sum_revenue"]
        gm, gm_na = safe_ratio(s["sum_gross_profit"], s["sum_revenue"], "ZERO_REVENUE_DENOMINATOR")
        avg_tx, avg_na = safe_ratio(s["sum_revenue"], Decimal(s["completed_count"]), "ZERO_COMPLETED_TRANSACTIONS")
        ne_ratio, ne_na = safe_ratio(
            Decimal(s["near_expiry_completed_count"]), Decimal(s["completed_count"]), "ZERO_COMPLETED_TRANSACTIONS"
        )
        monthly_store_rows.append(
            {
                "month": month,
                "store_id": store_id,
                "sales_coverage_status": "MISSING_OR_INCOMPLETE_TARGET",
                "tx_count": s["tx_count"],
                "completed_count": s["completed_count"],
                "near_expiry_completed_count": s["near_expiry_completed_count"],
                "total_revenue": _fmt_dec(s["sum_revenue"], 0),
                "total_cost": _fmt_dec(s["sum_cost"], 0),
                "total_gross_profit": _fmt_dec(s["sum_gross_profit"], 0),
                "revenue_target": "NA",
                "revenue_variance_vs_target": "NA",
                "gross_margin_total": _fmt_dec(gm, 6),
                "gross_margin_na_reason": gm_na,
                "avg_completed_tx_value": _fmt_dec(avg_tx, 2),
                "avg_tx_na_reason": avg_na,
                "target_achievement_rate": "NA",
                "target_achievement_na_reason": "MISSING_TARGET_FOR_PERIOD",
                "near_expiry_sales_ratio": _fmt_dec(ne_ratio, 6),
                "near_expiry_na_reason": ne_na,
                "promo_index": "NA",
                "operating_days": "NA",
            }
        )

    # Reconcile pre-join vs post-join (Rule 7)
    if (post_join_tx_count + unmatched_tx_count) != pre_join_tx_count or (
        post_join_total_revenue + unmatched_rev
    ) != pre_join_total_revenue:
        raise KPICalculationError(
            "Pre/Post-join reconciliation failed on targets.csv join: "
            f"pre_tx={pre_join_tx_count}, post_tx={post_join_tx_count + unmatched_tx_count}, "
            f"pre_rev={pre_join_total_revenue}, post_rev={post_join_total_revenue + unmatched_rev}"
        )

    # Overall chain KPIs (ratio-of-sums!)
    overall_gm, overall_gm_na = safe_ratio(pre_join_total_gp, pre_join_total_revenue, "ZERO_REVENUE_DENOMINATOR")
    overall_avg_tx, overall_avg_na = safe_ratio(
        pre_join_total_revenue, Decimal(pre_join_completed_count), "ZERO_COMPLETED_TRANSACTIONS"
    )
    overall_ach, overall_ach_na = safe_ratio(
        post_join_total_revenue, total_target_sum, "ZERO_REVENUE_TARGET_DENOMINATOR"
    )
    overall_rev_var = post_join_total_revenue - total_target_sum
    overall_rev_var_pct, overall_rev_var_na = safe_ratio(
        overall_rev_var, total_target_sum, "ZERO_REVENUE_TARGET_DENOMINATOR"
    )
    overall_ne, overall_ne_na = safe_ratio(
        Decimal(near_expiry_count), Decimal(pre_join_completed_count), "ZERO_COMPLETED_TRANSACTIONS"
    )

    # Dimensional KPI breakdown across 5 required dimensions: month, store_id, region, category, channel
    # Targets exist at (month, store_id) and aggregate validly to month, store_id, and region (via units.csv)
    units_path = config.resolve_source_file(config.reference_files["units"], must_exist=True)
    _, units_rows = read_csv_with_lineage(units_path)
    store_to_region = {r["store_id"].strip().upper(): r["region"].strip().upper() for _, _, r in units_rows}

    targets_by_month: Dict[str, Decimal] = {}
    targets_by_store: Dict[str, Decimal] = {}
    targets_by_region: Dict[str, Decimal] = {}
    for (m_key, s_key), t_val in targets_map.items():
        targets_by_month[m_key] = targets_by_month.get(m_key, Decimal("0")) + t_val
        targets_by_store[s_key] = targets_by_store.get(s_key, Decimal("0")) + t_val
        reg = store_to_region.get(s_key, "UNKNOWN/UNMAPPED")
        targets_by_region[reg] = targets_by_region.get(reg, Decimal("0")) + t_val

    dim_target_lookup: Dict[str, Optional[Dict[str, Decimal]]] = {
        "month": targets_by_month,
        "store_id": targets_by_store,
        "region": targets_by_region,
        "category": None,
        "channel": None,
    }

    dim_rows: List[Dict[str, Any]] = []
    for dim_name in ("month", "store_id", "region", "category", "channel"):
        if dim_name not in df.columns:
            continue
        t_lookup = dim_target_lookup[dim_name]
        dim_series = df[dim_name].fillna("UNKNOWN/UNMAPPED").replace("", "UNKNOWN/UNMAPPED").astype(str)
        df_tmp = df.copy()
        df_tmp["_dim_val"] = dim_series

        sales_groups: Dict[str, pd.DataFrame] = {str(k): g for k, g in df_tmp.groupby("_dim_val", sort=True)}
        all_keys = sorted(set(sales_groups.keys()) | (set(t_lookup.keys()) if t_lookup else set()))

        for grp_key in all_keys:
            if grp_key in sales_groups:
                grp = sales_groups[grp_key]
                tx_cnt = len(grp)
                comp_cnt = int((grp["status"] == "COMPLETED").sum())
                ne_cnt = int(
                    ((grp["status"] == "COMPLETED") & (grp["shelf_days_remaining"] <= config.near_expiry_days_threshold)).sum()
                )
                rev_s = sum(grp["revenue_dec"], Decimal("0"))
                cost_s = sum(grp["cost_dec"], Decimal("0"))
                gp_s = sum(grp["gross_profit_dec"], Decimal("0"))
                cov_status = "HAS_SALES" if comp_cnt > 0 else "ZERO_COMPLETED_SALES"
            else:
                tx_cnt = comp_cnt = ne_cnt = 0
                rev_s = cost_s = gp_s = Decimal("0")
                cov_status = "ZERO_SALES"

            gm_d, gm_d_na = safe_ratio(gp_s, rev_s, "ZERO_REVENUE_DENOMINATOR")
            avg_d, avg_d_na = safe_ratio(rev_s, Decimal(comp_cnt), "ZERO_COMPLETED_TRANSACTIONS")
            ne_d, ne_d_na = safe_ratio(Decimal(ne_cnt), Decimal(comp_cnt), "ZERO_COMPLETED_TRANSACTIONS")

            if t_lookup is not None and grp_key in t_lookup:
                t_val = t_lookup[grp_key]
                var_val = rev_s - t_val
                var_pct, var_pct_na = safe_ratio(var_val, t_val, "ZERO_REVENUE_TARGET_DENOMINATOR")
                ach_d, ach_d_na = safe_ratio(rev_s, t_val, "ZERO_REVENUE_TARGET_DENOMINATOR")
                t_str = _fmt_dec(t_val, 0)
                var_str = _fmt_dec(var_val, 0)
                var_pct_str = _fmt_dec(var_pct, 6)
                ach_str = _fmt_dec(ach_d, 6)
                ach_na = ach_d_na or var_pct_na
            else:
                t_str = var_str = var_pct_str = ach_str = "NA"
                ach_na = f"TARGET_NOT_DEFINED_AT_{dim_name.upper()}_GRAIN"

            dim_rows.append(
                {
                    "dimension": dim_name,
                    "group": grp_key,
                    "sales_coverage_status": cov_status,
                    "tx_count": tx_cnt,
                    "completed_count": comp_cnt,
                    "actual_revenue": _fmt_dec(rev_s, 0),
                    "target_revenue": t_str,
                    "revenue_variance": var_str,
                    "revenue_variance_pct": var_pct_str,
                    "revenue_achievement_rate": ach_str,
                    "target_na_reason": ach_na,
                    "cogs": _fmt_dec(cost_s, 0),
                    "actual_gross_profit": _fmt_dec(gp_s, 0),
                    "target_gross_profit": "NA",
                    "target_gp_na_reason": "NOT_IN_TARGETS_CSV",
                    "gross_margin_total": _fmt_dec(gm_d, 6),
                    "gross_margin_na_reason": gm_d_na,
                    "avg_completed_tx_value": _fmt_dec(avg_d, 2),
                    "avg_tx_na_reason": avg_d_na,
                    "near_expiry_completed_count": ne_cnt,
                    "near_expiry_sales_ratio": _fmt_dec(ne_d, 6),
                    "near_expiry_na_reason": ne_d_na,
                }
            )

    summary_rows = [
        {
            "kpi_name": "total_revenue",
            "value": _fmt_dec(pre_join_total_revenue, 0),
            "target": _fmt_dec(total_target_sum, 0),
            "variance": _fmt_dec(overall_rev_var, 0),
            "variance_pct": _fmt_dec(overall_rev_var_pct, 6),
            "status": "ACHIEVED" if post_join_total_revenue >= total_target_sum else "BELOW_TARGET",
            "numerator": _fmt_dec(pre_join_total_revenue, 0),
            "denominator": "N/A",
            "na_reason": overall_rev_var_na,
            "unit": "VND",
            "formula": "SUM(r)",
            "source_data": "integrated.parquet",
        },
        {
            "kpi_name": "total_cogs",
            "value": _fmt_dec(pre_join_total_cost, 0),
            "target": "NA",
            "variance": "NA",
            "variance_pct": "NA",
            "status": "COMPUTED",
            "numerator": _fmt_dec(pre_join_total_cost, 0),
            "denominator": "N/A",
            "na_reason": "",
            "unit": "VND",
            "formula": "SUM(c), c = quantity * unit_cost nếu COMPLETED ngược lại 0",
            "source_data": "integrated.parquet",
        },
        {
            "kpi_name": "total_gross_profit",
            "value": _fmt_dec(pre_join_total_gp, 0),
            "target": "NA",
            "variance": "NA",
            "variance_pct": "NA",
            "status": "COMPUTED",
            "numerator": _fmt_dec(pre_join_total_gp, 0),
            "denominator": "N/A",
            "na_reason": "TARGET_GROSS_PROFIT_NOT_IN_TARGETS_CSV",
            "unit": "VND",
            "formula": "SUM(g) = SUM(r - c)",
            "source_data": "integrated.parquet",
        },
        {
            "kpi_name": "gross_margin_total",
            "value": _fmt_dec(overall_gm, 6),
            "target": "NA",
            "variance": "NA",
            "variance_pct": "NA",
            "status": "NA" if overall_gm is None else "COMPUTED",
            "numerator": _fmt_dec(pre_join_total_gp, 0),
            "denominator": _fmt_dec(pre_join_total_revenue, 0),
            "na_reason": overall_gm_na,
            "unit": "ratio",
            "formula": "SUM(g) / SUM(r)",
            "source_data": "integrated.parquet",
        },
        {
            "kpi_name": "avg_completed_tx_value",
            "value": _fmt_dec(overall_avg_tx, 2),
            "target": "NA",
            "variance": "NA",
            "variance_pct": "NA",
            "status": "NA" if overall_avg_tx is None else "COMPUTED",
            "numerator": _fmt_dec(pre_join_total_revenue, 0),
            "denominator": str(pre_join_completed_count),
            "na_reason": overall_avg_na,
            "unit": "VND/transaction",
            "formula": "SUM(r) / COUNT(COMPLETED)",
            "source_data": "integrated.parquet",
        },
        {
            "kpi_name": "target_achievement_rate",
            "value": _fmt_dec(overall_ach, 6),
            "target": "1.000000",
            "variance": _fmt_dec(overall_ach - Decimal("1"), 6) if overall_ach is not None else "NA",
            "variance_pct": _fmt_dec(overall_rev_var_pct, 6),
            "status": "NA" if overall_ach is None else ("ACHIEVED" if overall_ach >= Decimal("1") else "BELOW_TARGET"),
            "numerator": _fmt_dec(post_join_total_revenue, 0),
            "denominator": _fmt_dec(total_target_sum, 0),
            "na_reason": overall_ach_na,
            "unit": "ratio",
            "formula": "SUM(r) / SUM(revenue_target)",
            "source_data": "targets.csv LEFT JOIN aggregated integrated.parquet",
        },
        {
            "kpi_name": "near_expiry_sales_ratio",
            "value": _fmt_dec(overall_ne, 6),
            "target": "NA",
            "variance": "NA",
            "variance_pct": "NA",
            "status": "NA" if overall_ne is None else "COMPUTED",
            "numerator": str(near_expiry_count),
            "denominator": str(pre_join_completed_count),
            "na_reason": overall_ne_na,
            "unit": "ratio",
            "formula": f"COUNT(COMPLETED & shelf_days_remaining <= {config.near_expiry_days_threshold}) / COUNT(COMPLETED)",
            "source_data": "integrated.parquet",
        },
    ]

    summary_df = pd.DataFrame(summary_rows)
    summary_df.to_csv(out_dir / "kpi_summary.csv", index=False, encoding="utf-8")
    summary_df.to_csv(out_dir / "kpi_results.csv", index=False, encoding="utf-8")
    pd.DataFrame(monthly_store_rows).to_csv(out_dir / "kpi_monthly_store.csv", index=False, encoding="utf-8")
    pd.DataFrame(dim_rows).to_csv(out_dir / "kpi_by_dimensions.csv", index=False, encoding="utf-8")

    with open(out_dir / "kpi_registry.json", "w", encoding="utf-8") as fh:
        json.dump(registry, fh, ensure_ascii=False, indent=2)

    reconciliation = {
        "run_id": run_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "validation_status": STATUS_VALIDATED,
        "pre_join_tx_count": pre_join_tx_count,
        "post_join_tx_count_in_targets": post_join_tx_count,
        "unmatched_sales_tx_count": unmatched_tx_count,
        "pre_join_total_revenue": _fmt_dec(pre_join_total_revenue, 0),
        "post_join_total_revenue_in_targets": _fmt_dec(post_join_total_revenue, 0),
        "unmatched_sales_revenue": _fmt_dec(unmatched_rev, 0),
        "total_revenue_target_sum": _fmt_dec(total_target_sum, 0),
        "target_store_month_cells": len(targets_map),
        "zero_sales_target_cells": zero_sales_target_cells,
        "sales_without_target_cells": len(sales_without_target_keys),
        "zero_denominator_cases_count": len(zero_denom_cells),
        "reconciliation_passed": True,
    }
    with open(out_dir / "kpi_reconciliation.json", "w", encoding="utf-8") as fh:
        json.dump(reconciliation, fh, ensure_ascii=False, indent=2)

    if dq_logger:
        dq_logger.info(
            "KPI Engine %s: revenue=%s, gp=%s, target=%s, zero_sales_cells=%d",
            STATUS_VALIDATED,
            _fmt_dec(pre_join_total_revenue, 0),
            _fmt_dec(pre_join_total_gp, 0),
            _fmt_dec(total_target_sum, 0),
            zero_sales_target_cells,
        )

    return {
        "summary": summary_rows,
        "reconciliation": reconciliation,
        "registry": registry,
    }
