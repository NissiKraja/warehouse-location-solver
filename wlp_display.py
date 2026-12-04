"""
wlp_display.py
--------------
Formatting and display utilities for WLP solver results.

Author : Enis Kraja
Project: Warehouse Location Problem Solver — AI Course, University of Prishtina

Provides console-friendly output with ASCII tables and a cost breakdown.
"""

from typing import Dict
from wlp_problem import WLPInstance


TABLE_WIDTH = 82


def _bar(char: str = "─", width: int = TABLE_WIDTH) -> str:
    return char * width


def _fmt_obj(result: Dict) -> str:
    obj = result.get("objective")
    return f"{obj:.2f}" if obj is not None else "—"


def print_result(result: Dict, instance: WLPInstance, solver_name: str = "CSP B&B") -> None:
    """
    Print a formatted solution report to the console.
    """
    print()
    print(_bar("═"))
    print(f"  SOLVER : {solver_name}")
    print(f"  STATUS : {result.get('status', 'N/A')}")
    print(_bar("═"))

    if "objective" not in result:
        msg = result.get("message", "No feasible solution found.")
        print(f"  {msg}")
        print(_bar())
        return

    alloc = result.get("allocation", {})
    elapsed = result.get("elapsed", 0.0)
    open_names = result.get("open_warehouses", [])

    # --- Open warehouses summary ---
    print(f"\n  Objective (total cost): {_fmt_obj(result)}")
    if result.get("status") == "FEASIBLE":
        print("  (time limit reached — best solution found, not proven optimal)")
    print(f"\n  Open warehouses: {', '.join(open_names)}")
    closed = [w for w in instance.warehouses if w not in open_names]
    print(f"  Closed warehouses: {', '.join(closed) if closed else '—'}")

    # --- Allocation table ---
    print(f"\n  {'Warehouse':<14} {'Cap':>4}  {'Stores Assigned':<30}  {'Fixed':>7}  {'Supply':>8}  {'Subtotal':>9}")
    print("  " + _bar("─", TABLE_WIDTH - 2))

    total_fixed  = 0.0
    total_supply = 0.0

    for w_name, stores in alloc.items():
        w_idx = instance.warehouses.index(w_name)
        fixed  = instance.fixed_costs[w_idx]
        supply = sum(instance.supply_costs[s][w_idx] for s in stores)
        cap    = instance.capacities[w_idx]
        stores_str = str(stores) if stores else "[]"
        print(f"  {w_name:<14} {cap:>4}  {stores_str:<30}  {fixed:>7.2f}  {supply:>8.2f}  {fixed+supply:>9.2f}")
        total_fixed  += fixed
        total_supply += supply

    print("  " + _bar("─", TABLE_WIDTH - 2))
    print(f"  {'TOTAL':<14} {'':>4}  {'':30}  {total_fixed:>7.2f}  {total_supply:>8.2f}  {total_fixed+total_supply:>9.2f}")

    # --- Per-store assignment ---
    print("\n  Per-store assignment:")
    print(f"  {'Store':>6}  {'Warehouse':<14}  {'Supply cost':>12}")
    print("  " + _bar("─", 36))
    for s, w_idx in enumerate(result.get("assignment", [])):
        if w_idx >= 0:
            w_name = instance.warehouses[w_idx]
            sc     = instance.supply_costs[s][w_idx]
            print(f"  {s:>6}  {w_name:<14}  {sc:>12.2f}")

    # --- Search statistics (CSP only) ---
    if "nodes_explored" in result:
        print("\n  Search statistics:")
        print(f"    Greedy upper bound       : {result['initial_upper_bound']:.2f}")
        print(f"    Nodes explored           : {result['nodes_explored']}")
        print(f"    Branches pruned by bound : {result['bound_prunes']}")
        print(f"    Forward-checking wipeouts: {result['fc_wipeouts']}")
        print(f"    Dead ends (backtracks)   : {result['dead_ends']}")

    print(f"\n  Solve time: {elapsed:.4f}s")
    print(_bar("═"))


def compare_results(csp_result: Dict, mip_result: Dict, instance: WLPInstance) -> None:
    """
    Print a side-by-side comparison of CSP and MIP results.
    """
    print()
    print(_bar("═"))
    print("  SOLVER COMPARISON")
    print(_bar("═"))
    print(f"  {'Metric':<28}  {'CSP B&B':>15}  {'MIP (CBC)':>15}")
    print("  " + _bar("─", 62))

    metrics = [
        ("Status",         csp_result.get("status", "—"), mip_result.get("status", "—")),
        ("Objective",      _fmt_obj(csp_result),         _fmt_obj(mip_result)),
        ("Solve time (s)", f"{csp_result.get('elapsed', 0):.4f}",
                           f"{mip_result.get('elapsed', 0):.4f}"),
        ("Nodes explored", str(csp_result.get("nodes_explored", "—")), "—"),
    ]
    for label, cv, mv in metrics:
        print(f"  {label:<28}  {cv:>15}  {mv:>15}")

    # Check optimality agreement
    c_obj = csp_result.get("objective")
    m_obj = mip_result.get("objective")
    if c_obj is not None and m_obj is not None:
        both_optimal = (csp_result.get("status") == "OPTIMAL"
                        and mip_result.get("status") == "OPTIMAL")
        if abs(c_obj - m_obj) < 1e-4:
            verdict = "✓ MATCH"
        elif not both_optimal:
            verdict = "— differ (at least one solver hit the time limit)"
        else:
            verdict = "✗ MISMATCH"
        print(f"\n  Objective agreement: {verdict}")
    print("  Note: MIP time includes starting the external CBC process, so on")
    print("        tiny instances it mostly measures process start-up.")

    print(_bar("═"))


def print_instance_table(instance: WLPInstance) -> None:
    """Print the instance supply-cost matrix in a readable table."""
    print()
    print(_bar("─"))
    print("  Supply cost matrix (rows=stores, cols=warehouses)")
    header = f"  {'Store':>5}  " + "  ".join(f"{w:>10}" for w in instance.warehouses)
    print(header)
    print("  " + _bar("─", len(header) - 2))
    for s, row in enumerate(instance.supply_costs):
        row_str = "  ".join(f"{c:>10.2f}" for c in row)
        print(f"  {s:>5}  {row_str}")
    print(_bar("─"))
