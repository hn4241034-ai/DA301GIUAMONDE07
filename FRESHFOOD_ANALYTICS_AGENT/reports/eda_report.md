# BÁO CÁO PHÂN TÍCH KHÁM PHÁ DỮ LIỆU (EDA – ĐIỂM KIỂM DUYỆT CP3)

- **Mã phiên:** `RUN-20261205-133345-39EC54`
- **Nguồn dữ liệu:** `C:\Users\cong chua sofia\Downloads\DE07\FRESHFOOD_ANALYTICS_AGENT\data\processed\integrated.parquet`
- **Quy ước độ lệch chuẩn (`ddof`):** `1` (nhất quán toàn bộ báo cáo)
- **Dữ liệu sạch tích hợp:** `45,120` dòng | **Giao dịch hoàn tất (`COMPLETED`):** `39,834`

## 1. Thống kê mô tả chính (Trên tập giao dịch hoàn tất)

| Biến phân tích | Số quan sát hợp lệ | Giá trị thiếu | Trung bình | Độ lệch chuẩn (ddof=1) | Nhỏ nhất | Q25 | Trung vị | Q75 | Lớn nhất |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Số lượng sản phẩm (`quantity`) | 39,834 | 0 | 3.075363 | 4.047256 | 1.0 | 2.0 | 3.0 | 4.0 | 150.0 |
| Đơn giá bán (`unit_price_num`) | 39,834 | 0 | 111203.266054 | 30425.500801 | 61800.0 | 84000.0 | 111800.0 | 135200.0 | 166500.0 |
| Đơn giá vốn (`unit_cost_num`) | 39,834 | 0 | 78220.924938 | 21239.475137 | 45500.0 | 61880.0 | 78260.0 | 94640.0 | 117364.0 |
| Tỷ lệ giảm giá (`discount_rate_num`) | 39,834 | 0 | 0.126197 | 0.100118 | 0.0 | 0.05 | 0.1 | 0.19 | 0.47 |
| Số ngày còn hạn (`shelf_days_remaining`) | 39,834 | 0 | 7.017673 | 4.305687 | 0.0 | 3.0 | 7.0 | 11.0 | 14.0 |
| Doanh thu giao dịch (`revenue_num`) | 39,834 | 0 | 298366.454536 | 397216.792438 | 34450.0 | 142936.0 | 258084.0 | 393432.0 | 19266000.0 |
| Lợi nhuận gộp giao dịch (`gross_profit_num`) | 39,834 | 0 | 58168.918462 | 91711.219511 | -1688902.0 | 19265.0 | 44205.0 | 84320.0 | 5070000.0 |
| Biên lợi nhuận gộp cấp giao dịch (`tx_gross_margin`) | 39,834 | 0 | 0.181821 | 0.112281 | -0.47017 | 0.129412 | 0.221053 | 0.263158 | 0.333521 |
| Số sự kiện phản hồi (`event_count`) | 39,834 | 0 | 1.510719 | 1.115434 | 0.0 | 1.0 | 2.0 | 3.0 | 3.0 |
| Điểm sự kiện trung bình (`event_score_mean`) | 30,075 | 9,759 | 2.997196 | 1.111707 | 1.0 | 2.0 | 3.0 | 4.0 | 5.0 |

## 2. Phân biệt Biên lợi nhuận gộp tổng hợp và Biên lợi nhuận gộp cấp giao dịch
- **Biên lợi nhuận gộp tổng hợp (`SUM(g) / SUM(r)`):** `0.194958`
- **Trung bình biên lợi nhuận gộp cấp giao dịch (`tx_gross_margin = g / r`, `r > 0`):** `0.181821`
- *Ghi chú:* tx_gross_margin (g/r từng giao dịch) chỉ dùng cho EDA/tương quan; biên lợi nhuận kinh doanh chuẩn là SUM(g)/SUM(r).

## 3. Phân bố giao dịch theo Trạng thái, Nhóm hàng, Khu vực, Kênh bán và Phân khúc
- **Trạng thái giao dịch (`status` trên dữ liệu sạch):** `{'COMPLETED': 39834, 'CANCELLED': 3042, 'RETURNED': 2244}`
- **Nhóm hàng (`category` – hoàn tất):** `{'MEAT': 10107, 'VEGETABLE': 9987, 'DAIRY': 9985, 'FRUIT': 9755}`
- **Khu vực (`region` – hoàn tất):** `{'BAC': 13341, 'TRUNG': 13280, 'NAM': 13213}`
- **Kênh bán (`channel` – hoàn tất):** `{'STORE': 13488, 'APP': 13249, 'PHONE': 13097}`
- **Phân khúc khách hàng (`segment` – hoàn tất):** `{'PRIORITY': 13501, 'NEW': 13197, 'REGULAR': 13136}`

## 4. Phân tích giao dịch hàng cận hạn (`shelf_days_remaining <= 3`)
- **Mẫu số hợp lệ (giao dịch hoàn tất có `shelf_days_remaining`):** `39,834` (tỷ lệ giá trị thiếu: `0.0`)
- **Số giao dịch có hàng cận hạn (≤ 3 ngày):** `10,410`
- **Tỷ lệ giao dịch có hàng cận hạn:** `0.261335`
- **Tỷ lệ giảm giá trung bình (hàng cận hạn so với hàng tiêu chuẩn):** `0.259177` so với `0.079149`

## 5. Phân tích tương quan (Trên các cặp giao dịch hoàn tất hợp lệ)

| Biến X | Biến Y | Số cặp hợp lệ (N) | Hệ số tương quan Pearson (r) | Lý do NA |
|---|---|---:|---:|---|
| Số ngày còn hạn (`shelf_days_remaining`) | Tỷ lệ giảm giá (`discount_rate_num`) | 39,834 | `-0.599985` |  |
| Số ngày còn hạn (`shelf_days_remaining`) | Biên lợi nhuận gộp cấp giao dịch (`tx_gross_margin`) | 39,834 | `0.56559` |  |
| Số ngày còn hạn (`shelf_days_remaining`) | Điểm sự kiện trung bình (`event_score_mean`) | 30,075 | `0.005275` |  |
| Tỷ lệ giảm giá (`discount_rate_num`) | Biên lợi nhuận gộp cấp giao dịch (`tx_gross_margin`) | 39,834 | `-0.94521` |  |
| Tỷ lệ giảm giá (`discount_rate_num`) | Số lượng sản phẩm (`quantity`) | 39,834 | `-0.001276` |  |
| Điểm sự kiện trung bình (`event_score_mean`) | Biên lợi nhuận gộp cấp giao dịch (`tx_gross_margin`) | 30,075 | `0.007688` |  |

## 6. Kiểm tra giá trị ngoại lai (Không tự động xóa)
- **Tổng giao dịch sạch được gắn cờ giá trị ngoại lai:** `87` (hoàn tất: `74`)
- **Số giá trị ngoại lai bị xóa tự động:** `0` (giữ nguyên 100% theo Quy tắc 4)
- **Phân bổ giá trị ngoại lai theo nhóm hàng:** `{'DAIRY': 13, 'FRUIT': 28, 'MEAT': 16, 'VEGETABLE': 17}`

## 7. Danh mục biểu đồ Phân tích khám phá dữ liệu (`reports/charts/`)

| Loại biểu đồ | Tệp | Tiêu đề | Đơn vị | Phạm vi dữ liệu | Diễn giải ngắn |
|---|---|---|---|---|---|
| Biểu đồ tần suất (Histogram) | `hist_shelf_days_remaining.png` | Phân bố giao dịch theo số ngày còn hạn sử dụng | Trục X: ngày; Trục Y: giao dịch | 39,834 giao dịch hoàn tất (2025-01..2025-12) | Trung vị số ngày còn hạn sử dụng là 7.0 ngày; nhóm hàng cận hạn (≤ 3 ngày) chiếm 10,410 giao dịch (26.13%). |
| Biểu đồ hộp (Boxplot) | `box_quantity_by_category.png` | Số lượng sản phẩm theo nhóm hàng | Trục X: nhóm hàng; Trục Y: đơn vị sản phẩm/giao dịch | 39,834 giao dịch hoàn tất trên 4 nhóm hàng (2025-01..2025-12) | Số lượng lớn nhất đạt 150 đơn vị; có 74 giao dịch hoàn tất được gắn cờ giá trị ngoại lai và giữ nguyên 100% (không xóa). |
| Biểu đồ đường (Line Chart) | `line_monthly_revenue_gp.png` | Xu hướng doanh thu theo tháng & Lợi nhuận gộp theo tháng | Trục X: tháng (YYYY-MM); Trục Y: triệu VND | 12 tháng (2025-01..2025-12), 39,834 giao dịch hoàn tất | Doanh thu cao nhất vào tháng 2025-05 (1,080.74 triệu VND) và thấp nhất vào tháng 2025-12 (859.63 triệu VND). |
| Biểu đồ phân tán (Scatter Plot) | `scatter_discount_vs_tx_margin.png` | Mối tương quan giữa tỷ lệ giảm giá và biên lợi nhuận gộp | Trục X: tỷ lệ 0–1; Trục Y: tỷ lệ (g/r cấp giao dịch) | N = 39,834 giao dịch hoàn tất có r > 0 (2025-01..2025-12) | Hệ số tương quan Pearson r = -0.9452 trên 39,834 cặp hợp lệ (phân biệt rõ với biên lợi nhuận gộp tổng hợp SUM(g)/SUM(r)). |

## 8. Giả thuyết kiểm chứng cho giai đoạn Phân tích chẩn đoán Q3–Q4
1. **H1 (Hàng cận hạn & Tỷ lệ giảm giá):** Giao dịch có hàng cận hạn (`shelf_days_remaining <= 3`) có tỷ lệ giảm giá cao hơn và biên lợi nhuận gộp thấp hơn so với nhóm hàng tiêu chuẩn (`> 3` ngày).
2. **H2 (Biến động lợi nhuận gộp Q3 so với Q4):** Chênh lệch lợi nhuận gộp giữa Q3 và Q4 năm 2025 phân bổ không đồng đều giữa các nhóm hàng, khu vực, kênh bán và một số cửa hàng cụ thể.
3. **H3 (Điểm phản hồi & Hàng cận hạn):** Điểm sự kiện trung bình (`event_score_mean`, chỉ tính trên giao dịch có sự kiện) có sự khác biệt giữa nhóm hàng cận hạn và hàng tiêu chuẩn.

*Giới hạn dữ liệu: Không đặt giả thuyết về tỷ lệ hủy hàng hay vòng quay tồn kho do không có dữ liệu tồn kho, nhập hàng và hủy hàng; `event_score` không dùng đánh giá chất lượng nhân viên.*
