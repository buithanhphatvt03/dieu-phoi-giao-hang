"""Distance and travel-time matrix builders (Haversine * detour or custom road matrix)."""

from __future__ import annotations

from typing import Optional, Tuple

import numpy as np


def build_distance_time_matrices(
    coords: np.ndarray,
    detour_factor: float = 1.3,
    speed_kmh: float = 40.0,
    custom_dist_km: Optional[np.ndarray] = None,
) -> Tuple[np.ndarray, np.ndarray]:
    """Build (dist_km, time_min) matrices of shape (N+1, N+1).

    Node 0 is the depot, nodes 1..N are customer orders.
    Pass `custom_dist_km` to drop in real road-network distances from osmnx / OSRM / scipy.
    """
    n = coords.shape[0]
    if custom_dist_km is not None:
        dist_km = np.asarray(custom_dist_km, dtype=np.float64).copy()
        if dist_km.shape != (n, n):
            raise ValueError(f"custom_dist_km shape {dist_km.shape} != ({n}, {n})")
    else:
        lat = np.radians(coords[:, 0])
        lon = np.radians(coords[:, 1])
        dlat = lat[:, None] - lat[None, :]
        dlon = lon[:, None] - lon[None, :]
        a = (
            np.sin(dlat * 0.5) ** 2
            + np.cos(lat)[:, None] * np.cos(lat)[None, :] * np.sin(dlon * 0.5) ** 2
        )
        c = 2.0 * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))
        dist_km = 6371.0 * c * detour_factor

    np.fill_diagonal(dist_km, 0.0)
    time_min = dist_km / speed_kmh * 60.0
    return dist_km, time_min
