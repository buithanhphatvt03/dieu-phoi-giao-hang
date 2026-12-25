# Đặc tả dữ liệu đầu vào (Input Data Schema)

Để tái sử dụng pipeline này cho một thành phố, kho hàng hoặc tập đơn hàng mới, bạn chỉ cần chuẩn bị 2 file CSV theo đúng tên cột bên dưới (khuyến nghị lưu mã hóa `UTF-8` hoặc `UTF-8-SIG`) và khai báo đường dẫn trong `config/default.json` (hoặc truyền qua CLI `--orders` / `--vehicles`).

---

## 1. `orders.csv` — Danh sách kho và đơn hàng

| Tên cột | Kiểu dữ liệu | Bắt buộc | Mô tả & Ví dụ |
| :--- | :--- | :---: | :--- |
| `Order_ID` | String | Có | Mã duy nhất. **Phải có đúng 1 dòng kho** khớp `depot.id` trong config (mặc định `DEPOT_000`), các dòng còn lại là đơn hàng (VD: `ORD_001`). |
| `Customer_Type` | String | Tùy chọn | Phân loại khách hàng (VD: `Depot`, `Dai_Ly_Tap_Hoa`, `Sieu_Thi_Mini`, `B2B_Bep_An`). |
| `District` | String | Có | Quận / huyện / khu vực (VD: `Quan_1`, `Binh_Tan`, `TP_Thu_Duc`). Có thể gắn nhãn hiển thị đẹp trong `district_labels` của file JSON config. |
| `Zone` | String | Có | Phân vùng cấm tải. Giá trị phải khớp `routing.urban_zone_value` (VD: `Noi_Do`) hoặc `routing.suburban_zone_value` (VD: `Ngoai_Thanh`). |
| `Latitude` | Float | Có | Vĩ độ GPS (WGS84, VD: `10.805031`). |
| `Longitude` | Float | Có | Kinh độ GPS (WGS84, VD: `106.673869`). |
| `Weight_KG` | Float | Có | Trọng lượng đơn hàng (kg). Dòng kho bằng `0`. |
| `Volume_M3` | Float | Có | Thể tích đơn hàng (m³). Dòng kho bằng `0.0`. |
| `TW_Type` | String | Tùy chọn | Loại khung giờ (`Depot`, `Hard`, `Soft`). |
| `TW_Start` | String | Tùy chọn | Giờ mở cửa dạng `HH:MM` (VD: `06:00`, `13:30`, `18:00`). |
| `TW_End` | String | Tùy chọn | Giờ đóng cửa dạng `HH:MM` (VD: `12:30`, `17:00`, `23:00`). |
| `TW_Start_Min` | Float/Int | Có | Giờ mở cửa quy đổi ra **phút từ 00:00** (VD: `360` = 06:00, `810` = 13:30, `1080` = 18:00). |
| `TW_End_Min` | Float/Int | Có | Giờ đóng cửa quy đổi ra **phút từ 00:00** (VD: `750` = 12:30, `1020` = 17:00, `1380` = 23:00). |
| `Service_Time_Min` | Float | Có | Thời gian dừng bốc dỡ tại điểm giao (phút). Dòng kho bằng `0`. |

**Ví dụ 2 dòng đầu:**
```csv
Order_ID,Customer_Type,District,Zone,Latitude,Longitude,Weight_KG,Volume_M3,TW_Type,TW_Start,TW_End,TW_Start_Min,TW_End_Min,Service_Time_Min
DEPOT_000,Depot,KCN_Song_Than,Ngoai_Thanh,10.892,106.746,0,0.0,Depot,05:00,22:00,300,1320,0
ORD_001,Dai_Ly_Tap_Hoa,Phu_Nhuan,Noi_Do,10.805031,106.673869,70,0.3,Soft,13:30,17:00,810,1020,11
```

---

## 2. `vehicles.csv` — Danh sách đội xe không đồng nhất

| Tên cột | Kiểu dữ liệu | Bắt buộc | Mô tả & Ví dụ |
| :--- | :--- | :---: | :--- |
| `vehicle_id` | String | Có | Mã duy nhất của từng xe (VD: `VH_01` ... `VH_26`). |
| `vehicle_type` | String | Có | Loại xe (VD: `Cargo_Van`, `14ft_Box_Truck`, `24ft_Box_Truck`). |
| `max_weight` | Float | Có | Tải trọng tối đa 1 chuyến (kg). |
| `max_volume` | Float | Có | Thể tích chứa tối đa 1 chuyến (m³). |
| `Fixed_Cost_per_Day` | Float | Có | Chi phí cố định khi mở xe trong ngày (VNĐ), chỉ tính **1 lần duy nhất** tại chuyến 1 bất kể xe chạy 1, 2 hay 3 chuyến. |
| `Variable_Cost_per_KM` | Float | Có | Chi phí biến đổi theo quãng đường (VNĐ/km). |
| `Fuel_Consumption` | Float | Tùy chọn | Mức tiêu hao nhiên liệu tham khảo (L/100km). |
| `Urban_Access` | Int (`0` / `1`) | Có | `1` = Được phép vào vùng `Noi_Do` mọi ca; `0` = Xe tải nặng bị giới hạn giờ cấm tải (chỉ được vào `Noi_Do` trong ca/khung giờ cấu hình ở `routing.urban_ban_24ft`). |

**Ví dụ:**
```csv
vehicle_id,vehicle_type,max_weight,max_volume,Fixed_Cost_per_Day,Variable_Cost_per_KM,Fuel_Consumption,Urban_Access
VH_01,Cargo_Van,1500,8.5,550000,5000,10,1
VH_11,14ft_Box_Truck,2500,19.5,800000,7500,15,1
VH_21,24ft_Box_Truck,5000,42.0,1400000,13500,22,0
```

---

## 3. Lưu ý khi ánh xạ sang các dự án mới

- Nếu dự án mới có **số ca hoặc khung giờ khác**, cập nhật mảng `shifts` trong `config/default.json` sao cho `(tw_start_min, tw_end_min)` khớp với `(TW_Start_Min, TW_End_Min)` trong `orders.csv`.
- Nếu dự án mới **không có giờ cấm tải**, đặt toàn bộ `Urban_Access = 1` trong `vehicles.csv`.
- Nếu muốn thay khoảng cách `Haversine × detour_factor` bằng ma trận đường bộ thực tế (OSRM / Google Maps / OSMnx), truyền tham số `custom_dist_km` vào `build_distance_time_matrices()` trong `src/distance.py`.
