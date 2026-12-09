"""Measure real costs of the BST and the B-tree.

Run from the project root:
    python experiments/run_experiments.py

Experiment 1 inserts 1,000 names into a BST, first in sorted order and
then in random order (fixed seed), and compares the height with the nodes
visited by a search for every name.

Experiment 2 builds the same 1,000 file sizes into B-trees of order 3, 16
and 128, runs one inclusive range search on each, and compares the nodes
visited. All "visited" numbers come from counters inside the data
structures, never from an estimate.
"""

from __future__ import annotations

import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from explorer.btree import BTree  # noqa: E402
from explorer.bst import BST  # noqa: E402

FILE_COUNT = 1000
SEED = 42
RANGE_LOW = 2000
RANGE_HIGH = 5000


def file_names() -> list[str]:
    return [f"file{index:04d}.dat" for index in range(FILE_COUNT)]


def measure_bst(names: list[str]) -> tuple[int, float, int, int]:
    """Return height, average visited, max visited and total visited."""
    tree = BST()
    for name in names:
        tree.insert(name, name)
    total = 0
    worst = 0
    for name in names:
        _, visited = tree.search_counted(name)
        total += visited
        worst = max(worst, visited)
    return tree.height(), total / len(names), worst, total


def run_bst_experiment() -> None:
    names = file_names()
    shuffled = names[:]
    random.Random(SEED).shuffle(shuffled)

    print("Experiment 1: BST with 1,000 names (seed 42)")
    print(f"{'insert order':<14}{'height':>8}{'avg visited':>14}{'max visited':>14}{'total visited':>15}")
    for label, order in (("sorted", names), ("random", shuffled)):
        height, average, worst, total = measure_bst(order)
        print(f"{label:<14}{height:>8}{average:>14.2f}{worst:>14}{total:>15}")
    print()


def run_btree_experiment() -> None:
    generator = random.Random(SEED)
    keys = [(generator.randint(0, 9999), node_id) for node_id in range(FILE_COUNT)]

    print(
        f"Experiment 2: B-tree range search {RANGE_LOW}..{RANGE_HIGH} "
        f"on {FILE_COUNT} sizes (seed 42)"
    )
    print(f"{'order':>6}{'height':>8}{'keys stored':>13}{'results':>9}{'nodes visited':>15}{'time (ms)':>12}")
    for order in (3, 16, 128):
        tree = BTree(order=order)
        for key in keys:
            tree.insert(key)
        started = time.perf_counter()
        result = tree.range_search(RANGE_LOW, RANGE_HIGH)
        elapsed_ms = (time.perf_counter() - started) * 1000
        print(
            f"{order:>6}{tree.height():>8}{tree.stored_keys:>13}"
            f"{len(result):>9}{tree.last_visited:>15}{elapsed_ms:>12.3f}"
        )
    print()
    expected = sum(1 for size, _ in keys if RANGE_LOW <= size <= RANGE_HIGH)
    print(f"Independent check: {expected} of {FILE_COUNT} keys fall in the range.")


def main() -> int:
    run_bst_experiment()
    run_btree_experiment()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
