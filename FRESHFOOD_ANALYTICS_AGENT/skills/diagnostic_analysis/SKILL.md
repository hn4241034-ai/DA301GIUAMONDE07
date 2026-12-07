# SKILL 4: `diagnostic_analysis`

**Đường dẫn:** `FRESHFOOD_ANALYTICS_AGENT/skills/diagnostic_analysis/SKILL.md`  
**Giai đoạn phụ trách:** `8. Diagnostic Analysis` → *(CP4: Duyệt KPI và kết quả chẩn đoán)*  
**Động cơ thực thi:** Python (`decimal.Decimal`, `pandas`, `scipy`) – mọi con số phân rã phải được tính bằng Python và khớp tổng tuyệt đối.

---

## 1. Mục tiêu

Phân tích nguyên nhân biến động hiệu quả kinh doanh của **Tươi Mỗi Ngày**, tập trung giải đáp hai bài toán trọng tâm cho Ban Giám đốc:
1. **So sánh Q3 (`07–09/2025`) và Q4 (`10–12/2025`)** và **phân rã biến động lợi nhuận gộp ($\Delta G = G_{Q4} - G_{Q3}$)** theo từng chiều phân tích độc lập (cửa hàng, sản phẩm/nhóm hàng, vùng, kênh – tùy dữ liệu sẵn có).
2. **Phân tích đặc điểm các giao dịch cận hạn (`shelf_days_remaining <= 3`)** về tỷ trọng, chiết khấu, biên lợi nhuận gộp, cơ cấu sản phẩm/cửa hàng và tín hiệu phản hồi chất lượng (`event_score_mean`).

Đảm bảo kiểm chứng nghiêm túc các giả thuyết từ `CP3` và **phân biệt rạch ròi giữa Bằng chứng dữ liệu (Evidence) và Suy luận (Inference)**.

---

## 2. Input

| Đầu vào | Đường dẫn / Kiểu | Mô tả |
|---|---|---|
| `integrated_data_path` | `data/processed/integrated.parquet` | Tập giao dịch sạch hợp nhất năm 2025. |
| `kpi_monthly_store_path` | `data/processed/kpi_monthly_store.csv` | Bảng KPI đã đối soát từ `kpi_engine`. |
| `approved_hypotheses_path` | `reports/eda_report.md` (đã duyệt tại `CP3`) | Danh sách giả thuyết cần kiểm chứng bằng số liệu thực. |
| `periods` | Config | Kỳ gốc `Q3_2025` (`2025-07`..`2025-09`) vs Kỳ so sánh `Q4_2025` (`2025-10`..`2025-12`). |
| `available_dimensions` | List | Tự động kiểm tra các chiều có đủ dữ liệu danh mục: `store_id`, `product_id`/`category`, `region` *(chỉ chạy khi có `units.csv`)*, `channel`, `segment`, `expiry_group` (`<= 3` ngày vs `> 3` ngày). |

---

## 3. Output

| Tệp đầu ra | Vị trí | Nội dung bắt buộc |
|---|---|---|
| `diagnostic_q3_q4.csv` | `data/processed/diagnostic_q3_q4.csv` | Bảng so sánh Q3 vs Q4 năm 2025 trên cùng phạm vi cửa hàng cho doanh thu, giá vốn, **lợi nhuận gộp**, biên lợi nhuận tổng, giá trị GD bình quân, tỷ lệ hoàn thành chỉ tiêu và tỷ trọng bán cận hạn (kèm `delta_abs = Q4 - Q3`, `delta_pct = (Q4 - Q3)/Q3` hoặc `NA` nếu `Q3 == 0`). |
| `diagnostic_gp_decomposition.json` | `data/processed/diagnostic_gp_decomposition.json` | Phân rã biến động lợi nhuận gộp $\Delta G$ riêng rẽ theo từng chiều không giao nhau (`store_id`, `product_id`/`category`, `region`, `channel`, `expiry_group`), kèm trường kiểm chứng `sum_group_deltas == total_delta`. |
| `diagnostic_near_expiry.csv` | `data/processed/diagnostic_near_expiry.csv` | Hồ sơ so sánh nhóm giao dịch `shelf_days_remaining <= 3` với nhóm `> 3` theo sản phẩm/nhóm hàng, cửa hàng, kênh, vùng và theo hai quý Q3–Q4. |
| `diagnostic_summary.md` | `reports/diagnostic_summary.md` | Báo cáo chẩn đoán gồm: (a) Bảng kiểm chứng từng giả thuyết `CP3` (Xác nhận / Bác bỏ / Chưa đủ dữ liệu), (b) Tách riêng 2 mục **Bằng chứng dữ liệu (Evidence)** và **Suy luận & Giả định (Inference)**, (c) Giới hạn dữ liệu (trình duyệt tại `CP4`). |

---

## 4. Cách gọi (Invocation)

### Cách gọi từ AI Agent Orchestrator
```json
{
  "skill": "diagnostic_analysis",
  "inputs": {
    "integrated_data_path": "data/processed/integrated.parquet",
    "kpi_monthly_store_path": "data/processed/kpi_monthly_store.csv",
    "q3_months": ["2025-07", "2025-08", "2025-09"],
    "q4_months": ["2025-10", "2025-11", "2025-12"],
    "near_expiry_threshold_days": 3,
    "output_dir": "data/processed/",
    "report_path": "reports/diagnostic_summary.md"
  }
}
```

### Cách gọi qua Python CLI (dự kiến triển khai ở Task 2)
```bash
python -m src.diagnostic_analysis --input data/processed/integrated.parquet --kpi data/processed/kpi_monthly_store.csv --out-dir data/processed --report reports/diagnostic_summary.md
```

---

## 5. Quy tắc bắt buộc

1. **So sánh trên cùng phạm vi cửa hàng (Same-store Scope):** Công bố rõ tập `store_id` chung giữa Q3 và Q4 năm 2025.
2. **Phân rã cộng tính khớp tổng tuyệt đối:** Trong mỗi chiều phân tích độc lập, các nhóm phải không giao nhau và $\sum \Delta G_{\text{nhóm}} = \Delta G_{\text{tổng}}$. Tuyệt đối **không cộng đóng góp của hai chiều khác nhau thành một tổng**.
3. **Phân tích cận hạn dựa trên bằng chứng (`shelf_days_remaining <= 3`):** So sánh trực tiếp tỷ trọng bán cận hạn, `discount_rate`, biên lợi nhuận tổng và `event_score_mean` (công bố số dòng có sự kiện).
4. **Phân biệt rạch ròi Bằng chứng (Evidence) và Suy luận (Inference):**
   - *Bằng chứng:* Con số trực tiếp từ đầu ra Python (chênh lệch lợi nhuận gộp, thay đổi tỷ trọng cận hạn, thay đổi chiết khấu, hệ số tương quan kèm `N`).
   - *Suy luận:* Giải thích cơ chế nghiệp vụ có khả năng xảy ra, luôn gắn nhãn rõ là *suy luận/khuyến nghị kiểm tra thêm*, không trình bày như chân lý nhân quả.
5. **Ranh giới dữ liệu tuyệt đối:**
   - **Không kết luận tỷ lệ hủy hàng hoặc vòng quay kho** (do thiếu dữ liệu tồn kho, nhập hàng và hủy hàng).
   - **Không suy luận chất lượng nhân viên** từ `event_score`.
   - **Không nhầm lẫn `promo_index`** (bối cảnh 0–10) với `discount_rate`.
   - Chỉ phân tích theo các chiều có bảng danh mục hợp lệ (ví dụ chỉ phân rã theo `region` khi đã bổ sung `units.csv`).
6. **Ghi log đầy đủ** vào `logs/pipeline_execution.jsonl`.

---

## 6. Điều kiện kiểm tra (Validation & HITL Gate `CP4`)

- `kpi_engine` đã hoàn tất thành công và vượt qua đối soát `kpi_reconciliation.json`.
- Mọi chiều trong `diagnostic_gp_decomposition.json` đều có `reconciliation_diff == 0`.
- Mọi ô có `Q3 == 0` khi tính tỷ lệ thay đổi đều trả về `NA` có giải thích.
- Báo cáo `diagnostic_summary.md` có đầy đủ bảng kiểm chứng giả thuyết từ `CP3` và tách rõ hai mục **Bằng chứng** vs **Suy luận**.
- **Cổng chặn `CP4`:** Dừng trình người dùng duyệt toàn bộ kết quả KPI và chẩn đoán trước khi lập báo cáo Ban Giám đốc (`CP5`).

---

## 7. Xử lý lỗi

| Mã lỗi | Nguyên nhân | Hành động bắt buộc |
|---|---|---|
| `ERR_GP_DECOMP_MISMATCH` | Tổng chênh lệch lợi nhuận gộp các nhóm trong một chiều không bằng chênh lệch tổng. | **HALT tức thì**, kiểm tra nhóm giao nhau/thiếu nhóm hoặc lỗi làm tròn; không xuất kết quả sai. |
| `ERR_CROSS_DIM_AGGREGATION` | Logic cộng đóng góp của hai chiều khác nhau thành một tổng. | **HALT tức thì**, chặn kết quả vi phạm phương pháp phân rã. |
| `WARN_MISSING_DIMENSION_DATA` | Thiếu bảng danh mục cho một chiều (ví dụ thiếu `units.csv` nên chưa có `region`/`unit_name`). | Ghi cảnh báo `WARNING` trong báo cáo và log, **không tự bịa dữ liệu chiều thiếu**, chỉ báo cáo trên các chiều có dữ liệu xác thực (hoặc dừng nếu chiều đó là bắt buộc). |
| `WARN_ZERO_Q3_DENOMINATOR` | Kỳ gốc `Q3 == 0` ở một nhóm con khi tính `(Q4 - Q3) / Q3`. | Trả `delta_pct = NA` kèm giải thích; giữ nguyên `delta_abs = Q4 - Q3`. |
| `ERR_PROHIBITED_CLAIM` | Kiểm tra chất lượng phát hiện văn bản có kết luận về tỷ lệ hủy hàng, vòng quay kho hoặc chất lượng nhân viên. | Chặn gửi sang `CP5`, gắn cờ yêu cầu hiệu chỉnh văn bản chẩn đoán. |
