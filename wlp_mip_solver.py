"""
wlp_mip_solver.py
-----------------
Mixed Integer Programming (MIP) solver for the Warehouse Location Problem.

Author : Enis Kraja
Project: Warehouse Location Problem Solver — AI Course, University of Prishtina

This solver uses PuLP (Python LP/MIP modelling library) with the CBC
open-source solver. It implements the standard capacitated facility
location formulation (see e.g. Drezner & Hamacher, "Facility Location:
Applications and Theory", Springer, 2002):

  Variables:
    y[w]    ∈ {0,1}  — 1 if warehouse w is opened, 0 otherwise
    x[s,w]  ∈ {0,1}  — 1 if store s is served by warehouse w

  Objective (minimise):
    Σ_w  fixed[w] * y[w]  +  Σ_s Σ_w  supply[s][w] * x[s][w]

  Constraints:
    (1) Σ_w x[s,w] = 1                   ∀ s   (each store served by exactly one WH)
    (2) Σ_s x[s,w] ≤ capacity[w] * y[w]  ∀ w   (capacity, and only open WHs serve)
    (3) x[s,w] ≤ y[w]                    ∀ s,w (implied by (2) for integer
                                                solutions, but it tightens the
                                                LP relaxation, so CBC solves faster)

Role: independent verification oracle. The CSP solver's results are
checked against this exact solver.

Requires PuLP 2.x (see requirements.txt). PuLP 3+ changed its API.
"""

import time
from typing import Dict

try:
    import pulp
    PULP_AVAILABLE = True
    PULP_SUPPORTED = int(pulp.__version__.split(".")[0]) < 3
except ImportError:
    PULP_AVAILABLE = False
    PULP_SUPPORTED = False

from wlp_problem import WLPInstance


def solve_mip(instance: WLPInstance, time_limit: float = 60.0) -> Dict:
    """
    Solve WLP as a Mixed Integer Program via PuLP + CBC solver.

    Parameters
    ----------
    instance   : the WLP instance to solve
    time_limit : solver wall-clock time limit in seconds

    Returns
    -------
    dict with keys: status, objective, assignment, open_warehouses,
                    allocation, elapsed, solver
    """
    if not PULP_AVAILABLE:
        return {"status": "ERROR",
                "message": "PuLP not installed. Run: pip install -r requirements.txt"}
    if not PULP_SUPPORTED:
        return {"status": "ERROR",
                "message": f"PuLP {pulp.__version__} is not supported (needs 2.x). "
                           "Run: pip install -r requirements.txt"}

    instance.validate()
    nw = instance.n_warehouses()
    ns = instance.n_stores
    W = range(nw)
    S = range(ns)

    start = time.time()

    # Create the problem (minimisation)
    prob = pulp.LpProblem("Warehouse_Location_Problem", pulp.LpMinimize)

    # --- Decision variables ---
    # Names use indices, so warehouse names with spaces or symbols are safe.
    # y[w] = 1 if warehouse w is opened
    y = [pulp.LpVariable(f"y_{w}", cat="Binary") for w in W]

    # x[s,w] = 1 if store s is assigned to warehouse w
    x = [[pulp.LpVariable(f"x_{s}_{w}", cat="Binary") for w in W] for s in S]

    # --- Objective function ---
    fixed_part  = pulp.lpSum(instance.fixed_costs[w] * y[w] for w in W)
    supply_part = pulp.lpSum(instance.supply_costs[s][w] * x[s][w]
                             for s in S for w in W)
    prob += fixed_part + supply_part, "Total_Cost"

    # --- Constraint (1): each store served by exactly one warehouse ---
    for s in S:
        prob += pulp.lpSum(x[s][w] for w in W) == 1, f"SingleAssignment_S{s}"

    # --- Constraint (2): capacity limit on each open warehouse ---
    for w in W:
        prob += (pulp.lpSum(x[s][w] for s in S) <= instance.capacities[w] * y[w],
                 f"Capacity_W{w}")

    # --- Constraint (3): store can only be assigned to an open warehouse ---
    for s in S:
        for w in W:
            prob += x[s][w] <= y[w], f"OpenLink_S{s}_W{w}"

    # Solve (suppress CBC console output)
    solver = pulp.PULP_CBC_CMD(msg=0, timeLimit=time_limit)
    prob.solve(solver)

    elapsed = time.time() - start

    # sol_status: 1 = optimal, 2 = feasible solution found but not proven
    # optimal (time limit), others = no solution
    if prob.sol_status == 1:
        status = "OPTIMAL"
    elif prob.sol_status == 2:
        status = "FEASIBLE"
    else:
        return {
            "status": pulp.LpStatus[prob.status].upper(),
            "elapsed": elapsed,
            "solver": "MIP (PuLP/CBC)"
        }

    # Extract solution
    assignment = [-1] * ns
    open_wh_flags = [pulp.value(y[w]) > 0.5 for w in W]
    for s in S:
        for w in W:
            if pulp.value(x[s][w]) > 0.5:
                assignment[s] = w
                break

    open_names = [instance.warehouses[w] for w in W if open_wh_flags[w]]
    allocation = {name: [] for name in open_names}
    for s, w in enumerate(assignment):
        if w >= 0:
            allocation[instance.warehouses[w]].append(s)

    return {
        "status": status,
        "objective": pulp.value(prob.objective),
        "assignment": assignment,
        "open_warehouses": open_names,
        "allocation": allocation,
        "elapsed": elapsed,
        "solver": "MIP (PuLP/CBC)"
    }
