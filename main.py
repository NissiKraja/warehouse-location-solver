"""
main.py
-------
Entry point for the Warehouse Location Problem (WLP) solver.

Author : Enis Kraja
Project: Warehouse Location Problem Solver — AI Course, University of Prishtina

Run with no arguments for the interactive menu:
    python main.py

Or pass command-line options for a direct, non-interactive run:
    python main.py --benchmark
    python main.py --file sample_instance.txt --csp-only --time-limit 120
    python main.py --help
"""

import argparse
import os
import sys

from wlp_problem import WLPInstance, canonical_opl_instance, input_custom_instance, load_instance_from_file
from wlp_csp_solver import WLPCSPSolver
from wlp_mip_solver import solve_mip
from wlp_display import print_result, compare_results, print_instance_table


BANNER = r"""
 ██╗    ██╗██╗     ██████╗
 ██║    ██║██║     ██╔══██╗
 ██║ █╗ ██║██║     ██████╔╝
 ██║███╗██║██║     ██╔═══╝
 ╚███╔███╔╝███████╗██║
  ╚══╝╚══╝ ╚══════╝╚═╝
  Warehouse Location Problem Solver
  by Enis Kraja — AI Course, University of Prishtina
"""


def _line(char="─", width=55):
    return "  " + char * width


def _prompt(msg: str) -> str:
    """Print a styled prompt and return stripped input."""
    return input(f"\n  ▶  {msg} ").strip()


def _ask_choice(prompt: str, options: list) -> int:
    """
    Display a numbered menu and return the 0-based index of the
    user's selection. Re-prompts on invalid input.
    """
    while True:
        print()
        for i, label in enumerate(options, 1):
            print(f"     [{i}]  {label}")
        raw = _prompt(prompt)
        if raw.isdigit() and 1 <= int(raw) <= len(options):
            return int(raw) - 1
        print(f"  ✗  Please enter a number between 1 and {len(options)}.")


# ── Step 1: choose instance source ──────────────────────────────────────

def menu_instance() -> WLPInstance:
    print(_line("═"))
    print("  STEP 1 — Choose input source")
    print(_line())

    choice = _ask_choice(
        "Select an option [1-3]:",
        [
            "Use canonical OPL benchmark  (5 warehouses, 10 stores — known optimal: 383)",
            "Enter a custom instance interactively",
            "Load instance from a text file",
        ]
    )

    if choice == 0:
        print("\n  Using canonical OPL benchmark instance.")
        return canonical_opl_instance()

    elif choice == 1:
        return input_custom_instance()

    else:
        path = _prompt("File path:").strip('"').strip("'")
        if not os.path.isfile(path):
            print(f"\n  ✗  File not found: {path}")
            sys.exit(1)
        print(f"\n  Loading instance from: {path}")
        return load_instance_from_file(path)


# ── Step 2: choose solver ────────────────────────────────────────────────

def menu_solver() -> tuple:
    """Return (run_csp: bool, run_mip: bool)."""
    print()
    print(_line("═"))
    print("  STEP 2 — Choose solver")
    print(_line())

    choice = _ask_choice(
        "Select an option [1-3]:",
        [
            "CSP Branch-and-Bound  +  MIP verification  (recommended)",
            "CSP Branch-and-Bound only",
            "MIP solver only  (PuLP / CBC)",
        ]
    )

    return (
        (True,  True),
        (True,  False),
        (False, True),
    )[choice]


# ── Step 3: choose time limit ────────────────────────────────────────────

def menu_time_limit() -> float:
    print()
    print(_line("═"))
    print("  STEP 3 — Solver time limit")
    print(_line())

    choice = _ask_choice(
        "Select an option [1-4]:",
        [
            "30 seconds",
            "60 seconds  (default)",
            "120 seconds",
            "Enter a custom value",
        ]
    )

    if choice == 0:
        return 30.0
    elif choice == 1:
        return 60.0
    elif choice == 2:
        return 120.0
    else:
        raw = _prompt("Time limit in seconds:")
        try:
            val = float(raw)
            if val <= 0:
                raise ValueError
            return val
        except ValueError:
            print("  ✗  Invalid value, using default 60s.")
            return 60.0


# ── Step 4: show cost matrix? ────────────────────────────────────────────

def menu_show_matrix() -> bool:
    print()
    print(_line("═"))
    print("  STEP 4 — Display supply cost matrix?")
    print(_line())

    choice = _ask_choice(
        "Select an option [1-2]:",
        [
            "Yes — print the cost matrix before solving",
            "No  — skip the matrix, go straight to results",
        ]
    )
    return choice == 0


# ── Solving ──────────────────────────────────────────────────────────────

def run_solvers(instance: WLPInstance, run_csp: bool, run_mip: bool,
                time_limit: float, show_matrix: bool) -> None:
    """Solve the instance with the selected solver(s) and print the results."""
    print()
    print(instance.summary())

    if show_matrix:
        print_instance_table(instance)

    csp_result = None
    mip_result = None

    # Run CSP Branch-and-Bound
    if run_csp:
        print("\n  Running CSP Branch-and-Bound solver...")
        print("  (first-fail variable ordering + min-cost value ordering)")
        solver = WLPCSPSolver(instance, time_limit=time_limit)
        csp_result = solver.solve()
        print_result(csp_result, instance, solver_name="CSP Branch-and-Bound")

    # Run MIP solver
    if run_mip:
        print("\n  Running MIP solver (PuLP/CBC) for verification...")
        mip_result = solve_mip(instance, time_limit=time_limit)
        print_result(mip_result, instance, solver_name="MIP (PuLP/CBC)")

    # Side-by-side comparison if both ran
    if csp_result and mip_result:
        compare_results(csp_result, mip_result, instance)


# ── Interactive mode ─────────────────────────────────────────────────────

def interactive() -> None:
    print(BANNER)
    print("  Welcome! Answer the questions below to configure your run.")

    while True:
        # Gather all settings upfront
        try:
            instance         = menu_instance()
            run_csp, run_mip = menu_solver()
            time_limit       = menu_time_limit()
            show_matrix      = menu_show_matrix()
        except KeyboardInterrupt:
            print("\n\n  Interrupted. Goodbye.\n")
            sys.exit(0)

        # Confirmation screen
        print()
        print(_line("═"))
        print("  READY TO SOLVE")
        print(_line())
        solvers_str = ("CSP B&B + MIP" if (run_csp and run_mip)
                       else "CSP B&B only" if run_csp
                       else "MIP only")
        print(f"  Instance    : {instance.name}")
        print(f"  Solver(s)   : {solvers_str}")
        print(f"  Time limit  : {time_limit}s")

        try:
            go = _prompt("Press Enter to start solving (or type 'q' to quit):")
            if go.lower() == 'q':
                print("\n  Cancelled. Goodbye.\n")
                sys.exit(0)
        except KeyboardInterrupt:
            print("\n\n  Cancelled. Goodbye.\n")
            sys.exit(0)

        run_solvers(instance, run_csp, run_mip, time_limit, show_matrix)

        # Offer to run again
        print()
        again = _prompt("Run again with different settings? [y/N]:").lower()
        if again != 'y':
            print("\n  Done. Goodbye.\n")
            return
        print("\n" + "─" * 60 + "\n")


# ── Command-line mode ────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Warehouse Location Problem solver (CSP branch-and-bound + MIP verification). "
                    "Run without arguments for the interactive menu.",
        epilog="Author: Enis Kraja",
    )
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--benchmark", action="store_true",
                        help="solve the canonical OPL benchmark (default input)")
    source.add_argument("--custom", action="store_true",
                        help="enter a custom instance interactively")
    source.add_argument("--file", metavar="PATH",
                        help="load an instance from a text file")

    solvers = parser.add_mutually_exclusive_group()
    solvers.add_argument("--csp-only", action="store_true", help="run only the CSP solver")
    solvers.add_argument("--mip-only", action="store_true", help="run only the MIP solver")

    parser.add_argument("--time-limit", type=float, default=60.0, metavar="SECONDS",
                        help="time limit per solver in seconds (default: 60)")
    parser.add_argument("--show-matrix", action="store_true",
                        help="print the supply cost matrix before solving")
    return parser


def main(argv=None) -> None:
    # Avoid crashes on consoles that cannot print the box-drawing characters
    try:
        sys.stdout.reconfigure(errors="replace")
    except AttributeError:
        pass

    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        interactive()
        return

    args = build_parser().parse_args(argv)
    if args.time_limit <= 0:
        sys.exit("error: --time-limit must be positive")

    print(BANNER)
    if args.custom:
        instance = input_custom_instance()
    elif args.file:
        if not os.path.isfile(args.file):
            sys.exit(f"error: file not found: {args.file}")
        instance = load_instance_from_file(args.file)
    else:
        instance = canonical_opl_instance()

    run_solvers(instance,
                run_csp=not args.mip_only,
                run_mip=not args.csp_only,
                time_limit=args.time_limit,
                show_matrix=args.show_matrix)


if __name__ == "__main__":
    main()
