"""Centralized Vietnamese Localization & Terminology Standard for FRESHFOOD_ANALYTICS_AGENT.

Presentation-layer glossary ONLY:
- Never renames Python variables, functions, CSV columns, JSON keys, or data filenames.
- Single source of truth for Vietnamese KPI names, chart titles, axes, tooltips,
  navigation menu labels, governance status badges, and report section titles.
"""

from __future__ import annotations

from typing import Any, Dict

import pandas as pd

# =============================================================================
# 1. STANDARD TERMINOLOGY GLOSSARY (A: Financial, B: Analytics, C: Governance)
# =============================================================================
FINANCIAL_TERMS: Dict[str, str] = {
    "Revenue": "Doanh thu",
    "Actual Revenue": "Doanh thu thực tế",
    "Target Revenue": "Doanh thu mục tiêu",
    "Revenue Variance": "Chênh lệch doanh thu",
    "Revenue Achievement": "Tỷ lệ hoàn thành mục tiêu doanh thu",
    "COGS": "Giá vốn hàng bán",
    "Gross Profit": "Lợi nhuận gộp",
    "Gross Margin": "Biên lợi nhuận gộp",
    "Aggregate Gross Margin": "Biên lợi nhuận gộp tổng hợp",
    "Transaction-level Gross Margin": "Biên lợi nhuận gộp cấp giao dịch",
    "Average Transaction Value": "Giá trị giao dịch trung bình",
    "Discount Rate": "Tỷ lệ giảm giá",
    "Average Discount Rate": "Tỷ lệ giảm giá trung bình",
}

ANALYTICS_TERMS: Dict[str, str] = {
    "Data Ingestion": "Tiếp nhận dữ liệu",
    "Data Profiling": "Khảo sát dữ liệu",
    "Data Cleaning": "Làm sạch dữ liệu",
    "Data Validation": "Kiểm định dữ liệu",
    "Data Integration": "Tích hợp dữ liệu",
    "Exploratory Data Analysis": "Phân tích khám phá dữ liệu",
    "EDA": "Phân tích khám phá dữ liệu (EDA)",
    "KPI Dashboard": "Bảng điều khiển chỉ số KPI",
    "Diagnostic Analysis": "Phân tích chẩn đoán",
    "Data Quality": "Chất lượng dữ liệu",
    "Data Dictionary": "Từ điển dữ liệu",
    "Data Reconciliation": "Đối soát dữ liệu",
    "Outlier": "Giá trị ngoại lai",
    "Duplicate": "Bản ghi trùng lặp",
    "Missing Value": "Giá trị thiếu",
    "Quarantine": "Dữ liệu cách ly",
    "Clean Data": "Dữ liệu sạch",
    "Correlation": "Tương quan",
    "Forecasting": "Dự báo",
    "Data Source": "Nguồn dữ liệu",
}

GOVERNANCE_TERMS: Dict[str, str] = {
    "Human Approval": "Phê duyệt của con người",
    "Human-in-the-Loop": "Cơ chế con người tham gia kiểm soát",
    "Checkpoint": "Điểm kiểm duyệt",
    "Pending": "Đang chờ phê duyệt",
    "Approved": "Đã phê duyệt",
    "Rejected": "Bị từ chối",
    "Released": "Đã phát hành",
    "Draft Report": "Báo cáo dự thảo",
    "Executive Summary": "Tóm tắt điều hành",
    "Evidence": "Bằng chứng dữ liệu",
    "Inference": "Nhận định suy luận",
    "Recommendation": "Khuyến nghị",
    "Pipeline Status": "Trạng thái quy trình",
    "Run History": "Lịch sử chạy hệ thống",
}

# =============================================================================
# 2. SIDEBAR MENU & NAVIGATION LABELS (11 STANDARD VIETNAMESE PAGES)
# =============================================================================
SIDEBAR_BRAND_SUBTITLE_VI = "Nền tảng Phân tích Kinh doanh"

MENU_GROUP_LABELS_VI: Dict[str, str] = {
    "overview": "TỔNG QUAN",
    "data": "DỮ LIỆU & CHẤT LƯỢNG",
    "analytics": "PHÂN TÍCH & CHỈ SỐ KINH DOANH",
    "governance": "QUẢN TRỊ & BÁO CÁO",
}

MENU_LABELS_VI: Dict[str, str] = {
    "overview": "Tổng quan",
    "ingestion": "Tiếp nhận dữ liệu",
    "profiling": "Khảo sát dữ liệu",
    "cleaning": "Làm sạch dữ liệu",
    "integration": "Tích hợp dữ liệu",
    "eda": "Phân tích khám phá dữ liệu",
    "kpi": "Bảng điều khiển chỉ số KPI",
    "diagnostic": "Phân tích chẩn đoán",
    "approval": "Phê duyệt của con người",
    "reports": "Báo cáo",
    "history": "Lịch sử chạy hệ thống",
}

CHECKPOINT_NAMES_VI: Dict[str, str] = {
    "CP1": "Khảo sát dữ liệu và cấu trúc lược đồ",
    "CP2": "Làm sạch và kiểm định dữ liệu",
    "CP3": "Tích hợp và phân tích khám phá dữ liệu (EDA)",
    "CP4": "Chỉ số KPI và phân tích chẩn đoán",
    "CP5": "Báo cáo điều hành cuối cùng",
}

CHECKPOINT_SHORT_SUB_VI: Dict[str, str] = {
    "CP1": "Cấu trúc & mã băm SHA-256",
    "CP2": "Đối soát & dữ liệu cách ly",
    "CP3": "Tích hợp & khám phá (EDA)",
    "CP4": "KPI chuẩn xác & chẩn đoán Q3–Q4",
    "CP5": "Phê duyệt phát hành báo cáo",
}

# =============================================================================
# 3. KPI DISPLAY LABELS (MAPPED FROM BACKEND kpi_name KEYS)
# =============================================================================
KPI_LABELS_VI: Dict[str, str] = {
    "total_revenue": "Doanh thu thực tế",
    "target_revenue": "Doanh thu mục tiêu",
    "revenue_variance": "Chênh lệch doanh thu so với mục tiêu",
    "target_achievement_rate": "Tỷ lệ hoàn thành mục tiêu doanh thu",
    "total_cogs": "Giá vốn hàng bán",
    "total_gross_profit": "Lợi nhuận gộp",
    "gross_margin_total": "Biên lợi nhuận gộp",
    "avg_completed_tx_value": "Giá trị giao dịch trung bình",
    "near_expiry_sales_ratio": "Tỷ lệ giao dịch có hàng cận hạn",
    "clean_tx_count": "Tổng số giao dịch sạch",
    "completed_tx_count": "Số giao dịch hoàn tất",
    "mean_discount_rate": "Tỷ lệ giảm giá trung bình",
}

# =============================================================================
# 4. STANDARDIZED CHART TITLES (SECTION 3)
# =============================================================================
CHART_TITLES_VI: Dict[str, str] = {
    "monthly_revenue_trend": "Xu hướng doanh thu theo tháng",
    "monthly_revenue_vs_target": "Doanh thu thực tế và mục tiêu theo tháng",
    "revenue_by_region": "Doanh thu theo khu vực",
    "revenue_by_category": "Doanh thu theo nhóm hàng",
    "revenue_by_channel": "Doanh thu theo kênh bán",
    "gross_profit_by_month": "Lợi nhuận gộp theo tháng",
    "gross_margin_trend": "Xu hướng biên lợi nhuận gộp theo tháng",
    "gross_margin_by_channel": "Biên lợi nhuận gộp theo kênh bán",
    "gp_change_by_channel": "Biến động lợi nhuận gộp theo kênh bán",
    "gp_change_by_region": "Biến động lợi nhuận gộp theo khu vực",
    "gp_change_by_category": "Biến động lợi nhuận gộp theo nhóm hàng",
    "gp_change_by_store": "Biến động lợi nhuận gộp theo cửa hàng",
    "gp_change_by_product": "Biến động lợi nhuận gộp theo sản phẩm",
    "gp_change_by_segment": "Biến động lợi nhuận gộp theo phân khúc khách hàng",
    "gp_change_by_expiry": "Biến động lợi nhuận gộp theo nhóm hạn sử dụng",
    "near_expiry_vs_standard_margin": "So sánh biên lợi nhuận gộp giữa hàng cận hạn và hàng tiêu chuẩn",
    "discount_vs_gross_margin": "Mối tương quan giữa tỷ lệ giảm giá và biên lợi nhuận gộp",
    "transaction_distribution": "Phân bố giao dịch",
    "quantity_by_category": "Số lượng sản phẩm theo nhóm hàng",
    "shelf_days_distribution": "Phân bố số ngày còn hạn sử dụng",
    "correlation_heatmap": "Bản đồ nhiệt tương quan giữa các biến số",
    "data_quality_composition": "Phân bố dữ liệu sạch, dữ liệu cách ly và bản ghi trùng lặp",
    "error_breakdown": "Phân bổ lỗi chất lượng dữ liệu",
}

# =============================================================================
# 5. DIMENSION, VARIABLE & STATUS DISPLAY MAPPINGS (PRESENTATION ONLY)
# =============================================================================
DIMENSION_LABELS_VI: Dict[str, str] = {
    "month": "Tháng",
    "store_id": "Cửa hàng",
    "region": "Khu vực",
    "category": "Nhóm hàng",
    "channel": "Kênh bán",
    "product_id": "Sản phẩm",
    "segment": "Phân khúc khách hàng",
    "expiry_group": "Nhóm hạn sử dụng",
}

CATEGORY_VALUES_VI: Dict[str, str] = {
    "VEGETABLE": "Rau củ (VEGETABLE)",
    "FRUIT": "Trái cây (FRUIT)",
    "MEAT": "Thịt tươi (MEAT)",
    "DAIRY": "Sữa & chế phẩm (DAIRY)",
}

REGION_VALUES_VI: Dict[str, str] = {
    "BAC": "Miền Bắc (BAC)",
    "TRUNG": "Miền Trung (TRUNG)",
    "NAM": "Miền Nam (NAM)",
}

CHANNEL_VALUES_VI: Dict[str, str] = {
    "STORE": "Cửa hàng (STORE)",
    "APP": "Ứng dụng (APP)",
    "PHONE": "Điện thoại (PHONE)",
}

SEGMENT_VALUES_VI: Dict[str, str] = {
    "NEW": "Khách hàng mới (NEW)",
    "REGULAR": "Khách hàng thường xuyên (REGULAR)",
    "PRIORITY": "Khách hàng ưu tiên (PRIORITY)",
}

EXPIRY_VALUES_VI: Dict[str, str] = {
    "NEAR_EXPIRY_LE_3": "Hàng cận hạn (<= 3 ngày)",
    "STANDARD_GT_3": "Hàng tiêu chuẩn (> 3 ngày)",
}

SCOPE_VALUES_VI: Dict[str, str] = {
    "FULL_YEAR_2025": "Cả năm 2025",
    "Q3_2025_SAME_STORES": "Quý 3/2025 (30 cửa hàng chung)",
    "Q4_2025_SAME_STORES": "Quý 4/2025 (30 cửa hàng chung)",
    "CATEGORY:DAIRY": "Nhóm Sữa (DAIRY)",
    "CATEGORY:FRUIT": "Nhóm Trái cây (FRUIT)",
    "CATEGORY:MEAT": "Nhóm Thịt tươi (MEAT)",
    "CATEGORY:VEGETABLE": "Nhóm Rau củ (VEGETABLE)",
}

VARIABLE_LABELS_VI: Dict[str, str] = {
    "quantity": "Số lượng sản phẩm",
    "unit_price_num": "Đơn giá bán",
    "unit_cost_num": "Đơn giá vốn",
    "discount_rate_num": "Tỷ lệ giảm giá",
    "shelf_days_remaining": "Số ngày còn hạn",
    "revenue_num": "Doanh thu giao dịch",
    "gross_profit_num": "Lợi nhuận gộp giao dịch",
    "tx_gross_margin": "Biên lợi nhuận gộp cấp giao dịch",
    "event_count": "Số sự kiện phản hồi",
    "event_score_mean": "Điểm sự kiện trung bình",
}

STATUS_LABELS_VI: Dict[str, str] = {
    "PENDING": "Đang chờ phê duyệt",
    "PENDING APPROVAL": "Đang chờ phê duyệt",
    "APPROVED": "Đã phê duyệt",
    "REJECTED": "Bị từ chối",
    "STALE": "Cần chạy lại (STALE)",
    "RELEASED": "Đã phát hành",
    "DRAFT": "Báo cáo dự thảo",
    "DRAFT – NOT APPROVED": "Báo cáo dự thảo – Chưa phê duyệt",
    "DRAFT_NOT_APPROVED": "Báo cáo dự thảo – Chưa phê duyệt",
    "VERIFIED": "Đã xác minh",
    "VALID": "Hợp lệ",
    "VALIDATED": "Đã kiểm định",
    "INVALID": "Không hợp lệ",
    "COMPLETED": "Hoàn tất",
    "CANCELLED": "Đã hủy",
    "RETURNED": "Hoàn trả",
    "ACHIEVED": "Đạt mục tiêu",
    "BELOW_TARGET": "Thấp hơn mục tiêu",
    "PASS": "Đạt",
    "FAILED": "Không đạt",
    "0 FAN-OUT": "Không phát sinh nhân bản dòng",
    "NOT_STARTED": "Chưa khởi chạy",
    "NOT_GENERATED": "Chưa khởi tạo",
    "ACTIVE": "Đang hoạt động",
    "ENDED": "Đã kết thúc",
    "READY": "Sẵn sàng",
    "APPROVED_AWAITING_RELEASE": "Đã phê duyệt – Chờ phát hành",
    "STOPPED_AT_CP1": "Đang chờ phê duyệt CP1",
    "STOPPED_AT_CP2": "Đang chờ phê duyệt CP2",
    "STOPPED_AT_CP3": "Đang chờ phê duyệt CP3",
    "STOPPED_AT_CP4": "Đang chờ phê duyệt CP4",
    "STOPPED_AT_CP5": "Đang chờ phê duyệt CP5",
    "HALTED_ON_ERROR": "Đã dừng do lỗi",
    "INFO": "Thông tin",
}


def translate_status_vi(status_code: Any) -> str:
    """Translate a canonical backend status code to standardized Vietnamese display text."""
    raw = str(status_code or "").strip()
    if not raw:
        return "Chưa xác định"
    up = raw.upper()
    if up in STATUS_LABELS_VI:
        return STATUS_LABELS_VI[up]
    if up.startswith("READY_AFTER_"):
        cp = up.replace("READY_AFTER_", "")
        return f"Sẵn sàng chạy bước sau {cp}"
    return raw


def translate_group_value_vi(dimension: str, value: Any) -> str:
    """Translate a categorical code for Vietnamese chart labels without altering backend values."""
    s = str(value or "").strip()
    if dimension == "category":
        return CATEGORY_VALUES_VI.get(s, s)
    if dimension == "region":
        return REGION_VALUES_VI.get(s, s)
    if dimension == "channel":
        return CHANNEL_VALUES_VI.get(s, s)
    if dimension == "segment":
        return SEGMENT_VALUES_VI.get(s, s)
    if dimension == "expiry_group":
        return EXPIRY_VALUES_VI.get(s, s)
    if dimension == "scope":
        if s in SCOPE_VALUES_VI:
            return SCOPE_VALUES_VI[s]
        if s.startswith("CATEGORY:"):
            cat = s.split(":", 1)[1]
            return f"Nhóm hàng: {CATEGORY_VALUES_VI.get(cat, cat)}"
    return s


def localize_dataframe_columns(df: pd.DataFrame, col_map: Dict[str, str]) -> pd.DataFrame:
    """Return a display copy of a DataFrame with Vietnamese column headings (never modifies source)."""
    if df is None or df.empty:
        return df
    rename_dict = {k: v for k, v in col_map.items() if k in df.columns}
    return df.rename(columns=rename_dict)
