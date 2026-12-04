# Warehouse Location Problem Solver

**Constraint-programming branch-and-bound with exact MIP verification**

**Author: Enis Kraja** · BSc Computer Science, University of Prishtina · Artificial Intelligence course project

![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![PuLP](https://img.shields.io/badge/PuLP-2.x-orange)
![Tests](https://img.shields.io/badge/tests-unittest-brightgreen)
![License](https://img.shields.io/badge/license-MIT-green)

---

## Overview

This project, written by **Enis Kraja**, solves the **Capacitated Warehouse Location Problem (WLP)**:
choose which warehouses to open and which warehouse serves each store, so that the total of
fixed opening costs and supply costs is as low as possible while no warehouse serves more stores
than its capacity allows.

Two independent solvers are implemented:

| Solver | Role | Technique |
|---|---|---|
| **CSP Branch-and-Bound** (`wlp_csp_solver.py`) | Primary, the AI method | Depth-first search with first-fail variable ordering, min-cost value ordering, forward checking and cost-based pruning |
| **MIP** (`wlp_mip_solver.py`) | Verification oracle | 0/1 integer program solved exactly by the open-source CBC solver through PuLP |

Every result from the CSP solver can be checked against the MIP solver, and the test suite does
this automatically on 100 random instances.

📄 **Full project report:** [PDF](docs/WLP_Documentation.pdf) · [Word](docs/WLP_Documentation.docx)

## Results

### Canonical benchmark

The benchmark is the warehouse location example distributed with IBM ILOG OPL: 5 warehouses
(Bonn, Bordeaux, London, Paris, Rome), 10 stores, fixed cost 30 per open warehouse. Both solvers
find the known optimum of **383**.

| Warehouse | Capacity | Stores | Fixed | Supply | Subtotal |
|---|---:|---|---:|---:|---:|
| Bonn | 1 | 3 | 30 | 2 | 32 |
| Bordeaux | 4 | 1, 5, 6, 8 | 30 | 89 | 119 |
| London | 2 | 7, 9 | 30 | 68 | 98 |
| Rome | 3 | 0, 2, 4 | 30 | 104 | 134 |
| **Total** | | | **120** | **263** | **383** |

Paris stays closed.

| CSP search statistic | Value |
|---|---:|
| Greedy upper bound (starting point) | 440 |
| Nodes explored | 63 |
| Branches pruned by the cost bound | 162 |
| Dead ends (backtracks) | 12 |
| Solve time | ≈ 1–2 ms |

On this instance the CSP solver takes about 1–2 ms and the MIP solver about 15 ms. That MIP time
is mostly the cost of starting the external CBC process, so the gap says little about the
algorithms themselves.

### Scaling: where the search reaches its limits

`benchmark.py` compares both solvers on random instances of growing size (20 s limit per solver,
seed 7):

| Warehouses × Stores | CSP status | CSP cost | CSP nodes | CSP time | MIP cost | MIP time |
|---|---|---:|---:|---:|---:|---:|
| 6 × 15 | Optimal | 422 | 1,961 | 0.05 s | 422 | 0.01 s |
| 8 × 20 | Optimal | 506 | 57,455 | ≈ 4 s | 506 | 0.02 s |
| 10 × 30 | Time limit | 708 | 290,557 | 20 s | **676** | 0.03 s |

The CSP search grows exponentially with instance size. At 10 × 30 it runs out of time with a
solution about 5% above the optimum, while CBC proves optimality in milliseconds. CBC works from
LP relaxations and cutting planes, which give far tighter bounds than the combinatorial bound used
here. Closing that gap is the main direction for future work (see below).

## How the CSP solver works

**Model.** One variable `assign[s]` per store with domain = all warehouses; `open[w]` is derived
from the assignment. Constraints: each store gets exactly one warehouse, and at most `capacity[w]`
stores per warehouse.

**Search.**

1. **Greedy seed.** Two greedy constructions (pure supply cost, and supply cost plus the fixed
   cost of opening a closed warehouse) produce an initial upper bound. The cheaper one is kept.
2. **First-fail variable ordering.** Branch on the unassigned store with the fewest remaining
   warehouses.
3. **Min-cost value ordering.** Try warehouses in order of supply cost plus 10% of the fixed cost
   if still closed. This only changes the order of the search, never its correctness.
4. **Forward checking.** When a warehouse becomes full, it is removed from every unassigned
   store's domain. An empty domain ends the branch immediately.
5. **Branch-and-bound.** A branch is cut when its lower bound reaches the best known cost.

**Lower bound.** For a partial assignment extended by `store → w`, the bound is

```
  cost already committed
+ supply cost of store at w (+ fixed cost of w if it is still closed)
+ Σ over remaining stores: cheapest supply cost among warehouses with capacity left
+ minimum fixed cost to open the capacity still missing
  (fractional cover: closed warehouses taken in order of fixed cost per slot)
```

Each part underestimates its share of the true remaining cost, so the bound never cuts off an
optimal solution. If the search finishes inside the time limit, the result is **proven optimal**.

## MIP formulation

```
minimise    Σ_w fixed[w]·y[w] + Σ_s Σ_w supply[s][w]·x[s,w]
subject to  Σ_w x[s,w] = 1                  for every store s
            Σ_s x[s,w] ≤ capacity[w]·y[w]   for every warehouse w
            x[s,w] ≤ y[w]                   for every s, w   (tightens the LP relaxation)
            x, y ∈ {0, 1}
```

## Getting started

**Requirements:** Python 3.9+ and pip.

```bash
git clone https://github.com/NissiKraja/warehouse-location-solver.git
cd warehouse-location-solver
pip install -r requirements.txt
```

> PuLP is pinned to 2.x. PuLP 3 and later changed the modelling API, and the MIP solver reports
> a clear error if a newer version is installed.

## Usage

Run without arguments for the interactive, menu-driven mode:

```bash
python main.py
```

Or pass options for a direct run:

| Command | What it does |
|---|---|
| `python main.py --benchmark` | Solve the canonical OPL benchmark with both solvers |
| `python main.py --file sample_instance.txt` | Load an instance from a text file |
| `python main.py --custom` | Type in a custom instance at the prompt |
| `python main.py --csp-only` | Run only the CSP solver |
| `python main.py --mip-only` | Run only the MIP solver |
| `python main.py --time-limit 120` | Set the time limit per solver, in seconds (default 60) |
| `python main.py --show-matrix` | Print the supply-cost matrix before solving |
| `python main.py --help` | Show all options |

Options combine, for example `python main.py --file my_instance.txt --csp-only --time-limit 30`.

### Instance file format

```
# Lines starting with # are ignored
NAME         My Instance
WAREHOUSES   W1 W2 W3
CAPACITIES   2 3 4
FIXED_COSTS  50 40 60
N_STORES     5
SUPPLY_COSTS
10 20 30
15 25 35
12 22 32
8  18 28
11 21 31
```

`SUPPLY_COSTS` must come last, with one row per store and one column per warehouse in the order
given by `WAREHOUSES`.

## Testing

```bash
python -m unittest discover -s tests -v
```

The tests check that both solvers reach the known optimum of 383, that the file loader reproduces
the built-in instance, and that the CSP solver matches the MIP optimum and respects all capacities
on 100 random instances.

## Project structure

```
├── main.py              # Command-line and interactive entry point
├── wlp_problem.py       # Instance data model, validation, loaders
├── wlp_csp_solver.py    # CSP branch-and-bound solver (primary)
├── wlp_mip_solver.py    # MIP solver via PuLP/CBC (verification)
├── wlp_display.py       # Console reports and solver comparison
├── benchmark.py         # Reproducible scaling benchmark
├── sample_instance.txt  # The OPL benchmark as an instance file
├── tests/
│   └── test_solvers.py  # Unit tests
├── docs/
│   ├── WLP_Documentation.pdf    # Full project report (viewable on GitHub)
│   └── WLP_Documentation.docx   # Same report, Word format
├── requirements.txt
└── LICENSE
```

## Documentation

The full project report by Enis Kraja covers the problem definition, the CSP model, every part of
the search algorithm, the MIP formulation, the benchmark and scaling results, and conclusions:

- [WLP_Documentation.pdf](docs/WLP_Documentation.pdf) (opens directly on GitHub)
- [WLP_Documentation.docx](docs/WLP_Documentation.docx) (Word)

## Future work

- **Stronger lower bounds** from the LP relaxation or Lagrangian relaxation of the capacity
  constraints, the standard way to make branch-and-bound competitive on larger instances.
- **Branching on warehouses first** (open or closed), then assigning stores, which lets the search
  reason about fixed costs much earlier.
- **Local search** (for example swap and move neighbourhoods) for a tighter starting upper bound.
- Extensions to stochastic demand and multi-echelon networks.

## References

- Z. Drezner and H. W. Hamacher (eds.), *Facility Location: Applications and Theory*, Springer, 2002.
- S. Russell and P. Norvig, *Artificial Intelligence: A Modern Approach*, 4th ed., Pearson, 2020
  (Chapter 6: Constraint Satisfaction Problems).
- IBM ILOG OPL / CPLEX Optimization Studio, warehouse location example.
- [PuLP documentation](https://coin-or.github.io/pulp/) and the [CBC solver](https://github.com/coin-or/Cbc).

## Author

**Enis Kraja**
BSc Computer Science, University of Prishtina
GitHub: [@NissiKraja](https://github.com/NissiKraja)

Designed, implemented and documented by Enis Kraja as an individual project for the Artificial
Intelligence course at the University of Prishtina.

## License

Released under the [MIT License](LICENSE). © 2026 Enis Kraja.
