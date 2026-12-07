# BÁO CÁO ĐIỀU HÀNH – FRESHFOOD ANALYTICS AGENT
## Phân tích Hiệu quả Bán hàng & Rủi ro Hạn sử dụng – Chuỗi thực phẩm Tươi Mỗi Ngày (Năm 2025)

**TRẠNG THÁI BÁO CÁO: `RELEASED` (BẢN PHÁT HÀNH CHÍNH THỨC – ĐÃ PHÊ DUYỆT CP5)**

---

## 1. Trang tiêu đề và thông tin dự án

| Thông tin | Chi tiết |
|---|---|
| **Tên dự án** | FRESHFOOD ANALYTICS AGENT – Chuỗi thực phẩm Tươi Mỗi Ngày (Đề 07) |
| **Trạng thái báo cáo** | `RELEASED` |
| **Run ID tạo báo cáo** | `RUN-20261205-170552-215C60` |
| **Data Version Hash** | `64c2fc05b37b0a8c053daf85df3f325f5e1e7a90b336fd45967260f8e8e6d652` |
| **Thời điểm xuất bản thảo/báo cáo** | `2026-12-05T17:24:10.609784+00:00` |
| **Phạm vi dữ liệu lịch sử** | Năm 2025 (`2025-01-01` đến `2025-12-31`), cô lập hoàn toàn `replay_batch.csv` |
| **Công cụ tính toán** | Python `decimal.Decimal` (`ROUND_HALF_UP` đến 1 VND); AI không tự tính số liệu |
| **Lưu ý dữ liệu giả lập** | Dữ liệu giả lập phục vụ đánh giá bài thi, không phải số liệu thực tế doanh nghiệp ngoài đời thực |

---

## 2. Tóm tắt điều hành

### Các phát hiện trọng tâm – Bằng chứng dữ liệu (Evidence)
1. **Doanh thu toàn chuỗi thấp hơn mục tiêu năm 2025:** Doanh thu thực tế đạt **11,885,129,350 VND** so với chỉ tiêu **12,271,337,479 VND** (hụt **-386,208,129 VND**, tương ứng **-3.15%**; tỷ lệ hoàn thành chỉ tiêu **96.85%**).
2. **Lợi nhuận gộp Q4 giảm mạnh so với Q3:** Trên cùng phạm vi **30 cửa hàng**, tổng lợi nhuận gộp giảm **-250,567,638 VND** (từ **640,899,766 VND** ở Q3 xuống **390,332,128 VND** ở Q4, giảm **-39.10%**); biên lợi nhuận gộp tổng giảm từ **20.80%** xuống **14.77%**.
3. **Kênh `PHONE` đóng góp tỷ trọng lớn nhất vào mức giảm Gross Profit (chiều độc lập `channel`):** Giảm **-189,107,159 VND**, tương ứng **75.47%** tổng mức giảm lợi nhuận gộp toàn chuỗi giữa Q3 và Q4.
4. **Khu vực `NAM` và nhóm hàng `VEGETABLE` là các điểm nóng cần điều tra sâu (hai chiều phân rã độc lập, không cộng gộp):** Theo chiều `region`, `NAM` giảm **-117,077,202 VND** (**46.72%**); theo chiều `category`, `VEGETABLE` giảm **-100,378,078 VND** (**40.06%**).
5. **Nhóm hàng cận hạn (`shelf_days_remaining <= 3`) có Gross Margin âm trong Q4:** Trong Q4/2025, lợi nhuận gộp của nhóm cận hạn chuyển âm **-6,650,751 VND** (biên lợi nhuận gộp **-1.08%**, giảm mạnh từ **6.71%** ở Q3; mức giảm giá trung bình tăng từ **24.83%** lên **29.22%**).

### Nhận định suy luận điều hành (Inference)
- Sự suy giảm mạnh lợi nhuận gộp ở Q4 diễn ra đồng thời với việc giảm doanh thu (`-14.23%`), giảm giá trị bình quân mỗi giao dịch hoàn tất (`-10.72%`) và tăng mức giảm giá trung bình trên cả nhóm tiêu chuẩn lẫn nhóm cận hạn. Đây là các yếu tố đồng biến rõ rệt cần rà soát đồng thời về chính sách giá/chiết khấu, cơ cấu kênh `PHONE`, hoạt động khu vực `NAM` và nhóm `VEGETABLE` — **không quy kết một yếu tố đơn lẻ là nguyên nhân duy nhất**.

---

## 3. Mục tiêu và phạm vi phân tích

- **Mục tiêu:** Đánh giá toàn diện hiệu quả bán hàng năm 2025, đối chiếu kết quả thực tế với chỉ tiêu (`targets.csv`), chẩn đoán biến động lợi nhuận gộp giữa Q3 (`07–09/2025`) và Q4 (`10–12/2025`), và phân tích rủi ro nhóm giao dịch cận hạn (`shelf_days_remaining <= 3`).
- **Phạm vi dữ liệu:** Toàn bộ lịch sử giao dịch năm 2025 sau làm sạch (`45,120` bản ghi sạch gồm `COMPLETED`, `CANCELLED`, `RETURNED`; `39,834` giao dịch `COMPLETED`) trên `30` cửa hàng, `120` mặt hàng, `6,000` khách hàng và `360` ô chỉ tiêu tháng–cửa hàng.
- **Phạm vi loại trừ:** Dữ liệu `quarantine.csv` (`2,880`), `duplicates.csv` (`480`) và lô kiểm thử `replay_batch.csv` (`1,050`, tháng `01/2026`) bị cô lập hoàn toàn khỏi phân tích lịch sử năm 2025.
- **Kiểm soát con người (HITL):** Mọi giai đoạn đều trải qua kiểm duyệt tường minh của Người dùng từ `CP1` đến `CP4` trước khi lập bản dự thảo trình duyệt `CP5`.

---

## 4. Nguồn dữ liệu và phương pháp xử lý

- **Nguồn dữ liệu chỉ đọc (`VERIFIED`):** `C:\Users\cong chua sofia\Downloads\DE07` — toàn bộ 9/9 tệp CSV khớp `100%` SHA-256, kích thước bytes và số dòng với `manifest.json`.
- **Ánh xạ lược đồ:** Sử dụng `schema_mapping.json` chuẩn hóa `source_A.csv` (12 cột chuẩn) và `source_B.csv` (12 cột tiền tố `src_*`).
- **Quy ước tài chính (`DATA_DICTIONARY (1).md`):**
  - Doanh thu giao dịch `COMPLETED`: `r = round_half_up(quantity * unit_price * (1 - discount_rate), 0)` bằng Python `Decimal` (`ROUND_HALF_UP` đến 1 VND); `CANCELLED` và `RETURNED` ghi nhận `0`.
  - Giá vốn `COMPLETED`: `c = quantity * unit_cost`; `CANCELLED` và `RETURNED` ghi nhận `0`. Lợi nhuận gộp `g = r - c` (chưa trừ chi phí cố định, không gồm VAT).
  - Mọi chỉ số tỷ lệ tính theo **tỷ lệ của tổng (ratio-of-sums)**; mẫu số `0` trả về `NA` kèm `na_reason`.
  - Tích hợp chỉ tiêu: Lấy `targets.csv` làm bảng cơ sở `LEFT JOIN` doanh số đã tổng hợp cấp `(month, store_id)` để không nhân bản chỉ tiêu và không làm mất ô không phát sinh giao dịch.

---

## 5. Kết quả Chất lượng dữ liệu và Kiểm định dữ liệu

### Bằng chứng dữ liệu (Evidence – Đối soát từ `data/processed/reconciliation_audit.json`)

| Phân loại | Số bản ghi | Tỷ lệ | Tệp đầu ra |
|---|---:|---:|---|
| Tổng dòng thô năm 2025 (`raw_rows`) | 48,480 | 100.00% | `source_A.csv` + `source_B.csv` |
| Bản ghi sạch (`clean_rows`) | 45,120 | 93.07% | `data/processed/clean.csv` |
| Bản ghi cách ly (`quarantine_rows`) | 2,880 | 5.94% | `data/processed/quarantine.csv` |
| Bản ghi trùng dư (`duplicate_rows`) | 480 | 0.99% | `data/processed/duplicates.csv` |

- **Phương trình đối soát:** `48,480 == 45,120 + 2,880 + 480` → **ĐẠT (`reconciliation_passed = True`, `partition_disjoint_passed = True`)**.
- **Xung đột trùng mã (`conflicting_duplicate_groups`):** `0` | **Giao nhau giữa bản sao trùng dư và dòng lỗi:** `0` (cả `480` nhóm trùng đều có canonical record hợp lệ).
- **Phân bổ 6 nhóm lỗi cách ly (`quarantine.csv`):** `{'INVALID_PRODUCT_FK': 480, 'NON_POSITIVE_QUANTITY': 480, 'INVALID_UNIT_PRICE': 480, 'INVALID_RECORD_DATE': 480, 'OUT_OF_RANGE_DISCOUNT_RATE': 480, 'MISSING_STORE_ID': 480}` (`0` bản ghi nhiều lỗi cùng lúc; không tự điền giá trị thiếu).
- **Bảo toàn trạng thái & ngoại lai:** Giữ đủ `{'COMPLETED': 39834, 'CANCELLED': 3042, 'RETURNED': 2244}` và giữ nguyên **87** bản ghi ngoại lai đã gắn cờ (`0` bản ghi bị xóa).

---

## 6. Kết quả Tích hợp dữ liệu

### Bằng chứng dữ liệu (Evidence – Từ `data/processed/integration_audit.json`)
- **Chống join fan-out:** Số dòng trước JOIN = **`45,120`** → sau JOIN (`integrated.parquet`) = **`45,120`** (`fanout_check_passed = True`).
- **Kiểm soát cách ly & cô lập:** Bản ghi quarantine quay lại = **`0`**; trùng `record_id` = **`0`**; dòng ngoài 2025/`replay_batch` = **`0`**.
- **Ánh xạ danh mục (`units`, `items`, `parties`):** Không ánh xạ được = **`0` / `0` / `0`**.
- **Tổng hợp `events.csv` trước LEFT JOIN:** `72,485` sự kiện tổng hợp thành **`34,055`** giao dịch sạch có sự kiện và **`11,065`** giao dịch sạch không có sự kiện (`event_count = 0`, `event_score_mean = NA` xác minh `True`).

---

## 7. Tổng quan hoạt động kinh doanh năm 2025

### Evidence (Từ `kpi_summary.csv` & `eda_stats.json`, `ddof = 1`)
- **Quy mô giao dịch sạch:** `45,120` giao dịch (`COMPLETED`: `39,834`, `CANCELLED`: `3,042`, `RETURNED`: `2,244`).
- **Doanh thu ghi nhận năm 2025:** **11,885,129,350 VND** | **COGS:** **9,568,028,652 VND** | **Lợi nhuận gộp:** **2,317,100,698 VND**.
- **Giá trị giao dịch hoàn tất bình quân:** **298,366.45 VND/GD**.
- **Tỷ trọng bán cận hạn (`<= 3` ngày):** **26.13%** (`10410 / 39834` GD `COMPLETED`).
- **Biểu đồ EDA tham chiếu (`reports/charts/`):** `hist_shelf_days_remaining.png`, `box_quantity_by_category.png`, `line_monthly_revenue_gp.png`, `scatter_discount_vs_tx_margin.png`.

---

## 8. Phân tích Doanh thu thực tế và Giá vốn hàng bán

### Bằng chứng dữ liệu (Evidence)
- **Tổng doanh thu cả năm 2025:** **11,885,129,350 VND**; **Tổng giá vốn hàng bán:** **9,568,028,652 VND** (Giá vốn hàng bán chiếm **80.50%** doanh thu).
- **Chuyển dịch Quý 3 → Quý 4 (30 cửa hàng chung):** Doanh thu giảm **-438,367,796 VND** (**-14.23%**), trong khi giá vốn hàng bán chỉ giảm **-187,800,158 VND** (**-7.70%**).

### Nhận định suy luận (Inference)
- Doanh thu giảm nhanh gần gấp đôi tốc độ giảm của giá vốn hàng bán trong Quý 4 (`-14.23%` so với `-7.70%`), cho thấy giá thực thu bình quân trên mỗi đơn vị giá vốn bị thu hẹp mạnh (áp lực nén biên lợi nhuận gộp), bên cạnh tác động giảm số lượng giao dịch hoàn tất (`-3.93%`).

---

## 9. Phân tích Lợi nhuận gộp và Biên lợi nhuận gộp

### Bằng chứng dữ liệu (Evidence) – Phân biệt bắt buộc hai loại Biên lợi nhuận gộp
- **Biên lợi nhuận gộp tổng hợp (`SUM(g) / SUM(r)` – KPI kinh doanh chuẩn):** **19.50%** (`0.194958` = `2,317,100,698 / 11,885,129,350`).
- **Biên lợi nhuận gộp cấp giao dịch trung bình (`mean(g/r)` trên `39,834` GD hoàn tất, `r > 0`):** **18.18%** (`0.181821`, trung vị = `22.11%`).
- *Giải thích kỹ thuật:* Hai chỉ số chênh lệch `1.31` điểm phần trăm vì biên lợi nhuận gộp tổng hợp có trọng số theo quy mô doanh thu từng giao dịch, trong khi biên lợi nhuận gộp cấp giao dịch gán trọng số ngang nhau cho đơn nhỏ và đơn lớn (chỉ dùng cho phân tích khám phá dữ liệu và tương quan).
- **Diễn biến theo tháng:** Biên lợi nhuận gộp tổng hợp duy trì quanh `20.74%–20.85%` trong Quý 3 (`2025-07`..`2025-09`) nhưng tụt xuống `14.52%–15.17%` trong cả 3 tháng Quý 4 (`2025-10`..`2025-12`).

---

## 10. Phân tích Chỉ số KPI so với Mục tiêu

### Bằng chứng dữ liệu (Evidence – Từ `kpi_summary.csv` & `kpi_reconciliation.json`)

| Chỉ số KPI | Giá trị thực tế | Mục tiêu | Chênh lệch | Tỷ lệ chênh lệch | Trạng thái |
|---|---:|---:|---:|---:|---|
| **Doanh thu thực tế** (`total_revenue`) | 11,885,129,350 | 12,271,337,479 | -386,208,129 | -3.15% | Thấp hơn mục tiêu |
| **Giá vốn hàng bán** (`total_cogs`) | 9,568,028,652 | NA | NA | Không áp dụng | COMPUTED |
| **Lợi nhuận gộp** (`total_gross_profit`) | 2,317,100,698 | NA | NA | Không áp dụng | COMPUTED |
| **Biên lợi nhuận gộp** (`gross_margin_total`) | 19.50% | NA | NA | Không áp dụng | COMPUTED |
| **Giá trị giao dịch trung bình** (`avg_completed_tx_value`) | 298,366.45 | NA | NA | Không áp dụng | COMPUTED |
| **Tỷ lệ hoàn thành mục tiêu doanh thu** (`target_achievement_rate`) | 96.85% | 100.00% | -3.15% | -3.15% | Thấp hơn mục tiêu |
| **Tỷ lệ giao dịch có hàng cận hạn** (`near_expiry_sales_ratio`) | 26.13% | NA | NA | Không áp dụng | COMPUTED |

- **Đối soát nối `targets.csv`:** Khớp `100%` trên `360` ô `(month, store_id)` (`pre_join_tx_count == post_join_tx_count == 45,120`; `zero_sales_target_cells = 0`; `sales_without_target_cells = 0`; `zero_denominator_cases_count = 0`).
- **Lưu ý dữ liệu mục tiêu:** `targets.csv` chỉ chứa `revenue_target`, không có chỉ tiêu lợi nhuận gộp (`Target Gross Profit = NA`, `na_reason = TARGET_GROSS_PROFIT_NOT_IN_TARGETS_CSV`); `DATA_DICTIONARY (1).md` không định nghĩa KPI riêng cho `Discount Amount` nên không tự đặt công thức ngoài tài liệu.
- **Biểu đồ tham chiếu:** `reports/charts/kpi_monthly_actual_vs_target.png`.

---

## 11. Phân tích theo tháng, cửa hàng, khu vực, nhóm hàng và kênh bán

### 11.1. Theo Tháng (2025-01 đến 2025-12)
| Tháng | Doanh thu (VND) | Chỉ tiêu (VND) | Đạt chỉ tiêu | Lợi nhuận gộp (VND) | Biên LN tổng | Tỷ trọng cận hạn |
|---|---:|---:|---:|---:|---:|---:|
| `2025-01` | 1,052,054,743 | 1,098,091,818 | 95.81% | 217,113,363 | 20.64% | 26.98% |
| `2025-02` | 948,938,336 | 988,147,879 | 96.03% | 197,863,466 | 20.85% | 26.29% |
| `2025-03` | 1,032,337,214 | 1,070,972,178 | 96.39% | 214,438,314 | 20.77% | 26.79% |
| `2025-04` | 1,012,701,432 | 1,017,540,452 | 99.52% | 213,589,482 | 21.09% | 26.34% |
| `2025-05` | 1,080,737,796 | 1,157,923,732 | 93.33% | 224,334,976 | 20.76% | 26.12% |
| `2025-06` | 1,035,515,373 | 1,063,030,175 | 97.41% | 218,529,203 | 21.10% | 24.53% |
| `2025-07` | 1,067,398,054 | 1,088,335,847 | 98.08% | 222,301,074 | 20.83% | 25.53% |
| `2025-08` | 1,013,835,334 | 1,046,598,210 | 96.87% | 211,340,914 | 20.85% | 25.69% |
| `2025-09` | 999,372,738 | 1,005,495,081 | 99.39% | 207,257,778 | 20.74% | 26.44% |
| `2025-10` | 895,977,206 | 928,762,015 | 96.47% | 131,238,218 | 14.65% | 26.64% |
| `2025-11` | 886,631,326 | 909,040,802 | 97.53% | 128,701,790 | 14.52% | 26.28% |
| `2025-12` | 859,629,798 | 897,399,290 | 95.79% | 130,392,120 | 15.17% | 25.99% |

### 11.2. Theo Khu vực (`region`)
| Khu vực | Doanh thu (VND) | Chỉ tiêu (VND) | Đạt chỉ tiêu | Lợi nhuận gộp (VND) | Biên LN tổng | Tỷ trọng cận hạn |
|---|---:|---:|---:|---:|---:|---:|
| `BAC` | 4,020,581,456 | 4,167,777,150 | 96.47% | 801,184,366 | 19.93% | 25.78% |
| `NAM` | 3,932,858,405 | 4,077,164,088 | 96.46% | 735,562,303 | 18.70% | 26.31% |
| `TRUNG` | 3,931,689,489 | 4,026,396,241 | 97.65% | 780,354,029 | 19.85% | 26.32% |

### 11.3. Theo Nhóm hàng (`category` — không có target riêng theo nhóm hàng: `NA`)
| Nhóm hàng | Doanh thu (VND) | COGS (VND) | Lợi nhuận gộp (VND) | Biên LN tổng | Tỷ trọng cận hạn |
|---|---:|---:|---:|---:|---:|
| `DAIRY` | 3,050,001,820 | 2,465,068,476 | 584,933,344 | 19.18% | 26.30% |
| `FRUIT` | 3,020,167,731 | 2,432,495,676 | 587,672,055 | 19.46% | 26.41% |
| `MEAT` | 3,062,833,835 | 2,458,382,446 | 604,451,389 | 19.73% | 25.91% |
| `VEGETABLE` | 2,752,125,964 | 2,212,082,054 | 540,043,910 | 19.62% | 25.92% |

### 11.4. Theo Kênh bán (`channel` — không có target riêng theo kênh: `NA`)
| Kênh bán | Doanh thu (VND) | COGS (VND) | Lợi nhuận gộp (VND) | Biên LN tổng | Tỷ trọng cận hạn |
|---|---:|---:|---:|---:|---:|
| `APP` | 4,041,393,325 | 3,218,151,378 | 823,241,947 | 20.37% | 25.59% |
| `PHONE` | 3,799,899,849 | 3,132,744,134 | 667,155,715 | 17.56% | 26.38% |
| `STORE` | 4,043,836,176 | 3,217,133,140 | 826,703,036 | 20.44% | 26.43% |

### 11.5. Điểm nổi bật theo Cửa hàng (`store_id`, 30 cửa hàng)
- **Top 3 cửa hàng đạt tỷ lệ chỉ tiêu doanh thu cao nhất:** `U005` (100.64%, GM 18.11%); `U016` (100.18%, GM 19.88%); `U022` (99.87%, GM 19.75%)
- **Bottom 3 cửa hàng đạt tỷ lệ chỉ tiêu doanh thu thấp nhất:** `U014` (93.01%, GM 17.71%); `U018` (93.12%, GM 20.07%); `U028` (94.40%, GM 19.84%)

---

## 12. Chẩn đoán biến động Q3 so với Q4

- **Phạm vi so sánh đồng nhất:** `30` cửa hàng chung | **Q3 (`07–09/2025`):** `11,429` GD sạch (`10,167` `COMPLETED`) | **Q4 (`10–12/2025`):** `11,326` GD sạch (`9,767` `COMPLETED`).

### 12.1. Bảng so sánh Q3 vs Q4 (Evidence)
| Chỉ số | Q3 2025 | Q4 2025 | Chênh lệch (`Q4 - Q3`) | Tỷ lệ thay đổi |
|---|---:|---:|---:|---:|
| `clean_tx_count` | 11,429 | 11,326 | -103 | -0.90% |
| `completed_tx_count` | 10,167 | 9,767 | -400 | -3.93% |
| `total_revenue` | 3,080,606,126 | 2,642,238,330 | -438,367,796 | -14.23% |
| `total_cogs` | 2,439,706,360 | 2,251,906,202 | -187,800,158 | -7.70% |
| `total_gross_profit` | 640,899,766 | 390,332,128 | -250,567,638 | -39.10% |
| `gross_margin_total` | 20.80% | 14.77% | -6.03% | NA |
| `avg_completed_tx_value` | 303,000.50 | 270,527.11 | -32,473.39 | -10.72% |
| `near_expiry_sales_ratio` | 25.88% | 26.30% | 0.42% | NA |

### 12.2. Phân rã biến động lợi nhuận gộp theo từng chiều độc lập (Tổng biến động = `-250,567,638 VND`, sai lệch đối soát = `0` trên mọi chiều; KHÔNG cộng gộp giữa các chiều)

- **Chiều 1 – Kênh bán (`channel`, biểu đồ `diag_gp_delta_by_channel.png`):** `PHONE`: -189,107,159 VND (75.47%) | `STORE`: -31,547,864 VND (12.59%) | `APP`: -29,912,615 VND (11.94%)
- **Chiều 2 – Khu vực (`region`, biểu đồ `diag_gp_delta_by_region.png`):** `NAM`: -117,077,202 VND (46.72%) | `BAC`: -69,304,642 VND (27.66%) | `TRUNG`: -64,185,794 VND (25.62%)
- **Chiều 3 – Nhóm hàng (`category`, biểu đồ `diag_gp_delta_by_category.png`):** `VEGETABLE`: -100,378,078 VND (40.06%) | `MEAT`: -54,099,625 VND (21.59%) | `DAIRY`: -51,048,405 VND (20.37%) | `FRUIT`: -45,041,530 VND (17.98%)
- **Chiều 4 – Nhóm hạn sử dụng (`expiry_group`):** `STANDARD_GT_3`: -198,032,827 VND (79.03%) | `NEAR_EXPIRY_LE_3`: -52,534,811 VND (20.97%)
- **Chiều 5 – Top 5 Cửa hàng giảm GP lớn nhất (`store_id`):** `U023`: -14,461,764 VND (5.77%) | `U017`: -14,075,532 VND (5.62%) | `U008`: -13,053,119 VND (5.21%) | `U029`: -12,642,051 VND (5.05%) | `U020`: -12,620,568 VND (5.04%)
- **Chiều 6 – Top 5 Sản phẩm giảm GP lớn nhất (`product_id`):** `P013`: -6,993,748 VND (2.79%) | `P053`: -6,009,603 VND (2.40%) | `P033`: -5,264,228 VND (2.10%) | `P097`: -5,237,254 VND (2.09%) | `P082`: -4,857,740 VND (1.94%)
- **Nhóm `UNKNOWN/UNMAPPED`:** `0` bản ghi không ánh xạ được ở tất cả các chiều.

### 12.3. Diễn giải chẩn đoán (Inference)
- Mức tập trung bất thường ở kênh **`PHONE` (75.47% mức giảm GP)**, khu vực **`NAM` (46.72%)** và nhóm **`VEGETABLE` (40.06%)** cho thấy biến động Q4 không chỉ là xu hướng mùa vụ đồng đều toàn chuỗi mà có điểm nghẽn tập trung cần điều tra sâu ở cấp quy trình định giá, chương trình khuyến mại qua điện thoại và vận hành từng nhóm hàng/vùng. Các chiều này độc lập nên không cộng phần trăm đóng góp giữa `PHONE`, `NAM` và `VEGETABLE`.

---

## 13. Phân tích Hàng cận hạn và chính sách giảm giá

### Bằng chứng dữ liệu (Evidence – Mẫu số đầy đủ, tỷ lệ thiếu hạn = `0.0%`, biểu đồ `diag_near_expiry_margin_q3_q4.png`)

| Phạm vi | Nhóm hạn sử dụng | GD `COMPLETED` / Mẫu số | Doanh thu (VND) | COGS (VND) | Lợi nhuận gộp (VND) | Biên LN tổng | Giảm giá TB |
|---|---|---:|---:|---:|---:|---:|---:|
| `FULL_YEAR_2025` | `NEAR_EXPIRY_LE_3` | 10,410 / 39,834 (26.13%) | 2,639,640,972 | 2,509,304,512 | 130,336,460 | 4.94% | 25.92% |
| `FULL_YEAR_2025` | `STANDARD_GT_3` | 29,424 / 39,834 (73.87%) | 9,245,488,378 | 7,058,724,140 | 2,186,764,238 | 23.65% | 7.91% |
| `Q3_2025_SAME_STORES` | `NEAR_EXPIRY_LE_3` | 2,631 / 10,167 (25.88%) | 683,722,170 | 637,838,110 | 45,884,060 | 6.71% | 24.83% |
| `Q3_2025_SAME_STORES` | `STANDARD_GT_3` | 7,536 / 10,167 (74.12%) | 2,396,883,956 | 1,801,868,250 | 595,015,706 | 24.82% | 6.87% |
| `Q4_2025_SAME_STORES` | `NEAR_EXPIRY_LE_3` | 2,569 / 9,767 (26.30%) | 616,332,961 | 622,983,712 | -6,650,751 | -1.08% | 29.22% |
| `Q4_2025_SAME_STORES` | `STANDARD_GT_3` | 7,198 / 9,767 (73.70%) | 2,025,905,369 | 1,628,922,490 | 396,982,879 | 19.60% | 11.18% |

- **Tương quan EDA (`N = 39,834` cặp hợp lệ):** `shelf_days_remaining` vs `discount_rate` có `r = -0.599985`; `discount_rate` vs `tx_gross_margin` có `r = -0.945210`; trong khi `shelf_days_remaining` vs `event_score_mean` (`N = 30,075`) gần như không tương quan (`r = +0.005275`).
- **Tín hiệu rủi ro nghiêm trọng ở Q4:** Nhóm cận hạn (`<= 3` ngày) cả năm chỉ đạt biên lợi nhuận tổng **4.94%** (so với **23.65%** của nhóm tiêu chuẩn), và riêng **Q4/2025 chuyển sang lỗ gộp `-6,650,751 VND` (biên `-1.08%`)** khi mức giảm giá bình quân tăng lên **29.22%**.

### Inference
- Tương quan mạnh giữa `discount_rate` và `tx_gross_margin` cho thấy mức chiết khấu sâu hơn ở nhóm cận hạn đi kèm với sự bào mòn biên lợi nhuận gộp, đặc biệt khi chiết khấu vượt ngưỡng bù đắp chênh lệch giá bán–giá vốn trong Q4. Tuy nhiên, **tương quan không đồng nghĩa với quan hệ nhân quả duy nhất** và **không kết luận giảm giá là nguyên nhân duy nhất** làm thay đổi lợi nhuận (cần xem xét song song biến động giá vốn đơn vị, cơ cấu mặt hàng và sản lượng bán).

---

## 14. Khuyến nghị hành động kinh doanh

*(Mỗi khuyến nghị đều gắn với Bằng chứng, Diễn giải, Đơn vị phụ trách đề xuất và Chỉ số theo dõi; không tự đặt mục tiêu định lượng khi chưa có cơ sở ngân sách/vận hành được phê duyệt.)*

| # | Khuyến nghị hành động (Recommendation) | Bằng chứng gắn kết (Evidence) | Đơn vị phụ trách đề xuất | Chỉ số theo dõi (Monitoring KPI) |
|---:|---|---|---|---|
| 1 | **Kiểm toán sâu vận hành và chính sách giá–chiết khấu kênh `PHONE`:** Rà soát nguyên nhân lợi nhuận gộp kênh `PHONE` sụt giảm đột biến ở Q4 (kiểm tra danh mục sản phẩm, mức giảm giá áp dụng và đơn giá thực thu theo tháng). | Kênh `PHONE` giảm `-189,107,159 VND` GP ở Q4 vs Q3, chiếm `75.47%` tổng mức giảm toàn chuỗi; GM cả năm chỉ `17.56%` (thấp hơn `STORE` `20.44%` và `APP` `20.37%`). | Khối Kinh doanh Kênh Trực tuyến/Điện thoại & Bộ phận Giá (Pricing) | `gross_margin_total`, `total_gross_profit`, `mean_discount_rate` riêng cho kênh `PHONE` theo tuần/tháng. |
| 2 | **Thiết lập cơ chế kiểm soát trần giảm giá & ngưỡng biên tối thiểu cho nhóm cận hạn (`shelf_days_remaining <= 3`):** Rà soát bậc chiết khấu hiện hành để ngăn tình trạng bán dưới giá vốn (`r < c`), đồng thời theo dõi sát hiệu quả chuyển đổi theo từng mức ngày còn hạn (`0–3` ngày). | Nhóm `NEAR_EXPIRY_LE_3` chuyển từ biên gộp `6.71%` (Q3) sang lỗ gộp `-1.08%` (`-6,650,751 VND`) ở Q4 khi `discount_rate` TB tăng lên `29.22%`. | Bộ phận Quản trị Giá (Pricing) & Quản lý Ngành hàng (Merchandising) | `gross_margin_total` và `total_gross_profit` của nhóm `NEAR_EXPIRY_LE_3`, tỷ trọng giao dịch có `g < 0`, `near_expiry_sales_ratio`. |
| 3 | **Điều tra chuyên sâu khu vực `NAM`, nhóm hàng `VEGETABLE` và nhóm cửa hàng suy giảm mạnh (`U023`, `U017`, `U008`):** Đối chiếu cơ cấu mặt hàng bán ra, giá vốn và chiết khấu tại các điểm nóng này so với mặt bằng chuỗi. | Theo chiều độc lập `region`, `NAM` giảm `-117,077,202 VND` (`46.72%`); theo chiều độc lập `category`, `VEGETABLE` giảm `-100,378,078 VND` (`40.06%`). | Giám đốc Khu vực `NAM`, Quản lý Ngành hàng Rau củ (`VEGETABLE`) & Quản lý Cửa hàng | `total_gross_profit`, `gross_margin_total`, `target_achievement_rate` theo từng `store_id` và `category`. |
| 4 | **Cải thiện chất lượng dữ liệu đầu nguồn (Data Governance):** Chuẩn hóa nhập liệu `store_id`, định dạng ngày/số, chặn `quantity <= 0`, `product_id = UNKNOWN`, `unit_price = not_available`, `discount_rate > 1` và chống xuất lặp ngay tại hệ thống POS/ETL nguồn. | Có `2,880` bản ghi (`5.94%`) phải đưa vào `quarantine.csv` và `480` bản ghi (`0.99%`) trùng dư trong `source_B.csv`. | Khối Công nghệ Thông tin / Data Engineering & Vận hành POS | Tỷ lệ `quarantine_rows / raw_rows`, tỷ lệ `duplicate_rows / raw_rows` mỗi kỳ nạp dữ liệu. |
| 5 | **Bổ sung dữ liệu tồn kho, nhập hàng và nhật ký hủy hàng ở giai đoạn tiếp theo:** Mở rộng nguồn dữ liệu để đo lường đầy đủ hao hụt vật lý và tối ưu vòng quay hàng tươi sống (hiện chưa có dữ liệu). | Bộ dữ liệu hiện chỉ có giao dịch bán hàng, danh mục, chỉ tiêu doanh thu, sự kiện và bối cảnh; thiếu dữ liệu tồn kho/nhập/hủy. | Khối Chuỗi Cung ứng (Supply Chain) & Data Engineering | Mức độ sẵn sàng tích hợp bảng tồn kho/nhập/hủy đạt chuẩn `VERIFIED` & `VALIDATED`. |

---

## 15. Hạn chế dữ liệu, rủi ro và kết luận

### 15.1. Hạn chế dữ liệu & Ranh giới diễn giải bắt buộc
- Không có dữ liệu tồn kho (inventory), đơn nhập hàng (purchasing) hoặc nhật ký hủy hàng (spoilage/waste) -> không đủ dữ liệu để kết luận tỷ lệ hủy hàng hay vòng quay kho.
- event_score là điểm phản hồi giả lập, không dùng để đánh giá chất lượng nhân viên.
- promo_index trong context.csv chỉ là biến bối cảnh (0-10), không phải discount_rate.
- Lợi nhuận trong báo cáo là **lợi nhuận gộp (`r - c`)**, chưa bao gồm chi phí cố định, chi phí vận hành cửa hàng, chi phí vận chuyển hay VAT.
- `targets.csv` chỉ có chỉ tiêu doanh thu (`revenue_target`), không có chỉ tiêu lợi nhuận gộp; dữ liệu chỉ phản ánh quan sát bán hàng nên không suy diễn quan hệ nhân quả tuyệt đối từ tương quan thống kê.

### 15.2. Danh mục Biểu đồ đã kiểm chứng (`reports/charts/`)
- **Biểu đồ EDA:** `hist_shelf_days_remaining.png`, `box_quantity_by_category.png`, `line_monthly_revenue_gp.png`, `scatter_discount_vs_tx_margin.png`.
- **Biểu đồ KPI/Diagnostic:** `kpi_monthly_actual_vs_target.png` — *Doanh thu thực tế và mục tiêu theo tháng* (Đơn vị: Triệu VND; Phạm vi: 12 tháng năm 2025; Nguồn: `data/processed/kpi_by_dimensions.csv`).
- **Biểu đồ KPI/Diagnostic:** `diag_gp_delta_by_channel.png` — *Biến động lợi nhuận gộp theo kênh bán* (Đơn vị: Triệu VND; Phạm vi: Quý 3 và Quý 4/2025 (30 cửa hàng chung); Nguồn: `data/processed/diagnostic_gp_decomposition.json`).
- **Biểu đồ KPI/Diagnostic:** `diag_gp_delta_by_region.png` — *Biến động lợi nhuận gộp theo khu vực* (Đơn vị: Triệu VND; Phạm vi: Quý 3 và Quý 4/2025 (30 cửa hàng chung); Nguồn: `data/processed/diagnostic_gp_decomposition.json`).
- **Biểu đồ KPI/Diagnostic:** `diag_gp_delta_by_category.png` — *Biến động lợi nhuận gộp theo nhóm hàng* (Đơn vị: Triệu VND; Phạm vi: Quý 3 và Quý 4/2025 (30 cửa hàng chung); Nguồn: `data/processed/diagnostic_gp_decomposition.json`).
- **Biểu đồ KPI/Diagnostic:** `diag_near_expiry_margin_q3_q4.png` — *So sánh biên lợi nhuận gộp giữa hàng cận hạn và hàng tiêu chuẩn* (Đơn vị: Phần trăm (%); Phạm vi: Quý 3 và Quý 4/2025 (30 cửa hàng chung); Nguồn: `data/processed/diagnostic_near_expiry.csv`).

### 15.3. Lịch sử phê duyệt Human-in-the-Loop (Audit Trail)

| Checkpoint | Trạng thái | Người duyệt | Thời gian (UTC) | Run ID | Ghi chú |
|---|---|---|---|---|---|
| `CP1` | `PENDING` | SYSTEM | `2026-12-04T08:47:35.261985+00:00` | `RUN-20261204-084731-BE360C` | Reached CP1 (Data Profiling và Schema); awaiting human approval. |
| `CP1` | `APPROVED` | Người dùng | `2026-12-04T08:52:41.721776+00:00` | `RUN-20261204-084731-BE360C` | Chấp thuận kết quả Data Profiling và Schema của RUN-20261204-084731-BE360C, Data Version Hash: 64c2fc05b37b0a8c053daf85df3f325f5e1e7a90b336fd45967260f8e8e6d652. |
| `CP2` | `PENDING` | SYSTEM | `2026-12-04T08:52:49.509011+00:00` | `RUN-20261204-085241-25DA7A` | Reached CP2 (Data Cleaning và Validation); awaiting human approval. |
| `CP2` | `APPROVED` | Người dùng | `2026-12-05T13:33:45.041320+00:00` | `RUN-20261204-085241-25DA7A` | Chấp thuận kết quả Data Cleaning & Data Validation của Run ID RUN-20261204-085241-25DA7A, Data Version Hash 64c2fc05b37b0a8c053daf85df3f325f5e1e7a90b336fd45967260f8e8e6d652. |
| `CP3` | `PENDING` | SYSTEM | `2026-12-05T13:33:48.131388+00:00` | `RUN-20261205-133345-39EC54` | Reached CP3 (EDA Results); awaiting human approval. |
| `CP3` | `APPROVED` | Người dùng | `2026-12-05T13:53:13.624977+00:00` | `RUN-20261205-133345-39EC54` | Phê duyệt kết quả Integration & EDA của phiên RUN-20261205-133345-39EC54, Data Version Hash 64c2fc05b37b0a8c053daf85df3f325f5e1e7a90b336fd45967260f8e8e6d652. |
| `CP4` | `PENDING` | SYSTEM | `2026-12-05T13:53:20.431622+00:00` | `RUN-20261205-135313-74D456` | Reached CP4 (KPI và Diagnostic Analysis); awaiting human approval. |
| `CP4` | `APPROVED` | Người dùng | `2026-12-05T14:05:28.591776+00:00` | `RUN-20261205-135313-74D456` | Phê duyệt kết quả KPI Engine và Diagnostic Analysis của Run ID RUN-20261205-135313-74D456, Data Version Hash 64c2fc05b37b0a8c053daf85df3f325f5e1e7a90b336fd45967260f8e8e6d652. |
| `CP5` | `PENDING` | SYSTEM | `2026-12-05T14:05:32.777802+00:00` | `RUN-20261205-140528-BE00A9` | Reached CP5 (Final Report); awaiting human approval. |
| `CP5` | `PENDING` | SYSTEM | `2026-12-05T14:19:50.610010+00:00` | `RUN-20261205-141944-320F43` | Reached CP5 (Final Report); awaiting human approval. |
| `CP5` | `PENDING` | SYSTEM | `2026-12-05T14:19:51.270933+00:00` | `RUN-20261205-141944-59BE65` | Reached CP5 (Final Report); awaiting human approval. |
| `CP5` | `PENDING` | SYSTEM | `2026-12-05T14:19:51.570229+00:00` | `RUN-20261205-141945-9379F9` | Reached CP5 (Final Report); awaiting human approval. |
| `CP5` | `APPROVED` | Người dùng | `2026-12-05T14:31:25.643703+00:00` | `RUN-20261205-141945-9379F9` | Phê duyệt CP5 qua giao diện Streamlit. |
| `CP1` | `APPROVED` | Người dùng | `2026-12-05T15:16:22.311089+00:00` | `RUN-20261205-150912-D76394` | Phê duyệt CP1 qua giao diện FreshFood Analytics. |
| `CP1` | `APPROVED` | Người dùng | `2026-12-05T15:16:23.894186+00:00` | `RUN-20261205-150912-D76394` | Phê duyệt CP1 qua giao diện FreshFood Analytics. |
| `CP1` | `APPROVED` | Người dùng | `2026-12-05T15:16:24.742923+00:00` | `RUN-20261205-150912-D76394` | Phê duyệt CP1 qua giao diện FreshFood Analytics. |
| `CP1` | `APPROVED` | Người dùng | `2026-12-05T15:16:25.097997+00:00` | `RUN-20261205-150912-D76394` | Phê duyệt CP1 qua giao diện FreshFood Analytics. |
| `CP1` | `APPROVED` | Người dùng | `2026-12-05T15:16:26.528442+00:00` | `RUN-20261205-150912-D76394` | Phê duyệt CP1 qua giao diện FreshFood Analytics. |
| `CP1` | `APPROVED` | Người dùng | `2026-12-05T15:16:31.542305+00:00` | `RUN-20261205-150912-D76394` | Phê duyệt CP1 qua giao diện FreshFood Analytics. |
| `CP1` | `APPROVED` | Người dùng | `2026-12-05T15:16:31.877227+00:00` | `RUN-20261205-150912-D76394` | Phê duyệt CP1 qua giao diện FreshFood Analytics. |
| `CP1` | `APPROVED` | Người dùng | `2026-12-05T15:16:32.827542+00:00` | `RUN-20261205-150912-D76394` | Phê duyệt CP1 qua giao diện FreshFood Analytics. |
| `CP1` | `APPROVED` | Người dùng | `2026-12-05T15:16:33.195444+00:00` | `RUN-20261205-150912-D76394` | Phê duyệt CP1 qua giao diện FreshFood Analytics. |
| `CP1` | `APPROVED` | Người dùng | `2026-12-05T15:16:35.892728+00:00` | `RUN-20261205-150912-D76394` | Phê duyệt CP1 qua giao diện FreshFood Analytics. |
| `CP1` | `APPROVED` | Người dùng | `2026-12-05T15:16:37.278108+00:00` | `RUN-20261205-150912-D76394` | Phê duyệt CP1 qua giao diện FreshFood Analytics. |
| `CP1` | `APPROVED` | Người dùng | `2026-12-05T15:16:38.110599+00:00` | `RUN-20261205-150912-D76394` | Phê duyệt CP1 qua giao diện FreshFood Analytics. |
| `CP1` | `APPROVED` | Người dùng | `2026-12-05T15:16:39.540556+00:00` | `RUN-20261205-150912-D76394` | Phê duyệt CP1 qua giao diện FreshFood Analytics. |
| `CP2` | `APPROVED` | Người dùng | `2026-12-05T15:16:41.186575+00:00` | `RUN-20261205-150912-D76394` | Phê duyệt CP2 qua giao diện FreshFood Analytics. |
| `CP2` | `APPROVED` | Người dùng | `2026-12-05T15:16:42.493479+00:00` | `RUN-20261205-150912-D76394` | Phê duyệt CP2 qua giao diện FreshFood Analytics. |
| `CP2` | `APPROVED` | Người dùng | `2026-12-05T15:16:43.444164+00:00` | `RUN-20261205-150912-D76394` | Phê duyệt CP2 qua giao diện FreshFood Analytics. |
| `CP2` | `APPROVED` | Người dùng | `2026-12-05T15:16:44.238644+00:00` | `RUN-20261205-150912-D76394` | Phê duyệt CP2 qua giao diện FreshFood Analytics. |
| `CP3` | `APPROVED` | Người dùng | `2026-12-05T15:16:46.478927+00:00` | `RUN-20261205-150912-D76394` | Phê duyệt CP3 qua giao diện FreshFood Analytics. |
| `CP5` | `APPROVED` | Người dùng | `2026-12-05T15:16:48.729943+00:00` | `RUN-20261205-150912-D76394` | Phê duyệt CP5 qua giao diện FreshFood Analytics. |

### 15.4. Kết luận
- Toàn bộ quy trình xử lý dữ liệu, tính KPI bằng `Decimal` (`ROUND_HALF_UP`) và phân rã chẩn đoán Q3–Q4 đều đạt đối soát `100%` (`VERIFIED` & `VALIDATED`), bảo toàn dữ liệu gốc và có đầy đủ nhật ký kiểm toán.
- Trạng thái phát hành hiện tại: **`RELEASED`**. Đã hoàn tất phê duyệt `CP5` và phát hành chính thức.
