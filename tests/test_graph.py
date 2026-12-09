"""Tests for the directed graph (containment and symlink edges)."""

import unittest

from explorer.graph import DiGraph


class DiGraphTests(unittest.TestCase):
    def test_add_and_check_edges(self):
        graph = DiGraph()
        self.assertTrue(graph.add_edge(0, 1))
        self.assertFalse(graph.add_edge(0, 1))
        self.assertTrue(graph.has_edge(0, 1))
        self.assertFalse(graph.has_edge(1, 0))
        self.assertEqual(graph.neighbours(0), [1])
        self.assertEqual(graph.edge_count, 1)

    def test_missing_node_has_no_neighbours(self):
        graph = DiGraph()
        self.assertEqual(graph.neighbours(99), [])
        self.assertFalse(graph.has_edge(99, 0))

    def test_remove_edge(self):
        graph = DiGraph()
        graph.add_edge(0, 1)
        self.assertTrue(graph.remove_edge(0, 1))
        self.assertFalse(graph.remove_edge(0, 1))
        self.assertFalse(graph.has_edge(0, 1))

    def test_remove_node_drops_incoming_and_outgoing_edges(self):
        graph = DiGraph()
        graph.add_edge(0, 1)
        graph.add_edge(1, 2)
        graph.add_edge(2, 1)
        graph.remove_node(1)
        self.assertFalse(graph.has_edge(0, 1))
        self.assertFalse(graph.has_edge(1, 2))
        self.assertFalse(graph.has_edge(2, 1))
        self.assertEqual(graph.edge_count, 0)

    def test_dag_has_no_cycle(self):
        graph = DiGraph()
        graph.add_edge(0, 1)
        graph.add_edge(0, 2)
        graph.add_edge(1, 3)
        graph.add_edge(2, 3)
        self.assertFalse(graph.has_cycle())

    def test_detects_three_node_cycle(self):
        graph = DiGraph()
        graph.add_edge(0, 1)
        graph.add_edge(1, 2)
        graph.add_edge(2, 0)
        cycle = graph.find_cycle()
        self.assertIsNotNone(cycle)
        self.assertEqual(cycle[0], cycle[-1])
        self.assertEqual(sorted(cycle[:-1]), [0, 1, 2])

    def test_detects_self_loop(self):
        graph = DiGraph()
        graph.add_edge(3, 3)
        self.assertEqual(graph.find_cycle(), [3, 3])

    def test_deep_chain_does_not_hit_recursion_limit(self):
        graph = DiGraph()
        for node in range(2000):
            graph.add_edge(node, node + 1)
        self.assertFalse(graph.has_cycle())
        self.assertEqual(graph.edge_count, 2000)


if __name__ == "__main__":
    unittest.main()
