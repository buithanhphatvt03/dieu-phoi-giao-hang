# BÁO CÁO PHÂN TÍCH KINH DOANH: TỐI ƯU ĐIỀU PHỐI ĐỘI XE ĐA CHUYẾN (MT-HFVRPTW)

> **Phạm vi:** TP. Hồ Chí Minh — Kế hoạch điều phối 1 ngày (`DEPOT_000`, KCN Sóng Thần)  
> **Nguồn dữ liệu kiểm chứng:** `orders.csv` (300 đơn), `vehicles.csv` (26 xe), `ga_routes_excel_ready.csv` (55 chuyến), `ga_gantt_matrix.csv` (23 xe hoạt động), kết quả Audit từ `mt_hfvrptw_ga.py`  
> **Phương pháp:** Genetic Algorithm (GA) + hậu xử lý 2-opt, ràng buộc cứng tải trọng, thể tích, khung giờ giao hàng, `turnaround ≥ 30 phút`, và cấm tải xe `24ft` vào Nội đô (chỉ được vào `13:30–16:00` Ca 2).

---

## 1. Tóm tắt điều hành (Executive Summary)

* **Kết quả tối ưu:** Giải thuật phục vụ **100% đơn hàng (300/300)** đúng khung giờ cứng, **0 vi phạm cấm tải/tải trọng/thể tích/thời gian quay đầu**, sử dụng **23/26 xe (88.5%)** thực hiện **55 chuyến** trên tổng quãng đường **2,578.99 km**.
* **Tổng chi phí vận hành trong ngày:** **36,867,397 VNĐ** *(đã bao gồm **18,550,000 VNĐ** định phí mở xe — 50.3%, và **18,317,397 VNĐ** biến phí theo km — 49.7%)*, tương đương **122,891 VNĐ/đơn** | **342 VNĐ/kg** | **14,295 VNĐ/km**. *(Chênh lệch 2 VNĐ so với `36,867,399 VNĐ` trong log tối ưu là do làm tròn biến phí nguyên đồng trên từng dòng CSV).*
* **Hiệu quả thuật toán:** Chi phí giảm **6,169,543 VNĐ (-14.3%)** từ nghiệm khả thi đầu tiên ở Thế hệ 0 (**43,036,942 VNĐ**) xuống **37,480,125 VNĐ** ở Thế hệ 250 và **36,867,399 VNĐ** sau bước tinh chỉnh nội tuyến `2-opt`.
* **Quyết định trọng tâm đề xuất:** Tập trung **san tải Ca Chiều (`13:30–17:00`)** thay vì mua thêm xe mới, vì riêng Ca Chiều chiếm **65.7% số đơn** và buộc mở **70.9% tổng định phí cả ngày**.

---

## 2. Phân tích bằng chứng & Insight cốt lõi

### Insight 1: Nút thắt vận hành là **tải trọng (kg)**, không phải thể tích (m³)
* **Quan sát (Observation):** Tỷ lệ lấp đầy trung bình toàn đội theo trọng lượng đạt **87.67%** (riêng `14ft_Box_Truck` đạt **95.07%**, chuyến cao nhất **99.88%**), trong khi lấp đầy thể tích chỉ đạt **48.48%** (`24ft_Box_Truck` chỉ **32.12%**).
* **Diễn giải (Interpretation):** Cơ cấu hàng hóa hiện tại là **hàng nặng, gọn** (mật độ trung bình `107,869 kg / 399.58 m³ ≈ 270 kg/m³`). Các chuyến đều chạm trần tải trọng trước khi đầy thùng.
* **Hệ quả quyết định:** Không cần ưu tiên thùng xe siêu thể tích; nếu mở rộng năng lực đội xe trong tương lai, cần đánh giá **chỉ số tải trọng (kg)** và chi phí cố định/tấn thay vì số khối (m³).

### Insight 2: Ca Chiều (`13:30–17:00`) là "đỉnh tải" quyết định quy mô đội xe và định phí
| Ca giao hàng | Số chuyến | Số đơn (% tổng) | Tổng tải (kg) | Định phí (VNĐ) | Biến phí (VNĐ) | Tổng chi phí (% tổng) | Chi phí/đơn | Lấp đầy tải TB |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Ca Sáng (`06:00–12:30`)** | 10 | 51 (17.0%) | 25,775 | 5,400,000 | 4,458,397 | 9,858,397 (26.7%) | **193,302** | 93.74% |
| **Ca Chiều (`13:30–17:00`)** | **31** | **197 (65.7%)** | **57,910** | **13,150,000** | **10,059,353** | **23,209,353 (63.0%)** | 117,814 | **83.03%** |
| **Ca Tối (`18:00–23:00`)** | 14 | 52 (17.3%) | 24,184 | **0** | 3,799,647 | 3,799,647 (10.3%) | **73,070** | 93.62% |

* **Quan sát:** Ca Chiều dồn **197 đơn (65.7%)** vào khung ngắn chỉ **3.5 giờ**, cần tới **31/55 chuyến** (tỷ lệ lấp đầy tải TB tụt xuống **83.03%**, thấp hơn ~10 điểm % so với Ca Sáng và Ca Tối).
* **Lưu ý kế toán (Caveat quan trọng):** Chi phí/đơn Ca Tối thấp đột biến (**73,070 VNĐ/đơn**) **một phần do quy tắc hạch toán định phí**: định phí chỉ ghi nhận **1 lần duy nhất ở chuyến đầu tiên** xe rời kho trong ngày. Ca Tối tái sử dụng 100% xe đã mở ở Ca Sáng/Ca Chiều nên không phát sinh định phí mới (`0 VNĐ`), chứ **không đồng nghĩa** biến phí/km Ca Tối rẻ gấp 2.6 lần Ca Sáng.
* **Diễn giải đúng:** Tổng chi phí định phí ngày (`18.55 triệu VNĐ`) bị đẩy lên cao vì **phải đủ xe để gánh đỉnh 197 đơn trong 3.5 giờ Ca Chiều**.

### Insight 3: `14ft_Box_Truck` là đội xe hiệu quả nhất; `24ft_Box_Truck` đắt nhất nhưng chưa thể loại bỏ ngay
| Loại xe | Xe mở / Tổng | Số chuyến | Số đơn | Tổng tải (kg) | Định phí (VNĐ) | Biến phí (VNĐ) | Tổng chi phí (VNĐ) | Chi phí/đơn | Chi phí/kg | Lấp đầy tải TB |
| :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Cargo_Van** | 9 / 10 | 26 | 84 | 32,653 | 4,950,000 | 5,545,154 | 10,495,154 | 124,942 | 321 | 83.73% |
| **14ft_Box_Truck** | **10 / 10** | 24 | **161** | **57,041** | 8,000,000 | 8,840,319 | 16,840,319 | **104,598** | **295** | **95.07%** |
| **24ft_Box_Truck** | 4 / 6 | 5 | 55 | 18,175 | 5,600,000 | 3,931,924 | 9,531,924 | **173,308** | **524** | **72.70%** |

* **Quan sát:**
  * **`14ft_Box_Truck`** hoạt động **100% đội xe (10/10)**, gánh **53.7% tổng số đơn** và **52.9% tổng khối lượng** với đơn giá rẻ nhất: **104,598 VNĐ/đơn (295 VNĐ/kg)** — rẻ hơn `24ft` tới **39.6%/đơn** và **43.7%/kg**.
  * **`24ft_Box_Truck`** chỉ mở 4/6 xe (nhàn rỗi `VH_25`, `VH_26`), chạy trung bình chỉ **1.25 chuyến/xe**, tải TB **72.70%**, chi phí lên tới **173,308 VNĐ/đơn (524 VNĐ/kg)**.
  * **`Cargo_Van`** có 1 xe nhàn rỗi (`VH_10`), hiệu quả đứng giữa (**124,942 VNĐ/đơn**), rất linh hoạt để nối 3 chuyến/ngày trong nội đô.
* **Không vội kết luận cực đoan:** Dù `24ft` đắt nhất trên từng đơn, **không thể kết luận nên cắt bỏ toàn bộ xe `24ft`**, vì toàn bộ `10/10` xe `14ft` đã hoạt động hết công suất. 4 xe `24ft` vẫn đang giải tỏa **55 đơn** (trong đó có **11 điểm Nội đô hợp lệ** trong khung `13:30–16:00` Ca 2).

### Insight 4: Rủi ro vận hành ẩn — thời gian quay đầu (turnaround) đang sát ngưỡng cứng 30 phút
* **Quan sát:** Có **13/23 xe (56.5%)** chạy tối đa **3 chuyến/ngày**, **6 xe** chạy 2 chuyến và **4 xe** chạy 1 chuyến. Thời gian nghỉ quay đầu tại kho có **trung vị đúng bằng 30.0 phút** ở cả hai cặp chuyến `1→2` (min 30, max 282 phút) và `2→3` (min 30, max 84 phút).
* **Rủi ro thực tế (Adverse Finding):** Kế hoạch hiện tại **không có biên độ an toàn (buffer)** giữa các chuyến nối tiếp. Trong thực tế tại TP.HCM, chỉ cần kẹt xe hoặc chờ dỡ hàng tại siêu thị chậm **15–20 phút** ở chuyến trước sẽ gây **trễ dây chuyền** cho chuyến tiếp theo trong Ca Chiều/Ca Tối.

### Insight 5: Phân bố địa lý — đơn hàng tập trung ở Nội đô (60%)
* **Nội đô (`Noi_Do`):** **180 đơn (60.0%)**, **63,297 kg** (`234.99 m³`).
* **Ngoại thành (`Ngoai_Thanh`):** **120 đơn (40.0%)**, **44,572 kg** (`164.59 m³`).
* **Top 6 quận/huyện chiếm 58.0% tổng số đơn (174/300):** Quận 1 (`33`), Bình Tân (`30`), Phú Nhuận (`29`), TP. Thủ Đức (`29`), Bình Chánh (`27`), Bình Thạnh (`26`). Huyện ít đơn nhất là Hóc Môn (`13`).

---

## 3. Giới hạn & giả định cần lưu ý trước khi triển khai thực tế

1. **Khoảng cách & vận tốc giả định:** Ma trận đang dùng **`Haversine × 1.3`** và vận tốc đồng nhất **`40 km/h`**. Chưa phản ánh ùn tắc giờ cao điểm (07:00–09:00, 16:30–19:00) hay đường cấm/một chiều thực tế tại TP.HCM.
2. **Định phí & hạch toán theo ca:** So sánh chi phí/đơn giữa 3 ca cần tách bạch biến phí trực tiếp theo ca và định phí mở xe toàn ngày để tránh hiểu nhầm rằng "chuyển đơn sang Ca Tối sẽ tự động giảm chi phí xuống 73k/đơn" (nếu vượt năng lực xe đã mở thì vẫn phát sinh định phí mới).
3. **Chưa xét ràng buộc nhân sự & bốc dỡ tại kho:** Chưa đưa giới hạn số giờ lái liên tục của tài xế hoặc năng lực cổng xuất hàng (dock capacity) khi nhiều xe cùng quay về kho lúc `14:30–16:00`.

---

## 4. Khuyến nghị & bước hành động tiếp theo

| Ưu tiên | Hành động đề xuất | Căn cứ từ dữ liệu | Cách kiểm chứng tiếp theo |
| :---: | :--- | :--- | :--- |
| **1 (Cao)** | **Thử nghiệm giãn/san tải một phần đơn `Dai_Ly_Tap_Hoa` từ Ca Chiều sang Ca Sáng hoặc Ca Tối** | Ca Chiều chiếm **65.7% đơn** và ép mở đỉnh đội xe; Ca Sáng/Ca Tối có biên thời gian rộng hơn (`6.5h` và `5h`). | Chạy lại `mt_hfvrptw_ga.py` với kịch bản dịch chuyển `15%–25%` đơn Ca Chiều sang Ca Sáng/Tối để đo số xe giảm được & định phí tiết kiệm thực. |
| **2 (Cao)** | **Tăng `turnaround_min` từ `30` → `45` phút trong kịch bản chạy thử (buffer kẹt xe)** | Trung vị nghỉ giữa chuyến đang sát đúng **`30.0 phút`**, rất dễ trễ dây chuyền. | Chạy kịch bản độ nhạy (`sensitivity test`) `turnaround = 45 phút` để đo chi phí đánh đổi đổi lấy độ tin cậy giao hàng. |
| **3 (Trung bình)** | **Thay ma trận `Haversine × 1.3` bằng ma trận đường bộ thực (`osmnx` / API giao thông)** | Hàm `build_distance_time_matrices` trong `mt_hfvrptw_ga.py` đã tách sẵn tham số `custom_dist_km`. | So sánh quãng đường, giờ đến thực tế và kiểm tra lại khả năng đáp ứng khung `13:30–16:00` của xe `24ft`. |
| **4 (Trung bình)** | **Đánh giá lại cơ cấu đội xe khi mở rộng (`14ft` vs `24ft`)** | `14ft` đang dùng **10/10** và có đơn giá thấp nhất (`295 đ/kg`), trong khi `24ft` dư 2 xe (`VH_25`, `VH_26`) và đắt hơn **77.6%/kg**. | Mô phỏng kịch bản thay 2 xe `24ft` chưa dùng bằng 2 xe `14ft` (hoặc thuê ngoài `14ft` theo ngày) để kiểm tra tổng chi phí. |
