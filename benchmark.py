"""
benchmark.py
------------
Reproducible scaling benchmark: CSP branch-and-bound vs. MIP (PuLP/CBC)
on random capacitated WLP instances of increasing size.

Author : Enis Kraja
Project: Warehouse Location Problem Solver — AI Course, University of Prishtina

Run with:
    python benchmark.py                 # default sizes, 20 s limit per solver
    python benchmark.py --time-limit 60

Exact timings depend on the machine; node counts and objectives do not.
"""

import argparse
import random

from wlp_problem import WLPInstance
from wlp_csp_solver import WLPCSPSolver
from wlp_mip_solver import solve_mip

SIZES = [(6, 15), (8, 20), (10, 30)]   # (warehouses, stores)


def random_instance(nw: int, ns: int, rng: random.Random) -> WLPInstance:
    """Random instance: capacities 2-6, fixed costs 20-80, supply costs 1-100."""
    caps = [rng.randint(2, 6) for _ in range(nw)]
    while sum(caps) < ns:
        caps[rng.randrange(nw)] += 1
    fixed = [rng.randint(20, 80) for _ in range(nw)]
    supply = [[rng.randint(1, 100) for _ in range(nw)] for _ in range(ns)]
    return WLPInstance([f"W{k}" for k in range(nw)], caps, fixed, supply, ns,
                       name=f"Random {nw}x{ns}")


def main() -> None:
    parser = argparse.ArgumentParser(description="CSP vs MIP scaling benchmark")
    parser.add_argument("--time-limit", type=float, default=20.0)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()

    rng = random.Random(args.seed)
    print("| Warehouses x Stores | CSP status | CSP cost | CSP nodes | CSP time (s) "
          "| MIP cost | MIP time (s) |")
    print("|---|---|---|---|---|---|---|")
    for nw, ns in SIZES:
        inst = random_instance(nw, ns, rng)
        csp = WLPCSPSolver(inst, time_limit=args.time_limit).solve()
        mip = solve_mip(inst, time_limit=args.time_limit)
        print(f"| {nw} x {ns} | {csp['status']} | {csp['objective']:.0f} | "
              f"{csp['nodes_explored']:,} | {csp['elapsed']:.2f} | "
              f"{mip.get('objective', float('nan')):.0f} | {mip['elapsed']:.3f} |")


if __name__ == "__main__":
    main()
