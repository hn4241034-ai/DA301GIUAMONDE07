# SKILL 3: `kpi_engine`

**Đường dẫn:** `FRESHFOOD_ANALYTICS_AGENT/skills/kpi_engine/SKILL.md`  
**Giai đoạn phụ trách:** `7. KPI Calculation` (và trình duyệt chung tại `CP4`)  
**Động cơ thực thi:** Python (`decimal.Decimal` với `ROUND_HALF_UP`, `pandas`) – tuyệt đối không dùng LLM tính toán.

---

## 1. Mục tiêu

Đọc và quản lý tập trung toàn bộ định nghĩa KPI từ `DATA_DICTIONARY.md` (công thức, đơn vị tính, cấp dữ liệu/grain, quy tắc làm tròn và mẫu số), thực thi tính toán chính xác bằng Python trên toàn bộ tập sạch lịch sử, kiểm soát chặt mọi trường hợp mẫu số bằng `0` và lưu kết quả KPI thành các bảng có thể đối soát trực tiếp.

---

## 2. Input

| Đầu vào | Đường dẫn / Kiểu | Mô tả |
|---|---|---|
| `data_dictionary_path` | `data/reference/DATA_DICTIONARY.md` *(hoặc đường dẫn xác nhận từ `DATA_DICTIONARY (1).md`)* | Nguồn sự thật duy nhất (Single Source of Truth) về công thức KPI, quy ước ghi nhận và làm tròn. **Không tự tạo KPI nếu chưa có tài liệu này.** |
| `integrated_data_path` | `data/processed/integrated.parquet` | Tập giao dịch sạch đã hợp nhất năm 2025. |
| `targets_path` | `data/reference/targets.csv` | Bảng chỉ tiêu doanh thu cấp `(month, store_id)` năm 2025 (`revenue_target >= 0`). |
| `context_path` | `data/reference/context.csv` *(tùy chọn)* | Bảng bối cảnh cấp `(month, store_id)` (`promo_index`, `operating_days`). |

---

## 3. Output

| Tệp đầu ra | Vị trí | Nội dung bắt buộc |
|---|---|---|
| `kpi_registry.json` | `data/processed/kpi_registry.json` | Danh mục siêu dữ liệu KPI đọc từ `DATA_DICTIONARY.md`: tên KPI, công thức, đơn vị (VNĐ / % / VNĐ/giao dịch), cấp dữ liệu, tử số, mẫu số và quy tắc mẫu số `0`. |
| `kpi_summary.csv` | `data/processed/kpi_summary.csv` | Bảng KPI tổng toàn chuỗi năm 2025 kèm tử số, mẫu số và cột `na_reason` (nếu mẫu số bằng `0`). |
| `kpi_monthly_store.csv` | `data/processed/kpi_monthly_store.csv` | Bảng KPI đã gộp ở cấp `(month, store_id)` rồi mới nối `targets.csv` (và `context.csv`), bảo đảm không nhân bản `revenue_target`. |
| `kpi_by_dimensions.csv` | `data/processed/kpi_by_dimensions.csv` | Bảng KPI tổng hợp theo từng chiều độc lập (`month`, `quarter`, `store_id`, `region`, `category`, `channel`, `segment` – tùy dữ liệu danh mục hiện có). |
| `kpi_reconciliation.json` | `data/processed/kpi_reconciliation.json` | Đối soát `COUNT(record_id)` và `SUM(r)` trước và sau nối `targets.csv`/`context.csv`, cùng báo cáo kiểm tra mẫu số `0`. |

---

## 4. Cách gọi (Invocation)

### Cách gọi từ AI Agent Orchestrator
```json
{
  "skill": "kpi_engine",
  "inputs": {
    "data_dictionary_path": "../DATA_DICTIONARY (1).md",
    "integrated_data_path": "data/processed/integrated.parquet",
    "targets_path": "../targets.csv",
    "context_path": "../context.csv",
    "output_dir": "data/processed/",
    "log_file": "logs/pipeline_execution.jsonl"
  }
}
```

### Cách gọi qua Python CLI (dự kiến triển khai ở Task 2)
```bash
python -m src.kpi_engine --dict data/reference/DATA_DICTIONARY.md --input data/processed/integrated.parquet --targets data/reference/targets.csv --out-dir data/processed
```

---

## 5. Quy tắc bắt buộc

1. **Không tự tạo KPI khi chưa có định nghĩa nghiệp vụ:** Nếu `DATA_DICTIONARY.md` chưa được cung cấp hoặc không định nghĩa công thức cho một chỉ số (ví dụ *tỷ lệ hủy hàng*, *vòng quay kho*), `kpi_engine` **từ chối tính** và ghi cảnh báo rõ ràng.
2. **Tính chính xác bằng Python `Decimal`:**
   - Doanh thu ghi nhận mỗi giao dịch `COMPLETED`: `r = round_half_up(quantity * unit_price * (1 - discount_rate), 0)` (làm tròn đến 1 VNĐ, đúng `0.5` làm tròn lên); `CANCELLED` và `RETURNED` có `r = 0`.
   - Giá vốn ghi nhận `COMPLETED`: `c = quantity * unit_cost`; `CANCELLED` và `RETURNED` có `c = 0`.
   - Lợi nhuận gộp: `g = r - c` (lợi nhuận gộp chưa trừ chi phí cố định; không gồm VAT).
3. **Đúng cấp dữ liệu (Grain Discipline):** Phải tổng hợp giao dịch theo `(month, store_id)` **trước khi** nối `targets.csv` và `context.csv` để tránh nhân bản `revenue_target` theo từng giao dịch.
4. **Quy tắc tỷ lệ của tổng (Ratio-of-Sums):** Mọi chỉ số tỷ lệ (Biên lợi nhuận `SUM(g)/SUM(r)`, Giá trị GD hoàn tất bình quân `SUM(r)/COUNT(COMPLETED)`, Tỷ lệ hoàn thành chỉ tiêu `SUM(r)/SUM(revenue_target)`, Tỷ trọng bán cận hạn `COUNT(COMPLETED & shelf_days_remaining <= 3)/COUNT(COMPLETED)`) phải tính từ tỷ số của các tổng, tuyệt đối **không lấy trung bình các tỷ lệ con**.
5. **Kiểm tra mẫu số bằng 0:** Mọi phép chia có mẫu số bằng `0` phải trả về `NA` kèm giải thích tường minh trong cột `na_reason`; tuyệt đối không trả về `inf`, `NaN` ẩn hay ép thành `0`.
6. **Ghi log đầy đủ** mọi thao tác và thời gian chạy vào `logs/pipeline_execution.jsonl`.

---

## 6. Điều kiện kiểm tra (Validation Criteria)

- `CP3 == APPROVE` và `DATA_DICTIONARY.md` đã được nạp thành công vào `kpi_registry.json`.
- Đối soát trước/sau nối `targets.csv`: `pre_join_tx_count == post_join_tx_count` và `pre_join_total_revenue == post_join_total_revenue`.
- Tổng `revenue_target` không bị nhân bội sau nối.
- Kiểm tra đơn vị: `SUM(r)`, `SUM(g)`, `revenue_target` (VNĐ); biên lợi nhuận, tỷ lệ hoàn thành, tỷ trọng cận hạn (tỷ lệ/phần trăm); giá trị giao dịch bình quân (VNĐ/giao dịch).
- `0` trường hợp chia cho `0` chưa được xử lý (`NA` + giải thích).
- Kết quả được chuyển sang `diagnostic_analysis` và đồng kiểm duyệt tại **`CP4`**.

---

## 7. Xử lý lỗi

| Mã lỗi | Nguyên nhân | Hành động bắt buộc |
|---|---|---|
| `ERR_MISSING_KPI_DEFINITION` | Chưa có `DATA_DICTIONARY.md` hoặc yêu cầu tính KPI không có định nghĩa nghiệp vụ. | **HALT tức thì**, từ chối tự bịa công thức, thông báo cho người dùng bổ sung tài liệu. |
| `ERR_JOIN_FANOUT_DETECTED` | Tổng doanh thu hoặc số giao dịch thay đổi sau khi nối `targets.csv`/`context.csv`, hoặc trùng khóa `(month, store_id)`. | **HALT tức thì**, ghi chi tiết vào `kpi_reconciliation.json`. |
| `ERR_ZERO_DENOMINATOR_HANDLED` | Một phân khúc/tháng có `SUM(r) == 0`, `COUNT(COMPLETED) == 0`, hoặc `SUM(revenue_target) == 0`. | Ghi `NA` kèm `na_reason`, log mức `WARNING` và tiếp tục tính các nhóm khác. |
| `ERR_FLOAT_PRECISION_RISK` | Phát hiện phép tính doanh thu dùng `float` nhị phân hoặc làm tròn mặc định `ROUND_HALF_EVEN`. | **HALT tức thì**, bắt buộc chuyển sang `decimal.Decimal` với `ROUND_HALF_UP`. |
| `ERR_MISSING_TARGET_PERIOD` | Tháng mới (ví dụ `2026-01` ở lô kiểm thử `replay_batch.csv`) không có dòng trong `targets.csv`. | Giữ `revenue_target = NA`, `target_achievement_rate = NA`; cấm điền `0` hay gắn nhãn không đạt chỉ tiêu. |
