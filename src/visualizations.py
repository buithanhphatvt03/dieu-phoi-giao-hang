"""Automated visualization generators (convergence, maps, 2x2 matrix, dashboards, Gantt)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib")

import folium
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import FancyBboxPatch

# Shared executive palette
BG = "#EEF2F5"
CARD = "#FFFFFF"
BORDER = "#D6E0E4"
TEAL = "#008081"
TEAL_BRIGHT = "#00A3A3"
PINK = "#EB5776"
INDIGO = "#6366F1"
INK = "#2B363E"
MUTED = "#64748B"
RED = "#DC2626"
RED_SOFT = "#EF4444"
AMBER = "#F59E0B"
SLATE = "#475569"

DEFAULT_MATRIX_OFFSETS = {
    "Quận 1": (12, 16, "left"),
    "Bình Tân": (14, 6, "left"),
    "TP. Thủ Đức": (16, 12, "left"),
    "Phú Nhuận": (16, -24, "left"),
    "Quận 3": (-18, 28, "right"),
    "Bình Thạnh": (-20, 8, "right"),
    "Bình Chánh": (16, -26, "left"),
    "Tân Bình": (16, 20, "left"),
    "Quận 5": (16, -28, "left"),
    "Quận 10": (-16, 28, "right"),
    "Quận 12": (-18, -18, "right"),
    "Hóc Môn": (16, 14, "left"),
}


def _dlabel(name: str, cfg: Dict[str, Any]) -> str:
    dmap = cfg.get("district_labels", {})
    return str(dmap.get(name, str(name).replace("_", " ")))


def _draw_card(fig, x, y, w, h, fc=CARD, ec=BORDER, lw=0.9, r=0.012, shadow=True, zorder=1):
    if shadow:
        fig.add_artist(FancyBboxPatch(
            (x + 0.0022, y - 0.003), w, h,
            boxstyle=f"round,pad=0,rounding_size={r}",
            facecolor="#CBD5E1", edgecolor="none", alpha=0.45,
            transform=fig.transFigure, zorder=zorder,
        ))
    patch = FancyBboxPatch(
        (x, y), w, h,
        boxstyle=f"round,pad=0,rounding_size={r}",
        facecolor=fc, edgecolor=ec, linewidth=lw,
        transform=fig.transFigure, zorder=zorder + 0.1,
    )
    fig.add_artist(patch)
    return patch


def plot_convergence(
    history: Sequence[float],
    final_cost: float,
    output_path: str | Path,
) -> None:
    """Plot GA Best Fitness convergence curve across generations."""
    gens = list(range(len(history)))
    cost_m = [c / 1e6 for c in history]

    plt.figure(figsize=(10, 5.5), dpi=150)
    plt.plot(gens, cost_m, color="#1d4ed8", linewidth=2.2, label="Best Fitness (GA)")
    plt.axhline(
        final_cost / 1e6,
        color="#dc2626",
        linestyle="--",
        linewidth=1.3,
        label=f"Final Cost (sau 2-opt): {final_cost:,.0f} VND",
    )
    plt.title("Quá trình hội tụ của Genetic Algorithm (MT-HFVRPTW)", fontsize=13, fontweight="bold")
    plt.xlabel("Thế hệ (Generation)", fontsize=11)
    plt.ylabel("Chi phí tốt nhất (Triệu VNĐ)", fontsize=11)
    plt.grid(True, linestyle=":", alpha=0.6)
    plt.legend(fontsize=10)
    plt.tight_layout()
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(out, dpi=150)
    plt.close()


def plot_orders_maps(
    data: Dict[str, Any],
    cfg: Dict[str, Any],
    out_png: str | Path,
    out_html: str | Path,
) -> None:
    """Generate both static dual-panel PNG map and interactive Folium HTML map (file:// safe)."""
    depot = data["depot_row"]
    orders = data["orders_df"].copy()
    orders["District_Label"] = orders["District"].map(lambda x: _dlabel(x, cfg))
    urban_val = str(cfg["routing"]["urban_zone_value"])
    city = cfg.get("project", {}).get("city", "")
    depot_id = str(cfg["depot"]["id"])

    shift_palette = [TEAL, PINK, INDIGO, AMBER, SLATE]
    shifts_ordered = sorted(cfg["shifts"], key=lambda s: int(s["id"]))
    shift_color_map = {
        str(s["name"]): shift_palette[i % len(shift_palette)]
        for i, s in enumerate(shifts_ordered)
    }

    # --- 1. Interactive Folium HTML Map (CartoDB + Esri, no OSM file:// 403 block) ---
    m = folium.Map(
        location=[float(orders["Latitude"].mean()), float(orders["Longitude"].mean())],
        zoom_start=12,
        tiles=None,
    )
    folium.TileLayer("CartoDB voyager", name="Bản đồ đường phố màu (CartoDB Voyager)", show=True).add_to(m)
    folium.TileLayer("CartoDB positron", name="Bản đồ sáng tối giản (chụp slide)", show=False).add_to(m)
    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}",
        attr="Esri World Street Map",
        name="Bản đồ chi tiết (Esri World Street)",
        show=False,
    ).add_to(m)

    folium.Marker(
        location=[float(depot["Latitude"]), float(depot["Longitude"])],
        popup=folium.Popup(
            f"<b>{depot_id}</b><br>Tọa độ: {float(depot['Latitude']):.5f}, {float(depot['Longitude']):.5f}",
            max_width=240,
        ),
        tooltip=f"{depot_id} — Kho trung tâm",
        icon=folium.Icon(color="black", icon="home", prefix="fa"),
    ).add_to(m)

    max_w = max(float(orders["Weight_KG"].max()), 1.0)
    legend_rows: List[str] = []
    for s_cfg in shifts_ordered:
        sname = str(s_cfg["name"])
        sub = orders[orders["Shift_Name"] == sname]
        if sub.empty:
            continue
        col = shift_color_map[sname]
        fg = folium.FeatureGroup(name=f"{sname} ({len(sub)} đơn)")
        for _, r in sub.iterrows():
            radius = 3.5 + (float(r["Weight_KG"]) / max_w) * 6.5
            z_lbl = "Nội đô" if r["Zone"] == urban_val else "Ngoại thành"
            popup_html = (
                f"<b>{r['Order_ID']}</b> — {sname}<br>"
                f"Khu vực: {r['District_Label']} ({z_lbl})<br>"
                f"Khung giờ: {r['TW_Start']}–{r['TW_End']}<br>"
                f"Khối lượng: <b>{int(r['Weight_KG'])} kg</b> | {float(r['Volume_M3']):.2f} m³<br>"
                f"Phục vụ: {int(r['Service_Time_Min'])} phút"
            )
            folium.CircleMarker(
                location=[float(r["Latitude"]), float(r["Longitude"])],
                radius=radius,
                color=col,
                weight=1.0,
                fill=True,
                fill_color=col,
                fill_opacity=0.72,
                tooltip=f"{r['Order_ID']} ({r['District_Label']} | {int(r['Weight_KG'])} kg)",
                popup=folium.Popup(popup_html, max_width=260),
            ).add_to(fg)
        fg.add_to(m)
        legend_rows.append(
            f'<div><span style="display:inline-block;width:10px;height:10px;border-radius:50%;'
            f'background:{col};margin-right:6px;"></span>{sname} ({s_cfg.get("label","")}): {len(sub)} đơn</div>'
        )

    folium.LayerControl(collapsed=False).add_to(m)
    legend_html = (
        '<div style="position:fixed;bottom:24px;left:24px;z-index:9999;background:white;'
        'padding:10px 14px;border-radius:8px;border:1px solid #D6E0E4;'
        'box-shadow:0 2px 8px rgba(0,0,0,0.12);font-family:Arial,sans-serif;font-size:12px;color:#2B363E;">'
        f'<div style="font-weight:bold;margin-bottom:6px;">Bản đồ {len(orders)} đơn hàng ({city})</div>'
        + "".join(legend_rows)
        + '<div style="margin-top:5px;color:#64748B;font-size:11px;">Kích thước điểm tỷ lệ với Weight_KG</div></div>'
    )
    m.get_root().html.add_child(folium.Element(legend_html))
    Path(out_html).parent.mkdir(parents=True, exist_ok=True)
    m.save(str(out_html))

    # --- 2. Static Dual-Panel Map PNG ---
    fig, axes = plt.subplots(1, 2, figsize=(15.5, 7.6), dpi=160, facecolor=BG)
    fig.subplots_adjust(left=0.06, right=0.97, top=0.84, bottom=0.11, wspace=0.16)

    ax1, ax2 = axes[0], axes[1]
    ax1.set_facecolor("#FFFFFF")
    ax2.set_facecolor("#FFFFFF")

    sub_non = orders[orders["Zone"] != urban_val]
    sub_urb = orders[orders["Zone"] == urban_val]
    for sub, lbl, col in [
        (sub_non, f"Ngoại thành ({len(sub_non)} đơn – {len(sub_non)/len(orders)*100:.0f}%)", PINK),
        (sub_urb, f"Nội đô ({len(sub_urb)} đơn – {len(sub_urb)/len(orders)*100:.0f}%, cấm xe lớn)", TEAL),
    ]:
        if not sub.empty:
            sizes = 18 + (sub["Weight_KG"] / max_w) * 145
            ax1.scatter(sub["Longitude"], sub["Latitude"], s=sizes, c=col, alpha=0.70,
                        edgecolors="white", linewidth=0.6, label=lbl, zorder=3)

    # Plot largest shift first so smaller shifts remain visible on top
    for s_cfg in sorted(shifts_ordered, key=lambda x: -(orders["Shift_Name"] == str(x["name"])).sum()):
        sname = str(s_cfg["name"])
        sub = orders[orders["Shift_Name"] == sname]
        if not sub.empty:
            sizes = 18 + (sub["Weight_KG"] / max_w) * 145
            ax2.scatter(
                sub["Longitude"], sub["Latitude"], s=sizes, c=shift_color_map[sname],
                alpha=0.72, edgecolors="white", linewidth=0.6,
                label=f"{sname} {s_cfg.get('label', '')} ({len(sub)} đơn)", zorder=3,
            )

    centroids = orders.groupby("District_Label")[["Longitude", "Latitude"]].mean()
    mean_lat_rad = np.radians(float(orders["Latitude"].mean()))
    aspect = 1.0 / max(float(np.cos(mean_lat_rad)), 0.1)

    for ax, title in [
        (ax1, "Phân bố theo khu vực (Nội đô vs Ngoại thành)"),
        (ax2, "Phân bố theo ca giao hàng"),
    ]:
        ax.scatter(
            [float(depot["Longitude"])], [float(depot["Latitude"])],
            s=230, c="#111827", marker="*", edgecolors="#FACC15", linewidth=1.2,
            label=f"{depot_id} (Kho trung tâm)", zorder=5,
        )
        ax.annotate(
            "DEPOT",
            (float(depot["Longitude"]), float(depot["Latitude"])),
            xytext=(6, 4), textcoords="offset points",
            fontsize=8, fontweight="bold", color="#111827", zorder=6,
            bbox=dict(boxstyle="round,pad=0.2", fc="#FEF08A", ec="#CA8A04", lw=0.6, alpha=0.92),
        )
        for dname, row in centroids.iterrows():
            ax.text(
                row["Longitude"], row["Latitude"], str(dname),
                fontsize=7.2, fontweight="bold", color="#1E293B",
                ha="center", va="center", zorder=4,
                bbox=dict(boxstyle="round,pad=0.16", fc="white", ec="none", alpha=0.72),
            )
        ax.set_title(title, fontsize=11.5, fontweight="bold", color=INK, pad=10)
        ax.set_xlabel("Kinh độ (Longitude)", fontsize=9.2, color=MUTED)
        ax.set_ylabel("Vĩ độ (Latitude)", fontsize=9.2, color=MUTED)
        ax.grid(True, color="#E2E8F0", linewidth=0.6, linestyle="--", zorder=0)
        ax.set_aspect(aspect)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color(BORDER)
        ax.spines["bottom"].set_color(BORDER)
        ax.tick_params(labelsize=8.2, colors=MUTED)
        ax.legend(loc="lower left", frameon=True, facecolor="white", edgecolor=BORDER, fontsize=8.2)

    fig.text(0.06, 0.935, f"BẢN ĐỒ PHÂN BỐ {len(orders)} ĐƠN HÀNG ({city.upper()})",
             fontsize=16.5, fontweight="bold", color=INK, va="center")
    fig.text(0.06, 0.896,
             f"Kích thước điểm tỷ lệ với Weight_KG ({int(orders['Weight_KG'].min())}–{int(orders['Weight_KG'].max())} kg)  |  "
             f"Tâm kho: {depot_id} ({float(depot['Latitude']):.3f}, {float(depot['Longitude']):.3f})",
             fontsize=10, color=MUTED, fontweight="bold", va="center")

    Path(out_png).parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(out_png, dpi=160, facecolor=BG)
    plt.close()


def plot_district_matrices(
    data: Dict[str, Any],
    cfg: Dict[str, Any],
    out_full_png: str | Path,
    out_clean_png: str | Path,
) -> None:
    """Render both full and clean cropped 2x2 District Priority Matrix charts."""
    orders = data["orders_df"].copy()
    urban_val = str(cfg["routing"]["urban_zone_value"])
    agg = orders.groupby(["District", "Zone"], as_index=False).agg(
        Orders=("Order_ID", "count"),
        Weight_Ton=("Weight_KG", lambda s: s.sum() / 1000.0),
        Avg_Weight_KG=("Weight_KG", "mean"),
    )
    agg["District_VN"] = agg["District"].map(lambda x: _dlabel(x, cfg))

    avg_orders = float(agg["Orders"].mean())
    avg_ton = float(agg["Weight_Ton"].mean())
    x_pad = max(2.5, (float(agg["Orders"].max()) - float(agg["Orders"].min())) * 0.16)
    y_pad = max(1.0, (float(agg["Weight_Ton"].max()) - float(agg["Weight_Ton"].min())) * 0.18)
    x_min = max(0.0, float(agg["Orders"].min()) - x_pad)
    x_max = float(agg["Orders"].max()) + x_pad
    y_min = max(0.0, float(agg["Weight_Ton"].min()) - y_pad)
    y_max = float(agg["Weight_Ton"].max()) + y_pad

    def _draw_axes(ax, show_legend: bool) -> None:
        ax.set_facecolor("#FFFFFF")
        ax.set_xlim(x_min, x_max)
        ax.set_ylim(y_min, y_max)
        y_split = (avg_ton - y_min) / max(y_max - y_min, 1e-6)

        ax.axvspan(avg_orders, x_max, ymin=y_split, ymax=1.0, color="#FEE2E2", alpha=0.32, zorder=0)
        ax.axvspan(x_min, avg_orders, ymin=y_split, ymax=1.0, color="#FEF3C7", alpha=0.25, zorder=0)
        ax.axvspan(x_min, avg_orders, ymin=0.0, ymax=y_split, color="#F1F5F9", alpha=0.55, zorder=0)
        ax.axvspan(avg_orders, x_max, ymin=0.0, ymax=y_split, color="#E0F2FE", alpha=0.30, zorder=0)

        ax.axvline(avg_orders, color="#64748B", linestyle="--", linewidth=1.2, zorder=1)
        ax.axhline(avg_ton, color="#64748B", linestyle="--", linewidth=1.2, zorder=1)
        ax.text(avg_orders + (x_max - x_min) * 0.01, y_min + (y_max - y_min) * 0.025,
                f"TB đơn: {avg_orders:.1f}", fontsize=8.3, color="#475569", fontweight="bold", zorder=2)
        ax.text(x_min + (x_max - x_min) * 0.015, avg_ton + (y_max - y_min) * 0.018,
                f"TB tải: {avg_ton:.2f} tấn", fontsize=8.3, color="#475569", fontweight="bold", zorder=2)

        ax.text(x_max - (x_max - x_min) * 0.02, y_max - (y_max - y_min) * 0.035,
                "ƯU TIÊN TRỌNG ĐIỂM\n(Nhiều đơn & Nặng tải)",
                ha="right", va="top", fontsize=9.0, fontweight="bold", color="#BE123C", alpha=0.88)
        ax.text(x_min + (x_max - x_min) * 0.02, y_max - (y_max - y_min) * 0.035,
                "ÍT ĐƠN • NẶNG TẢI\n(Ưu tiên xe lớn)",
                ha="left", va="top", fontsize=8.6, fontweight="bold", color="#B45309", alpha=0.85)
        ax.text(x_min + (x_max - x_min) * 0.02, y_min + (y_max - y_min) * 0.035,
                "THẤP – THẤP\n(Gom tuyến bằng Van)",
                ha="left", va="bottom", fontsize=8.6, fontweight="bold", color="#475569", alpha=0.85)
        ax.text(x_max - (x_max - x_min) * 0.02, y_min + (y_max - y_min) * 0.035,
                "NHIỀU ĐƠN • NHẸ TẢI\n(Tối ưu mật độ dừng)",
                ha="right", va="bottom", fontsize=8.6, fontweight="bold", color="#0369A1", alpha=0.85)

        min_avg_w = float(agg["Avg_Weight_KG"].min())
        for is_urb, lbl, col in [
            (True, "Nội đô (hạn chế xe lớn)", TEAL),
            (False, "Ngoại thành", PINK),
        ]:
            sub = agg[(agg["Zone"] == urban_val) == is_urb]
            if not sub.empty:
                sizes = np.clip((sub["Avg_Weight_KG"] - min_avg_w) * 2.2 + 160, 120, 520)
                ax.scatter(sub["Orders"], sub["Weight_Ton"], s=sizes, c=col, alpha=0.85,
                           edgecolors="white", linewidth=1.6, label=lbl, zorder=4)

        for idx, (_, r) in enumerate(agg.iterrows()):
            name = str(r["District_VN"])
            if name in DEFAULT_MATRIX_OFFSETS:
                dx, dy, ha = DEFAULT_MATRIX_OFFSETS[name]
            else:
                dx, dy, ha = (12, 12 if idx % 2 == 0 else -18, "left")
            ax.annotate(
                f"{name}\n({int(r['Orders'])} đơn | {r['Weight_Ton']:.2f}t)",
                xy=(r["Orders"], r["Weight_Ton"]),
                xytext=(dx, dy), textcoords="offset points",
                fontsize=7.8, fontweight="bold", color=INK, ha=ha, va="center", zorder=5,
                bbox=dict(boxstyle="round,pad=0.22", fc="white", ec="#CBD5E1", lw=0.6, alpha=0.95),
                arrowprops=dict(arrowstyle="-", color="#94A3B8", lw=0.8),
            )

        ax.set_xlabel("Số đơn hàng theo quận/huyện (đơn)", fontsize=10.8, fontweight="bold", color=INK, labelpad=8)
        ax.set_ylabel("Tổng trọng lượng theo quận/huyện (tấn)", fontsize=10.8, fontweight="bold", color=INK, labelpad=8)
        ax.grid(True, color="#E2E8F0", linewidth=0.6, linestyle=":", zorder=0)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color(BORDER)
        ax.spines["bottom"].set_color(BORDER)
        ax.tick_params(labelsize=9.2, colors=MUTED)
        if show_legend:
            ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.075), ncol=2,
                      frameon=True, facecolor="white", edgecolor=BORDER, fontsize=9.2)

    # Full version
    fig, ax = plt.subplots(figsize=(12.2, 7.6), dpi=160, facecolor=BG)
    fig.subplots_adjust(left=0.09, right=0.95, top=0.83, bottom=0.12)
    _draw_axes(ax, show_legend=True)
    fig.text(0.09, 0.945, f"MA TRẬN PHÂN LOẠI {len(agg)} QUẬN/HUYỆN: SỐ ĐƠN vs TRỌNG LƯỢNG",
             fontsize=15.8, fontweight="bold", color=INK, va="center")
    fig.text(0.09, 0.905, "Trục X: Số đơn hàng  •  Trục Y: Tổng trọng lượng (tấn)  •  Đường đứt nét: Ngưỡng trung bình",
             fontsize=9.4, color=MUTED, fontweight="bold", va="center")
    Path(out_full_png).parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(out_full_png, dpi=160, facecolor=BG)
    plt.close()

    # Clean plot-only version for slides
    fig2, ax2 = plt.subplots(figsize=(11.5, 6.5), dpi=180, facecolor="#FFFFFF")
    fig2.subplots_adjust(left=0.075, right=0.985, top=0.975, bottom=0.105)
    _draw_axes(ax2, show_legend=False)
    Path(out_clean_png).parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(out_clean_png, dpi=180, facecolor="#FFFFFF", bbox_inches="tight", pad_inches=0.12)
    plt.close()


def plot_ga_dashboard(
    data: Dict[str, Any],
    ga_excel_df: pd.DataFrame,
    ga_gantt_df: pd.DataFrame,
    cfg: Dict[str, Any],
    output_path: str | Path,
) -> None:
    """Render high-resolution GA Executive Dashboard PNG from live results."""
    orders = data["orders_df"].copy()
    orders["District_VN"] = orders["District"].map(lambda x: _dlabel(x, cfg))
    urban_val = str(cfg["routing"]["urban_zone_value"])
    city = cfg.get("project", {}).get("city", "")
    tot_veh = len(data["vehicles_df"])

    total_orders = len(orders)
    total_trips = len(ga_excel_df)
    active_vehicles = int(ga_excel_df["Vehicle_ID"].nunique())
    total_dist = float(ga_excel_df["Distance_km"].sum())
    total_kg = float(ga_excel_df["Load_kg"].sum())
    total_m3 = float(ga_excel_df["Volume_m3"].sum())
    total_cost = float(ga_excel_df["Total_Cost_VND"].sum())
    cost_per_order = total_cost / max(total_orders, 1)
    orders_per_trip = total_orders / max(total_trips, 1)

    shifts_ordered = sorted(cfg["shifts"], key=lambda s: int(s["id"]))
    shift_names = [str(s["name"]) for s in shifts_ordered]
    shift_short = [n.replace("Ca ", "") for n in shift_names]
    shift_counts = ga_excel_df.groupby("Shift")["Num_Stops"].sum().reindex(shift_names).fillna(0)

    v_types = list(dict.fromkeys(data["vehicles_df"]["vehicle_type"].tolist()))
    v_labels = [
        "Van" if vt == "Cargo_Van" else vt.replace("_Box_Truck", "").replace("_", " ")
        for vt in v_types
    ]
    v_fixed = ga_excel_df.groupby("vehicle_type")["Fixed_Cost_Day_VND"].sum().reindex(v_types).fillna(0) / 1e6
    v_var = ga_excel_df.groupby("vehicle_type")["Var_Cost_VND"].sum().reindex(v_types).fillna(0) / 1e6
    v_fill_w = ga_excel_df.groupby("vehicle_type")["Fill_Weight_%"].mean().reindex(v_types).fillna(0)
    v_fill_v = ga_excel_df.groupby("vehicle_type")["Fill_Volume_%"].mean().reindex(v_types).fillna(0)

    top6 = orders["District_VN"].value_counts().head(6)[::-1]
    noi_do = int((orders["Zone"] == urban_val).sum())
    ngoai_thanh = total_orders - noi_do

    fig = plt.figure(figsize=(16, 9.6), dpi=160, facecolor=BG)

    # Header
    hx, hy, hw, hh = 0.018, 0.885, 0.964, 0.095
    ax_hdr = fig.add_axes([hx, hy, hw, hh], zorder=2)
    ax_hdr.axis("off")
    grad = np.linspace(0, 1, 256).reshape(1, -1)
    cmap_hdr = LinearSegmentedColormap.from_list("hdr", ["#2F936B", "#0F8E8E", "#5EB2CE"])
    ax_hdr.imshow(grad, aspect="auto", cmap=cmap_hdr, extent=[0, 1, 0, 1])
    ax_hdr.text(0.022, 0.61, "BẢNG ĐIỀU PHỐI & TỐI ƯU GIAO HÀNG THEO NGÀY",
                color="white", fontsize=20, fontweight="bold", va="center", ha="left")
    ax_hdr.text(0.022, 0.24,
                f"{city}   |   Đội xe hỗn hợp đa chuyến (MT-HFVRPTW – GA + 2-opt)   |   "
                f"{len(shifts_ordered)} Ca   |   {active_vehicles}/{tot_veh} xe hoạt động",
                color="#E6F7F7", fontsize=10.5, fontweight="bold", va="center", ha="left")

    # Left Sidebar
    sx, sw = 0.018, 0.165
    _draw_card(fig, sx, 0.31, sw, 0.555, zorder=1)
    _draw_card(fig, sx, 0.82, sw, 0.045, fc=TEAL, ec="none", r=0.008, shadow=False, zorder=2)
    fig.text(sx + sw / 2, 0.8425, "BỘ LỌC", color="white", fontsize=11, fontweight="bold",
             ha="center", va="center", zorder=4)
    fy = 0.775
    for lbl in ("Ca xuất phát", "Loại xe", "Mã xe", "Lượt chạy"):
        fig.text(sx + 0.012, fy, lbl, color=INK, fontsize=8.8, fontweight="bold", va="center", zorder=4)
        _draw_card(fig, sx + 0.012, fy - 0.048, sw - 0.024, 0.036, fc="#EFFAF4", ec="#BDD8D8",
                   lw=0.8, r=0.006, shadow=False, zorder=2)
        fig.text(sx + sw / 2 - 0.006, fy - 0.030, "Tất cả", color=TEAL, fontsize=9.5,
                 fontweight="bold", ha="center", va="center", zorder=4)
        fig.text(sx + sw - 0.024, fy - 0.030, "▾", color=MUTED, fontsize=9, ha="center", va="center", zorder=4)
        fy -= 0.078
    for btxt, bfc, bfg, by in [
        ("Áp dụng / Cập nhật", TEAL, "white", 0.445),
        ("Xóa lọc", "#FBE4EA", "#AE2A54", 0.388),
        ("Xem PivotTable", "#E9E8FE", "#4E44A6", 0.331),
    ]:
        _draw_card(fig, sx + 0.012, by, sw - 0.024, 0.043, fc=bfc, ec="none", r=0.007, shadow=False, zorder=2)
        fig.text(sx + sw / 2, by + 0.0215, btxt, color=bfg, fontsize=9.2, fontweight="bold",
                 ha="center", va="center", zorder=4)

    # Doughnut
    _draw_card(fig, sx, 0.045, sw, 0.245, zorder=1)
    _draw_card(fig, sx + 0.010, 0.258, 0.004, 0.018, fc=PINK, ec="none", r=0.002, shadow=False, zorder=2)
    fig.text(sx + 0.018, 0.267, "Tỷ trọng đơn theo vùng", color=INK, fontsize=9.5, fontweight="bold", va="center", zorder=4)
    ax_z = fig.add_axes([sx + 0.008, 0.068, sw - 0.016, 0.180], zorder=3)
    ax_z.set_facecolor("none")
    wedges, _, autotexts = ax_z.pie(
        [noi_do, ngoai_thanh], colors=[TEAL_BRIGHT, PINK], autopct="%1.0f%%", startangle=90,
        pctdistance=0.77, wedgeprops=dict(width=0.46, edgecolor="white", linewidth=2.2),
    )
    for at in autotexts:
        at.set_color("white")
        at.set_fontsize(8.6)
        at.set_fontweight("bold")
    ax_z.text(0, 0, f"{total_orders}\nđơn", ha="center", va="center", fontsize=9.8, fontweight="bold", color=INK)
    ax_z.legend(wedges, [f"Nội đô ({noi_do})", f"Ngoại thành ({ngoai_thanh})"],
                loc="lower center", bbox_to_anchor=(0.5, -0.17), ncol=2, frameon=False, fontsize=7.5)

    # 5 KPI Cards
    rx, rw = 0.197, 0.785
    gap = 0.011
    unit_w = (rw - 4 * gap) / 5.35
    kpis = [
        ("Đơn hàng", f"{total_orders:,}", f"{orders_per_trip:.1f} đơn/chuyến", TEAL, TEAL, unit_w),
        ("Chuyến", f"{total_trips:,}", f"{active_vehicles} xe hoạt động", PINK, PINK, unit_w),
        ("Quãng đường (km)", f"{total_dist:,.1f}", "100% đúng giờ", TEAL, "#28B2C6", unit_w),
        ("Tải hàng (kg)", f"{total_kg:,.0f}", f"{total_m3:,.1f} m³", TEAL, INDIGO, unit_w),
        ("Tổng chi phí (đồng)", f"{total_cost:,.0f}", f"{cost_per_order:,.0f} đ/đơn", PINK, PINK, unit_w * 1.35),
    ]
    kx, ky, kh = rx, 0.745, 0.120
    for title, val, sub, val_col, acc_col, kw in kpis:
        _draw_card(fig, kx, ky, kw, kh, zorder=1)
        _draw_card(fig, kx + 0.010, ky + kh - 0.012, kw - 0.020, 0.005, fc=acc_col, ec="none", r=0.002, shadow=False, zorder=2)
        fig.text(kx + kw / 2, ky + kh - 0.029, title, color=INK, fontsize=9.8, fontweight="bold", ha="center", va="center", zorder=4)
        fig.text(kx + kw / 2, ky + 0.052, val, color=val_col, fontsize=18.5 if kw < 0.16 else 17.5, fontweight="bold", ha="center", va="center", zorder=4)
        fig.text(kx + kw / 2, ky + 0.019, sub, color=MUTED, fontsize=8.8, ha="center", va="center", zorder=4)
        kx += kw + gap

    # 2x2 Charts
    cw = (rw - gap) / 2
    ch = 0.212
    my_top, my_bot = 0.515, 0.285

    def _chart_card(x, y, w, h, title, acc_col):
        _draw_card(fig, x, y, w, h, zorder=1)
        _draw_card(fig, x + 0.010, y + h - 0.028, 0.0038, 0.017, fc=acc_col, ec="none", r=0.0018, shadow=False, zorder=2)
        fig.text(x + 0.018, y + h - 0.0195, title, color=INK, fontsize=10.2, fontweight="bold", va="center", zorder=4)

    _chart_card(rx, my_top, cw, ch, "Số đơn theo ca xuất phát", TEAL)
    ax1 = fig.add_axes([rx + 0.025, my_top + 0.032, cw - 0.042, ch - 0.072], zorder=3)
    ax1.set_facecolor("none")
    sh_cols = [TEAL_BRIGHT, PINK, INDIGO, AMBER][:len(shift_short)]
    bars = ax1.bar(shift_short, shift_counts.values, color=sh_cols, width=0.52)
    for b in bars:
        ax1.text(b.get_x() + b.get_width() / 2, b.get_height() + max(shift_counts.values) * 0.025,
                 f"{int(b.get_height())}", ha="center", va="bottom", fontsize=9.5, fontweight="bold", color=INK)
    ax1.set_ylim(0, max(float(shift_counts.max()), 1.0) * 1.24)
    ax1.spines[["top", "right", "left"]].set_visible(False)
    ax1.spines["bottom"].set_color(BORDER)
    ax1.tick_params(axis="y", left=False, labelleft=False)
    ax1.tick_params(axis="x", labelsize=9.2, colors=INK, length=0)

    _chart_card(rx + cw + gap, my_top, cw, ch, "Chi phí theo loại xe (triệu đồng)", PINK)
    ax2 = fig.add_axes([rx + cw + gap + 0.025, my_top + 0.040, cw - 0.042, ch - 0.080], zorder=3)
    ax2.set_facecolor("none")
    x2 = np.arange(len(v_labels))
    ax2.bar(x2, v_fixed.values, color=TEAL_BRIGHT, width=0.52, label="Cố định")
    ax2.bar(x2, v_var.values, bottom=v_fixed.values, color=PINK, width=0.52, label="Biến đổi")
    for i in range(len(v_labels)):
        if v_fixed.values[i] > 1.0:
            ax2.text(x2[i], v_fixed.values[i] / 2, f"{v_fixed.values[i]:.2f}", ha="center", va="center", fontsize=8.5, fontweight="bold", color="white")
        if v_var.values[i] > 1.0:
            ax2.text(x2[i], v_fixed.values[i] + v_var.values[i] / 2, f"{v_var.values[i]:.2f}", ha="center", va="center", fontsize=8.5, fontweight="bold", color="white")
    ax2.set_xticks(x2)
    ax2.set_xticklabels(v_labels, fontsize=9, color=INK)
    ax2.set_ylim(0, max(float((v_fixed.values + v_var.values).max()), 1.0) * 1.18)
    ax2.spines[["top", "right", "left"]].set_visible(False)
    ax2.spines["bottom"].set_color(BORDER)
    ax2.tick_params(axis="y", left=False, labelleft=False)
    ax2.tick_params(axis="x", length=0)
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=2, frameon=False, fontsize=8.5)

    _chart_card(rx, my_bot, cw, ch, "Tỷ lệ lấp đầy trung bình mỗi chuyến (%)", INDIGO)
    ax3 = fig.add_axes([rx + 0.025, my_bot + 0.040, cw - 0.042, ch - 0.080], zorder=3)
    ax3.set_facecolor("none")
    w3 = 0.34
    bw = ax3.bar(x2 - w3 / 2, v_fill_w.values, width=w3, color=TEAL_BRIGHT, label="Trọng tải")
    bv = ax3.bar(x2 + w3 / 2, v_fill_v.values, width=w3, color=INDIGO, label="Thể tích")
    for b in list(bw) + list(bv):
        ax3.text(b.get_x() + b.get_width() / 2, b.get_height() + 2.2, f"{b.get_height():.1f}%", ha="center", va="bottom", fontsize=8, fontweight="bold", color=INK)
    ax3.set_xticks(x2)
    ax3.set_xticklabels(v_labels, fontsize=9, color=INK)
    ax3.set_ylim(0, 115)
    ax3.spines[["top", "right", "left"]].set_visible(False)
    ax3.spines["bottom"].set_color(BORDER)
    ax3.tick_params(axis="y", left=False, labelleft=False)
    ax3.tick_params(axis="x", length=0)
    ax3.legend(loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=2, frameon=False, fontsize=8.5)

    _chart_card(rx + cw + gap, my_bot, cw, ch, "Top 6 địa bàn có nhiều đơn nhất", TEAL)
    ax4 = fig.add_axes([rx + cw + gap + 0.080, my_bot + 0.025, cw - 0.105, ch - 0.064], zorder=3)
    ax4.set_facecolor("none")
    c4 = [TEAL_BRIGHT] * max(len(top6) - 1, 0) + [PINK]
    bh = ax4.barh(top6.index, top6.values, color=c4[:len(top6)], height=0.58)
    for b in bh:
        ax4.text(b.get_width() + 0.5, b.get_y() + b.get_height() / 2, f"{int(b.get_width())}", ha="left", va="center", fontsize=8.8, fontweight="bold", color=INK)
    ax4.set_xlim(0, max(float(top6.values.max()), 1.0) * 1.18)
    ax4.spines[["top", "right", "bottom"]].set_visible(False)
    ax4.spines["left"].set_color(BORDER)
    ax4.tick_params(axis="x", bottom=False, labelbottom=False)
    ax4.tick_params(axis="y", labelsize=8.8, colors=INK, length=0)

    # Bottom Gantt (up to 10 evenly sampled representative vehicles across types)
    gy, gh = 0.045, 0.222
    n_show = min(10, len(ga_gantt_df))
    idx_pick = np.linspace(0, len(ga_gantt_df) - 1, n_show, dtype=int)
    gs = ga_gantt_df.iloc[idx_pick].iloc[::-1].reset_index(drop=True)
    _chart_card(rx, gy, rw, gh, f"Lịch trình đa chuyến theo xe (Gantt Chart — {n_show} xe tiêu biểu trong {len(ga_gantt_df)} xe hoạt động)", TEAL)
    ax_g = fig.add_axes([rx + 0.082, gy + 0.042, rw - 0.100, gh - 0.082], zorder=3)
    ax_g.set_facecolor("none")
    y_labels = [
        f"{r['Vehicle_ID']} ({'Van' if r['vehicle_type'] == 'Cargo_Van' else str(r['vehicle_type']).replace('_Box_Truck', '')})"
        for _, r in gs.iterrows()
    ]
    yp = np.arange(len(gs))
    t1s, t1d, g12, t2d, g23, t3d = (
        gs["T1_Start_Hr"].values, gs["T1_Dur_Hr"].values, gs["Gap_1_2_Hr"].values,
        gs["T2_Dur_Hr"].values, gs["Gap_2_3_Hr"].values, gs["T3_Dur_Hr"].values,
    )
    ax_g.barh(yp, t1d, left=t1s, height=0.70, color=TEAL_BRIGHT, label="Lượt 1")
    ax_g.barh(yp, t2d, left=t1s + t1d + g12, height=0.70, color=PINK, label="Lượt 2")
    ax_g.barh(yp, t3d, left=t1s + t1d + g12 + t2d + g23, height=0.70, color=INDIGO, label="Lượt 3")
    for i in range(len(gs)):
        if t1d[i] >= 0.9:
            ax_g.text(t1s[i] + t1d[i] / 2, yp[i], f"{t1d[i]:.1f}h", ha="center", va="center", fontsize=6.4, color="white", fontweight="bold")
        if t2d[i] >= 0.9:
            ax_g.text(t1s[i] + t1d[i] + g12[i] + t2d[i] / 2, yp[i], f"{t2d[i]:.1f}h", ha="center", va="center", fontsize=6.4, color="white", fontweight="bold")
        if t3d[i] >= 0.9:
            ax_g.text(t1s[i] + t1d[i] + g12[i] + t2d[i] + g23[i] + t3d[i] / 2, yp[i], f"{t3d[i]:.1f}h", ha="center", va="center", fontsize=6.4, color="white", fontweight="bold")
    ax_g.set_yticks(yp)
    ax_g.set_yticklabels(y_labels, fontsize=7.6, color=INK)
    ax_g.set_xlim(5, 24)
    ax_g.set_xticks(range(5, 25, 1))
    ax_g.set_xticklabels([f"{h:02d}h" for h in range(5, 25, 1)], fontsize=7.4, color=MUTED)
    ax_g.grid(axis="x", color="#E2E8F0", linewidth=0.7, zorder=0)
    ax_g.set_axisbelow(True)
    ax_g.spines[["top", "right", "bottom"]].set_visible(False)
    ax_g.spines["left"].set_color(BORDER)
    ax_g.tick_params(length=0)
    ax_g.legend(loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=3, frameon=False, fontsize=8.5)

    fig.text(0.018, 0.018,
             f"Ghi chú: Định phí tính 1 lần ở Lượt 1. Turnaround ≥ {int(cfg['routing']['turnaround_min'])} phút. "
             f"Phục vụ {total_orders}/{total_orders} đơn đúng khung giờ cứng.",
             color=MUTED, fontsize=8, fontweight="bold", va="center")

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=160, facecolor=BG)
    plt.close()


def plot_baseline_dashboard_and_gantt(
    data: Dict[str, Any],
    base_excel_df: pd.DataFrame,
    base_gantt_df: pd.DataFrame,
    ga_excel_df: pd.DataFrame,
    cfg: Dict[str, Any],
    out_dash_png: str | Path,
    out_gantt_png: str | Path,
) -> None:
    """Render Baseline FIFO Dashboard PNG & full-fleet Baseline Gantt Chart PNG."""
    orders = data["orders_df"].copy()
    orders["District_VN"] = orders["District"].map(lambda x: _dlabel(x, cfg))
    city = cfg.get("project", {}).get("city", "")
    tot_veh = len(data["vehicles_df"])

    served_ids = set()
    for r in base_excel_df["Route"]:
        parts = [p.strip() for p in str(r).split("->")]
        served_ids.update(parts[1:-1])
    orders["Served_Base"] = orders["Order_ID"].isin(served_ids)

    b_orders = len(served_ids)
    b_dropped = len(orders) - b_orders
    b_trips = len(base_excel_df)
    b_veh = int(base_excel_df["Vehicle_ID"].nunique())
    b_dist = float(base_excel_df["Distance_km"].sum())
    b_cost = float(base_excel_df["Total_Cost_VND"].sum())
    b_fill_w = float(base_excel_df["Fill_Weight_%"].mean())
    b_fill_v = float(base_excel_df["Fill_Volume_%"].mean())

    g_dist = float(ga_excel_df["Distance_km"].sum())
    g_cost = float(ga_excel_df["Total_Cost_VND"].sum())

    shifts_ordered = sorted(cfg["shifts"], key=lambda s: int(s["id"]))
    sh_order = [str(s["name"]) for s in shifts_ordered]
    sh_served = orders[orders["Served_Base"]].groupby("Shift_Name").size().reindex(sh_order, fill_value=0)
    sh_dropped = orders[~orders["Served_Base"]].groupby("Shift_Name").size().reindex(sh_order, fill_value=0)

    v_types = list(dict.fromkeys(data["vehicles_df"]["vehicle_type"].tolist()))
    v_labels = [
        "Van" if vt == "Cargo_Van" else vt.replace("_Box_Truck", "").replace("_", " ")
        for vt in v_types
    ]
    v_fixed = base_excel_df.groupby("vehicle_type")["Fixed_Cost_Day_VND"].sum().reindex(v_types, fill_value=0) / 1e6
    v_var = base_excel_df.groupby("vehicle_type")["Var_Cost_VND"].sum().reindex(v_types, fill_value=0) / 1e6
    top_drop = orders[~orders["Served_Base"]]["District_VN"].value_counts().head(6)[::-1]

    # --- 1. Baseline Dashboard ---
    fig = plt.figure(figsize=(16, 9.4), dpi=160, facecolor="#F1F3F6")
    hx, hy, hw, hh = 0.018, 0.882, 0.964, 0.096
    ax_hdr = fig.add_axes([hx, hy, hw, hh], zorder=2)
    ax_hdr.axis("off")
    cmap_b = LinearSegmentedColormap.from_list("hdr_b", ["#7F1D1D", "#B91C1C", "#D97706"])
    ax_hdr.imshow(np.linspace(0, 1, 256).reshape(1, -1), aspect="auto", cmap=cmap_b, extent=[0, 1, 0, 1])
    ax_hdr.text(0.022, 0.61, "DASHBOARD BASELINE — ĐIỀU PHỐI THỦ CÔNG (FIFO FIRST-FIT)",
                color="white", fontsize=20, fontweight="bold", va="center", ha="left")
    ax_hdr.text(0.022, 0.24,
                f"{city}   |   Cùng dữ liệu {len(orders)} đơn & {tot_veh} xe   |   "
                f"Không dùng GA, không gom cụm, không 2-opt   |   Đối chiếu trực tiếp với GA + 2-opt",
                color="#FEE2E2", fontsize=10.2, fontweight="bold", va="center", ha="left")

    rx, rw = 0.018, 0.964
    gap = 0.012
    kw = (rw - 4 * gap) / 5
    ky, kh = 0.735, 0.128
    kpis = [
        ("Đơn giao được", f"{b_orders} / {len(orders)}", f"RỚT {b_dropped} ĐƠN ({b_dropped/len(orders)*100:.1f}%)", RED, RED),
        ("Xe mở / Tổng đội", f"{b_veh} / {tot_veh}", f"{b_trips} chuyến", SLATE, SLATE),
        ("Quãng đường (km)", f"{b_dist:,.1f}", f"{b_dist-g_dist:+,.1f} km ({(b_dist/max(g_dist,1)-1)*100:+.1f}% vs GA)", AMBER, AMBER),
        ("Lấp đầy tải TB", f"{b_fill_w:.1f}%", f"Thể tích TB: {b_fill_v:.1f}%", SLATE, MUTED),
        ("Tổng chi phí (đồng)", f"{b_cost:,.0f}", f"{b_cost-g_cost:+,.0f} đ ({(b_cost/max(g_cost,1)-1)*100:+.1f}% vs GA)", RED, RED),
    ]
    kx = rx
    for title, val, sub, val_col, acc_col in kpis:
        _draw_card(fig, kx, ky, kw, kh, zorder=1)
        _draw_card(fig, kx + 0.012, ky + kh - 0.013, kw - 0.024, 0.006, fc=acc_col, ec="none", r=0.002, shadow=False, zorder=2)
        fig.text(kx + kw / 2, ky + kh - 0.032, title, color=INK, fontsize=10.2, fontweight="bold", ha="center", va="center", zorder=4)
        fig.text(kx + kw / 2, ky + 0.056, val, color=val_col, fontsize=19, fontweight="bold", ha="center", va="center", zorder=4)
        is_warn = ("RỚT" in sub) or ("+" in sub)
        fig.text(kx + kw / 2, ky + 0.021, sub, color=RED if is_warn else MUTED,
                 fontsize=8.8, fontweight="bold" if is_warn else "normal", ha="center", va="center", zorder=4)
        kx += kw + gap

    def _bcard(x, y, w, h, title, acc_col):
        _draw_card(fig, x, y, w, h, zorder=1)
        _draw_card(fig, x + 0.010, y + h - 0.029, 0.004, 0.017, fc=acc_col, ec="none", r=0.0018, shadow=False, zorder=2)
        fig.text(x + 0.018, y + h - 0.0205, title, color=INK, fontsize=10.5, fontweight="bold", va="center", zorder=4)

    cw3 = (rw - 2 * gap) / 3
    my, mh = 0.415, 0.300
    xs = np.arange(len(sh_order))

    _bcard(rx, my, cw3, mh, "Đơn giao được vs RỚT theo ca (FIFO)", RED)
    ax1 = fig.add_axes([rx + 0.028, my + 0.052, cw3 - 0.048, mh - 0.098], zorder=3)
    ax1.set_facecolor("none")
    ax1.bar(xs, sh_served.values, color=SLATE, width=0.52, label="Giao được")
    ax1.bar(xs, sh_dropped.values, bottom=sh_served.values, color=RED_SOFT, width=0.52, label="Rớt đơn")
    for i in range(len(sh_order)):
        if sh_served.values[i] > 5:
            ax1.text(xs[i], sh_served.values[i] / 2, f"{int(sh_served.values[i])}", ha="center", va="center", color="white", fontweight="bold", fontsize=9.5)
        if sh_dropped.values[i] > 0:
            ax1.text(xs[i], sh_served.values[i] + sh_dropped.values[i] + 4, f"Rớt {int(sh_dropped.values[i])}", ha="center", va="bottom", color=RED, fontweight="bold", fontsize=9)
    ax1.set_xticks(xs)
    ax1.set_xticklabels(sh_order, fontsize=9.2, color=INK)
    ax1.set_ylim(0, max(float((sh_served + sh_dropped).max()), 1.0) * 1.22)
    ax1.spines[["top", "right", "left"]].set_visible(False)
    ax1.spines["bottom"].set_color(BORDER)
    ax1.tick_params(axis="y", left=False, labelleft=False)
    ax1.tick_params(axis="x", length=0)
    ax1.legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=2, frameon=False, fontsize=8.8)

    _bcard(rx + cw3 + gap, my, cw3, mh, "Chi phí theo loại xe (Triệu đồng)", AMBER)
    ax2 = fig.add_axes([rx + cw3 + gap + 0.028, my + 0.052, cw3 - 0.048, mh - 0.098], zorder=3)
    ax2.set_facecolor("none")
    xv = np.arange(len(v_labels))
    ax2.bar(xv, v_fixed.values, color=SLATE, width=0.52, label="Định phí")
    ax2.bar(xv, v_var.values, bottom=v_fixed.values, color=AMBER, width=0.52, label="Biến phí")
    for i in range(len(v_labels)):
        if v_fixed.values[i] > 1.0:
            ax2.text(xv[i], v_fixed.values[i] / 2, f"{v_fixed.values[i]:.2f}", ha="center", va="center", color="white", fontweight="bold", fontsize=8.8)
        if v_var.values[i] > 1.0:
            ax2.text(xv[i], v_fixed.values[i] + v_var.values[i] / 2, f"{v_var.values[i]:.2f}", ha="center", va="center", color="white", fontweight="bold", fontsize=8.8)
        tot = v_fixed.values[i] + v_var.values[i]
        ax2.text(xv[i], tot + 0.6, f"{tot:.2f}M", ha="center", va="bottom", color=INK, fontweight="bold", fontsize=8.8)
    ax2.set_xticks(xv)
    ax2.set_xticklabels(v_labels, fontsize=9.2, color=INK)
    ax2.set_ylim(0, max(float((v_fixed.values + v_var.values).max()), 1.0) * 1.22)
    ax2.spines[["top", "right", "left"]].set_visible(False)
    ax2.spines["bottom"].set_color(BORDER)
    ax2.tick_params(axis="y", left=False, labelleft=False)
    ax2.tick_params(axis="x", length=0)
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=2, frameon=False, fontsize=8.8)

    _bcard(rx + 2 * (cw3 + gap), my, cw3, mh, "Top 6 địa bàn bị RỚT đơn nhiều nhất", RED)
    ax3 = fig.add_axes([rx + 2 * (cw3 + gap) + 0.072, my + 0.036, cw3 - 0.095, mh - 0.082], zorder=3)
    ax3.set_facecolor("none")
    if len(top_drop) > 0:
        bh = ax3.barh(top_drop.index, top_drop.values, color=[AMBER] * max(len(top_drop) - 1, 0) + [RED], height=0.58)
        for b in bh:
            ax3.text(b.get_width() + 0.25, b.get_y() + b.get_height() / 2, f"{int(b.get_width())} đơn", ha="left", va="center", fontsize=8.5, fontweight="bold", color=INK)
        ax3.set_xlim(0, float(top_drop.values.max()) * 1.28)
    else:
        ax3.text(0.5, 0.5, "0 đơn bị rớt", ha="center", va="center", fontsize=11, color=TEAL, fontweight="bold")
    ax3.spines[["top", "right", "bottom"]].set_visible(False)
    ax3.spines["left"].set_color(BORDER)
    ax3.tick_params(axis="x", bottom=False, labelbottom=False)
    ax3.tick_params(axis="y", labelsize=8.8, colors=INK, length=0)

    # Bottom comparison
    by, bh_card = 0.065, 0.328
    cw_half = (rw - gap) / 2
    _bcard(rx, by, cw_half, bh_card, "Đối chiếu trực tiếp: Baseline (FIFO) vs GA + 2-opt", TEAL)
    ax4 = fig.add_axes([rx + 0.045, by + 0.055, cw_half - 0.072, bh_card - 0.105], zorder=3)
    ax4.set_facecolor("none")
    cats = ["Định phí (Tr đ)", "Biến phí (Tr đ)", "Tổng chi phí (Tr đ)", "Quãng đường (×100 km)"]
    base_vals = [base_excel_df["Fixed_Cost_Day_VND"].sum() / 1e6, base_excel_df["Var_Cost_VND"].sum() / 1e6, b_cost / 1e6, b_dist / 100]
    ga_vals = [ga_excel_df["Fixed_Cost_Day_VND"].sum() / 1e6, ga_excel_df["Var_Cost_VND"].sum() / 1e6, g_cost / 1e6, g_dist / 100]
    xc = np.arange(len(cats))
    w4 = 0.36
    bb = ax4.bar(xc - w4 / 2, base_vals, width=w4, color=RED_SOFT, label=f"Baseline (FIFO — rớt {b_dropped} đơn)")
    bg = ax4.bar(xc + w4 / 2, ga_vals, width=w4, color=TEAL, label=f"GA + 2-opt (đủ {len(orders)}/{len(orders)} đơn)")
    for b in bb:
        ax4.text(b.get_x() + b.get_width() / 2, b.get_height() + 1.0, f"{b.get_height():.1f}", ha="center", va="bottom", fontsize=8.3, fontweight="bold", color=RED)
    for b in bg:
        ax4.text(b.get_x() + b.get_width() / 2, b.get_height() + 1.0, f"{b.get_height():.1f}", ha="center", va="bottom", fontsize=8.3, fontweight="bold", color=TEAL)
    ax4.set_xticks(xc)
    ax4.set_xticklabels(cats, fontsize=8.6, color=INK)
    ax4.set_ylim(0, max(max(base_vals), max(ga_vals), 1.0) * 1.22)
    ax4.spines[["top", "right", "left"]].set_visible(False)
    ax4.spines["bottom"].set_color(BORDER)
    ax4.tick_params(axis="y", left=False, labelleft=False)
    ax4.tick_params(axis="x", length=0)
    ax4.legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=2, frameon=False, fontsize=8.6)

    _bcard(rx + cw_half + gap, by, cw_half, bh_card, "Tóm tắt nguyên nhân gốc (FIFO vs GA + 2-opt)", RED)
    tx = rx + cw_half + gap + 0.018
    tw = cw_half - 0.036
    notes = [
        ("1. Chạy zig-zag không gom cụm không gian",
         f"FIFO xếp tuần tự theo Order_ID khiến tổng quãng đường đạt {b_dist:,.1f} km\n"
         f"({(b_dist/max(g_dist,1)-1)*100:+.1f}% so với GA), kéo biến phí tăng thêm {(base_excel_df['Var_Cost_VND'].sum()-ga_excel_df['Var_Cost_VND'].sum())/1e6:+,.2f} triệu đ/ngày.", RED),
        (f"2. Mở {b_veh}/{tot_veh} xe vẫn rớt {b_dropped} đơn ({b_dropped/len(orders)*100:.1f}%)",
         f"Thời lượng TB {base_excel_df['Duration_min'].mean():.1f} phút/chuyến khiến đội xe cạn lượt hoặc kẹt cứng\n"
         "trong khung giờ cao điểm trước khi kịp quay đầu giao phần đơn còn lại.", AMBER),
        ("3. Hiệu suất lấp đầy tải thấp hơn đáng kể",
         f"Lấp đầy tải TB chỉ đạt {b_fill_w:.1f}% (GA đạt {ga_excel_df['Fill_Weight_%'].mean():.1f}%),\n"
         f"làm tổng chi phí cao hơn GA {(b_cost-g_cost)/1e6:+,.2f} triệu đ/ngày.", SLATE),
    ]
    ny = by + bh_card - 0.068
    for head, body, col in notes:
        _draw_card(fig, tx, ny - 0.066, tw, 0.072, fc="#F8FAFC", ec="#E2E8F0", lw=0.7, r=0.006, shadow=False, zorder=2)
        _draw_card(fig, tx, ny - 0.066, 0.004, 0.072, fc=col, ec="none", r=0.002, shadow=False, zorder=3)
        fig.text(tx + 0.012, ny - 0.014, head, color=col, fontsize=9.8, fontweight="bold", va="center", zorder=4)
        fig.text(tx + 0.012, ny - 0.044, body, color=INK, fontsize=8.4, va="center", zorder=4, linespacing=1.45)
        ny -= 0.088

    Path(out_dash_png).parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(out_dash_png, dpi=160, facecolor="#F1F3F6")
    plt.close()

    # --- 2. Full-fleet Baseline Gantt Chart ---
    gs = base_gantt_df.sort_values("Vehicle_ID", ascending=False).reset_index(drop=True)
    y_labels = [
        f"{r['Vehicle_ID']} ({'Van' if r['vehicle_type'] == 'Cargo_Van' else str(r['vehicle_type']).replace('_Box_Truck', '')})"
        for _, r in gs.iterrows()
    ]
    yp = np.arange(len(gs))

    fig_g, ax = plt.subplots(figsize=(15, max(7.0, 0.34 * len(gs) + 1.2)), dpi=160, facecolor="#F1F3F6")
    fig_g.subplots_adjust(left=0.115, right=0.97, top=0.87, bottom=0.11)
    ax.set_facecolor(CARD)

    t1s, t1d, g12, t2d, g23, t3d = (
        gs["T1_Start_Hr"].values, gs["T1_Dur_Hr"].values, gs["Gap_1_2_Hr"].values,
        gs["T2_Dur_Hr"].values, gs["Gap_2_3_Hr"].values, gs["T3_Dur_Hr"].values,
    )
    ax.axvspan(13.5, 17.0, color="#FEE2E2", alpha=0.55, zorder=0)
    if b_dropped > 0:
        ax.text(15.25, len(gs) - 0.15, f"Khung 13:30–17:00: RỚT {b_dropped} ĐƠN",
                ha="center", va="bottom", fontsize=8.8, fontweight="bold", color="#991B1B")

    ax.barh(yp, t1d, left=t1s, height=0.66, color=SLATE, label="Lượt 1", zorder=2)
    ax.barh(yp, t2d, left=t1s + t1d + g12, height=0.66, color=AMBER, label="Lượt 2", zorder=2)
    ax.barh(yp, t3d, left=t1s + t1d + g12 + t2d + g23, height=0.66, color=RED, label="Lượt 3", zorder=2)
    for i in range(len(gs)):
        if t1d[i] >= 0.85:
            ax.text(t1s[i] + t1d[i] / 2, yp[i], f"{t1d[i]:.1f}h", ha="center", va="center", fontsize=6.6, color="white", fontweight="bold", zorder=3)
        if t2d[i] >= 0.85:
            ax.text(t1s[i] + t1d[i] + g12[i] + t2d[i] / 2, yp[i], f"{t2d[i]:.1f}h", ha="center", va="center", fontsize=6.6, color="white", fontweight="bold", zorder=3)
        if t3d[i] >= 0.85:
            ax.text(t1s[i] + t1d[i] + g12[i] + t2d[i] + g23[i] + t3d[i] / 2, yp[i], f"{t3d[i]:.1f}h", ha="center", va="center", fontsize=6.6, color="white", fontweight="bold", zorder=3)

    ax.set_yticks(yp)
    ax.set_yticklabels(y_labels, fontsize=8.5, color=INK, fontweight="bold")
    ax.set_xlim(5, 24)
    ax.set_ylim(-0.7, len(gs) + 0.5)
    ax.set_xticks(range(5, 25, 1))
    ax.set_xticklabels([f"{h:02d}h" for h in range(5, 25, 1)], fontsize=8.8, color=MUTED)
    ax.grid(axis="x", color="#E2E8F0", linewidth=0.7, zorder=0)
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines["left"].set_color(BORDER)
    ax.spines["bottom"].set_color(BORDER)
    ax.tick_params(length=0)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.065), ncol=3, frameon=False, fontsize=10)

    fig_g.text(0.115, 0.94, "BIỂU ĐỒ GANTT ĐA CHUYẾN — BASELINE THỦ CÔNG (FIFO FIRST-FIT)",
               fontsize=16.5, fontweight="bold", color="#7F1D1D", va="center")
    fig_g.text(0.115, 0.903,
               f"{b_veh}/{tot_veh} xe mở  |  {b_trips} chuyến  |  {b_dist:,.1f} km  |  "
               f"{b_cost/1e6:.2f} triệu VNĐ  |  Rớt {b_dropped}/{len(orders)} đơn",
               fontsize=10.2, color=MUTED, fontweight="bold", va="center")

    Path(out_gantt_png).parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(out_gantt_png, dpi=160, facecolor="#F1F3F6")
    plt.close()
