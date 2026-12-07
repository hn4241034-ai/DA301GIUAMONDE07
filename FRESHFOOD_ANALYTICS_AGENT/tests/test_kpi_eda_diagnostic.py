"""Pytest suite for KPI Engine (Decimal, ROUND_HALF_UP, zero denominator, targets LEFT JOIN), EDA & Diagnostic."""

from __future__ import annotations

from decimal import Decimal

import pandas as pd
import pytest

from src.data_preparation import run_cleaning, run_integration
from src.diagnostic_analysis import (
    DecompositionReconciliationError,
    decompose_gross_profit_by_dimension,
    run_diagnostic_analysis,
)
from src.eda_analysis import compute_pairwise_correlation, run_eda_analysis
from src.kpi_engine import (
    compute_transaction_financials_df,
    compute_transaction_revenue,
    round_half_up_vnd,
    run_kpi_engine,
    safe_ratio,
)


def test_11_zero_denominator_returns_na_with_reason():
    val, reason = safe_ratio(Decimal("1000"), Decimal("0"), "ZERO_REVENUE_DENOMINATOR")
    assert val is None
    assert reason == "ZERO_REVENUE_DENOMINATOR"


def test_12_decimal_rounding_avoids_float_error():
    # Binary float 100100 * (1 - 0.15) can exhibit precision drift; Decimal stays exact
    rev = compute_transaction_revenue("COMPLETED", 3, Decimal("33333.5"), Decimal("0.0"))
    assert rev == Decimal("100001")
    # CANCELLED and RETURNED must recognize 0 revenue
    assert compute_transaction_revenue("CANCELLED", 5, Decimal("50000"), Decimal("0.0")) == Decimal("0")
    assert compute_transaction_revenue("RETURNED", 5, Decimal("50000"), Decimal("0.0")) == Decimal("0")


def test_13_round_half_up_exact_behavior():
    # Python's built-in round(10.5) == 10 (ROUND_HALF_EVEN), but DE07 mandates ROUND_HALF_UP: 10.5 -> 11!
    assert round_half_up_vnd(Decimal("10.5")) == Decimal("11")
    assert round_half_up_vnd(Decimal("11.5")) == Decimal("12")
    assert round_half_up_vnd(Decimal("10.499999")) == Decimal("10")
    assert compute_transaction_revenue("COMPLETED", 1, Decimal("21"), Decimal("0.5")) == Decimal("11")


def test_14_gp_decomposition_reconciliation_and_mismatch_error(synthetic_env):
    cfg = synthetic_env["config"]
    run_cleaning(cfg, run_id="TEST-14-CL")
    run_integration(cfg, run_id="TEST-14-IN")
    run_kpi_engine(cfg, run_id="TEST-14-KPI")
    diag = run_diagnostic_analysis(cfg, run_id="TEST-14-DIAG")

    decomp = diag["decomposition"]
    total_delta = Decimal(decomp["total_delta_gross_profit"])
    for dim in ("store_id", "category", "product_id", "region", "channel", "segment", "expiry_group"):
        d = decomp["decompositions"][dim]
        assert d["reconciled"] is True
        assert d["reconciliation_diff"] == "0"
        assert Decimal(d["sum_group_deltas"]) == total_delta

    # Verify DecompositionReconciliationError is raised if total_delta doesn't match
    df = compute_transaction_financials_df(pd.read_parquet(cfg.processed_dir / "integrated.parquet"))
    q3 = df[df["month"].isin(cfg.q3_months)]
    q4 = df[df["month"].isin(cfg.q4_months)]
    with pytest.raises(DecompositionReconciliationError):
        decompose_gross_profit_by_dimension(q3, q4, "category", total_delta + Decimal("1"))


def test_25_targets_base_table_preserves_zero_sales_store_months(synthetic_env):
    cfg = synthetic_env["config"]
    run_cleaning(cfg, run_id="TEST-25-CL")
    run_integration(cfg, run_id="TEST-25-IN")
    res = run_kpi_engine(cfg, run_id="TEST-25-KPI")
    ms = pd.read_csv(cfg.processed_dir / "kpi_monthly_store.csv", dtype=str, keep_default_na=False)

    # 2025-08 U002 has a target (200,000) but ZERO sales -> must be preserved as ZERO_SALES with NA margins
    zero_row = ms[(ms["month"] == "2025-08") & (ms["store_id"] == "U002")].iloc[0]
    assert zero_row["sales_coverage_status"] == "ZERO_SALES"
    assert zero_row["total_revenue"] == "0"
    assert zero_row["revenue_target"] == "200000"
    assert zero_row["gross_margin_total"] == "NA"
    assert zero_row["gross_margin_na_reason"] == "ZERO_REVENUE_DENOMINATOR"
    assert res["reconciliation"]["zero_sales_target_cells"] == 1
    assert res["reconciliation"]["reconciliation_passed"] is True


def test_26_eda_distinguishes_tx_gm_vs_agg_gm_and_preserves_outliers(synthetic_env):
    cfg = synthetic_env["config"]
    run_cleaning(cfg, run_id="TEST-26-CL")
    run_integration(cfg, run_id="TEST-26-IN")
    eda = run_eda_analysis(cfg, run_id="TEST-26-EDA", generate_charts=True)

    assert eda["outlier_investigation"]["outliers_deleted"] == 0
    assert eda["std_ddof_convention"] == 1
    assert "aggregate_gross_margin_SUM_g_div_SUM_r" in eda["gross_margin_comparison"]
    assert "mean_per_transaction_tx_gross_margin" in eda["gross_margin_comparison"]
    assert eda["near_expiry_analysis"]["valid_denominator_count"] == eda["completed_rows_total"]
    assert len(eda["charts_generated"]) == 4

    # Test insufficient pairs returns NA in correlation helper
    tiny = pd.DataFrame({"a": [1.0], "b": [2.0]})
    c = compute_pairwise_correlation(tiny, "a", "b")
    assert c["pearson_r"] == "NA"
    assert c["valid_pair_count_N"] == 1


def test_30_integration_verifies_zero_quarantine_zero_replay_and_audit_fields(synthetic_env):
    cfg = synthetic_env["config"]
    run_cleaning(cfg, run_id="TEST-30-CL")
    audit = run_integration(cfg, run_id="TEST-30-IN")
    assert audit["quarantine_records_resurrected"] == 0
    assert audit["duplicate_record_ids_in_integrated"] == 0
    assert audit["non_2025_or_replay_rows_in_integrated"] == 0
    assert audit["unmapped_units"] == 0
    assert audit["unmapped_items"] == 0
    assert audit["unmapped_parties"] == 0
    assert audit["event_score_mean_na_for_zero_events_verified"] is True


def test_31_eda_charts_include_metadata_scope_units_and_report_traceability(synthetic_env):
    cfg = synthetic_env["config"]
    run_cleaning(cfg, run_id="TEST-31-CL")
    run_integration(cfg, run_id="TEST-31-IN")
    eda = run_eda_analysis(cfg, run_id="TEST-31-EDA", generate_charts=True)
    assert len(eda["charts_generated"]) == 4
    for ch in eda["charts_generated"]:
        assert ch["title"]
        assert ch["unit"]
        assert ch["scope"]
        assert ch["interpretation"]
        assert (cfg.charts_dir / ch["filename"]).exists()
    rep_text = (cfg.reports_dir / "eda_report.md").read_text(encoding="utf-8")
    assert "TEST-31-EDA" in rep_text
    assert "integrated.parquet" in rep_text


def test_32_kpi_by_dimensions_includes_all_5_dimensions_and_cogs_variance(synthetic_env):
    cfg = synthetic_env["config"]
    run_cleaning(cfg, run_id="TEST-32-CL")
    run_integration(cfg, run_id="TEST-32-IN")
    run_kpi_engine(cfg, run_id="TEST-32-KPI")

    summary = pd.read_csv(cfg.processed_dir / "kpi_summary.csv", dtype=str, keep_default_na=False)
    assert "total_cogs" in set(summary["kpi_name"])
    assert "variance_pct" in summary.columns

    dims = pd.read_csv(cfg.processed_dir / "kpi_by_dimensions.csv", dtype=str, keep_default_na=False)
    assert set(dims["dimension"]) == {"month", "store_id", "region", "category", "channel"}
    # Category has no target -> must be NA with explicit na_reason
    cat_rows = dims[dims["dimension"] == "category"]
    assert (cat_rows["target_revenue"] == "NA").all()
    assert (cat_rows["target_na_reason"] == "TARGET_NOT_DEFINED_AT_CATEGORY_GRAIN").all()


def test_33_diagnostic_includes_period_tx_counts_cogs_near_expiry_and_evidence_vs_inference(synthetic_env):
    cfg = synthetic_env["config"]
    run_cleaning(cfg, run_id="TEST-33-CL")
    run_integration(cfg, run_id="TEST-33-IN")
    run_kpi_engine(cfg, run_id="TEST-33-KPI")
    diag = run_diagnostic_analysis(cfg, run_id="TEST-33-DIAG")

    scope = diag["decomposition"]["same_store_scope"]
    assert scope["q3_completed_tx_count"] > 0
    assert scope["q4_completed_tx_count"] > 0

    ne = pd.read_csv(cfg.processed_dir / "diagnostic_near_expiry.csv", dtype=str, keep_default_na=False)
    assert "total_cogs" in ne.columns
    assert "scope_completed_denominator" in ne.columns
    assert "shelf_days_missing_rate" in ne.columns
    assert {"FULL_YEAR_2025", "Q3_2025_SAME_STORES", "Q4_2025_SAME_STORES"}.issubset(set(ne["scope"]))

    md_text = (cfg.reports_dir / "diagnostic_summary.md").read_text(encoding="utf-8")
    assert "**Evidence:**" in md_text
    assert "**Inference:**" in md_text


