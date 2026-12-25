# Điều Phối Giao Hàng Đa Chuyến — MT-HFVRPTW Optimization Pipeline

> **Hệ thống tự động hóa tối ưu điều phối đội xe đa chuyến, không đồng nhất, có khung giờ giao hàng và quy định giờ cấm tải nội đô** (*Multi-Trip Heterogeneous Fleet Vehicle Routing Problem with Time Windows*).
>
> **Tác giả:** Bùi Thành Phát  
> **Bài toán mẫu:** 300 đơn hàng/ngày tại 12 quận/huyện TP. Hồ Chí Minh · 26 xe thuộc 3 phân khúc (`Cargo_Van`, `14ft_Box_Truck`, `24ft_Box_Truck`) · 3 ca giao hàng.

---

## 1. Kết quả chuẩn trên bộ dữ liệu mẫu TP. HCM

Chạy một lệnh duy nhất (`python3 run_pipeline.py`) với `pop_size=100`, `generations=250`, `seed=42` + hậu tối ưu cục bộ **2-opt** + hàm **Audit độc lập 6/6 ràng buộc cứng**:

| Chỉ số KPI | Baseline thủ công (FIFO) | Mô hình GA + 2-opt | Cải thiện |
| :--- | ---: | ---: | ---: |
| **Đơn giao thành công** | 237 / 300 *(rớt 63 đơn)* | **300 / 300** *(0 đơn rớt)* | **+63 đơn (+26,6%)** |
| **Xe huy động** | 26 / 26 xe | **23 / 26 xe** | **Tiết kiệm 3 xe** |
| **Tổng số chuyến** | 57 chuyến | **55 chuyến** | **-2 chuyến** |
| **Tổng quãng đường** | 4.111,93 km | **2.578,99 km** | **-37,3%** |
| **Tỷ lệ lấp đầy tải TB** | 74,53% | **87,67%** | **+13,14 điểm %** |
| **Tổng chi phí vận hành/ngày** | 52.338.245 VNĐ | **36.867.397 VNĐ** | **-29,6% (-15,47 tr/ngày)** |
| **Kiểm toán 6/6 ràng buộc cứng** | Rớt 63 đơn Ca Chiều | **6 / 6 PASS (0 vi phạm)** | Sẵn sàng triển khai |

---

## 2. Cấu trúc thư mục dự án

```text
Điều phối/
├── README.md                         # Tài liệu tổng quan & hướng dẫn tái sử dụng
├── requirements.txt                  # Thư viện Python cần thiết
├── run_pipeline.py                   # Entrypoint tự động hóa toàn bộ quy trình 1 lệnh
├── .gitignore                        # Bỏ qua cache, .venv, file tạm Excel/macOS
│
├── config/
│   └── default.json                  # Toàn bộ tham số (kho, ca, cấm tải, GA, nhãn quận)
│
├── data/
│   ├── SCHEMA.md                     # Đặc tả cấu trúc cột orders.csv & vehicles.csv
│   └── raw/
│       ├── orders.csv                # Dữ liệu mẫu: 300 đơn + 1 kho DEPOT_000
│       └── vehicles.csv              # Dữ liệu mẫu: 26 xe (10 Van, 10x14ft, 6x24ft)
│
├── src/                              # Mã nguồn lõi dạng module (tái sử dụng cho mọi dự án)
│   ├── config.py                     # Đọc JSON config & chuẩn hóa đường dẫn
│   ├── data_loader.py                # Nạp dữ liệu, tách kho, kiểm tra schema & EDA
│   ├── distance.py                   # Ma trận Haversine × Detour Factor & hook OSRM/OSMnx
│   ├── ga_solver.py                  # Genetic Algorithm + 2-opt + Audit độc lập 6/6
│   ├── baseline_fifo.py              # Mô phỏng Baseline FIFO thủ công cùng ràng buộc
│   ├── excel_export.py               # Xuất CSV utf-8-sig, Gantt Matrix, Stops & Báo cáo tự động
│   └── visualizations.py             # Biểu đồ hội tụ, Map Folium/PNG, Ma trận Quận & Dashboard
│
├── excel_vba/                        # Tự động hóa PivotTable, Gantt & Slicer trong Excel
│   ├── README_VBA.md                 # Hướng dẫn nạp & chạy Macro trên Mac & Windows
│   ├── DispatchOps_Full.bas          # Bản gộp All-in-One (khuyến nghị)
│   ├── DispatchOps_PivotGantt.bas    # Module PivotTable + Bảng phụ + Gantt
│   └── DispatchOps_SlicerStyle.bas   # Module Slicer
│
├── docs/
│   ├── model.md                      # Mô hình toán học MT-HFVRPTW đầy đủ
│   ├── workflow_guide.md             # Quy trình triển khai 5 giai đoạn chuẩn
│   └── business_report_sample.md     # Báo cáo phân tích kinh doanh mẫu
│
├── tests/
│   └── test_pipeline.py              # Kiểm thử tự động (unittest) xác minh pipeline
│
└── outputs/                          # Kết quả mẫu sinh tự động từ run_pipeline.py
    ├── data/                         # CSV lịch trình GA, Baseline, Excel-ready, Stops, Gantt, So sánh
    ├── charts/                       # PNG hội tụ, bản đồ đơn hàng (+ HTML tương tác), ma trận, dashboard
    └── reports/
        └── auto_summary_report.md    # Báo cáo tổng hợp KPI sinh tự động sau mỗi lần chạy
```

---

## 3. Cài đặt nhanh & Chạy tự động 1 lệnh

### Bước 1: Tạo môi trường ảo và cài thư viện
```bash
python3 -m venv .venv
source .venv/bin/activate        # Trên Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Bước 2: Chạy toàn bộ pipeline (EDA → Quick Test Ca 1 → GA + 2-opt → Audit 6/6 → Baseline → Excel CSV → Biểu đồ & Báo cáo)
```bash
python3 run_pipeline.py
```

### Bước 3: Chạy kiểm thử tự động (Unit Tests)
```bash
python3 -m unittest discover -s tests -v
```

### Các tùy chọn dòng lệnh (CLI flags)
```bash
# Chạy với bộ dữ liệu và thư mục xuất riêng cho dự án mới
python3 run_pipeline.py \
  --orders path/to/new_orders.csv \
  --vehicles path/to/new_vehicles.csv \
  --output-dir outputs/runs/du_an_ha_noi

# Chạy với file cấu hình JSON riêng (đổi vận tốc, khung giờ, giờ cấm tải...)
python3 run_pipeline.py --config config/ha_noi.json

# Tùy chỉnh nhanh tham số GA hoặc bỏ qua bước không cần thiết
python3 run_pipeline.py --pop-size 120 --generations 300 --seed 7 --skip-quick-test
python3 run_pipeline.py --skip-baseline --skip-viz
```

---

## 4. Cách tái sử dụng cho dự án / thành phố mới

Bạn **không cần sửa code Python** khi đổi sang dữ liệu mới:
1. Chuẩn bị 2 file `orders.csv` và `vehicles.csv` theo đặc tả trong [`data/SCHEMA.md`](data/SCHEMA.md).
2. Sao chép `config/default.json` thành ví dụ `config/du_an_moi.json` và cập nhật:
   - `depot.id` và `depot.open_min` (mã kho & giờ mở kho tính theo phút).
   - `routing`: `detour_factor`, `avg_speed_kmh`, `turnaround_min`, `max_trips_per_vehicle`, `urban_ban_24ft`.
   - `shifts`: danh sách ca và khung giờ `(tw_start_min, tw_end_min)`.
   - `district_labels`: từ điển đổi mã quận sang tiếng Việt có dấu trên biểu đồ.
3. Chạy `python3 run_pipeline.py --config config/du_an_moi.json`.
4. Toàn bộ bảng dữ liệu Excel-ready (`utf-8-sig`), biểu đồ, bản đồ HTML tương tác và báo cáo `auto_summary_report.md` sẽ được tự động sinh ra.

---

## 5. Tích hợp Excel Dashboard bằng VBA

Xem hướng dẫn chi tiết từng bước tại [`excel_vba/README_VBA.md`](excel_vba/README_VBA.md). Tóm tắt nhanh:
1. Import `outputs/data/ga_routes_excel_ready.csv` vào sheet `route_data` (format thành Excel Table).
2. Import `outputs/data/ga_stops_excel_ready.csv` vào sheet `ga_routes_excel_ready` (format thành Excel Table).
3. Nạp file `excel_vba/DispatchOps_Full.bas` vào VBA Editor và chạy lần lượt `BuildPivots` → `CreateStyledSlicers`.

---

## 6. Đưa dự án lên GitHub cá nhân

Thư mục này đã được khởi tạo sẵn Git với nhánh `main`. Để đẩy lên GitHub của bạn:
1. Truy cập https://github.com/new và tạo một repository trống (ví dụ: `dieu-phoi-giao-hang-vrptw`), **không** tích chọn *Add a README* hay *.gitignore*.
2. Chạy 3 lệnh sau trong Terminal tại thư mục `Điều phối`:
```bash
git remote add origin https://github.com/<ten-github-cua-ban>/<ten-repo>.git
git branch -M main
git push -u origin main
```
3. Từ các dự án sau, bạn chỉ cần `git clone` hoặc bấm **Use this template** trên GitHub để tái sử dụng ngay lập tức.
