"""
wlp_problem.py
--------------
Data model for the Warehouse Location Problem (WLP).

Author : Enis Kraja
Project: Warehouse Location Problem Solver — AI Course, University of Prishtina

Holds all instance data: warehouse names, capacities, fixed costs,
store indices, and the supply-cost matrix. Also provides the canonical
OPL benchmark instance and an interactive input builder.
"""

from dataclasses import dataclass
from typing import List


@dataclass
class WLPInstance:
    """
    Stores one complete WLP instance.

    Attributes
    ----------
    warehouses   : list of warehouse names (strings)
    capacities   : max stores each warehouse can serve
    fixed_costs  : fixed maintenance cost to open each warehouse
    supply_costs : matrix [store_index][warehouse_index] = cost
    n_stores     : number of stores to assign
    name         : optional label for display / reporting
    """
    warehouses: List[str]
    capacities: List[int]
    fixed_costs: List[float]
    supply_costs: List[List[float]]   # shape: n_stores x n_warehouses
    n_stores: int
    name: str = "WLP Instance"

    def n_warehouses(self) -> int:
        return len(self.warehouses)

    def validate(self) -> None:
        """Raise ValueError if instance data is inconsistent."""
        nw = len(self.warehouses)
        if len(self.capacities) != nw:
            raise ValueError("capacities length mismatch")
        if len(self.fixed_costs) != nw:
            raise ValueError("fixed_costs length mismatch")
        if len(self.supply_costs) != self.n_stores:
            raise ValueError("supply_costs rows must equal n_stores")
        for i, row in enumerate(self.supply_costs):
            if len(row) != nw:
                raise ValueError(f"supply_costs row {i} has wrong length")
        if sum(self.capacities) < self.n_stores:
            raise ValueError("Total capacity is less than number of stores — infeasible.")

    def summary(self) -> str:
        """Return a compact human-readable description of the instance."""
        lines = [
            f"\n{'='*55}",
            f"  Instance : {self.name}",
            f"  Warehouses ({self.n_warehouses()}): {', '.join(self.warehouses)}",
            f"  Capacities : {self.capacities}",
            f"  Fixed costs: {self.fixed_costs}",
            f"  Stores     : {self.n_stores}",
            f"{'='*55}"
        ]
        return "\n".join(lines)


def canonical_opl_instance() -> WLPInstance:
    """
    Returns the canonical OPL benchmark instance: the warehouse location
    example distributed with IBM ILOG OPL / CPLEX Optimization Studio.

    5 warehouses: Bonn, Bordeaux, London, Paris, Rome
    10 stores, fixed cost = 30 per open warehouse
    Known optimal: value 383, open Bonn/Bordeaux/London/Rome, close Paris.
    (Verified in this project by both the CSP and the MIP solver.)
    """
    warehouses = ["Bonn", "Bordeaux", "London", "Paris", "Rome"]
    capacities = [1, 4, 2, 1, 3]
    fixed_costs = [30, 30, 30, 30, 30]

    # Supply cost matrix [store][warehouse]  (10 stores x 5 warehouses)
    supply_costs = [
        [20, 24, 11, 25, 30],   # store 0
        [28, 27, 82, 83, 74],   # store 1
        [74, 97, 71, 96, 70],   # store 2
        [2,  55, 73, 69, 61],   # store 3
        [46, 96, 59, 83, 4],    # store 4
        [42, 22, 29, 67, 59],   # store 5
        [1,  5,  73, 59, 56],   # store 6
        [10, 73, 13, 43, 96],   # store 7
        [93, 35, 63, 85, 46],   # store 8
        [47, 65, 55, 71, 95],   # store 9
    ]

    return WLPInstance(
        warehouses=warehouses,
        capacities=capacities,
        fixed_costs=fixed_costs,
        supply_costs=supply_costs,
        n_stores=10,
        name="Canonical OPL Benchmark"
    )


def input_custom_instance() -> WLPInstance:
    """
    Interactive console builder for a custom WLP instance.
    Guides the user step-by-step to enter all required data.
    """
    print("\n--- Custom WLP Instance Builder ---")
    name = input("Instance name (press Enter for 'Custom'): ").strip() or "Custom"

    # Warehouses
    nw = int(input("Number of warehouses: "))
    warehouses = []
    capacities = []
    fixed_costs = []
    for i in range(nw):
        w = input(f"  Warehouse {i} name: ").strip() or f"W{i}"
        warehouses.append(w)
        cap = int(input(f"  Capacity of {w}: "))
        capacities.append(cap)
        fc = float(input(f"  Fixed cost to open {w}: "))
        fixed_costs.append(fc)

    # Stores
    ns = int(input("Number of stores: "))

    print(f"\nEnter supply cost matrix ({ns} stores x {nw} warehouses).")
    print(f"Warehouse order: {warehouses}")
    supply_costs = []
    for s in range(ns):
        row_str = input(f"  Store {s} costs (space-separated, {nw} values): ")
        row = list(map(float, row_str.split()))
        if len(row) != nw:
            raise ValueError(f"Expected {nw} costs for store {s}, got {len(row)}")
        supply_costs.append(row)

    instance = WLPInstance(
        warehouses=warehouses,
        capacities=capacities,
        fixed_costs=fixed_costs,
        supply_costs=supply_costs,
        n_stores=ns,
        name=name
    )
    instance.validate()
    return instance


def load_instance_from_file(filepath: str) -> WLPInstance:
    """
    Load a WLP instance from a plain-text file.

    File format (lines starting with # are ignored):
        NAME  My Instance
        WAREHOUSES  Bonn Bordeaux London Paris Rome
        CAPACITIES  1 4 2 1 3
        FIXED_COSTS 30 30 30 30 30
        N_STORES    10
        SUPPLY_COSTS
        20 24 11 25 30
        28 27 82 83 74
        ...  (one row per store)
    """
    warehouses, capacities, fixed_costs = [], [], []
    supply_costs = []
    n_stores = 0
    name = "Loaded Instance"
    reading_costs = False

    with open(filepath) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("SUPPLY_COSTS"):
                reading_costs = True
                continue
            if reading_costs:
                supply_costs.append(list(map(float, line.split())))
                continue
            key, *vals = line.split()
            if key == "NAME":
                name = " ".join(vals)
            elif key == "WAREHOUSES":
                warehouses = vals
            elif key == "CAPACITIES":
                capacities = list(map(int, vals))
            elif key == "FIXED_COSTS":
                fixed_costs = list(map(float, vals))
            elif key == "N_STORES":
                n_stores = int(vals[0])

    inst = WLPInstance(warehouses, capacities, fixed_costs, supply_costs, n_stores, name)
    inst.validate()
    return inst
