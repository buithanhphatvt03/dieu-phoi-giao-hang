#!/usr/bin/env python3
"""One-command automated pipeline for MT-HFVRPTW Delivery Dispatch Optimization.

Usage:
    python3 run_pipeline.py
    python3 run_pipeline.py --orders path/to/orders.csv --vehicles path/to/vehicles.csv --output-dir outputs/runs/exp1
    python3 run_pipeline.py --pop-size 120 --generations 300 --skip-quick-test
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Optional

from src.baseline_fifo import solve_fifo_baseline
from src.config import load_config, resolve_path
from src.data_loader import load_data, summarize_eda
from src.distance import build_distance_time_matrices
from src.excel_export import (
    export_comparison_csv,
    export_excel_ready_csv,
    export_gantt_matrix_csv,
    export_routes_csv,
    export_stops_excel_ready_csv,
    write_auto_summary_report,
)
from src.ga_solver import ProblemInstance, audit_solution, run_ga
from src.visualizations import (
    plot_baseline_dashboard_and_gantt,
    plot_convergence,
    plot_district_matrices,
    plot_ga_dashboard,
    plot_orders_maps,
)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Automated MT-HFVRPTW Multi-Trip Fleet Dispatch Pipeline (GA + 2-opt + Baseline + Excel/Charts)"
    )
    p.add_argument("--config", type=str, default=None, help="Path to JSON config (default: config/default.json)")
    p.add_argument("--orders", type=str, default=None, help="Override path to orders.csv")
    p.add_argument("--vehicles", type=str, default=None, help="Override path to vehicles.csv")
    p.add_argument("--output-dir", type=str, default=None, help="Override output directory (default: outputs)")
    p.add_argument("--pop-size", type=int, default=None, help="Override GA population size")
    p.add_argument("--generations", type=int, default=None, help="Override GA generations")
    p.add_argument("--seed", type=int, default=None, help="Override random seed")
    p.add_argument("--skip-quick-test", action="store_true", help="Skip quick single-shift validation run")
    p.add_argument("--skip-baseline", action="store_true", help="Skip FIFO baseline comparison")
    p.add_argument("--skip-viz", action="store_true", help="Skip PNG/HTML chart & map generation")
    return p.parse_args()


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)

    orders_path = resolve_path(args.orders or cfg["paths"]["orders_csv"])
    vehicles_path = resolve_path(args.vehicles or cfg["paths"]["vehicles_csv"])
    out_root = resolve_path(args.output_dir or cfg["paths"]["output_dir"])
    out_data = out_root / "data"
    out_charts = out_root / "charts"
    out_reports = out_root / "reports"
    for d in (out_data, out_charts, out_reports):
        d.mkdir(parents=True, exist_ok=True)

    ga_cfg = cfg["ga"]
    pop_size = int(args.pop_size or ga_cfg["pop_size"])
    generations = int(args.generations or ga_cfg["generations"])
    seed = int(args.seed if args.seed is not None else ga_cfg["seed"])
    detour = float(cfg["routing"]["detour_factor"])
    speed = float(cfg["routing"]["avg_speed_kmh"])

    # ------------------------------------------------------------------
    # Phase 1: Load Data & EDA
    # ------------------------------------------------------------------
    print(f">>> [1/5] LOADING DATA & EDA ({orders_path.name}, {vehicles_path.name})")
    data_all = load_data(orders_path, vehicles_path, cfg, shifts=None)
    eda = summarize_eda(data_all, cfg)
    print(
        f"    Depot: {eda['depot_id']} ({eda['depot_lat']:.3f}, {eda['depot_lon']:.3f}) | "
        f"Orders: {eda['total_orders']} ({eda['total_weight_kg']:,.0f} kg, {eda['total_volume_m3']:,.2f} m3) | "
        f"Vehicles: {eda['total_vehicles']} (1-trip cap: {eda['fleet_1trip_weight_kg']:,.0f} kg)"
    )

    # ------------------------------------------------------------------
    # Phase 2 & 3a: Optional Quick Validation Test on Shift 1
    # ------------------------------------------------------------------
    if not args.skip_quick_test:
        q_shift = int(ga_cfg["quick_test_shift_id"])
        print(f"\n>>> [2/5] QUICK VALIDATION TEST (Shift {q_shift})")
        data_q = load_data(orders_path, vehicles_path, cfg, shifts=[q_shift])
        dist_q, time_q = build_distance_time_matrices(data_q["coords"], detour, speed)
        prob_q = ProblemInstance(data_q, dist_q, time_q, cfg)
        res_q = run_ga(
            prob_q,
            pop_size=int(ga_cfg["quick_test_pop_size"]),
            generations=int(ga_cfg["quick_test_generations"]),
            elitism=int(ga_cfg["elitism"]),
            tournament_k=int(ga_cfg["tournament_k"]),
            mutation_prob=float(ga_cfg["mutation_prob"]),
            seed=seed,
            apply_2opt=bool(ga_cfg["apply_2opt"]),
            label=f"QUICK_SHIFT_{q_shift}",
        )
        audit_solution(
            prob_q, res_q["trips"], res_q["unassigned"],
            res_q["fixed_cost"], res_q["var_cost"], label=f"QUICK_SHIFT_{q_shift}",
        )

    # ------------------------------------------------------------------
    # Phase 3b & 4: Full Multi-Shift GA + 2-opt + Independent Audit
    # ------------------------------------------------------------------
    print(f"\n>>> [3/5] FULL GA + 2-OPT OPTIMIZATION (pop={pop_size}, gen={generations}, seed={seed})")
    dist_all, time_all = build_distance_time_matrices(data_all["coords"], detour, speed)
    prob_all = ProblemInstance(data_all, dist_all, time_all, cfg)
    res_all = run_ga(
        prob_all,
        pop_size=pop_size,
        generations=generations,
        elitism=int(ga_cfg["elitism"]),
        tournament_k=int(ga_cfg["tournament_k"]),
        mutation_prob=float(ga_cfg["mutation_prob"]),
        seed=seed,
        apply_2opt=bool(ga_cfg["apply_2opt"]),
        label="ALL_SHIFTS",
    )
    audit_solution(
        prob_all, res_all["trips"], res_all["unassigned"],
        res_all["fixed_cost"], res_all["var_cost"], label="ALL_SHIFTS",
    )

    # Export GA CSVs
    ga_routes_df = export_routes_csv(prob_all, res_all["trips"], out_data / "ga_routes_result.csv")
    ga_excel_df = export_excel_ready_csv(ga_routes_df, cfg, out_data / "ga_routes_excel_ready.csv")
    ga_stops_df = export_stops_excel_ready_csv(ga_excel_df, data_all["orders_df"], out_data / "ga_stops_excel_ready.csv")
    ga_gantt_df = export_gantt_matrix_csv(ga_excel_df, out_data / "ga_gantt_matrix.csv")

    # ------------------------------------------------------------------
    # Phase 4b: FIFO Baseline Comparison
    # ------------------------------------------------------------------
    base_excel_df: Optional[object] = None
    base_gantt_df: Optional[object] = None
    base_unassigned = 0
    if not args.skip_baseline:
        print("\n>>> [4/5] BASELINE FIFO COMPARISON")
        b_fixed, b_var, b_trips, b_un = solve_fifo_baseline(prob_all)
        base_unassigned = len(b_un)
        print(
            f"    Baseline FIFO: served={prob_all.n_orders - base_unassigned}/{prob_all.n_orders} "
            f"(dropped={base_unassigned}) | Total Cost: {b_fixed + b_var:,.0f} VND"
        )
        base_routes_df = export_routes_csv(prob_all, b_trips, out_data / "baseline_routes_result.csv")
        base_excel_df = export_excel_ready_csv(base_routes_df, cfg, out_data / "baseline_routes_excel_ready.csv")
        export_stops_excel_ready_csv(base_excel_df, data_all["orders_df"], out_data / "baseline_stops_excel_ready.csv")
        base_gantt_df = export_gantt_matrix_csv(base_excel_df, out_data / "baseline_gantt_matrix.csv")

    export_comparison_csv(
        ga_excel_df=ga_excel_df,
        base_excel_df=base_excel_df,
        total_orders=prob_all.n_orders,
        total_vehicles=prob_all.n_vehicles,
        ga_unassigned=len(res_all["unassigned"]),
        base_unassigned=base_unassigned,
        ga_gen0_cost=res_all["gen0_fit"],
        output_path=out_data / "comparison_summary.csv",
    )
    report_path = write_auto_summary_report(
        cfg=cfg,
        eda=eda,
        ga_excel_df=ga_excel_df,
        ga_res=res_all,
        base_excel_df=base_excel_df,
        base_unassigned=base_unassigned,
        output_path=out_reports / "auto_summary_report.md",
    )

    # ------------------------------------------------------------------
    # Phase 5: Visualizations & Interactive Map
    # ------------------------------------------------------------------
    if not args.skip_viz:
        print("\n>>> [5/5] GENERATING CHARTS, MAPS & DASHBOARD MOCKUPS")
        plot_convergence(
            res_all["history"],
            res_all["fixed_cost"] + res_all["var_cost"],
            out_charts / "ga_convergence.png",
        )
        plot_orders_maps(
            data_all, cfg,
            out_png=out_charts / "orders_map.png",
            out_html=out_charts / "orders_map_interactive.html",
        )
        plot_district_matrices(
            data_all, cfg,
            out_full_png=out_charts / "district_matrix.png",
            out_clean_png=out_charts / "district_matrix_clean.png",
        )
        plot_ga_dashboard(
            data_all, ga_excel_df, ga_gantt_df, cfg,
            output_path=out_charts / "dashboard_mockup.png",
        )
        if base_excel_df is not None and base_gantt_df is not None:
            plot_baseline_dashboard_and_gantt(
                data_all, base_excel_df, base_gantt_df, ga_excel_df, cfg,
                out_dash_png=out_charts / "baseline_dashboard_mockup.png",
                out_gantt_png=out_charts / "baseline_gantt_chart.png",
            )

    print("\n================ PIPELINE COMPLETE ================")
    print(f"Data outputs:    {out_data}")
    print(f"Visual outputs:  {out_charts}")
    print(f"Summary report:  {report_path}")
    print("===================================================")


if __name__ == "__main__":
    main()
