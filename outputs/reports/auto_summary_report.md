# Báo cáo tự động: Điều Phối Giao Hàng Đa Chuyến (MT-HFVRPTW)

> **Khu vực:** TP. Hồ Chí Minh | **Đơn hàng:** 300 (107,869 kg / 399.58 m³) | **Đội xe:** 26 xe
> **Tham số:** `Haversine × 1.3`, tốc độ `40.0 km/h`, `turnaround ≥ 30.0 phút`, `max_trips = 3`

## 1. Kết quả tối ưu GA + 2-opt (Audit 6/6 PASS)

| Chỉ số KPI | Giá trị |
| :--- | ---: |
| Đơn phục vụ thành công | **300 / 300** (100.0%) |
| Xe huy động | **23 / 26** |
| Tổng số chuyến | **55** |
| Tổng quãng đường | **2,578.99 km** |
| Định phí mở xe (1 lần/xe/ngày) | **18,550,000 VNĐ** (50.3%) |
| Biến phí vận hành (theo km) | **18,317,397 VNĐ** (49.7%) |
| **Tổng chi phí ngày** | **36,867,397 VNĐ** (122,891 đ/đơn) |
| Lấp đầy tải TB / Thể tích TB | **87.67%** / **48.48%** |
| Thời lượng TB / chuyến | **170.0 phút** |
| Tiết kiệm so với GA Thế hệ 0 (43,036,942 đ) | **-6,169,545 VNĐ (-14.3%)** |

## 2. So sánh với Baseline thủ công (FIFO First-Fit)

| Chỉ số | Baseline (FIFO) | GA + 2-opt | Cải thiện |
| :--- | ---: | ---: | ---: |
| Đơn giao được | 237 / 300 (rớt 63) | **300 / 300** | **+63 đơn** |
| Xe huy động | 26 / 26 | **23 / 26** | **-3 xe** |
| Quãng đường (km) | 4,111.93 | **2,578.99** | **-37.3%** |
| Lấp đầy tải TB | 74.53% | **87.67%** | **+13.14 điểm %** |
| Tổng chi phí (VNĐ) | 52,338,245 | **36,867,397** | **-29.6%** |

## 3. Phân tích theo loại xe (GA + 2-opt)

| Loại xe | Xe mở | Chuyến | Đơn | Tổng chi phí (VNĐ) | Chi phí/đơn | Tải TB (%) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `14ft_Box_Truck` | 10 | 24 | 161 | 16,840,319 | 104,598 | 95.07% |
| `24ft_Box_Truck` | 4 | 5 | 55 | 9,531,924 | 173,308 | 72.70% |
| `Cargo_Van` | 9 | 26 | 84 | 10,495,154 | 124,942 | 83.73% |
