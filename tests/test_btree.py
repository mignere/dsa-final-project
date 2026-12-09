"""Tests for the order-configurable B-tree with lazy deletion."""

import random
import unittest

from explorer.btree import BTree


def check_invariants(test: unittest.TestCase, tree: BTree) -> None:
    """Walk the tree and assert B-tree ordering and balance rules."""
    leaf_depths: list[int] = []

    def walk(node, depth: int) -> None:
        keys = node.keys
        test.assertEqual(len(keys), len(node.deleted))
        test.assertLessEqual(len(keys), tree.max_keys)
        test.assertEqual(keys, sorted(keys), "keys must be ascending")
        test.assertEqual(len(node.children), 0 if node.leaf else len(keys) + 1)
        if node is not tree.root:
            test.assertGreaterEqual(len(keys), tree.min_keys)
        if node.leaf:
            leaf_depths.append(depth)
        else:
            for child in node.children:
                walk(child, depth + 1)

    walk(tree.root, 0)
    test.assertEqual(len(set(leaf_depths)), 1, "all leaves must be on one level")


class BTreeOrderThreeTests(unittest.TestCase):
    def test_root_split_ten_twenty_thirty(self):
        tree = BTree(order=3)
        tree.insert((10, 0))
        tree.insert((20, 1))
        tree.insert((30, 2))
        self.assertEqual(tree.root.keys, [(20, 1)])
        self.assertEqual(len(tree.root.children), 2)
        self.assertEqual(tree.root.children[0].keys, [(10, 0)])
        self.assertEqual(tree.root.children[1].keys, [(30, 2)])
        self.assertEqual(len(tree), 3)
        check_invariants(self, tree)

    def test_duplicate_key_never_created(self):
        tree = BTree(order=3)
        for node_id in range(10):
            tree.insert((7, node_id))
        keys = tree.range_search(7, 7)
        self.assertEqual(len(keys), 10)
        self.assertEqual(keys, [(7, index) for index in range(10)])
        check_invariants(self, tree)

    def test_chain_of_splits_keeps_invariants(self):
        tree = BTree(order=3)
        for value in range(1, 31):
            tree.insert((value, value))
            check_invariants(self, tree)
        self.assertEqual(len(tree), 30)
        self.assertEqual(tree.range_search(1, 30), [(v, v) for v in range(1, 31)])

    def test_order_below_three_is_rejected(self):
        with self.assertRaises(ValueError):
            BTree(order=2)
        with self.assertRaises(ValueError):
            BTree(order=0)


class BTreeRangeTests(unittest.TestCase):
    def insert_sample(self, tree: BTree, count: int = 400) -> list[tuple[int, int]]:
        generator = random.Random(2026)
        keys = [(generator.randrange(0, 60), node_id) for node_id in range(count)]
        for key in keys:
            tree.insert(key)
        return keys

    def test_range_search_matches_sorted_filter_in_all_orders(self):
        for order in (3, 16, 128):
            with self.subTest(order=order):
                tree = BTree(order=order)
                keys = self.insert_sample(tree)
                for low, high in [(0, 0), (0, 59), (10, 20), (25, 25), (58, 59), (40, 45)]:
                    expected = sorted(k for k in keys if low <= k[0] <= high)
                    self.assertEqual(tree.range_search(low, high), expected)
                check_invariants(self, tree)

    def test_visited_counter_reports_real_work(self):
        tree = BTree(order=16)
        self.insert_sample(tree, count=300)
        result = tree.range_search(10, 20)
        self.assertTrue(result)
        self.assertGreater(tree.last_visited, 0)
        narrow = BTree(order=16)
        self.insert_sample(narrow, count=300)
        narrow.range_search(999_999, 999_999)
        # A query outside the key range still visits the path to a leaf.
        self.assertGreater(narrow.last_visited, 0)

    def test_empty_tree_range_search(self):
        tree = BTree(order=3)
        self.assertEqual(tree.range_search(0, 100), [])
        self.assertEqual(len(tree), 0)
        self.assertEqual(tree.height(), 1)

    def test_min_greater_than_max_raises(self):
        tree = BTree(order=3)
        tree.insert((5, 1))
        with self.assertRaises(ValueError):
            tree.range_search(10, 1)

    def test_same_size_is_tie_broken_by_node_id(self):
        tree = BTree(order=3)
        for node_id in (5, 2, 9, 1):
            tree.insert((42, node_id))
        self.assertEqual(tree.range_search(42, 42), [(42, 1), (42, 2), (42, 5), (42, 9)])

    def test_lazy_delete_is_skipped_by_range_search(self):
        tree = BTree(order=3)
        for node_id in range(20):
            tree.insert((node_id, node_id))
        self.assertTrue(tree.delete((5, 5)))
        self.assertTrue(tree.delete((6, 6)))
        self.assertFalse(tree.delete((5, 5)))
        self.assertFalse(tree.delete((999, 999)))
        self.assertEqual(len(tree), 18)
        self.assertEqual(tree.deleted_count, 2)
        self.assertEqual(
            tree.range_search(0, 20),
            [(v, v) for v in range(20) if v not in (5, 6)],
        )
        check_invariants(self, tree)

    def test_height_of_large_orders_is_small(self):
        heights = {}
        for order in (3, 16, 128):
            tree = BTree(order=order)
            for node_id in range(1000):
                tree.insert((node_id, node_id))
            heights[order] = tree.height()
            self.assertEqual(len(tree), 1000)
            check_invariants(self, tree)
        self.assertLess(heights[128], heights[16])
        self.assertLess(heights[16], heights[3])


if __name__ == "__main__":
    unittest.main()
