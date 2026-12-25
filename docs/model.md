# Mô Hình Toán Học: Bài Toán MT-HFVRPTW (Multi-Trip Heterogeneous Fleet Vehicle Routing Problem with Time Windows)

Bài toán được mô hình hóa dưới dạng **Quy hoạch tuyến tính nguyên hỗn hợp (MILP)** nhằm tối ưu hóa chi phí điều phối đội xe hỗn hợp chạy đa chuyến qua 3 ca giao hàng trong ngày, có xét đến tải trọng, thể tích, khung giờ cứng, thời gian quay đầu tại kho và lệnh cấm tải xe lớn vào khu vực nội đô.

---

## 1. Tập hợp (Sets & Indices)

* $V = \{0, 1, 2, \dots, N\}$: Tập hợp tất cả các nút (đỉnh), trong đó $0$ là kho trung tâm (`DEPOT_000`).
* $C = \{1, 2, \dots, N\}$: Tập hợp các đơn hàng / điểm khách hàng cần giao.
* $K = K_{\text{Van}} \cup K_{\text{14ft}} \cup K_{\text{24ft}}$: Tập hợp toàn bộ đội xe khả dụng ($26$ xe: $10$ xe `Cargo_Van`, $10$ xe `14ft_Box_Truck`, $6$ xe `24ft_Box_Truck`).
* $R = \{1, 2, \dots, R_{\max}\}$: Tập hợp các chuyến (trips) tối đa mà một xe có thể thực hiện trong ngày (ở đây $R_{\max} = 3$).
* $C_{\text{in}} \subseteq C$: Tập hợp các đơn hàng nằm trong khu vực **Nội Đô** (`Zone` là nội đô/trung tâm).
* $C_1, C_2, C_3 \subseteq C$: Tập hợp các đơn hàng thuộc **Ca 1** (`06:00–12:30`), **Ca 2** (`13:30–17:00`) và **Ca 3** (`18:00–23:00`).

---

## 2. Tham số đầu vào (Parameters)

* $d_{ij}$: Khoảng cách di chuyển từ nút $i$ đến nút $j$ ($\text{km}$).
* $t_{ij}$: Thời gian di chuyển từ nút $i$ đến nút $j$ ($\text{phút}$), tính theo vận tốc trung bình $v = 40\text{ km/h}$:
  $$t_{ij} = \frac{d_{ij}}{40} \times 60$$
* $w_i$: Khối lượng hàng hóa của đơn hàng $i$ (`Weight_KG`, $\text{kg}$).
* $v_i$: Thể tích hàng hóa của đơn hàng $i$ (`Volume_M3`, $\text{m}^3$).
* $s_i$: Thời gian bốc dỡ/phục vụ tại điểm giao $i$ (`Service_Time_Min`, $\text{phút}$).
* $[a_i, b_i]$: Khung giờ giao hàng cứng của đơn hàng $i$ (`TW_Start_Min`, `TW_End_Min`, tính bằng phút từ $00:00$).
* $Q_k$: Tải trọng tối đa của xe $k$ (`max_weight`, $\text{kg}$).
* $V^{\max}_k$: Thể tích thùng hàng tối đa của xe $k$ (`max_volume`, $\text{m}^3$).
* $F_k$: Chi phí cố định (bao xe) của xe $k$ tính **1 lần duy nhất cho cả ngày** (`Fixed_Cost_per_Day`, $\text{VNĐ}$).
* $c_k$: Biến phí vận hành trên mỗi km của xe $k$ (`Variable_Cost_per_KM`, $\text{VNĐ/km}$).
* $\tau$: Thời gian quay đầu bốc hàng tại kho giữa 2 chuyến liên tiếp của cùng một xe ($\tau = 30\text{ phút}$).
* $M$: Hằng số Big-M đủ lớn (chọn $M = 2000 > 1440\text{ phút}$).

---

## 3. Biến quyết định (Decision Variables)

* $x_{ijkr} \in \{0, 1\}$: Bằng $1$ nếu xe $k$ đi trực tiếp từ nút $i$ đến nút $j$ ở chuyến $r$; bằng $0$ nếu ngược lại.
* $u_{kr} \in \{0, 1\}$: Bằng $1$ nếu chuyến $r$ của xe $k$ được kích hoạt (rời kho giao hàng); bằng $0$ nếu không.
* $y_k \in \{0, 1\}$: Bằng $1$ nếu xe $k$ được mở sử dụng trong ngày (có ít nhất 1 chuyến); bằng $0$ nếu không.
* $T_{ikr} \ge 0$: Thời điểm xe $k$ bắt đầu phục vụ đơn hàng $i$ ở chuyến $r$ ($\text{phút từ } 00:00$).
* $T^{\text{start}}_{kr} \ge 0$: Thời điểm xe $k$ rời kho bắt đầu chuyến $r$ ($\text{phút từ } 00:00$).
* $T^{\text{end}}_{kr} \ge 0$: Thời điểm xe $k$ quay về kho kết thúc chuyến $r$ ($\text{phút từ } 00:00$).

---

## 4. Hàm mục tiêu (Objective Function)

Tối thiểu hóa **tổng chi phí vận hành trong ngày**, bao gồm định phí mở xe (tính 1 lần/ngày/đầu xe) và biến phí theo tổng quãng đường di chuyển:

$$\min Z = \sum_{k \in K} F_k y_k + \sum_{k \in K} \sum_{r \in R} \sum_{i \in V} \sum_{\substack{j \in V \\ j \neq i}} c_k d_{ij} x_{ijkr}$$

*(Trong triển khai thực tế, có thể cộng thêm thành phần hiệu chỉnh cực nhỏ $\varepsilon \sum_{k,r} (T^{\text{end}}_{kr} - T^{\text{start}}_{kr})$ với $\varepsilon = 0.01$ để ép solver kéo giờ rời/về kho sát thực tế mà không làm sai lệch chi phí).*

---

## 5. Hệ thống ràng buộc (Constraints)

### 5.1. Ràng buộc định tuyến và bảo toàn luồng
1. **Không tự vòng (No Self-Loop):**
   $$x_{iikr} = 0, \quad \forall i \in V, \; \forall k \in K, \; \forall r \in R$$

2. **Mỗi đơn hàng được phục vụ đúng 1 lần bởi đúng 1 xe và 1 chuyến:**
   $$\sum_{k \in K} \sum_{r \in R} \sum_{\substack{i \in V \\ i \neq j}} x_{ijkr} = 1, \quad \forall j \in C$$

3. **Xuất kho và quay về kho:**
   $$\sum_{j \in C} x_{0jkr} = u_{kr}, \quad \forall k \in K, \; \forall r \in R$$
   $$\sum_{i \in C} x_{i0kr} = u_{kr}, \quad \forall k \in K, \; \forall r \in R$$

4. **Bảo toàn luồng tại mỗi khách hàng:**
   $$\sum_{\substack{i \in V \\ i \neq h}} x_{ihkr} = \sum_{\substack{j \in V \\ j \neq h}} x_{hjkr}, \quad \forall h \in C, \; \forall k \in K, \; \forall r \in R$$

### 5.2. Ràng buộc mở xe & phá đối xứng (Multi-Trip)
5. **Liên kết mở chuyến với mở xe trong ngày:**
   $$u_{kr} \le y_k, \quad \forall k \in K, \; \forall r \in R$$

6. **Phá đối xứng thứ tự chuyến (chuyến sau chỉ mở khi chuyến trước đã mở):**
   $$u_{k, r+1} \le u_{kr}, \quad \forall k \in K, \; \forall r \in \{1, \dots, R_{\max}-1\}$$

### 5.3. Ràng buộc tải trọng và thể tích
7. **Giới hạn khối lượng hàng trên từng chuyến:**
   $$\sum_{i \in V} \sum_{\substack{j \in C \\ j \neq i}} w_j x_{ijkr} \le Q_k u_{kr}, \quad \forall k \in K, \; \forall r \in R$$

8. **Giới hạn thể tích hàng trên từng chuyến:**
   $$\sum_{i \in V} \sum_{\substack{j \in C \\ j \neq i}} v_j x_{ijkr} \le V^{\max}_k u_{kr}, \quad \forall k \in K, \; \forall r \in R$$

### 5.4. Ràng buộc thời gian, khử chu trình con & quay đầu tại kho
9. **Từ kho đến khách hàng đầu tiên:**
   $$T^{\text{start}}_{kr} + t_{0j} \le T_{jkr} + M(1 - x_{0jkr}), \quad \forall j \in C, \; \forall k \in K, \; \forall r \in R$$

10. **Giữa hai khách hàng liên tiếp (đồng thời khử chu trình con MTZ):**
    $$T_{ikr} + s_i + t_{ij} \le T_{jkr} + M(1 - x_{ijkr}), \quad \forall i, j \in C, \; i \neq j, \; \forall k \in K, \; \forall r \in R$$

11. **Từ khách hàng cuối cùng quay về kho:**
    $$T_{ikr} + s_i + t_{i0} \le T^{\text{end}}_{kr} + M(1 - x_{i0kr}), \quad \forall i \in C, \; \forall k \in K, \; \forall r \in R$$

12. **Nối chuyến Multi-Trip (thời gian quay đầu bốc hàng $\tau = 30\text{ phút}$):**
    $$T^{\text{start}}_{k, r+1} \ge T^{\text{end}}_{kr} + \tau - M(1 - u_{k, r+1}), \quad \forall k \in K, \; \forall r \in \{1, \dots, R_{\max}-1\}$$

### 5.5. Ràng buộc khung giờ cứng & cấm tải xe 24ft vào Nội Đô
13. **Khung giờ giao hàng cứng theo từng đơn:**
    $$a_j - M\left(1 - \sum_{\substack{i \in V \\ i \neq j}} x_{ijkr}\right) \le T_{jkr} \le b_j + M\left(1 - \sum_{\substack{i \in V \\ i \neq j}} x_{ijkr}\right), \quad \forall j \in C, \; \forall k \in K, \; \forall r \in R$$

14. **Cấm tuyệt đối xe `24ft_Box_Truck` vào Nội Đô ở Ca 1 và Ca 3:**
    $$\sum_{\substack{i \in V \\ i \neq j}} x_{ijkr} = 0, \quad \forall j \in C_{\text{in}} \cap (C_1 \cup C_3), \; \forall k \in K_{\text{24ft}}, \; \forall r \in R$$

15. **Giới hạn giờ xe `24ft_Box_Truck` vào Nội Đô ở Ca 2 (chỉ từ `13:30` đến `16:00`, tức `810–960` phút):**
    $$T_{jkr} \le 960 + M\left(1 - \sum_{\substack{i \in V \\ i \neq j}} x_{ijkr}\right), \quad \forall j \in C_{\text{in}} \cap C_2, \; \forall k \in K_{\text{24ft}}, \; \forall r \in R$$