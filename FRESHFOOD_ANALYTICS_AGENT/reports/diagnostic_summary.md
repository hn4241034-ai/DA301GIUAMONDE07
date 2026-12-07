# BÁO CÁO PHÂN TÍCH CHẨN ĐOÁN Q3 SO VỚI Q4 NĂM 2025 (ĐIỂM KIỂM DUYỆT CP4)

- **Mã phiên:** `RUN-20261205-135313-74D456`
- **Phạm vi cửa hàng đồng nhất (`same_store_scope`):** `30` cửa hàng chung giữa Q3 (`07-09/2025`) và Q4 (`10-12/2025`).
- **Biến động lợi nhuận gộp tổng (`Q4 - Q3`):** `-250567638 VND`

## 1. Bằng chứng dữ liệu (Evidence) – So sánh Q3 và Q4 năm 2025

| Chỉ số KPI | Q3 2025 | Q4 2025 | Chênh lệch (`Q4 - Q3`) | Tỷ lệ thay đổi | Đơn vị |
|---|---:|---:|---:|---:|---|
| clean_tx_count (`clean_tx_count`) | 11429 | 11326 | -103 | -0.009012 | transactions |
| completed_tx_count (`completed_tx_count`) | 10167 | 9767 | -400 | -0.039343 | transactions |
| total_revenue (`total_revenue`) | 3080606126 | 2642238330 | -438367796 | -0.142299 | VND |
| total_cogs (`total_cogs`) | 2439706360 | 2251906202 | -187800158 | -0.076977 | VND |
| total_gross_profit (`total_gross_profit`) | 640899766 | 390332128 | -250567638 | -0.390962 | VND |
| gross_margin_total (`gross_margin_total`) | 0.208043 | 0.147728 | -0.060316 | NA | ratio |
| avg_completed_tx_value (`avg_completed_tx_value`) | 303000.50 | 270527.11 | -32473.39 | -0.107173 | VND/transaction |
| near_expiry_sales_ratio (`near_expiry_sales_ratio`) | 0.258778 | 0.263029 | 0.004250 | NA | ratio |

## 2. Bằng chứng dữ liệu (Evidence) – Phân rã biến động lợi nhuận gộp theo từng chiều độc lập

*Lưu ý: Mỗi chiều dưới đây được đối soát dữ liệu độc lập khớp tuyệt đối với chênh lệch tổng; tuyệt đối không cộng gộp hai chiều khác nhau.*

### Chiều Cửa hàng (`store_id`) — Đối soát dữ liệu: tổng nhóm = `-250567638` so với tổng = `-250567638`, sai lệch = `0`
| Nhóm phân tích | Lợi nhuận gộp Q3 (VND) | Lợi nhuận gộp Q4 (VND) | Biến động lợi nhuận gộp (VND) | Tỷ trọng đóng góp |
|---|---:|---:|---:|---:|
| U023 (`U023`) | 23894990 | 9433226 | -14461764 | 0.057716 |
| U017 (`U017`) | 21194115 | 7118583 | -14075532 | 0.056175 |
| U008 (`U008`) | 24469057 | 11415938 | -13053119 | 0.052094 |
| U029 (`U029`) | 20819724 | 8177673 | -12642051 | 0.050454 |
| U020 (`U020`) | 23445149 | 10824581 | -12620568 | 0.050368 |
| U012 (`U012`) | 25493997 | 12984051 | -12509946 | 0.049926 |
| U005 (`U005`) | 19971476 | 8696861 | -11274615 | 0.044996 |
| U026 (`U026`) | 22755624 | 11537303 | -11218321 | 0.044772 |
| U002 (`U002`) | 19403839 | 9709266 | -9694573 | 0.038690 |
| U014 (`U014`) | 19659694 | 10359378 | -9300316 | 0.037117 |

### Chiều Nhóm hàng (`category`) — Đối soát dữ liệu: tổng nhóm = `-250567638` so với tổng = `-250567638`, sai lệch = `0`
| Nhóm phân tích | Lợi nhuận gộp Q3 (VND) | Lợi nhuận gộp Q4 (VND) | Biến động lợi nhuận gộp (VND) | Tỷ trọng đóng góp |
|---|---:|---:|---:|---:|
| Rau củ (VEGETABLE) (`VEGETABLE`) | 165077249 | 64699171 | -100378078 | 0.400603 |
| Thịt tươi (MEAT) (`MEAT`) | 163122906 | 109023281 | -54099625 | 0.215908 |
| Sữa & chế phẩm (DAIRY) (`DAIRY`) | 157951619 | 106903214 | -51048405 | 0.203731 |
| Trái cây (FRUIT) (`FRUIT`) | 154747992 | 109706462 | -45041530 | 0.179758 |

### Chiều Sản phẩm (`product_id`) — Đối soát dữ liệu: tổng nhóm = `-250567638` so với tổng = `-250567638`, sai lệch = `0`
| Nhóm phân tích | Lợi nhuận gộp Q3 (VND) | Lợi nhuận gộp Q4 (VND) | Biến động lợi nhuận gộp (VND) | Tỷ trọng đóng góp |
|---|---:|---:|---:|---:|
| P013 (`P013`) | 7706566 | 712818 | -6993748 | 0.027912 |
| P053 (`P053`) | 6668912 | 659309 | -6009603 | 0.023984 |
| P033 (`P033`) | 8309408 | 3045180 | -5264228 | 0.021009 |
| P097 (`P097`) | 7528441 | 2291187 | -5237254 | 0.020902 |
| P082 (`P082`) | 7061831 | 2204091 | -4857740 | 0.019387 |
| P041 (`P041`) | 6658103 | 2023240 | -4634863 | 0.018497 |
| P113 (`P113`) | 7098881 | 2587738 | -4511143 | 0.018004 |
| P089 (`P089`) | 8095559 | 3675831 | -4419728 | 0.017639 |
| P096 (`P096`) | 8271464 | 4010840 | -4260624 | 0.017004 |
| P085 (`P085`) | 6643702 | 2401892 | -4241810 | 0.016929 |

### Chiều Khu vực (`region`) — Đối soát dữ liệu: tổng nhóm = `-250567638` so với tổng = `-250567638`, sai lệch = `0`
| Nhóm phân tích | Lợi nhuận gộp Q3 (VND) | Lợi nhuận gộp Q4 (VND) | Biến động lợi nhuận gộp (VND) | Tỷ trọng đóng góp |
|---|---:|---:|---:|---:|
| Miền Nam (NAM) (`NAM`) | 215407793 | 98330591 | -117077202 | 0.467248 |
| Miền Bắc (BAC) (`BAC`) | 215053388 | 145748746 | -69304642 | 0.276591 |
| Miền Trung (TRUNG) (`TRUNG`) | 210438585 | 146252791 | -64185794 | 0.256162 |

### Chiều Kênh bán (`channel`) — Đối soát dữ liệu: tổng nhóm = `-250567638` so với tổng = `-250567638`, sai lệch = `0`
| Nhóm phân tích | Lợi nhuận gộp Q3 (VND) | Lợi nhuận gộp Q4 (VND) | Biến động lợi nhuận gộp (VND) | Tỷ trọng đóng góp |
|---|---:|---:|---:|---:|
| Điện thoại (PHONE) (`PHONE`) | 218577499 | 29470340 | -189107159 | 0.754715 |
| Cửa hàng (STORE) (`STORE`) | 213491618 | 181943754 | -31547864 | 0.125906 |
| Ứng dụng (APP) (`APP`) | 208830649 | 178918034 | -29912615 | 0.119379 |

### Chiều Phân khúc khách hàng (`segment`) — Đối soát dữ liệu: tổng nhóm = `-250567638` so với tổng = `-250567638`, sai lệch = `0`
| Nhóm phân tích | Lợi nhuận gộp Q3 (VND) | Lợi nhuận gộp Q4 (VND) | Biến động lợi nhuận gộp (VND) | Tỷ trọng đóng góp |
|---|---:|---:|---:|---:|
| Khách hàng mới (NEW) (`NEW`) | 215461628 | 125266854 | -90194774 | 0.359962 |
| Khách hàng thường xuyên (REGULAR) (`REGULAR`) | 216221242 | 129350809 | -86870433 | 0.346695 |
| Khách hàng ưu tiên (PRIORITY) (`PRIORITY`) | 209216896 | 135714465 | -73502431 | 0.293344 |

### Chiều Nhóm hạn sử dụng (`expiry_group`) — Đối soát dữ liệu: tổng nhóm = `-250567638` so với tổng = `-250567638`, sai lệch = `0`
| Nhóm phân tích | Lợi nhuận gộp Q3 (VND) | Lợi nhuận gộp Q4 (VND) | Biến động lợi nhuận gộp (VND) | Tỷ trọng đóng góp |
|---|---:|---:|---:|---:|
| Hàng tiêu chuẩn (> 3 ngày) (`STANDARD_GT_3`) | 595015706 | 396982879 | -198032827 | 0.790337 |
| Hàng cận hạn (<= 3 ngày) (`NEAR_EXPIRY_LE_3`) | 45884060 | -6650751 | -52534811 | 0.209663 |

## 3. Bằng chứng dữ liệu (Evidence) – So sánh biên lợi nhuận gộp giữa hàng cận hạn và hàng tiêu chuẩn (`shelf_days_remaining <= 3`)

| Phạm vi | Nhóm hạn sử dụng | Giao dịch hoàn tất / Mẫu số | Tỷ lệ thiếu hạn | Doanh thu (VND) | Giá vốn hàng bán (VND) | Lợi nhuận gộp (VND) | Biên lợi nhuận gộp tổng hợp | Tỷ lệ giảm giá trung bình | Điểm sự kiện TB (N có sự kiện) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Cả năm 2025 | Hàng cận hạn (<= 3 ngày) | 10,410 / 39,834 (0.261335) | 0.0 | 2639640972 | 2509304512 | 130336460 | 0.049377 | 0.259177 | 2.986015 (7,925) |
| Cả năm 2025 | Hàng tiêu chuẩn (> 3 ngày) | 29,424 / 39,834 (0.738665) | 0.0 | 9245488378 | 7058724140 | 2186764238 | 0.236522 | 0.079149 | 3.001196 (22,150) |
| Quý 3/2025 (30 cửa hàng chung) | Hàng cận hạn (<= 3 ngày) | 2,631 / 10,167 (0.258778) | 0.0 | 683722170 | 637838110 | 45884060 | 0.067109 | 0.248252 | 2.993753 (2,001) |
| Quý 3/2025 (30 cửa hàng chung) | Hàng tiêu chuẩn (> 3 ngày) | 7,536 / 10,167 (0.741222) | 0.0 | 2396883956 | 1801868250 | 595015706 | 0.248246 | 0.068735 | 3.039816 (5,697) |
| Quý 4/2025 (30 cửa hàng chung) | Hàng cận hạn (<= 3 ngày) | 2,569 / 9,767 (0.263029) | 0.0 | 616332961 | 622983712 | -6650751 | -0.010791 | 0.292207 | 3.004397 (1,971) |
| Quý 4/2025 (30 cửa hàng chung) | Hàng tiêu chuẩn (> 3 ngày) | 7,198 / 9,767 (0.736971) | 0.0 | 2025905369 | 1628922490 | 396982879 | 0.195953 | 0.111837 | 2.980627 (5,420) |
| Nhóm Sữa (DAIRY) | Hàng cận hạn (<= 3 ngày) | 2,626 / 9,985 (0.262994) | 0.0 | 697578788 | 662266072 | 35312716 | 0.050622 | 0.258534 | 2.98982 (1,981) |
| Nhóm Sữa (DAIRY) | Hàng tiêu chuẩn (> 3 ngày) | 7,359 / 9,985 (0.737006) | 0.0 | 2352423032 | 1802802404 | 549620628 | 0.233640 | 0.080374 | 2.999252 (5,567) |
| Nhóm Trái cây (FRUIT) | Hàng cận hạn (<= 3 ngày) | 2,576 / 9,755 (0.264070) | 0.0 | 681801440 | 647211448 | 34589992 | 0.050733 | 0.257974 | 2.973956 (1,971) |
| Nhóm Trái cây (FRUIT) | Hàng tiêu chuẩn (> 3 ngày) | 7,179 / 9,755 (0.735930) | 0.0 | 2338366291 | 1785284228 | 553082063 | 0.236525 | 0.078725 | 3.011512 (5,400) |
| Nhóm Thịt tươi (MEAT) | Hàng cận hạn (<= 3 ngày) | 2,619 / 10,107 (0.259127) | 0.0 | 649036241 | 617232122 | 31804119 | 0.049002 | 0.258347 | 3.005492 (2,003) |
| Nhóm Thịt tươi (MEAT) | Hàng tiêu chuẩn (> 3 ngày) | 7,488 / 10,107 (0.740873) | 0.0 | 2413797594 | 1841150324 | 572647270 | 0.237239 | 0.078723 | 3.008342 (5,674) |
| Nhóm Rau củ (VEGETABLE) | Hàng cận hạn (<= 3 ngày) | 2,589 / 9,987 (0.259237) | 0.0 | 611224503 | 582594870 | 28629633 | 0.046840 | 0.261866 | 2.97445 (1,970) |
| Nhóm Rau củ (VEGETABLE) | Hàng tiêu chuẩn (> 3 ngày) | 7,398 / 9,987 (0.740763) | 0.0 | 2140901461 | 1629487184 | 511414277 | 0.238878 | 0.078774 | 2.98569 (5,509) |

## 4. Tổng hợp phát hiện Phân tích chẩn đoán (Phân tách bắt buộc Bằng chứng dữ liệu và Nhận định suy luận)

### Phát hiện 1: Biến động lợi nhuận gộp Q4 so với Q3 năm 2025
- **Evidence:** (Bằng chứng dữ liệu) Trên cùng phạm vi `30` cửa hàng (Q3: `10,167` giao dịch hoàn tất; Q4: `9,767` giao dịch hoàn tất), tổng lợi nhuận gộp thay đổi `-250567638 VND` (Q3: `640899766 VND` → Q4: `390332128 VND`). Chiều nhóm hàng dẫn đầu bởi Rau củ (VEGETABLE) (`VEGETABLE`, Δ lợi nhuận gộp = `-100378078 VND`, đóng góp `0.400603`); chiều khu vực dẫn đầu bởi Miền Nam (NAM) (`NAM`, Δ lợi nhuận gộp = `-117077202 VND`, đóng góp `0.467248`); chiều nhóm hạn sử dụng dẫn đầu bởi Hàng tiêu chuẩn (> 3 ngày) (`STANDARD_GT_3`, Δ lợi nhuận gộp = `-198032827 VND`, đóng góp `0.790337`).
- **Inference:** (Nhận định suy luận) Biến động lợi nhuận gộp phân bổ không đồng đều giữa các nhóm hàng, khu vực và nhóm hạn sử dụng, gợi ý cần kiểm tra đồng thời cơ cấu sản lượng, giá bán–giá vốn hàng bán và tỷ lệ giảm giá tại các nhóm đóng góp lớn nhất (không quy kết tỷ lệ giảm giá là nguyên nhân duy nhất).

### Phát hiện 2: So sánh biên lợi nhuận gộp giữa hàng cận hạn và hàng tiêu chuẩn (`shelf_days_remaining <= 3`)
- **Evidence:** (Bằng chứng dữ liệu) Bảng Mục 3 thể hiện chi tiết số giao dịch, doanh thu, giá vốn hàng bán, lợi nhuận gộp, biên lợi nhuận gộp tổng hợp và tỷ lệ giảm giá trung bình của nhóm hàng cận hạn (`NEAR_EXPIRY_LE_3`) so với hàng tiêu chuẩn (`STANDARD_GT_3`) trên toàn năm 2025, Q3, Q4 và từng nhóm hàng (công bố rõ mẫu số và tỷ lệ thiếu `shelf_days_remaining`).
- **Inference:** (Nhận định suy luận) Tỷ lệ giảm giá trung bình cao hơn và biên lợi nhuận gộp tổng hợp thấp hơn ở nhóm hàng cận hạn là mối tương quan quan sát được trong dữ liệu bán hàng; **không kết luận tỷ lệ giảm giá là nguyên nhân duy nhất** làm thay đổi lợi nhuận và không suy diễn tỷ lệ hủy hàng vật lý do thiếu dữ liệu tồn kho/nhập–hủy hàng.

### Phát hiện 3: Tín hiệu điểm sự kiện & Bối cảnh khuyến mại
- **Evidence:** (Bằng chứng dữ liệu) `event_score_mean` được tính riêng trên các giao dịch có sự kiện (`event_count > 0`, công bố rõ N), còn `promo_index` trong `context.csv` là chỉ số quy ước 0–10 ở cấp tháng–cửa hàng.
- **Inference:** (Nhận định suy luận) `promo_index` chỉ đóng vai trò biến bối cảnh (không phải tỷ lệ giảm giá `discount_rate`), và `event_score` là điểm phản hồi giả lập nên tuyệt đối không suy diễn chất lượng nhân viên.

## 5. Giới hạn dữ liệu bắt buộc công bố
- Không có dữ liệu tồn kho (inventory), đơn nhập hàng (purchasing) hoặc nhật ký hủy hàng (spoilage/waste) -> không đủ dữ liệu để kết luận tỷ lệ hủy hàng hay vòng quay kho.
- event_score là điểm phản hồi giả lập, không dùng để đánh giá chất lượng nhân viên.
- promo_index trong context.csv chỉ là biến bối cảnh (0-10), không phải discount_rate.
