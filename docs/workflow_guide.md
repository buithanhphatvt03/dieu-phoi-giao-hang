# Kế Hoạch Triển Khai: Tối Ưu Điều Phối Giao Hàng MT-HFVRPTW bằng Genetic Algorithm (GA)

Tôi muốn bạn thực hiện dự án tối ưu điều phối giao hàng **Multi-Trip Heterogeneous Fleet VRPTW (MT-HFVRPTW)** bằng thuật toán **Genetic Algorithm (GA)** trên dữ liệu thật trong thư mục hiện tại (`orders.csv` và `vehicles.csv`).

Hãy làm theo đúng **5 giai đoạn** dưới đây, hoàn thành và báo cáo ngắn gọn từng giai đoạn trước khi chuyển sang bước tiếp theo:

---

## Giai đoạn 1: Khám phá & Chuẩn hóa dữ liệu (EDA)
- Đọc `orders.csv` và `vehicles.csv`, in ra số dòng, tên cột đầy đủ, kiểm tra giá trị thiếu/bất thường.
- Loại bỏ dòng kho (`DEPOT_000`) nếu nằm chung trong `orders.csv`, lưu tọa độ kho riêng.
- Thống kê nhanh:
  1. Tổng số đơn, tổng `Weight_KG`, tổng `Volume_M3`.
  2. Phân bổ số đơn và tải trọng theo **3 ca giao hàng** (`06:00–12:30`, `13:30–17:00`, `18:00–23:00`).
  3. Tỷ lệ đơn **Nội Đô** vs **Ngoại Thành** (từ cột `Zone`).
  4. Xác nhận 26 xe trong `vehicles.csv` (`VH_01`–`VH_10` `Cargo_Van`, `VH_11`–`VH_20` `14ft_Box_Truck`, `VH_21`–`VH_26` `24ft_Box_Truck`).

## Giai đoạn 2: Xây dựng Ma trận khoảng cách & thời gian
- Viết hàm tạo ma trận `dist_km` và `time_min` tách riêng (tạm dùng **`Haversine × 1.3`** và vận tốc trung bình **`40 km/h`** nếu chưa có ma trận đường bộ thực tế).
- Thiết kế sao cho sau này tôi có thể thay dễ dàng bằng ma trận từ `osmnx` / `scipy`.

## Giai đoạn 3: Thiết kế & Cài đặt Genetic Algorithm (`mt_hfvrptw_ga.py`)
- **Mã hóa nhiễm sắc thể (Chromosome):** Hoán vị các đơn hàng (đảm bảo mỗi đơn xuất hiện đúng 1 lần).
- **Bộ giải mã (Decoder / Split Procedure):** Duyệt từng đơn theo thứ tự trên nhiễm sắc thể, ưu tiên nhét vào chuyến/xe đã mở trước (để giảm Fixed Cost), sau đó mới mở chuyến mới (Multi-Trip) hoặc xe mới phù hợp.
- **Ràng buộc cứng bắt buộc:**
  1. Tải trọng (`Weight_KG <= max_weight`) và thể tích (`Volume_M3 <= max_volume`) cho từng chuyến.
  2. Khung giờ giao hàng cứng (`TW_Start_Min <= thời điểm giao <= TW_End_Min`), có tính `Service_Time_Min`.
  3. Multi-Trip: tối đa `max_trips = 3` chuyến/xe/ngày, thời gian quay đầu tại kho `turnaround_min = 30` phút.
  4. **Cấm xe `24ft_Box_Truck` (`Urban_Access == 0`) vào Nội Đô**:
     - Cấm tuyệt đối ca sáng (`06:00–12:30`) và ca tối (`18:00–23:00`).
     - Ca chiều (`13:30–17:00`) chỉ được vào Nội Đô trong đúng khung `13:30–16:00` (`810–960` phút).
- **Hàm thích nghi (Fitness Function):**
  - `Fixed_Cost_per_Day` chỉ tính **1 lần/ngày cho mỗi đầu xe vật lý được mở**, không tính lặp theo số chuyến.
  - Cộng `Variable_Cost_per_KM × tổng km` của từng chuyến.
  - Phạt nặng (`10,000,000 đ/đơn`) cho bất kỳ đơn nào không xếp được xe hoặc vi phạm ràng buộc cứng.
- **Toán tử tiến hóa:** Tournament Selection (`k=3`), Elitism (giữ top 4), Order Crossover (`OX`), và Mutation kết hợp `Swap` / `Inversion` / `Insert`.

## Giai đoạn 4: Thực thi & Kiểm chứng (Validation)
- Chạy **test nhanh trước** trên riêng **ca sáng (`06:00–12:30`)** với `pop_size = 60, generations = 150`.
- Sau khi xác nhận `0` đơn rớt và không vi phạm giờ cấm tải, chạy tiếp trên **toàn bộ đơn hàng cả 3 ca** (`pop_size = 100, generations = 250`).
- Viết hàm **kiểm tra hậu kỳ (Audit)** tự động quét kết quả và xác nhận:
  - Có xe `VH_21`–`VH_26` (`24ft`) nào vào Nội Đô ngoài khung `13:30–16:00` không?
  - Có chuyến nào vượt `max_weight` hoặc `max_volume` không?
  - Có cặp chuyến liên tiếp nào của cùng 1 xe vi phạm `turnaround_min = 30` phút không?
  - `Fixed_Cost_Day_VND` có đúng chỉ tính ở `Trip == 1` không?

## Giai đoạn 5: Xuất kết quả & Báo cáo
- Xuất lịch trình chi tiết ra `ga_routes_result.csv` gồm các cột: `Vehicle_ID`, `vehicle_type`, `Trip`, `Route`, `Stop_Times`, `Load_kg`, `Fill_Weight_%`, `Volume_m3`, `Fill_Volume_%`, `Distance_km`, `Start_Time`, `End_Time`, `Duration_min`, `Var_Cost_VND`, `Fixed_Cost_Day_VND`.
- Vẽ biểu đồ hội tụ của GA (Best Cost theo từng thế hệ) lưu thành `ga_convergence.png`.
- In bảng tóm tắt KPI: Tổng số xe mở theo loại, Tổng số chuyến, Tổng chi phí (Fixed + Variable), Tỷ lệ lấp đầy trung bình theo trọng lượng/thể tích, và Tỷ lệ giao đúng giờ.