"""Data loader, schema validator, and EDA summary for orders & vehicles CSVs."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional, Sequence

import numpy as np
import pandas as pd

REQUIRED_ORDER_COLS = {
    "Order_ID",
    "District",
    "Zone",
    "Latitude",
    "Longitude",
    "Weight_KG",
    "Volume_M3",
    "TW_Start",
    "TW_End",
    "TW_Start_Min",
    "TW_End_Min",
    "Service_Time_Min",
}

REQUIRED_VEHICLE_COLS = {
    "vehicle_id",
    "vehicle_type",
    "max_weight",
    "max_volume",
    "Fixed_Cost_per_Day",
    "Variable_Cost_per_KM",
    "Urban_Access",
}


def map_order_shift(tw_start_min: int, shifts_cfg: Sequence[Dict[str, Any]]) -> int:
    """Map an order's TW_Start_Min to its shift ID from config.

    Matches exact `tw_start_min` first, then falls back to shift window containment
    so new datasets with custom time windows work seamlessly.
    """
    for s in shifts_cfg:
        if int(tw_start_min) == int(s["tw_start_min"]):
            return int(s["id"])
    for s in shifts_cfg:
        if int(s["tw_start_min"]) <= int(tw_start_min) <= int(s["tw_end_min"]):
            return int(s["id"])
    # Nearest shift start fallback
    nearest = min(shifts_cfg, key=lambda s: abs(int(tw_start_min) - int(s["tw_start_min"])))
    return int(nearest["id"])


def load_data(
    orders_path: str | Path,
    vehicles_path: str | Path,
    cfg: Dict[str, Any],
    shifts: Optional[Sequence[int]] = None,
) -> Dict[str, Any]:
    """Load orders & vehicles CSVs, validate schema, and separate the depot row as node 0."""
    raw_orders = pd.read_csv(orders_path)
    vehicles_df = pd.read_csv(vehicles_path).reset_index(drop=True)

    missing_o = REQUIRED_ORDER_COLS - set(raw_orders.columns)
    if missing_o:
        raise ValueError(f"orders.csv missing required columns: {sorted(missing_o)}")
    missing_v = REQUIRED_VEHICLE_COLS - set(vehicles_df.columns)
    if missing_v:
        raise ValueError(f"vehicles.csv missing required columns: {sorted(missing_v)}")

    depot_id = str(cfg["depot"]["id"])
    depot_rows = raw_orders[raw_orders["Order_ID"] == depot_id]
    if depot_rows.empty:
        raise ValueError(f"Missing depot row {depot_id!r} in {orders_path}")
    depot_row = depot_rows.iloc[0]

    cust_df = raw_orders[raw_orders["Order_ID"] != depot_id].copy().reset_index(drop=True)
    if cust_df.empty:
        raise ValueError("No customer orders found after removing depot row.")
    if cust_df["Order_ID"].duplicated().any():
        raise ValueError("Duplicate Order_ID detected in orders.csv")

    shifts_cfg = cfg["shifts"]
    shift_name_map = {int(s["id"]): str(s["name"]) for s in shifts_cfg}
    urban_val = str(cfg["routing"]["urban_zone_value"])

    cust_df["Shift"] = cust_df["TW_Start_Min"].astype(int).map(
        lambda m: map_order_shift(m, shifts_cfg)
    )
    cust_df["Shift_Name"] = cust_df["Shift"].map(shift_name_map)
    cust_df["Is_Urban"] = (cust_df["Zone"] == urban_val).astype(bool)

    if shifts is not None:
        cust_df = cust_df[cust_df["Shift"].isin(shifts)].copy().reset_index(drop=True)

    coords = np.vstack([
        [[float(depot_row["Latitude"]), float(depot_row["Longitude"])]],
        cust_df[["Latitude", "Longitude"]].to_numpy(dtype=np.float64),
    ])

    return {
        "depot_row": depot_row,
        "orders_df": cust_df,
        "vehicles_df": vehicles_df,
        "coords": coords,
    }


def summarize_eda(data: Dict[str, Any], cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Compute structured EDA statistics for console logging and auto-reporting."""
    orders_df: pd.DataFrame = data["orders_df"]
    vehicles_df: pd.DataFrame = data["vehicles_df"]
    depot_row = data["depot_row"]

    shift_stats = (
        orders_df.groupby(["Shift", "Shift_Name"], as_index=False)
        .agg(
            Orders=("Order_ID", "count"),
            Weight_KG=("Weight_KG", "sum"),
            Volume_M3=("Volume_M3", "sum"),
        )
        .sort_values("Shift")
    )
    zone_stats = orders_df.groupby("Zone", as_index=False).agg(
        Orders=("Order_ID", "count"),
        Weight_KG=("Weight_KG", "sum"),
        Volume_M3=("Volume_M3", "sum"),
    )

    return {
        "depot_id": str(depot_row["Order_ID"]),
        "depot_lat": float(depot_row["Latitude"]),
        "depot_lon": float(depot_row["Longitude"]),
        "total_orders": int(len(orders_df)),
        "total_weight_kg": float(orders_df["Weight_KG"].sum()),
        "total_volume_m3": float(orders_df["Volume_M3"].sum()),
        "total_service_min": float(orders_df["Service_Time_Min"].sum()),
        "total_vehicles": int(len(vehicles_df)),
        "fleet_1trip_weight_kg": float(vehicles_df["max_weight"].sum()),
        "fleet_1trip_volume_m3": float(vehicles_df["max_volume"].sum()),
        "shift_stats": shift_stats,
        "zone_stats": zone_stats,
        "urban_zone_value": str(cfg["routing"]["urban_zone_value"]),
    }
