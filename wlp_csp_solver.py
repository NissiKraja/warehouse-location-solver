"""
wlp_csp_solver.py
-----------------
CSP Branch-and-Bound solver for the Warehouse Location Problem.

Author : Enis Kraja
Project: Warehouse Location Problem Solver — AI Course, University of Prishtina

Model
  - One domain variable per store: assign[s] ∈ {warehouses}
  - One derived boolean per warehouse: open[w] ∈ {True, False}
  - Constraints:
      (i)   assign[s] = w → open[w] = True
      (ii)  |{s : assign[s] = w}| ≤ capacity[w]  (global cardinality)
      (iii) each store assigned to exactly one warehouse
  - Objective: minimize Σ fixed[w]*open[w] + Σ supply[s][assign[s]]

Search strategy
  - Variable ordering : first-fail (smallest remaining domain first)
  - Value ordering    : cheapest estimated cost first (greedy heuristic)
  - Propagation       : forward checking on warehouse capacity
  - Pruning           : branch-and-bound against the best known cost, using
                        a lower bound that includes both supply costs and the
                        fixed cost of warehouses that must still be opened

The solver keeps a best-cost upper bound and prunes every branch whose
lower bound already reaches it. If the search finishes inside the time
limit, the returned solution is proven optimal.
"""

import time
from typing import Dict, List, Optional

from wlp_problem import WLPInstance


class CSPState:
    """
    Represents one node in the CSP search tree.

    Attributes
    ----------
    assignment   : assign[s] = warehouse_index, or -1 if unassigned
    open_wh      : open_wh[w] = True if warehouse w is already open
    remaining_cap: remaining_cap[w] = slots left at warehouse w
    domains      : domains[s] = list of feasible warehouse indices for store s
    partial_cost : cost accumulated so far (fixed + supply for assigned stores)
    """

    def __init__(self, instance: WLPInstance):
        nw = instance.n_warehouses()
        ns = instance.n_stores

        # All stores start unassigned
        self.assignment: List[int] = [-1] * ns
        # No warehouse open yet
        self.open_wh: List[bool] = [False] * nw
        # Capacities fully available
        self.remaining_cap: List[int] = list(instance.capacities)
        # Every store can initially go to any warehouse
        self.domains: List[List[int]] = [list(range(nw)) for _ in range(ns)]
        self.partial_cost: float = 0.0

    def clone(self) -> "CSPState":
        """Cheap explicit copy so a child node never mutates its parent."""
        s = CSPState.__new__(CSPState)
        s.assignment = self.assignment[:]
        s.open_wh = self.open_wh[:]
        s.remaining_cap = self.remaining_cap[:]
        s.domains = [d[:] for d in self.domains]
        s.partial_cost = self.partial_cost
        return s


class WLPCSPSolver:
    """
    Branch-and-bound CSP solver for the Warehouse Location Problem.

    Usage
    -----
    solver = WLPCSPSolver(instance)
    result = solver.solve()
    """

    def __init__(self, instance: WLPInstance, time_limit: float = 60.0):
        self.instance = instance
        self.time_limit = time_limit

        # Best solution found so far (upper bound)
        self.best_cost: float = float("inf")
        self.best_assignment: Optional[List[int]] = None
        self.best_open: Optional[List[bool]] = None
        self.initial_upper_bound: float = float("inf")

        # Search statistics
        self.nodes_explored: int = 0      # calls to _branch
        self.bound_prunes: int = 0        # branches cut by the cost bound
        self.fc_wipeouts: int = 0         # branches cut by forward checking
        self.dead_ends: int = 0           # nodes that produced no child (true backtracks)
        self.start_time: float = 0.0
        self.timed_out: bool = False

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------

    def solve(self) -> Dict:
        """
        Run the CSP branch-and-bound search and return a result dict.
        """
        self.instance.validate()
        self.start_time = time.time()

        # Seed the upper bound with a greedy solution so pruning starts early
        self._greedy_initialise()
        self.initial_upper_bound = self.best_cost

        # Start the recursive B&B from the root state
        root = CSPState(self.instance)
        self._branch(root)

        elapsed = time.time() - self.start_time

        if self.best_assignment is None:
            return {"status": "INFEASIBLE", "elapsed": elapsed}

        # Build readable result
        inst = self.instance
        open_wh = [inst.warehouses[w] for w, flag in enumerate(self.best_open) if flag]
        allocation: Dict[str, List[int]] = {w: [] for w in open_wh}
        for s, w in enumerate(self.best_assignment):
            allocation[inst.warehouses[w]].append(s)

        return {
            # OPTIMAL only when the whole tree was searched; otherwise the
            # best solution found before the time limit is returned.
            "status": "OPTIMAL" if not self.timed_out else "FEASIBLE",
            "objective": self.best_cost,
            "assignment": self.best_assignment,
            "open_warehouses": open_wh,
            "allocation": allocation,
            "initial_upper_bound": self.initial_upper_bound,
            "nodes_explored": self.nodes_explored,
            "bound_prunes": self.bound_prunes,
            "fc_wipeouts": self.fc_wipeouts,
            "dead_ends": self.dead_ends,
            "elapsed": elapsed,
        }

    # ------------------------------------------------------------------
    # Greedy initialisation (upper bound seed)
    # ------------------------------------------------------------------

    def _greedy_initialise(self) -> None:
        """
        Build greedy feasible solutions and keep the cheapest as the initial
        upper bound. Stores are processed in decreasing order of cost spread
        (max - min supply cost), so the stores with most to lose go first.

        Two greedy rules are tried:
          1. cheapest supply cost among warehouses with capacity left
          2. cheapest supply cost + fixed cost if the warehouse is still closed
        """
        inst = self.instance
        store_order = sorted(range(inst.n_stores),
                             key=lambda s: max(inst.supply_costs[s]) - min(inst.supply_costs[s]),
                             reverse=True)

        for count_fixed in (False, True):
            result = self._greedy_pass(store_order, count_fixed)
            if result is not None and result[0] < self.best_cost:
                self.best_cost, self.best_assignment, self.best_open = result

    def _greedy_pass(self, store_order: List[int], count_fixed: bool):
        """One greedy construction. Returns (cost, assignment, open) or None."""
        inst = self.instance
        nw = inst.n_warehouses()
        remaining = list(inst.capacities)
        assignment = [-1] * inst.n_stores
        open_wh = [False] * nw
        cost = 0.0

        for s in store_order:
            best_w, best_c = -1, float("inf")
            for w in range(nw):
                if remaining[w] <= 0:
                    continue
                c = inst.supply_costs[s][w]
                if count_fixed and not open_wh[w]:
                    c += inst.fixed_costs[w]
                if c < best_c:
                    best_w, best_c = w, c
            if best_w == -1:
                return None
            assignment[s] = best_w
            remaining[best_w] -= 1
            if not open_wh[best_w]:
                open_wh[best_w] = True
                cost += inst.fixed_costs[best_w]
            cost += inst.supply_costs[s][best_w]

        return cost, assignment, open_wh

    # ------------------------------------------------------------------
    # Core recursive branch-and-bound
    # ------------------------------------------------------------------

    def _branch(self, state: CSPState) -> None:
        """Recursively explore the CSP search tree."""

        # Time-limit check
        if time.time() - self.start_time > self.time_limit:
            self.timed_out = True
            return

        self.nodes_explored += 1

        # Select next unassigned store using first-fail heuristic
        store = self._select_variable(state)

        if store == -1:
            # All stores assigned — complete solution
            total = self._compute_total_cost(state)
            if total < self.best_cost:
                self.best_cost = total
                self.best_assignment = state.assignment[:]
                self.best_open = state.open_wh[:]
            return

        # Order warehouses by estimated cost (value ordering heuristic)
        ordered_wh = self._order_values(state, store)

        children = 0
        for w in ordered_wh:
            if self.timed_out:
                return

            # Pruning: skip store→w if it cannot beat the best known cost
            if self._lower_bound(state, store, w) >= self.best_cost:
                self.bound_prunes += 1
                continue

            # Try assigning store to warehouse w
            child = self._assign(state, store, w)
            if child is None:
                # Forward checking emptied another store's domain
                self.fc_wipeouts += 1
                continue

            children += 1
            self._branch(child)

        if children == 0:
            # Every value for this store was rejected: the search backtracks
            self.dead_ends += 1

    # ------------------------------------------------------------------
    # Variable selection: first-fail (smallest domain)
    # ------------------------------------------------------------------

    def _select_variable(self, state: CSPState) -> int:
        """
        Return the index of the unassigned store with the smallest domain.
        Returns -1 when all stores are assigned.
        """
        best_s, best_size = -1, float("inf")
        for s, asgn in enumerate(state.assignment):
            if asgn == -1:
                size = len(state.domains[s])
                if size < best_size:
                    best_s, best_size = s, size
        return best_s

    # ------------------------------------------------------------------
    # Value ordering: cheapest estimated cost first
    # ------------------------------------------------------------------

    def _order_values(self, state: CSPState, store: int) -> List[int]:
        """
        Return the feasible warehouses for 'store', sorted by estimated cost
        (ascending): supply cost plus 10% of the fixed cost if the warehouse
        is still closed. The 10% weight is a tuning choice that nudges the
        search toward reusing open warehouses. Value ordering only affects
        the order of exploration, never correctness, so it does not need to
        be a lower bound.
        """
        inst = self.instance

        def value_priority(w: int) -> float:
            supply = inst.supply_costs[store][w]
            extra_fixed = inst.fixed_costs[w] if not state.open_wh[w] else 0.0
            return supply + extra_fixed * 0.1

        return sorted(state.domains[store], key=value_priority)

    # ------------------------------------------------------------------
    # Forward checking + assignment
    # ------------------------------------------------------------------

    def _assign(self, state: CSPState, store: int, warehouse: int) -> Optional[CSPState]:
        """
        Clone the state, assign store→warehouse, and run forward checking.
        Returns None if the assignment empties another store's domain.
        """
        child = state.clone()
        inst = self.instance

        # Consume one slot at warehouse
        child.remaining_cap[warehouse] -= 1
        child.assignment[store] = warehouse

        # Update cost
        child.partial_cost += inst.supply_costs[store][warehouse]
        if not child.open_wh[warehouse]:
            child.open_wh[warehouse] = True
            child.partial_cost += inst.fixed_costs[warehouse]

        # Forward checking: once a warehouse is full, remove it from the
        # domains of all unassigned stores
        if child.remaining_cap[warehouse] == 0:
            for other_s, asgn in enumerate(child.assignment):
                if asgn == -1 and warehouse in child.domains[other_s]:
                    child.domains[other_s].remove(warehouse)
                    if not child.domains[other_s]:
                        return None  # domain wipeout

        return child

    # ------------------------------------------------------------------
    # Cost lower bound for pruning
    # ------------------------------------------------------------------

    def _lower_bound(self, state: CSPState, next_store: int, next_w: int) -> float:
        """
        Lower bound on the cost of any complete solution that extends the
        current state with next_store→next_w. It never overestimates, so
        pruning with it cannot discard an optimal solution.

        Bound = partial cost so far
              + supply cost of next_store at next_w (+ fixed cost if closed)
              + for every other unassigned store: its cheapest supply cost
                among warehouses that still have capacity
              + the minimum fixed cost needed to open enough capacity for the
                stores that the open warehouses cannot hold (fractional
                cover: closed warehouses taken by fixed-cost-per-slot)
        """
        inst = self.instance
        nw = inst.n_warehouses()
        bound = state.partial_cost

        # Cost of this assignment
        bound += inst.supply_costs[next_store][next_w]
        opened = state.open_wh[:]
        cap = state.remaining_cap[:]
        if not opened[next_w]:
            bound += inst.fixed_costs[next_w]
            opened[next_w] = True
        cap[next_w] -= 1

        # Supply part: each remaining store at its cheapest usable warehouse
        remaining_stores = 0
        for s, asgn in enumerate(state.assignment):
            if asgn == -1 and s != next_store:
                remaining_stores += 1
                feasible_costs = [inst.supply_costs[s][w] for w in state.domains[s]
                                  if cap[w] > 0]
                if not feasible_costs:
                    return float("inf")   # infeasible branch
                bound += min(feasible_costs)

        # Fixed-cost part: capacity still missing after using open warehouses
        open_slots = sum(cap[w] for w in range(nw) if opened[w])
        deficit = remaining_stores - open_slots
        if deficit > 0:
            closed = [w for w in range(nw) if not opened[w] and cap[w] > 0]
            closed.sort(key=lambda w: inst.fixed_costs[w] / cap[w])
            for w in closed:
                take = min(deficit, cap[w])
                bound += inst.fixed_costs[w] * take / cap[w]
                deficit -= take
                if deficit == 0:
                    break
            if deficit > 0:
                return float("inf")   # not enough capacity left anywhere

        return bound

    # ------------------------------------------------------------------
    # Compute total cost of a complete assignment
    # ------------------------------------------------------------------

    def _compute_total_cost(self, state: CSPState) -> float:
        inst = self.instance
        total = sum(inst.fixed_costs[w] for w, flag in enumerate(state.open_wh) if flag)
        total += sum(inst.supply_costs[s][w] for s, w in enumerate(state.assignment))
        return total
