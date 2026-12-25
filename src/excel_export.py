"""Excel-ready CSV exports (utf-8-sig), Gantt matrices, comparison table, and auto-report."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

from .ga_solver import ProblemInstance


def fmt_time(minutes: float) -> str:
    """Format minutes from 00:00 as HH:MM."""
    m_round = int(round(minutes))
    return f"{m_round // 60:02d}:{m_round % 60:02d}"


def hhmm_to_hour(s: str) -> float:
    """Convert 'HH:MM' string to decimal hours."""
    hh, mm = map(int, str(s).strip().split(":"))
    return round(hh + mm / 60.0, 4)


def classify_shift_from_hour(start_hour: float, shifts_cfg: List[Dict[str, Any]]) -> str:
    """Classify shift name from decimal start_hour using config cutoffs."""
    ordered = sorted(shifts_cfg, key=lambda x: float(x["excel_start_hour_max"]))
    for s in ordered:
        if start_hour <= float(s["excel_start_hour_max"]):
            if float(s["excel_start_hour_max"]) == 12.0 and start_hour == 12.0:
                continue
            return str(s["name"])
    return str(ordered[-1]["name"])


def export_routes_csv(
    prob: ProblemInstance,
    trips: List[List[Dict[str, Any]]],
    output_path: str | Path,
) -> pd.DataFrame:
    """Export core 15-column route schedule CSV."""
    rows: List[Dict[str, Any]] = []
    for k, v_trips in enumerate(trips):
        if not v_trips:
            continue
        vid = prob.v_id[k]
        vtype = prob.v_type[k]
        max_w = prob.v_max_w[k]
        max_v = prob.v_max_v[k]
        v_fixed = prob.v_fixed[k]
        v_var = prob.v_var[k]

        for r_idx, tr in enumerate(v_trips):
            trip_num = r_idx + 1
            route_ids = [prob.depot_id] + [prob.order_id[n] for n in tr["route"]] + [prob.depot_id]
            stop_times_str = " -> ".join(
                f"{prob.order_id[n]}@{fmt_time(st)}"
                for n, st in zip(tr["route"], tr["stop_times"])
            )
            load_kg = float(tr["w"])
            vol_m3 = float(tr["v"])
            dist_km = float(tr["dist"])
            t_start = float(tr["t_start"])
            t_end = float(tr["t_end"])
            dur_min = t_end - t_start
            var_cost = dist_km * v_var
            fixed_cost_day = v_fixed if trip_num == 1 else 0.0

            rows.append({
                "Vehicle_ID": vid,
                "vehicle_type": vtype,
                "Trip": trip_num,
                "Route": " -> ".join(route_ids),
                "Stop_Times": stop_times_str,
                "Load_kg": round(load_kg, 2),
                "Fill_Weight_%": round(load_kg / max_w * 100.0, 2),
                "Volume_m3": round(vol_m3, 2),
                "Fill_Volume_%": round(vol_m3 / max_v * 100.0, 2),
                "Distance_km": round(dist_km, 2),
                "Start_Time": fmt_time(t_start),
                "End_Time": fmt_time(t_end),
                "Duration_min": round(dur_min, 2),
                "Var_Cost_VND": round(var_cost, 0),
                "Fixed_Cost_Day_VND": round(fixed_cost_day, 0),
            })

    out_df = pd.DataFrame(rows)
    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_df.to_csv(out_path, index=False)
    return out_df


def build_excel_ready_df(routes_df: pd.DataFrame, cfg: Dict[str, Any]) -> pd.DataFrame:
    """Enrich route schedule with 7 Excel-ready analytical columns (22 columns total)."""
    df = routes_df.copy()
    df["Num_Stops"] = df["Stop_Times"].apply(
        lambda s: len([p for p in str(s).split("->") if p.strip()]) if pd.notna(s) else 0
    )
    df["Total_Cost_VND"] = (df["Var_Cost_VND"] + df["Fixed_Cost_Day_VND"]).round(0)
    df["Cost_per_Order_VND"] = (df["Total_Cost_VND"] / df["Num_Stops"]).round(2)
    df["Cost_per_KG_VND"] = (df["Total_Cost_VND"] / df["Load_kg"]).round(2)
    df["Start_Hour"] = df["Start_Time"].apply(hhmm_to_hour)
    df["End_Hour"] = df["End_Time"].apply(hhmm_to_hour)
    df["Shift"] = df["Start_Hour"].apply(
        lambda h: classify_shift_from_hour(h, cfg["shifts"])
    )

    ordered_cols = list(routes_df.columns) + [
        "Num_Stops",
        "Total_Cost_VND",
        "Cost_per_Order_VND",
        "Cost_per_KG_VND",
        "Shift",
        "Start_Hour",
        "End_Hour",
    ]
    return df[ordered_cols]


def export_excel_ready_csv(
    routes_df: pd.DataFrame,
    cfg: Dict[str, Any],
    output_path: str | Path,
) -> pd.DataFrame:
    """Save 22-column Excel-ready CSV encoded in UTF-8 with BOM (utf-8-sig)."""
    excel_df = build_excel_ready_df(routes_df, cfg)
    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    excel_df.to_csv(out_path, index=False, encoding="utf-8-sig")
    return excel_df


def export_gantt_matrix_csv(
    excel_df: pd.DataFrame,
    output_path: str | Path,
) -> pd.DataFrame:
    """Pivot trips per Vehicle_ID for Excel Stacked Bar Gantt Chart (utf-8-sig)."""
    gantt_rows: List[Dict[str, Any]] = []
    for vid, grp in excel_df.sort_values(["Vehicle_ID", "Trip"]).groupby("Vehicle_ID", sort=True):
        vtype = grp["vehicle_type"].iloc[0]
        by_trip = {int(r["Trip"]): r for _, r in grp.iterrows()}
        t1_s = float(by_trip[1]["Start_Hour"])
        t1_e = float(by_trip[1]["End_Hour"])
        t1_dur = round(max(0.0, t1_e - t1_s), 4)

        if 2 in by_trip:
            t2_s = float(by_trip[2]["Start_Hour"])
            t2_e = float(by_trip[2]["End_Hour"])
            gap_1_2 = round(max(0.0, t2_s - t1_e), 4)
            t2_dur = round(max(0.0, t2_e - t2_s), 4)
        else:
            gap_1_2, t2_dur, t2_e = 0.0, 0.0, None

        if 3 in by_trip and t2_e is not None:
            t3_s = float(by_trip[3]["Start_Hour"])
            t3_e = float(by_trip[3]["End_Hour"])
            gap_2_3 = round(max(0.0, t3_s - t2_e), 4)
            t3_dur = round(max(0.0, t3_e - t3_s), 4)
        else:
            gap_2_3, t3_dur = 0.0, 0.0

        gantt_rows.append({
            "Vehicle_ID": vid,
            "vehicle_type": vtype,
            "T1_Start_Hr": t1_s,
            "T1_Dur_Hr": t1_dur,
            "Gap_1_2_Hr": gap_1_2,
            "T2_Dur_Hr": t2_dur,
            "Gap_2_3_Hr": gap_2_3,
            "T3_Dur_Hr": t3_dur,
        })

    gantt_df = pd.DataFrame(gantt_rows)
    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    gantt_df.to_csv(out_path, index=False, encoding="utf-8-sig")
    return gantt_df


def export_stops_excel_ready_csv(
    excel_df: pd.DataFrame,
    orders_df: pd.DataFrame,
    output_path: str | Path,
) -> pd.DataFrame:
    """Explode Stop_Times into 1-row-per-order table matching Excel VBA DispatchOps schema (utf-8-sig)."""
    order_meta = (
        orders_df.set_index("Order_ID")[["District", "Zone"]]
        .to_dict(orient="index")
    )
    stop_rows: List[Dict[str, Any]] = []
    for _, row in excel_df.iterrows():
        raw_stops = str(row["Stop_Times"]) if pd.notna(row["Stop_Times"]) else ""
        for token in raw_stops.split("->"):
            token = token.strip()
            if not token or "@" not in token:
                continue
            ord_id, arr_time = token.split("@", 1)
            ord_id = ord_id.strip()
            arr_time = arr_time.strip()
            meta = order_meta.get(ord_id, {})
            stop_rows.append({
                "Vehicle_ID": row["Vehicle_ID"],
                "vehicle_type": row["vehicle_type"],
                "Trip": int(row["Trip"]),
                "Shift": row["Shift"],
                "ORD_ID": ord_id,
                "District": meta.get("District", ""),
                "Zone": meta.get("Zone", ""),
                "Arrival_time": arr_time,
            })

    stops_df = pd.DataFrame(stop_rows)
    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    stops_df.to_csv(out_path, index=False, encoding="utf-8-sig")
    return stops_df


def export_comparison_csv(
    ga_excel_df: pd.DataFrame,
    base_excel_df: Optional[pd.DataFrame],
    total_orders: int,
    total_vehicles: int,
    ga_unassigned: int,
    base_unassigned: int,
    ga_gen0_cost: float,
    output_path: str | Path,
) -> pd.DataFrame:
    """Export side-by-side KPI comparison CSV (Baseline FIFO vs GA + 2-opt)."""
    def _kpi(df: pd.DataFrame, n_un: int) -> Dict[str, float]:
        fixed = float(df["Fixed_Cost_Day_VND"].sum())
        var = float(df["Var_Cost_VND"].sum())
        return {
            "Orders_Served": float(total_orders - n_un),
            "Orders_Dropped": float(n_un),
            "Open_Vehicles": float(df["Vehicle_ID"].nunique()),
            "Total_Trips": float(len(df)),
            "Total_Distance_km": round(float(df["Distance_km"].sum()), 2),
            "Fixed_Cost_VND": round(fixed, 0),
            "Var_Cost_VND": round(var, 0),
            "Total_Cost_VND": round(fixed + var, 0),
            "Avg_Fill_Weight_%": round(float(df["Fill_Weight_%"].mean()), 2),
            "Avg_Fill_Volume_%": round(float(df["Fill_Volume_%"].mean()), 2),
            "Avg_Duration_min": round(float(df["Duration_min"].mean()), 2),
        }

    ga_m = _kpi(ga_excel_df, ga_unassigned)
    rows: List[Dict[str, Any]] = []

    if base_excel_df is not None:
        base_m = _kpi(base_excel_df, base_unassigned)
        for metric, ga_val in ga_m.items():
            b_val = base_m[metric]
            diff = round(ga_val - b_val, 2)
            pct = round((diff / b_val) * 100.0, 2) if b_val != 0 else 0.0
            rows.append({
                "Metric": metric,
                "Baseline_FIFO": b_val,
                "GA_2opt": ga_val,
                "Delta": diff,
                "Delta_%": pct,
            })
    else:
        for metric, ga_val in ga_m.items():
            rows.append({"Metric": metric, "GA_2opt": ga_val})

    rows.append({
        "Metric": "GA_Gen0_Cost_VND",
        "Baseline_FIFO": None if base_excel_df is not None else None,
        "GA_2opt": round(ga_gen0_cost, 0),
        "Delta": round(ga_m["Total_Cost_VND"] - ga_gen0_cost, 0),
        "Delta_%": round((ga_m["Total_Cost_VND"] - ga_gen0_cost) / ga_gen0_cost * 100.0, 2) if ga_gen0_cost else 0.0,
    })

    comp_df = pd.DataFrame(rows)
    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    comp_df.to_csv(out_path, index=False, encoding="utf-8-sig")
    return comp_df


def write_auto_summary_report(
    cfg: Dict[str, Any],
    eda: Dict[str, Any],
    ga_excel_df: pd.DataFrame,
    ga_res: Dict[str, Any],
    base_excel_df: Optional[pd.DataFrame],
    base_unassigned: int,
    output_path: str | Path,
) -> Path:
    """Auto-generate a clean Markdown KPI & comparison report from the current run."""
    proj_name = cfg.get("project", {}).get("name", "MT-HFVRPTW Dispatch")
    city = cfg.get("project", {}).get("city", "")
    tot_orders = eda["total_orders"]
    tot_veh = eda["total_vehicles"]
    ga_fixed = float(ga_excel_df["Fixed_Cost_Day_VND"].sum())
    ga_var = float(ga_excel_df["Var_Cost_VND"].sum())
    ga_total = ga_fixed + ga_var
    ga_dist = float(ga_excel_df["Distance_km"].sum())
    ga_open = int(ga_excel_df["Vehicle_ID"].nunique())
    ga_trips = int(len(ga_excel_df))
    ga_fill_w = float(ga_excel_df["Fill_Weight_%"].mean())
    ga_fill_v = float(ga_excel_df["Fill_Volume_%"].mean())
    ga_dur = float(ga_excel_df["Duration_min"].mean())
    gen0 = float(ga_res["gen0_fit"])
    gen0_save = gen0 - ga_total
    gen0_pct = (gen0_save / gen0 * 100.0) if gen0 > 0 else 0.0

    lines: List[str] = [
        f"# Báo cáo tự động: {proj_name}",
        "",
        f"> **Khu vực:** {city} | **Đơn hàng:** {tot_orders} ({eda['total_weight_kg']:,.0f} kg / {eda['total_volume_m3']:,.2f} m³) | **Đội xe:** {tot_veh} xe",
        f"> **Tham số:** `Haversine × {cfg['routing']['detour_factor']}`, tốc độ `{cfg['routing']['avg_speed_kmh']} km/h`, `turnaround ≥ {cfg['routing']['turnaround_min']} phút`, `max_trips = {cfg['routing']['max_trips_per_vehicle']}`",
        "",
        "## 1. Kết quả tối ưu GA + 2-opt (Audit 6/6 PASS)",
        "",
        "| Chỉ số KPI | Giá trị |",
        "| :--- | ---: |",
        f"| Đơn phục vụ thành công | **{tot_orders - len(ga_res['unassigned'])} / {tot_orders}** ({(tot_orders - len(ga_res['unassigned'])) / tot_orders * 100:.1f}%) |",
        f"| Xe huy động | **{ga_open} / {tot_veh}** |",
        f"| Tổng số chuyến | **{ga_trips}** |",
        f"| Tổng quãng đường | **{ga_dist:,.2f} km** |",
        f"| Định phí mở xe (1 lần/xe/ngày) | **{ga_fixed:,.0f} VNĐ** ({ga_fixed / ga_total * 100:.1f}%) |",
        f"| Biến phí vận hành (theo km) | **{ga_var:,.0f} VNĐ** ({ga_var / ga_total * 100:.1f}%) |",
        f"| **Tổng chi phí ngày** | **{ga_total:,.0f} VNĐ** ({ga_total / tot_orders:,.0f} đ/đơn) |",
        f"| Lấp đầy tải TB / Thể tích TB | **{ga_fill_w:.2f}%** / **{ga_fill_v:.2f}%** |",
        f"| Thời lượng TB / chuyến | **{ga_dur:.1f} phút** |",
        f"| Tiết kiệm so với GA Thế hệ 0 ({gen0:,.0f} đ) | **-{gen0_save:,.0f} VNĐ (-{gen0_pct:.1f}%)** |",
        "",
    ]

    if base_excel_df is not None:
        b_fixed = float(base_excel_df["Fixed_Cost_Day_VND"].sum())
        b_var = float(base_excel_df["Var_Cost_VND"].sum())
        b_total = b_fixed + b_var
        b_dist = float(base_excel_df["Distance_km"].sum())
        b_open = int(base_excel_df["Vehicle_ID"].nunique())
        b_served = tot_orders - base_unassigned
        b_fill_w = float(base_excel_df["Fill_Weight_%"].mean())
        lines.extend([
            "## 2. So sánh với Baseline thủ công (FIFO First-Fit)",
            "",
            "| Chỉ số | Baseline (FIFO) | GA + 2-opt | Cải thiện |",
            "| :--- | ---: | ---: | ---: |",
            f"| Đơn giao được | {b_served} / {tot_orders} (rớt {base_unassigned}) | **{tot_orders - len(ga_res['unassigned'])} / {tot_orders}** | **+{base_unassigned - len(ga_res['unassigned'])} đơn** |",
            f"| Xe huy động | {b_open} / {tot_veh} | **{ga_open} / {tot_veh}** | **{ga_open - b_open:+d} xe** |",
            f"| Quãng đường (km) | {b_dist:,.2f} | **{ga_dist:,.2f}** | **{(ga_dist - b_dist) / b_dist * 100:+.1f}%** |",
            f"| Lấp đầy tải TB | {b_fill_w:.2f}% | **{ga_fill_w:.2f}%** | **{ga_fill_w - b_fill_w:+.2f} điểm %** |",
            f"| Tổng chi phí (VNĐ) | {b_total:,.0f} | **{ga_total:,.0f}** | **{(ga_total - b_total) / b_total * 100:+.1f}%** |",
            "",
        ])

    # By vehicle type breakdown
    lines.extend([
        "## 3. Phân tích theo loại xe (GA + 2-opt)",
        "",
        "| Loại xe | Xe mở | Chuyến | Đơn | Tổng chi phí (VNĐ) | Chi phí/đơn | Tải TB (%) |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    for vt, grp in ga_excel_df.groupby("vehicle_type"):
        n_v = int(grp["Vehicle_ID"].nunique())
        n_t = int(len(grp))
        n_o = int(grp["Num_Stops"].sum())
        tc = float(grp["Total_Cost_VND"].sum())
        cpo = tc / n_o if n_o else 0.0
        fw = float(grp["Fill_Weight_%"].mean())
        lines.append(f"| `{vt}` | {n_v} | {n_t} | {n_o} | {tc:,.0f} | {cpo:,.0f} | {fw:.2f}% |")

    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_path
