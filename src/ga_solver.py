"""Core MT-HFVRPTW Genetic Algorithm, 2-opt Polish, and Independent Post-Run Audit."""

from __future__ import annotations

import math
import random
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

EPS = 1e-9


class ProblemInstance:
    """Pre-indexed Python-list view of orders, vehicles, and matrices for fast GA decoding."""

    def __init__(
        self,
        data: Dict[str, Any],
        dist_km: np.ndarray,
        time_min: np.ndarray,
        cfg: Dict[str, Any],
    ) -> None:
        self.cfg = cfg
        self.depot_row = data["depot_row"]
        self.orders_df: pd.DataFrame = data["orders_df"]
        self.vehicles_df: pd.DataFrame = data["vehicles_df"]
        self.dist_km_np = dist_km
        self.time_min_np = time_min

        self.depot_id: str = str(cfg["depot"]["id"])
        self.depot_open_min: float = float(cfg["depot"]["open_min"])
        self.turnaround_min: float = float(cfg["routing"]["turnaround_min"])
        self.max_trips: int = int(cfg["routing"]["max_trips_per_vehicle"])
        self.urban_zone_value: str = str(cfg["routing"]["urban_zone_value"])

        ban_cfg = cfg["routing"]["urban_ban_24ft"]
        self.ban_allowed_shift: int = int(ban_cfg["allowed_shift_id"])
        self.ban_win_start: float = float(ban_cfg["window_start_min"])
        self.ban_win_end: float = float(ban_cfg["window_end_min"])
        self.unassigned_penalty: float = float(cfg["ga"]["unassigned_penalty"])

        self.dist: List[List[float]] = dist_km.tolist()
        self.tmat: List[List[float]] = time_min.tolist()

        self.n_orders = len(self.orders_df)
        self.n_vehicles = len(self.vehicles_df)

        # Node 0 is depot placeholder so indexing matches 1..N directly
        self.order_id: List[str] = [self.depot_id] + self.orders_df["Order_ID"].tolist()
        self.weight: List[float] = [0.0] + self.orders_df["Weight_KG"].astype(float).tolist()
        self.volume: List[float] = [0.0] + self.orders_df["Volume_M3"].astype(float).tolist()
        self.svc: List[float] = [0.0] + self.orders_df["Service_Time_Min"].astype(float).tolist()
        self.tw_s: List[float] = [self.depot_open_min] + self.orders_df["TW_Start_Min"].astype(float).tolist()
        self.tw_e: List[float] = [1440.0] + self.orders_df["TW_End_Min"].astype(float).tolist()
        self.is_urban: List[bool] = [False] + self.orders_df["Is_Urban"].astype(bool).tolist()
        self.shift: List[int] = [0] + self.orders_df["Shift"].astype(int).tolist()
        self.district: List[str] = ["Depot"] + self.orders_df["District"].tolist()
        self.lat: List[float] = data["coords"][:, 0].tolist()
        self.lon: List[float] = data["coords"][:, 1].tolist()

        # Shift blocks ordered chronologically by config order
        shift_ids = [int(s["id"]) for s in sorted(cfg["shifts"], key=lambda x: int(x["id"]))]
        self.shift_nodes: Dict[int, List[int]] = {}
        self.shift_total_w: Dict[int, float] = {}
        self.active_shifts: List[int] = []
        for sh in shift_ids:
            nodes = [i for i in range(1, self.n_orders + 1) if self.shift[i] == sh]
            if nodes:
                self.shift_nodes[sh] = nodes
                self.shift_total_w[sh] = sum(self.weight[i] for i in nodes)
                self.active_shifts.append(sh)

        # Vehicle arrays
        self.v_id: List[str] = self.vehicles_df["vehicle_id"].tolist()
        self.v_type: List[str] = self.vehicles_df["vehicle_type"].tolist()
        self.v_max_w: List[float] = self.vehicles_df["max_weight"].astype(float).tolist()
        self.v_max_v: List[float] = self.vehicles_df["max_volume"].astype(float).tolist()
        self.v_fixed: List[float] = self.vehicles_df["Fixed_Cost_per_Day"].astype(float).tolist()
        self.v_var: List[float] = self.vehicles_df["Variable_Cost_per_KM"].astype(float).tolist()
        self.v_urban: List[int] = self.vehicles_df["Urban_Access"].astype(int).tolist()
        self.v_is24: List[bool] = [ua == 0 for ua in self.v_urban]

        self.vehicles_by_type: Dict[str, List[int]] = {}
        for k, vt in enumerate(self.v_type):
            self.vehicles_by_type.setdefault(vt, []).append(k)

        # Dynamic capacity-ordered vehicle types (for generic fleets too!)
        self.types_by_cap_asc: List[str] = sorted(
            self.vehicles_by_type.keys(),
            key=lambda vt: self.v_max_w[self.vehicles_by_type[vt][0]],
        )
        self.types_by_cap_desc: List[str] = list(reversed(self.types_by_cap_asc))

        # Precompute shift-slice metadata for chromosomes
        self.shift_slices: List[Tuple[int, int, int]] = []
        pos = 0
        for sh in self.active_shifts:
            length = len(self.shift_nodes[sh])
            self.shift_slices.append((sh, pos, pos + length))
            pos += length


def evaluate_route(
    prob: ProblemInstance,
    route: Sequence[int],
    earliest_depart: float,
    is_restricted: bool,
    shift: int,
) -> Optional[Tuple[List[float], float, float, float]]:
    """Evaluate exact forward schedule for a route.

    Returns (stop_times, t_start, t_end, total_dist) if feasible, else None.
    Enforces hard time windows, restricted-vehicle urban ban, and pulls depot departure tight.
    """
    tmat = prob.tmat
    dist = prob.dist
    tw_s = prob.tw_s
    tw_e = prob.tw_e
    svc = prob.svc
    is_urban = prob.is_urban

    if not route:
        return None

    stop_times: List[float] = []
    curr = earliest_depart
    prev = 0
    total_dist = 0.0

    for node in route:
        if is_restricted and is_urban[node] and shift != prob.ban_allowed_shift:
            return None
        total_dist += dist[prev][node]
        arr = curr + tmat[prev][node]
        st = tw_s[node] if arr < tw_s[node] else arr
        if st > tw_e[node] + EPS:
            return None
        if is_restricted and is_urban[node]:
            if st < prob.ban_win_start - EPS or st > prob.ban_win_end + EPS:
                return None
        stop_times.append(st)
        curr = st + svc[node]
        prev = node

    total_dist += dist[prev][0]
    t_end = curr + tmat[prev][0]
    t_start = stop_times[0] - tmat[0][route[0]]
    if t_start < earliest_depart:
        t_start = earliest_depart
    return stop_times, t_start, t_end, total_dist


def trip_append_check(
    prob: ProblemInstance,
    trip: Dict[str, Any],
    node: int,
    is_restricted: bool,
    shift: int,
) -> Optional[Tuple[float, float, float]]:
    """O(1) feasibility check for appending `node` to the end of `trip`."""
    last = trip["route"][-1]
    last_finish = trip["stop_times"][-1] + prob.svc[last]
    arr = last_finish + prob.tmat[last][node]
    tw_s = prob.tw_s[node]
    st = tw_s if arr < tw_s else arr
    if st > prob.tw_e[node] + EPS:
        return None
    if is_restricted and prob.is_urban[node]:
        if (
            shift != prob.ban_allowed_shift
            or st < prob.ban_win_start - EPS
            or st > prob.ban_win_end + EPS
        ):
            return None
    new_t_end = st + prob.svc[node] + prob.tmat[node][0]
    delta_dist = prob.dist[last][node] + prob.dist[node][0] - prob.dist[last][0]
    return st, new_t_end, delta_dist


def _preferred_types(
    prob: ProblemInstance, is_urban: bool, shift: int, rem_w: float
) -> Tuple[str, ...]:
    """Vehicle type opening priority for Tier 3 (supports both standard HCMC & generic fleets)."""
    std = {"Cargo_Van", "14ft_Box_Truck", "24ft_Box_Truck"}
    if std.issubset(prob.vehicles_by_type.keys()):
        if not is_urban:
            if rem_w > 2500.0:
                return ("24ft_Box_Truck", "14ft_Box_Truck", "Cargo_Van")
            if rem_w > 1500.0:
                return ("14ft_Box_Truck", "Cargo_Van", "24ft_Box_Truck")
            return ("Cargo_Van", "14ft_Box_Truck", "24ft_Box_Truck")
        if shift != prob.ban_allowed_shift:
            if rem_w > 1500.0:
                return ("14ft_Box_Truck", "Cargo_Van")
            return ("Cargo_Van", "14ft_Box_Truck")
        if rem_w > 1500.0:
            return ("14ft_Box_Truck", "Cargo_Van", "24ft_Box_Truck")
        return ("Cargo_Van", "14ft_Box_Truck", "24ft_Box_Truck")

    # Generic fleet fallback: prefer urban-allowed medium/large trucks first, then smallest
    urban_ok = [
        vt for vt in prob.types_by_cap_desc
        if prob.v_urban[prob.vehicles_by_type[vt][0]] == 1
    ]
    restricted = [
        vt for vt in prob.types_by_cap_desc
        if prob.v_urban[prob.vehicles_by_type[vt][0]] == 0
    ]
    if is_urban and shift != prob.ban_allowed_shift:
        return tuple(urban_ok)
    if not is_urban:
        return tuple(prob.types_by_cap_desc)
    return tuple(urban_ok + restricted)


def decode_chromosome(
    prob: ProblemInstance,
    chromosome: Sequence[int],
    return_details: bool = False,
) -> Tuple[float, int, float, float, Optional[List[List[Dict[str, Any]]]], Optional[List[int]]]:
    """Decode a permutation chromosome into a feasible MT-HFVRPTW schedule."""
    n_veh = prob.n_vehicles
    v_max_w = prob.v_max_w
    v_max_v = prob.v_max_v
    v_var = prob.v_var
    v_fixed = prob.v_fixed
    v_is24 = prob.v_is24
    weight = prob.weight
    volume = prob.volume
    is_urban = prob.is_urban

    trips: List[List[Dict[str, Any]]] = [[] for _ in range(n_veh)]
    unassigned: List[int] = []

    for sh, s_idx, e_idx in prob.shift_slices:
        rem_w = prob.shift_total_w[sh]
        active_k: List[int] = []

        for idx in range(s_idx, e_idx):
            node = chromosome[idx]
            nw = weight[node]
            nv = volume[node]
            nu = is_urban[node]
            ban_24 = nu and sh != prob.ban_allowed_shift

            # Tier 1: Insert into active open trips in current shift
            best_t1_cost = float("inf")
            best_t1_k = -1
            best_t1_mode = 0
            best_t1_data: Any = None

            for k in active_k:
                if ban_24 and v_is24[k]:
                    continue
                trip = trips[k][-1]
                if trip["w"] + nw > v_max_w[k] + EPS or trip["v"] + nv > v_max_v[k] + EPS:
                    continue

                is24 = v_is24[k]
                app = trip_append_check(prob, trip, node, is24, sh)
                if app is not None:
                    st, new_t_end, delta_d = app
                    cost = delta_d * v_var[k]
                    if cost < best_t1_cost:
                        best_t1_cost = cost
                        best_t1_k = k
                        best_t1_mode = 0
                        best_t1_data = (st, new_t_end, delta_d)
                elif is24 and nu and sh == prob.ban_allowed_shift:
                    route = trip["route"]
                    ins_pos = -1
                    for p_idx, rnode in enumerate(route):
                        if not is_urban[rnode]:
                            ins_pos = p_idx
                            break
                    if ins_pos >= 0:
                        cand_route = route[:ins_pos] + [node] + route[ins_pos:]
                        ev = evaluate_route(prob, cand_route, trip["earliest_depart"], True, sh)
                        if ev is not None:
                            c_st, c_ts, c_te, c_dist = ev
                            cost = (c_dist - trip["dist"]) * v_var[k]
                            if cost < best_t1_cost:
                                best_t1_cost = cost
                                best_t1_k = k
                                best_t1_mode = 1
                                best_t1_data = (cand_route, c_st, c_ts, c_te, c_dist)

            if best_t1_k >= 0:
                trip = trips[best_t1_k][-1]
                trip["w"] += nw
                trip["v"] += nv
                if best_t1_mode == 0:
                    st, new_t_end, delta_d = best_t1_data
                    trip["route"].append(node)
                    trip["stop_times"].append(st)
                    trip["t_end"] = new_t_end
                    trip["dist"] += delta_d
                else:
                    cand_route, c_st, c_ts, c_te, c_dist = best_t1_data
                    trip["route"] = cand_route
                    trip["stop_times"] = c_st
                    trip["t_start"] = c_ts
                    trip["t_end"] = c_te
                    trip["dist"] = c_dist
                rem_w -= nw
                continue

            # Tier 2: Open a new Multi-Trip on an already-opened vehicle
            best_t2_score = float("inf")
            best_t2_k = -1
            best_t2_ev = None
            best_t2_earliest = 0.0
            best_t2_same_shift = False

            for pass_same_shift in (False, True):
                for k in range(n_veh):
                    n_tr = len(trips[k])
                    if n_tr == 0 or n_tr >= prob.max_trips:
                        continue
                    last_trip = trips[k][-1]
                    same_sh = last_trip["shift"] == sh
                    if same_sh != pass_same_shift:
                        continue
                    if ban_24 and v_is24[k]:
                        continue
                    if nw > v_max_w[k] + EPS or nv > v_max_v[k] + EPS:
                        continue
                    earliest = last_trip["t_end"] + prob.turnaround_min
                    ev = evaluate_route(prob, [node], earliest, v_is24[k], sh)
                    if ev is None:
                        continue
                    score = ev[3] * v_var[k]
                    if not nu and v_is24[k]:
                        score -= 1000.0
                    if score < best_t2_score:
                        best_t2_score = score
                        best_t2_k = k
                        best_t2_ev = ev
                        best_t2_earliest = earliest
                        best_t2_same_shift = same_sh
                if best_t2_k >= 0:
                    break

            if best_t2_k >= 0:
                c_st, c_ts, c_te, c_dist = best_t2_ev
                trips[best_t2_k].append({
                    "shift": sh,
                    "route": [node],
                    "stop_times": c_st,
                    "t_start": c_ts,
                    "t_end": c_te,
                    "earliest_depart": best_t2_earliest,
                    "w": nw,
                    "v": nv,
                    "dist": c_dist,
                })
                if not best_t2_same_shift:
                    active_k.append(best_t2_k)
                rem_w -= nw
                continue

            # Tier 3: Open a brand-new unopened vehicle
            placed = False
            for vt in _preferred_types(prob, nu, sh, rem_w):
                for k in prob.vehicles_by_type.get(vt, []):
                    if trips[k]:
                        continue
                    if ban_24 and v_is24[k]:
                        continue
                    if nw > v_max_w[k] + EPS or nv > v_max_v[k] + EPS:
                        continue
                    ev = evaluate_route(prob, [node], prob.depot_open_min, v_is24[k], sh)
                    if ev is not None:
                        c_st, c_ts, c_te, c_dist = ev
                        trips[k].append({
                            "shift": sh,
                            "route": [node],
                            "stop_times": c_st,
                            "t_start": c_ts,
                            "t_end": c_te,
                            "earliest_depart": prob.depot_open_min,
                            "w": nw,
                            "v": nv,
                            "dist": c_dist,
                        })
                        active_k.append(k)
                        placed = True
                        break
                if placed:
                    break

            if placed:
                rem_w -= nw
                continue

            # Tier 3.5: Best-position fallback insertion across active trips
            best_fb_cost = float("inf")
            best_fb_k = -1
            best_fb_data: Any = None

            for k in active_k:
                if ban_24 and v_is24[k]:
                    continue
                trip = trips[k][-1]
                if trip["w"] + nw > v_max_w[k] + EPS or trip["v"] + nv > v_max_v[k] + EPS:
                    continue
                route = trip["route"]
                earliest = trip["earliest_depart"]
                is24 = v_is24[k]
                for p_idx in range(len(route) + 1):
                    cand_route = route[:p_idx] + [node] + route[p_idx:]
                    ev = evaluate_route(prob, cand_route, earliest, is24, sh)
                    if ev is not None:
                        c_st, c_ts, c_te, c_dist = ev
                        cost = (c_dist - trip["dist"]) * v_var[k]
                        if cost < best_fb_cost:
                            best_fb_cost = cost
                            best_fb_k = k
                            best_fb_data = (cand_route, c_st, c_ts, c_te, c_dist)

            if best_fb_k >= 0:
                cand_route, c_st, c_ts, c_te, c_dist = best_fb_data
                trip = trips[best_fb_k][-1]
                trip["route"] = cand_route
                trip["stop_times"] = c_st
                trip["t_start"] = c_ts
                trip["t_end"] = c_te
                trip["dist"] = c_dist
                trip["w"] += nw
                trip["v"] += nv
            else:
                unassigned.append(node)

            rem_w -= nw

    fixed_cost = 0.0
    var_cost = 0.0
    for k in range(n_veh):
        if trips[k]:
            fixed_cost += v_fixed[k]
            vk = v_var[k]
            for tr in trips[k]:
                var_cost += tr["dist"] * vk

    n_un = len(unassigned)
    fitness = fixed_cost + var_cost + prob.unassigned_penalty * n_un

    if return_details:
        return fitness, n_un, fixed_cost, var_cost, trips, unassigned
    return fitness, n_un, fixed_cost, var_cost, None, None


def _nn_order(prob: ProblemInstance, nodes: List[int], start_node: int) -> List[int]:
    remaining = set(nodes)
    order: List[int] = []
    curr = start_node
    dist = prob.dist
    while remaining:
        nxt = min(remaining, key=lambda x: dist[curr][x])
        order.append(nxt)
        remaining.remove(nxt)
        curr = nxt
    return order


def build_initial_population(
    prob: ProblemInstance,
    pop_size: int,
    rng: random.Random,
) -> List[List[int]]:
    """Build seeded (~15%) + random (~85%) initial population."""
    seeds: List[List[int]] = []
    d_lat = float(prob.depot_row["Latitude"])
    d_lon = float(prob.depot_row["Longitude"])

    def angle(n: int) -> float:
        return math.atan2(prob.lat[n] - d_lat, prob.lon[n] - d_lon)

    s1: List[int] = []
    for sh in prob.active_shifts:
        s1.extend(sorted(prob.shift_nodes[sh], key=angle))
    seeds.append(s1)

    s2: List[int] = []
    for sh in prob.active_shifts:
        if sh == prob.ban_allowed_shift:
            s2.extend(sorted(prob.shift_nodes[sh], key=lambda n: (0 if prob.is_urban[n] else 1, -angle(n))))
        else:
            s2.extend(sorted(prob.shift_nodes[sh], key=lambda n: -angle(n)))
    seeds.append(s2)

    s3: List[int] = []
    for sh in prob.active_shifts:
        s3.extend(sorted(prob.shift_nodes[sh], key=lambda n: (1 if prob.is_urban[n] else 0, prob.district[n], angle(n))))
    seeds.append(s3)

    s4: List[int] = []
    for sh in prob.active_shifts:
        s4.extend(sorted(prob.shift_nodes[sh], key=lambda n: (0 if prob.is_urban[n] else 1, prob.district[n], prob.dist[0][n])))
    seeds.append(s4)

    s5: List[int] = []
    for sh in prob.active_shifts:
        s5.extend(sorted(prob.shift_nodes[sh], key=lambda n: (0 if prob.is_urban[n] else 1, -prob.weight[n], angle(n))))
    seeds.append(s5)

    s6: List[int] = []
    for sh in prob.active_shifts:
        nodes = prob.shift_nodes[sh]
        far = max(nodes, key=lambda n: prob.dist[0][n])
        s6.extend(_nn_order(prob, nodes, far))
    seeds.append(s6)

    s7: List[int] = []
    for sh in prob.active_shifts:
        nodes = prob.shift_nodes[sh]
        near = min(nodes, key=lambda n: prob.dist[0][n])
        s7.extend(_nn_order(prob, nodes, near))
    seeds.append(s7)

    s8: List[int] = []
    for sh in prob.active_shifts:
        s8.extend(sorted(prob.shift_nodes[sh], key=lambda n: -prob.weight[n]))
    seeds.append(s8)

    s9: List[int] = []
    for sh in prob.active_shifts:
        urban = sorted([n for n in prob.shift_nodes[sh] if prob.is_urban[n]], key=angle)
        suburban = sorted([n for n in prob.shift_nodes[sh] if not prob.is_urban[n]], key=angle)
        s9.extend(urban + suburban)
    seeds.append(s9)

    max_seeds = max(1, int(round(pop_size * 0.15)))
    population: List[List[int]] = seeds[:max_seeds]

    while len(population) < pop_size:
        ind: List[int] = []
        for sh in prob.active_shifts:
            blk = prob.shift_nodes[sh][:]
            rng.shuffle(blk)
            ind.extend(blk)
        population.append(ind)

    return population


def _ox_block(p1: Sequence[int], p2: Sequence[int], rng: random.Random) -> List[int]:
    n = len(p1)
    if n < 2:
        return list(p1)
    a = rng.randrange(n)
    b = rng.randrange(n)
    if a > b:
        a, b = b, a
    if a == 0 and b == n - 1:
        b = n - 2
    child: List[int] = [-1] * n
    copied = set(p1[a : b + 1])
    child[a : b + 1] = p1[a : b + 1]
    fill = [x for x in p2 if x not in copied]
    fi = 0
    for i in range(n):
        if child[i] == -1:
            child[i] = fill[fi]
            fi += 1
    return child


def order_crossover(
    prob: ProblemInstance,
    p1: Sequence[int],
    p2: Sequence[int],
    rng: random.Random,
) -> List[int]:
    child: List[int] = []
    for _, s_idx, e_idx in prob.shift_slices:
        child.extend(_ox_block(p1[s_idx:e_idx], p2[s_idx:e_idx], rng))
    return child


def mutate(prob: ProblemInstance, ind: List[int], rng: random.Random) -> None:
    _, s_idx, e_idx = rng.choice(prob.shift_slices)
    n = e_idx - s_idx
    if n < 2:
        return
    op = rng.random()
    if op < 0.34:
        i = s_idx + rng.randrange(n)
        j = s_idx + rng.randrange(n)
        while j == i:
            j = s_idx + rng.randrange(n)
        ind[i], ind[j] = ind[j], ind[i]
    elif op < 0.67:
        a = rng.randrange(n)
        b = rng.randrange(n)
        if a > b:
            a, b = b, a
        if a == b:
            b = a + 1 if a + 1 < n else a
            a = b - 1
        ind[s_idx + a : s_idx + b + 1] = reversed(ind[s_idx + a : s_idx + b + 1])
    else:
        i = s_idx + rng.randrange(n)
        j = s_idx + rng.randrange(n)
        while j == i:
            j = s_idx + rng.randrange(n)
        val = ind.pop(i)
        ind.insert(j, val)


def tournament_select(
    population: List[List[int]],
    fitnesses: List[float],
    k: int,
    rng: random.Random,
) -> List[int]:
    best_idx = rng.randrange(len(population))
    best_fit = fitnesses[best_idx]
    for _ in range(k - 1):
        cand = rng.randrange(len(population))
        if fitnesses[cand] < best_fit:
            best_fit = fitnesses[cand]
            best_idx = cand
    return population[best_idx]


def two_opt_polish(
    prob: ProblemInstance,
    trips: List[List[Dict[str, Any]]],
) -> Tuple[float, float, float]:
    """Run feasibility-checked intra-route 2-opt on every trip."""
    for k in range(prob.n_vehicles):
        is24 = prob.v_is24[k]
        v_trips = trips[k]
        for r_idx, trip in enumerate(v_trips):
            route = trip["route"]
            n = len(route)
            if n < 3:
                continue
            earliest = (
                prob.depot_open_min
                if r_idx == 0
                else v_trips[r_idx - 1]["t_end"] + prob.turnaround_min
            )
            next_start_limit = (
                v_trips[r_idx + 1]["t_start"] - prob.turnaround_min
                if r_idx + 1 < len(v_trips)
                else float("inf")
            )
            sh = trip["shift"]
            improved = True
            while improved:
                improved = False
                for i in range(n - 1):
                    for j in range(i + 1, n):
                        cand_route = route[:i] + route[i : j + 1][::-1] + route[j + 1 :]
                        ev = evaluate_route(prob, cand_route, earliest, is24, sh)
                        if ev is None:
                            continue
                        c_st, c_ts, c_te, c_dist = ev
                        if c_te > next_start_limit + EPS:
                            continue
                        if c_dist < trip["dist"] - 1e-6:
                            trip["route"] = cand_route
                            trip["stop_times"] = c_st
                            trip["t_start"] = c_ts
                            trip["t_end"] = c_te
                            trip["earliest_depart"] = earliest
                            trip["dist"] = c_dist
                            route = cand_route
                            improved = True
                            break
                    if improved:
                        break

    fixed_cost = 0.0
    var_cost = 0.0
    for k in range(prob.n_vehicles):
        if trips[k]:
            fixed_cost += prob.v_fixed[k]
            vk = prob.v_var[k]
            for tr in trips[k]:
                var_cost += tr["dist"] * vk
    return fixed_cost + var_cost, fixed_cost, var_cost


def run_ga(
    prob: ProblemInstance,
    pop_size: int = 100,
    generations: int = 250,
    elitism: int = 4,
    tournament_k: int = 3,
    mutation_prob: float = 0.30,
    seed: int = 42,
    apply_2opt: bool = True,
    label: str = "GA",
    verbose: bool = True,
) -> Dict[str, Any]:
    """Run Genetic Algorithm + optional intra-route 2-opt polish."""
    t0 = time.time()
    rng = random.Random(seed)

    population = build_initial_population(prob, pop_size, rng)
    fitnesses: List[float] = []
    unassigned_counts: List[int] = []

    for ind in population:
        fit, n_un, _, _, _, _ = decode_chromosome(prob, ind, return_details=False)
        fitnesses.append(fit)
        unassigned_counts.append(n_un)

    best_idx = min(range(pop_size), key=lambda i: fitnesses[i])
    best_ind = population[best_idx][:]
    best_fit = fitnesses[best_idx]
    best_un = unassigned_counts[best_idx]
    history: List[float] = [best_fit]

    if verbose:
        print(
            f"[{label}] Gen 0/{generations} | Best Fitness: {best_fit:,.0f} VND | "
            f"Unassigned: {best_un}"
        )

    log_every = max(1, generations // 5)
    for gen in range(1, generations + 1):
        order = sorted(range(pop_size), key=lambda i: fitnesses[i])
        new_pop: List[List[int]] = [population[i][:] for i in order[:elitism]]

        while len(new_pop) < pop_size:
            p1 = tournament_select(population, fitnesses, tournament_k, rng)
            p2 = tournament_select(population, fitnesses, tournament_k, rng)
            child = order_crossover(prob, p1, p2, rng)
            if rng.random() < mutation_prob:
                mutate(prob, child, rng)
            new_pop.append(child)

        population = new_pop
        fitnesses = []
        unassigned_counts = []
        for ind in population:
            fit, n_un, _, _, _, _ = decode_chromosome(prob, ind, return_details=False)
            fitnesses.append(fit)
            unassigned_counts.append(n_un)

        gen_best_idx = min(range(pop_size), key=lambda i: fitnesses[i])
        if fitnesses[gen_best_idx] < best_fit:
            best_fit = fitnesses[gen_best_idx]
            best_ind = population[gen_best_idx][:]
            best_un = unassigned_counts[gen_best_idx]

        history.append(best_fit)
        if verbose and (gen % log_every == 0 or gen == generations):
            print(
                f"[{label}] Gen {gen}/{generations} | Best Fitness: {best_fit:,.0f} VND | "
                f"Unassigned: {best_un} | Elapsed: {time.time() - t0:.1f}s"
            )

    best_fit, best_un, fixed_cost, var_cost, trips, unassigned = decode_chromosome(
        prob, best_ind, return_details=True
    )
    assert trips is not None and unassigned is not None

    pre_2opt_cost = fixed_cost + var_cost
    if apply_2opt and best_un == 0:
        post_cost, fixed_cost, var_cost = two_opt_polish(prob, trips)
        best_fit = post_cost
        if verbose:
            print(
                f"[{label}] 2-opt polish: {pre_2opt_cost:,.0f} -> {post_cost:,.0f} VND "
                f"(saved {pre_2opt_cost - post_cost:,.0f} VND)"
            )

    return {
        "best_ind": best_ind,
        "best_fit": best_fit,
        "gen0_fit": history[0],
        "pre_2opt_cost": pre_2opt_cost,
        "unassigned": unassigned,
        "fixed_cost": fixed_cost,
        "var_cost": var_cost,
        "trips": trips,
        "history": history,
        "elapsed_s": time.time() - t0,
    }


def audit_solution(
    prob: ProblemInstance,
    trips: List[List[Dict[str, Any]]],
    unassigned: List[int],
    expected_fixed_cost: float,
    expected_var_cost: float,
    label: str = "Audit",
    verbose: bool = True,
) -> Dict[str, Any]:
    """Independently re-verify all 6 hard constraints directly from raw tables & matrices."""
    orders_df = prob.orders_df
    vehicles_df = prob.vehicles_df
    dist_km = prob.dist_km_np
    time_min = prob.time_min_np

    oid_to_row = {row["Order_ID"]: (idx + 1, row) for idx, row in orders_df.iterrows()}
    expected_orders = set(orders_df["Order_ID"].tolist())
    seen_orders: List[str] = []

    ban_violations: List[str] = []
    cap_violations: List[str] = []
    tw_violations: List[str] = []
    turnaround_violations: List[str] = []
    trip_count_violations: List[str] = []

    audit_fixed = 0.0
    audit_var = 0.0
    fixed_charge_trip1_ok = True
    total_trips = 0

    for k, v_trips in enumerate(trips):
        if not v_trips:
            continue
        vrow = vehicles_df.iloc[k]
        vid = str(vrow["vehicle_id"])
        vtype = str(vrow["vehicle_type"])
        max_w = float(vrow["max_weight"])
        max_v = float(vrow["max_volume"])
        v_fixed = float(vrow["Fixed_Cost_per_Day"])
        v_var = float(vrow["Variable_Cost_per_KM"])
        is_24ft = int(vrow["Urban_Access"]) == 0

        if len(v_trips) > prob.max_trips:
            trip_count_violations.append(f"{vid}: {len(v_trips)} trips > {prob.max_trips}")

        prev_end: Optional[float] = None
        for r_idx, tr in enumerate(v_trips):
            total_trips += 1
            trip_num = r_idx + 1
            trip_fixed = v_fixed if trip_num == 1 else 0.0
            if trip_num == 1 and trip_fixed != v_fixed:
                fixed_charge_trip1_ok = False
            if trip_num > 1 and trip_fixed != 0.0:
                fixed_charge_trip1_ok = False
            audit_fixed += trip_fixed

            route = tr["route"]
            t_start = float(tr["t_start"])
            sh = int(tr["shift"])

            if prev_end is not None:
                gap = t_start - prev_end
                if gap < prob.turnaround_min - 1e-6:
                    turnaround_violations.append(
                        f"{vid} Trip {trip_num-1}->{trip_num}: gap={gap:.2f}m < {prob.turnaround_min}"
                    )

            load_w = 0.0
            load_v = 0.0
            re_dist = 0.0
            curr = t_start
            prev_node = 0

            for node in route:
                oid = prob.order_id[node]
                seen_orders.append(oid)
                row_idx, orow = oid_to_row[oid]
                assert row_idx == node

                load_w += float(orow["Weight_KG"])
                load_v += float(orow["Volume_M3"])
                re_dist += float(dist_km[prev_node, node])

                arr = curr + float(time_min[prev_node, node])
                tw_s = float(orow["TW_Start_Min"])
                tw_e = float(orow["TW_End_Min"])
                st = max(arr, tw_s)

                if st < tw_s - 1e-6 or st > tw_e + 1e-6:
                    tw_violations.append(f"{vid} T{trip_num} {oid}: st={st:.2f} outside [{tw_s}, {tw_e}]")

                if is_24ft and str(orow["Zone"]) == prob.urban_zone_value:
                    if sh != prob.ban_allowed_shift:
                        ban_violations.append(f"{vid} ({vtype}) T{trip_num} {oid}: Urban in shift {sh}")
                    elif st < prob.ban_win_start - 1e-6 or st > prob.ban_win_end + 1e-6:
                        ban_violations.append(
                            f"{vid} ({vtype}) T{trip_num} {oid}: Urban at {st:.2f} outside "
                            f"[{prob.ban_win_start}, {prob.ban_win_end}]"
                        )

                curr = st + float(orow["Service_Time_Min"])
                prev_node = node

            re_dist += float(dist_km[prev_node, 0])
            re_end = curr + float(time_min[prev_node, 0])
            audit_var += re_dist * v_var

            if load_w > max_w + 1e-6:
                cap_violations.append(f"{vid} T{trip_num}: weight {load_w:.2f} > {max_w}")
            if load_v > max_v + 1e-6:
                cap_violations.append(f"{vid} T{trip_num}: volume {load_v:.2f} > {max_v}")

            prev_end = re_end

    seen_set = set(seen_orders)
    missing_orders = sorted(expected_orders - seen_set)
    duplicate_count = len(seen_orders) - len(seen_set)
    cost_match = (
        abs(audit_fixed - expected_fixed_cost) < 1.0
        and abs(audit_var - expected_var_cost) < 1.0
    )

    checks = {
        "coverage_unique": (len(missing_orders) == 0 and duplicate_count == 0 and len(unassigned) == 0),
        "urban_24ft_ban": len(ban_violations) == 0,
        "capacity_weight_volume": len(cap_violations) == 0,
        "time_windows_100pct": len(tw_violations) == 0,
        "multi_trip_turnaround": (len(turnaround_violations) == 0 and len(trip_count_violations) == 0),
        "fixed_cost_trip1_and_match": (fixed_charge_trip1_ok and cost_match),
    }

    if verbose:
        print(f"\n=== AUDIT REPORT [{label}] ===")
        print(f"  1. Coverage (0 dropped, 0 dup): {'PASS' if checks['coverage_unique'] else 'FAIL'} "
              f"(served={len(seen_set)}/{len(expected_orders)}, dup={duplicate_count}, unassigned={len(unassigned)})")
        print(f"  2. Restricted urban ban:        {'PASS' if checks['urban_24ft_ban'] else 'FAIL'} "
              f"(violations={len(ban_violations)})")
        print(f"  3. Capacity (weight & volume):  {'PASS' if checks['capacity_weight_volume'] else 'FAIL'} "
              f"(violations={len(cap_violations)})")
        print(f"  4. Hard Time Windows (100%):    {'PASS' if checks['time_windows_100pct'] else 'FAIL'} "
              f"(violations={len(tw_violations)})")
        print(f"  5. Multi-Trip & turnaround:     {'PASS' if checks['multi_trip_turnaround'] else 'FAIL'} "
              f"(turnaround_v={len(turnaround_violations)}, trip_count_v={len(trip_count_violations)})")
        print(f"  6. Fixed Cost Trip==1 & match:  {'PASS' if checks['fixed_cost_trip1_and_match'] else 'FAIL'} "
              f"(fixed={audit_fixed:,.0f}, var={audit_var:,.0f})")

    if not all(checks.values()):
        details = {
            "missing_orders": missing_orders[:10],
            "ban_violations": ban_violations[:10],
            "cap_violations": cap_violations[:10],
            "tw_violations": tw_violations[:10],
            "turnaround_violations": turnaround_violations[:10],
            "trip_count_violations": trip_count_violations[:10],
        }
        raise AssertionError(f"Audit FAILED for [{label}]: {details}")

    return {
        "checks": checks,
        "total_trips": total_trips,
        "audit_fixed": audit_fixed,
        "audit_var": audit_var,
        "total_orders": len(seen_set),
    }
