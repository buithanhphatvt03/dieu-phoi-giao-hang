# Hướng dẫn tích hợp Excel VBA (`excel_vba/`)

Thư mục này chứa bộ mã nguồn VBA thuần ASCII (dùng hàm `T()` giải mã Unicode `~XXXX` để hiển thị tiếng Việt có dấu chuẩn trên cả **Excel for Mac** lẫn **Excel for Windows**, không cần tham chiếu thư viện ngoài).

## 1. Danh sách file VBA

| File | Vai trò | Khuyến nghị dùng |
| :--- | :--- | :--- |
| `DispatchOps_Full.bas` | **Bản gộp hoàn chỉnh (All-in-One)**: Tạo `Dispatch_Pivot` (6 PivotTable + 5 bảng phụ có công thức + Ma trận Gantt & Biểu đồ Gantt đa chuyến) **và** tạo/trang trí Slicer tự động. | **Dùng file này** (chỉ cần 1 Module duy nhất) |
| `DispatchOps_PivotGantt.bas` | Chỉ chứa phần tạo `Dispatch_Pivot`, bảng phụ và biểu đồ Gantt. | Tham khảo / tách module |
| `DispatchOps_SlicerStyle.bas` | Chỉ chứa phần tạo & trang trí Slicer (`DispatchTeal`). | Tham khảo / tách module |

> **Lưu ý:** Không import cùng lúc `DispatchOps_Full.bas` và 2 file tách lẻ vào cùng 1 Workbook để tránh trùng tên hàm (`Ambiguous name detected: T`).

---

## 2. Chuẩn bị 2 sheet dữ liệu nguồn trong Excel

Sau khi chạy `python3 run_pipeline.py`, pipeline đã xuất sẵn đủ 2 file CSV (`utf-8-sig`) trong `outputs/data/`:

1. Tạo sheet đặt tên chính xác là **`route_data`**:
   - Import file `outputs/data/ga_routes_excel_ready.csv`.
   - Bôi đen toàn bộ dữ liệu → nhấn `Cmd + T` (Mac) hoặc `Ctrl + T` (Windows) để chuyển thành **Excel Table** (`ListObject`).
2. Tạo sheet đặt tên chính xác là **`ga_routes_excel_ready`**:
   - Import file `outputs/data/ga_stops_excel_ready.csv` (file đã tách sẵn 1 dòng = 1 đơn hàng gồm `Vehicle_ID`, `vehicle_type`, `Trip`, `Shift`, `ORD_ID`, `District`, `Zone`, `Arrival_time` — **không cần dùng Power Query**).
   - Chuyển vùng dữ liệu thành **Excel Table** (`Cmd + T` / `Ctrl + T`).

---

## 3. Cách nạp `DispatchOps_Full.bas` vào Excel

1. Lưu file Excel ở định dạng hỗ trợ Macro: `.xlsm` hoặc `.xlsb`.
2. Mở cửa sổ VBA Editor:
   - **Mac:** `Fn + Option + F11` (hoặc bật tab *Developer* → *Visual Basic*).
   - **Windows:** `Alt + F11`.
3. Chọn **Insert → Module** (hoặc **File → Import File...** và chọn `DispatchOps_Full.bas`).
   - Nếu dán thủ công bằng Copy/Paste: mở `DispatchOps_Full.bas` bằng TextEdit/VS Code, chọn toàn bộ từ dòng `Option Explicit` đến hết file rồi dán vào Module mới.
4. Quay lại Excel, nhấn `Option + F8` (Mac) hoặc `Alt + F8` (Windows) để chạy Macro.

---

## 4. Danh sách Macro có sẵn trong `DispatchOps_Full.bas`

| Tên Macro | Chức năng |
| :--- | :--- |
| `BuildPivots` | Tạo (hoặc làm mới an toàn) sheet **`Dispatch_Pivot`** với 6 PivotTable, 5 bảng phụ (`Helper Tables`) liên kết công thức, bảng ma trận Gantt và biểu đồ Stacked Bar Gantt Chart. Không ghi đè sheet nguồn. |
| `CreateStyledSlicers` | Tự động tạo 4 Slicer chuẩn (`CA XUẤT PHÁT`, `LOẠI XE`, `LƯỢT CHẠY`, `KHU VỰC`), kết nối đồng bộ các PivotTable cùng nguồn và đặt lên sheet `Dashboard` (hoặc sheet đang mở). |
| `StyleExistingSlicers` | Áp dụng lại layout cột, tiêu đề tiếng Việt, ẩn viền ngoài cho toàn bộ Slicer đang có trên sheet hiện tại. |

---

## 5. Lưu ý nhỏ riêng cho Excel for Mac (màu nền Slicer)

Excel for Mac có giới hạn kỹ thuật là đôi khi không hiển thị màu nền nút Slicer được set bằng Custom `TableStyle` qua VBA. Nếu Slicer trên Mac bị nền trắng trơn sau khi chạy `CreateStyledSlicers`:
1. Click vào Slicer → mở tab **Slicer** trên thanh Ribbon.
2. Chọn 1 style sẵn có gần với màu chủ đạo (VD: kiểu Xanh/Teal đậm) → click chuột phải vào style đó → **Duplicate...** để chỉnh lại màu nút chọn / tắt viền khung ngoài `Whole Slicer → Border → None`.
3. Áp dụng style vừa nhân bản cho các Slicer còn lại.
