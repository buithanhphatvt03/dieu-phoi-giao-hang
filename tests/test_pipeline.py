"""Automated unit & integration tests for the MT-HFVRPTW dispatch pipeline."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import pandas as pd

from src.baseline_fifo import solve_fifo_baseline
from src.config import PROJECT_ROOT, load_config, resolve_path
from src.data_loader import load_data, summarize_eda
from src.distance import build_distance_time_matrices
from src.excel_export import (
    export_excel_ready_csv,
    export_gantt_matrix_csv,
    export_routes_csv,
    export_stops_excel_ready_csv,
)
from src.ga_solver import ProblemInstance, audit_solution, run_ga


class TestDispatchPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.cfg = load_config()
        cls.orders_path = resolve_path(cls.cfg["paths"]["orders_csv"], PROJECT_ROOT)
        cls.vehicles_path = resolve_path(cls.cfg["paths"]["vehicles_csv"], PROJECT_ROOT)

    def test_data_loader_and_eda(self) -> None:
        data = load_data(self.orders_path, self.vehicles_path, self.cfg)
        eda = summarize_eda(data, self.cfg)
        self.assertEqual(eda["total_orders"], 300)
        self.assertEqual(eda["total_vehicles"], 26)
        self.assertEqual(eda["depot_id"], "DEPOT_000")
        self.assertEqual(data["coords"].shape, (301, 2))

    def test_distance_matrix_symmetry_and_zero_diag(self) -> None:
        data = load_data(self.orders_path, self.vehicles_path, self.cfg, shifts=[1])
        dist, tmat = build_distance_time_matrices(data["coords"], 1.3, 40.0)
        self.assertEqual(dist.shape, (len(data["orders_df"]) + 1, len(data["orders_df"]) + 1))
        self.assertAlmostEqual(float(dist.diagonal().max()), 0.0, places=9)
        self.assertAlmostEqual(float(tmat[0, 1]), float(dist[0, 1] / 40.0 * 60.0), places=9)

    def test_ga_shift1_audit_and_excel_exports(self) -> None:
        data = load_data(self.orders_path, self.vehicles_path, self.cfg, shifts=[1])
        dist, tmat = build_distance_time_matrices(data["coords"], 1.3, 40.0)
        prob = ProblemInstance(data, dist, tmat, self.cfg)
        res = run_ga(prob, pop_size=30, generations=40, seed=42, apply_2opt=True, verbose=False)

        self.assertEqual(len(res["unassigned"]), 0)
        audit = audit_solution(
            prob, res["trips"], res["unassigned"],
            res["fixed_cost"], res["var_cost"], label="UNIT_SHIFT_1", verbose=False,
        )
        self.assertTrue(all(audit["checks"].values()))

        with tempfile.TemporaryDirectory() as tmp:
            p_routes = Path(tmp) / "routes.csv"
            p_excel = Path(tmp) / "excel_ready.csv"
            p_stops = Path(tmp) / "stops_ready.csv"
            p_gantt = Path(tmp) / "gantt.csv"

            rdf = export_routes_csv(prob, res["trips"], p_routes)
            edf = export_excel_ready_csv(rdf, self.cfg, p_excel)
            sdf = export_stops_excel_ready_csv(edf, data["orders_df"], p_stops)
            gdf = export_gantt_matrix_csv(edf, p_gantt)

            self.assertEqual(len(rdf.columns), 15)
            self.assertEqual(len(edf.columns), 22)
            self.assertEqual(list(sdf.columns), [
                "Vehicle_ID", "vehicle_type", "Trip", "Shift",
                "ORD_ID", "District", "Zone", "Arrival_time",
            ])
            self.assertEqual(len(sdf), prob.n_orders)
            self.assertEqual(len(gdf.columns), 8)
            self.assertEqual(p_excel.read_bytes()[:3], b"\xef\xbb\xbf")
            self.assertEqual(p_stops.read_bytes()[:3], b"\xef\xbb\xbf")
            self.assertEqual(p_gantt.read_bytes()[:3], b"\xef\xbb\xbf")
            self.assertTrue((rdf.loc[rdf["Trip"] > 1, "Fixed_Cost_Day_VND"] == 0).all())
            self.assertTrue((gdf["Gap_1_2_Hr"] >= 0).all())
            self.assertTrue((gdf["Gap_2_3_Hr"] >= 0).all())

    def test_fifo_baseline_runs_cleanly(self) -> None:
        data = load_data(self.orders_path, self.vehicles_path, self.cfg)
        dist, tmat = build_distance_time_matrices(data["coords"], 1.3, 40.0)
        prob = ProblemInstance(data, dist, tmat, self.cfg)
        b_fixed, b_var, b_trips, b_un = solve_fifo_baseline(prob)
        self.assertGreater(b_fixed + b_var, 0.0)
        self.assertEqual(sum(len(tr["route"]) for vt in b_trips for tr in vt) + len(b_un), prob.n_orders)


if __name__ == "__main__":
    unittest.main()
