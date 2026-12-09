"""Tests for the per-folder binary search tree."""

import random
import unittest

from explorer.bst import BST


class BSTTests(unittest.TestCase):
    def test_empty_tree(self):
        tree = BST()
        self.assertEqual(len(tree), 0)
        self.assertEqual(tree.height(), 0)
        self.assertIsNone(tree.search("a"))
        self.assertEqual(tree.in_order(), [])

    def test_insert_and_search(self):
        tree = BST()
        self.assertTrue(tree.insert("b", 2))
        tree.insert("a", 1)
        tree.insert("c", 3)
        self.assertEqual(tree.search("a"), 1)
        self.assertEqual(tree.search("b"), 2)
        self.assertEqual(tree.search("c"), 3)
        self.assertIsNone(tree.search("d"))
        self.assertEqual(len(tree), 3)

    def test_duplicate_insert_is_rejected(self):
        tree = BST()
        tree.insert("a", 1)
        self.assertFalse(tree.insert("a", 2))
        self.assertEqual(tree.search("a"), 1)
        self.assertEqual(len(tree), 1)

    def test_in_order_is_sorted(self):
        tree = BST()
        names = ["m", "c", "x", "a", "e", "z", "b"]
        for name in names:
            tree.insert(name, name.upper())
        self.assertEqual(tree.in_order(), [n.upper() for n in sorted(names)])
        self.assertEqual([k for k, _ in tree.items()], sorted(names))

    def test_delete_leaf(self):
        tree = BST()
        for name in ["b", "a", "c"]:
            tree.insert(name, name)
        self.assertTrue(tree.delete("a"))
        self.assertEqual(tree.in_order(), ["b", "c"])
        self.assertFalse(tree.delete("a"))

    def test_delete_node_with_one_child(self):
        tree = BST()
        for name in ["b", "a", "c", "d"]:
            tree.insert(name, name)
        self.assertTrue(tree.delete("c"))
        self.assertEqual(tree.in_order(), ["a", "b", "d"])

    def test_delete_node_with_two_children(self):
        tree = BST()
        for name in ["d", "b", "f", "a", "c", "e", "g"]:
            tree.insert(name, name)
        self.assertTrue(tree.delete("d"))
        self.assertEqual(tree.in_order(), ["a", "b", "c", "e", "f", "g"])
        self.assertEqual(tree.search("d"), None)

    def test_delete_root_only_node(self):
        tree = BST()
        tree.insert("only", 1)
        self.assertTrue(tree.delete("only"))
        self.assertEqual(len(tree), 0)
        self.assertEqual(tree.height(), 0)

    def test_sorted_input_gives_linear_height(self):
        tree = BST()
        for index in range(100):
            tree.insert(f"name{index:04d}", index)
        self.assertEqual(tree.height(), 100)

    def test_random_input_is_shorter_than_sorted(self):
        random.seed(7)
        names = [f"name{index:04d}" for index in range(1000)]
        random.shuffle(names)
        tree = BST()
        for name in names:
            tree.insert(name, name)
        self.assertEqual(len(tree), 1000)
        self.assertLess(tree.height(), 60)

    def test_search_counted_reports_visited_nodes(self):
        tree = BST()
        for name in ["m", "d", "s"]:
            tree.insert(name, name)
        value, visited = tree.search_counted("s")
        self.assertEqual(value, "s")
        self.assertEqual(visited, 2)
        _, visited = tree.search_counted("a")
        self.assertEqual(visited, 2)


if __name__ == "__main__":
    unittest.main()
