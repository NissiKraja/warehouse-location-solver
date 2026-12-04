"""
Unit tests for the WLP solvers.

Author : Enis Kraja

Run from the project root with:
    python -m unittest discover -s tests -v
"""

import os
import random
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from wlp_problem import WLPInstance, canonical_opl_instance, load_instance_from_file  # noqa: E402
from wlp_csp_solver import WLPCSPSolver  # noqa: E402
from wlp_mip_solver import solve_mip  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")


def solution_cost(inst: WLPInstance, assignment) -> float:
    opened = set(assignment)
    return (sum(inst.fixed_costs[w] for w in opened)
            + sum(inst.supply_costs[s][w] for s, w in enumerate(assignment)))


class TestBenchmark(unittest.TestCase):
    def test_csp_finds_known_optimum(self):
        res = WLPCSPSolver(canonical_opl_instance()).solve()
        self.assertEqual(res["status"], "OPTIMAL")
        self.assertAlmostEqual(res["objective"], 383)
        self.assertEqual(sorted(res["open_warehouses"]), ["Bonn", "Bordeaux", "London", "Rome"])

    def test_mip_finds_known_optimum(self):
        res = solve_mip(canonical_opl_instance())
        self.assertEqual(res["status"], "OPTIMAL")
        self.assertAlmostEqual(res["objective"], 383)

    def test_file_loader_matches_builtin_instance(self):
        inst = load_instance_from_file(os.path.join(ROOT, "sample_instance.txt"))
        ref = canonical_opl_instance()
        self.assertEqual(inst.warehouses, ref.warehouses)
        self.assertEqual(inst.capacities, ref.capacities)
        self.assertEqual(inst.supply_costs, [[float(c) for c in row] for row in ref.supply_costs])


class TestRandomInstances(unittest.TestCase):
    def test_csp_matches_mip_and_respects_capacity(self):
        rng = random.Random(1)
        for _ in range(100):
            nw, ns = rng.randint(2, 6), rng.randint(2, 9)
            caps = [rng.randint(1, 4) for _ in range(nw)]
            while sum(caps) < ns:
                caps[rng.randrange(nw)] += 1
            inst = WLPInstance([f"W{k}" for k in range(nw)], caps,
                               [rng.randint(0, 60) for _ in range(nw)],
                               [[rng.randint(1, 100) for _ in range(nw)] for _ in range(ns)], ns)
            csp = WLPCSPSolver(inst).solve()
            mip = solve_mip(inst)
            self.assertEqual(csp["status"], "OPTIMAL")
            self.assertAlmostEqual(csp["objective"], mip["objective"], places=6)
            self.assertAlmostEqual(csp["objective"], solution_cost(inst, csp["assignment"]))
            for w in range(nw):
                self.assertLessEqual(csp["assignment"].count(w), caps[w])

    def test_infeasible_instance_rejected(self):
        inst = WLPInstance(["A"], [1], [10], [[1], [2]], 2)
        with self.assertRaises(ValueError):
            inst.validate()


if __name__ == "__main__":
    unittest.main()
