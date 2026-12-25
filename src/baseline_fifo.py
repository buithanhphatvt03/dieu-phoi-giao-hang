"""Simple FIFO First-Fit Greedy Baseline using identical hard constraints as GA."""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from .ga_solver import EPS, ProblemInstance, evaluate_route, trip_append_check


def solve_fifo_baseline(
    prob: ProblemInstance,
) -> Tuple[float, float, List[List[Dict[str, Any]]], List[int]]:
    """Assign orders in raw FIFO Order_ID sequence using simple first-fit greedy append."""
    n_veh = prob.n_vehicles
    trips: List[List[Dict[str, Any]]] = [[] for _ in range(n_veh)]
    unassigned: List[int] = []

    for sh in prob.active_shifts:
        nodes = sorted(prob.shift_nodes[sh])
        active_k: List[int] = []

        for node in nodes:
            nw = prob.weight[node]
            nv = prob.volume[node]
            nu = prob.is_urban[node]
            ban_24 = nu and (sh != prob.ban_allowed_shift)
            placed = False

            # 1) First-fit append to any open active trip in this shift
            for k in active_k:
                if ban_24 and prob.v_is24[k]:
                    continue
                tr = trips[k][-1]
                if tr["w"] + nw > prob.v_max_w[k] + EPS or tr["v"] + nv > prob.v_max_v[k] + EPS:
                    continue
                app = trip_append_check(prob, tr, node, prob.v_is24[k], sh)
                if app is not None:
                    st, new_t_end, delta_d = app
                    tr["route"].append(node)
                    tr["stop_times"].append(st)
                    tr["t_end"] = new_t_end
                    tr["dist"] += delta_d
                    tr["w"] += nw
                    tr["v"] += nv
                    placed = True
                    break

            if placed:
                continue

            # 2) Open a new trip on first eligible opened vehicle (< max_trips)
            for k in range(n_veh):
                n_tr = len(trips[k])
                if n_tr == 0 or n_tr >= prob.max_trips:
                    continue
                if ban_24 and prob.v_is24[k]:
                    continue
                if nw > prob.v_max_w[k] + EPS or nv > prob.v_max_v[k] + EPS:
                    continue
                last_tr = trips[k][-1]
                earliest = last_tr["t_end"] + prob.turnaround_min
                ev = evaluate_route(prob, [node], earliest, prob.v_is24[k], sh)
                if ev is not None:
                    c_st, c_ts, c_te, c_dist = ev
                    same_sh = last_tr["shift"] == sh
                    trips[k].append({
                        "shift": sh,
                        "route": [node],
                        "stop_times": c_st,
                        "t_start": c_ts,
                        "t_end": c_te,
                        "earliest_depart": earliest,
                        "w": nw,
                        "v": nv,
                        "dist": c_dist,
                    })
                    if not same_sh:
                        active_k.append(k)
                    placed = True
                    break

            if placed:
                continue

            # 3) Open first eligible unopened vehicle
            for k in range(n_veh):
                if trips[k]:
                    continue
                if ban_24 and prob.v_is24[k]:
                    continue
                if nw > prob.v_max_w[k] + EPS or nv > prob.v_max_v[k] + EPS:
                    continue
                ev = evaluate_route(prob, [node], prob.depot_open_min, prob.v_is24[k], sh)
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

            if not placed:
                unassigned.append(node)

    fixed_cost = 0.0
    var_cost = 0.0
    for k in range(n_veh):
        if trips[k]:
            fixed_cost += prob.v_fixed[k]
            for tr in trips[k]:
                var_cost += tr["dist"] * prob.v_var[k]

    return fixed_cost, var_cost, trips, unassigned
