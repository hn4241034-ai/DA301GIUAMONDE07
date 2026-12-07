# SKILL 2: `eda_analysis`

**Đường dẫn:** `FRESHFOOD_ANALYTICS_AGENT/skills/eda_analysis/SKILL.md`  
**Giai đoạn phụ trách:** `6. EDA` → *(CP3: Duyệt kết quả EDA và giả thuyết)*  
**Động cơ thực thi:** Python (`pandas`, `numpy`, `scipy`, `matplotlib`, `seaborn`, `plotly`) – tuyệt đối không ước lượng thống kê bằng LLM.

---

## 1. Mục tiêu

Khám phá toàn diện dữ liệu sạch đã hợp nhất của **Tươi Mỗi Ngày** bằng Python: tính thống kê mô tả, phân tích phân phối, tạo đầy đủ 4 nhóm biểu đồ (**histogram, boxplot, line chart, scatter plot**), phân tích tương quan, phát hiện và điều tra chuyên sâu các ngoại lai (không xóa), từ đó xây dựng danh sách **giả thuyết có thể kiểm chứng** phục vụ phân tích KPI và chẩn đoán Q3–Q4.

---

## 2. Input

| Đầu vào | Đường dẫn / Kiểu | Mô tả |
|---|---|---|
| `integrated_data_path` | `data/processed/integrated.parquet` | Tập dữ liệu sạch hợp nhất đã vượt qua `CP2`. |
| `context_path` | `data/reference/context.csv` *(tùy chọn cấp tháng–cửa hàng)* | `promo_index`, `operating_days` để khảo sát bối cảnh ở cấp `(month, store_id)`. |
| `std_ddof` | Integer (`1` hoặc `0`, mặc định `1`) | Quy ước độ lệch chuẩn bắt buộc công bố rõ và dùng nhất quán trên toàn bộ báo cáo EDA. |
| `near_expiry_days` | Integer (`3`) | Ngưỡng phân tách giao dịch cận hạn `shelf_days_remaining <= 3`. |

---

## 3. Output

| Tệp đầu ra | Vị trí | Nội dung bắt buộc |
|---|---|---|
| `eda_stats.json` | `data/processed/eda_stats.json` | Thống kê mô tả đầy đủ (`count`, `missing`, `mean`, `std` kèm `ddof`, `min`, `Q1`, `median`, `Q3`, `max`, độ lệch skewness) cho các biến định lượng và tần suất cho biến phân loại. |
| `eda_correlations.csv` | `data/processed/eda_correlations.csv` | Bảng hệ số tương quan giữa các cặp biến trên tập `COMPLETED`, bắt buộc có cột `valid_pair_count_N` và phương pháp tính. |
| `eda_outliers_investigation.json` | `data/processed/eda_outliers_investigation.json` | Hồ sơ điều tra các giao dịch ngoại lai (phân bố theo cửa hàng, sản phẩm, kênh, nhóm hàng; đánh giá tác động đến mean vs median; xác nhận **không xóa**). |
| Bộ 4 nhóm biểu đồ | `reports/charts/` | `hist_*.png` (Histogram phân phối `quantity`, `unit_price`, `discount_rate`, `shelf_days_remaining`), `box_*.png` (Boxplot theo `category`/`channel`/`region` để soi ngoại lai), `line_*.png` (Line chart xu hướng giao dịch, doanh thu, tỷ trọng cận hạn theo tháng 01–12/2025), `scatter_*.png` (Scatter plot `shelf_days_remaining` vs `discount_rate` / biên từng giao dịch / `event_score_mean`). |
| `eda_report.md` | `reports/eda_report.md` | Báo cáo EDA tổng hợp kèm **Danh sách giả thuyết có thể kiểm chứng** trình duyệt tại `CP3`. |

---

## 4. Cách gọi (Invocation)

### Cách gọi từ AI Agent Orchestrator
```json
{
  "skill": "eda_analysis",
  "inputs": {
    "integrated_data_path": "data/processed/integrated.parquet",
    "context_path": "../context.csv",
    "std_ddof": 1,
    "charts_dir": "reports/charts/",
    "output_dir": "data/processed/",
    "report_path": "reports/eda_report.md"
  }
}
```

### Cách gọi qua Python CLI (dự kiến triển khai ở Task 2)
```bash
python -m src.eda_analysis --input data/processed/integrated.parquet --ddof 1 --charts-dir reports/charts --out-report reports/eda_report.md
```

---

## 5. Quy tắc bắt buộc

1. **Tính toàn bộ trên dữ liệu thật bằng Python:** Chạy trên 100% tập sạch 2025, không lấy mẫu nhỏ thay thế, không bịa số liệu cho biểu đồ.
2. **Không tự động xóa ngoại lai:** Phát hiện bằng quy tắc định lượng (IQR / phân vị cao) và điều tra bản chất giao dịch (ví dụ đơn hàng số lượng lớn ở nhóm `PRIORITY` hay cửa hàng lớn), giữ nguyên 100% bản ghi hợp lệ.
3. **Phân biệt rõ `gross_margin` từng giao dịch với biên lợi nhuận tổng:** Biên giao dịch `g / r` (khi `r > 0`, ngược lại `NA`) chỉ dùng cho EDA/tương quan, không lấy trung bình để thay cho biên lợi nhuận tổng `SUM(g) / SUM(r)`.
4. **Minh bạch tương quan và độ lệch chuẩn:** Công bố rõ `ddof` nhất quán; tính tương quan trên toàn bộ giao dịch `COMPLETED` có đủ 2 giá trị hợp lệ và luôn công bố số cặp hợp lệ `N`.
5. **Tôn trọng giới hạn dữ liệu khi lập giả thuyết:** Giả thuyết đề xuất chỉ được phép liên quan đến các biến thực có (`shelf_days_remaining`, `discount_rate`, `unit_price`, `unit_cost`, `category`, `channel`, `store_id`, `region`, `segment`, `event_score_mean`, `promo_index`). **Tuyệt đối không đặt giả thuyết kết luận về tỷ lệ hủy hàng hay vòng quay kho** vì không có dữ liệu tồn kho/nhập hàng/hủy hàng.
6. **Ghi log đầy đủ** vào `logs/pipeline_execution.jsonl`.

---

## 6. Điều kiện kiểm tra (Validation & HITL Gate `CP3`)

- Đã có bản ghi `CP2 == APPROVE` và `integrated.parquet` tồn tại hợp lệ.
- Sinh đủ cả 4 loại biểu đồ bắt buộc (**histogram, boxplot, line chart, scatter plot**) lưu thành tệp ảnh/tương tác thật trong `reports/charts/`.
- Mọi bảng thống kê đều công bố `ddof`; mọi hệ số tương quan đều có `valid_pair_count_N`.
- Mọi giả thuyết trong `reports/eda_report.md` đều nêu rõ *biến kiểm chứng*, *chiều dự kiến* và *tiêu chí bác bỏ/xác nhận*.
- **Cổng chặn `CP3`:** Dừng trình người dùng duyệt kết quả EDA và danh sách giả thuyết trước khi chạy `kpi_engine` và `diagnostic_analysis`.

---

## 7. Xử lý lỗi

| Mã lỗi | Nguyên nhân | Hành động bắt buộc |
|---|---|---|
| `ERR_CP2_NOT_APPROVED` | Chưa có phê duyệt `CP2` trong `logs/hitl_approvals.jsonl`. | **HALT tức thì**, từ chối chạy EDA. |
| `ERR_ZERO_VARIANCE_CORR` | Biến hằng số (phương sai = 0) hoặc `N < 2` khi tính tương quan. | Trả về `NA` kèm giải thích và `valid_pair_count_N`; không ép thành `0`. |
| `ERR_ZERO_REVENUE_TX` | Giao dịch `COMPLETED` có doanh thu `r == 0` khi tính biên giao dịch. | Gán `tx_gross_margin = NA`, ghi log số lượng trường hợp; không chia cho `0`. |
| `ERR_CHART_RENDER_FAIL` | Lỗi xuất tệp biểu đồ (thiếu thư viện hoặc đường dẫn). | Ghi log `ERROR`, không báo hoàn thành EDA cho đến khi tạo đủ 4 nhóm biểu đồ hợp lệ. |
| `ERR_MISSING_DIM_COLUMN` | Thiếu cột chiều (ví dụ `region` khi thiếu `units.csv`). | Ghi cảnh báo rõ chiều bị thiếu, không tự tạo cột giả, báo lên `CP3` để con người quyết định. |
