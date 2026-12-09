"""Tests for the hand-written separate-chaining hash table."""

import unittest

from explorer.hash_table import (
    INITIAL_CAPACITY,
    LOAD_FACTOR_LIMIT,
    HashTable,
    hash_string,
)


def keys_in_same_bucket(count: int, capacity: int = 8) -> list[str]:
    """Return ``count`` distinct keys that map to one bucket."""
    mask = capacity - 1
    groups: dict[int, list[str]] = {}
    for index in range(500):
        key = f"same-bucket-{index}"
        bucket = hash_string(key) & mask
        groups.setdefault(bucket, []).append(key)
        if len(groups[bucket]) == count:
            return groups[bucket]
    raise AssertionError("could not find colliding keys")


class HashTableTests(unittest.TestCase):
    def test_insert_and_lookup(self):
        table = HashTable()
        self.assertTrue(table.insert("/a", 1))
        self.assertEqual(table.lookup("/a"), 1)
        self.assertEqual(len(table), 1)

    def test_insert_existing_key_updates_value(self):
        table = HashTable()
        table.insert("/a", 1)
        self.assertFalse(table.insert("/a", 2))
        self.assertEqual(table.lookup("/a"), 2)
        self.assertEqual(len(table), 1)

    def test_lookup_missing_returns_none(self):
        table = HashTable()
        self.assertIsNone(table.lookup("/missing"))
        self.assertNotIn("/missing", table)

    def test_delete_present_and_missing(self):
        table = HashTable()
        table.insert("/a", 1)
        table.insert("/b", 2)
        self.assertTrue(table.delete("/a"))
        self.assertIsNone(table.lookup("/a"))
        self.assertFalse(table.delete("/a"))
        self.assertEqual(len(table), 1)

    def test_collisions_are_chained(self):
        table = HashTable()
        colliding = keys_in_same_bucket(4)
        for position, key in enumerate(colliding):
            table.insert(key, position)
        for position, key in enumerate(colliding):
            self.assertEqual(table.lookup(key), position)
        self.assertTrue(table.delete(colliding[1]))
        self.assertIsNone(table.lookup(colliding[1]))
        self.assertEqual(table.lookup(colliding[2]), 2)

    def test_resize_when_load_factor_exceeds_limit(self):
        table = HashTable()
        for index in range(100):
            table.insert(f"/file-{index}", index)
        self.assertGreater(table.resize_count, 0)
        self.assertGreater(table.capacity, INITIAL_CAPACITY)
        self.assertLessEqual(table.load_factor, LOAD_FACTOR_LIMIT)
        self.assertEqual(len(table), 100)
        for index in range(100):
            self.assertEqual(table.lookup(f"/file-{index}"), index)

    def test_load_factor_limit_is_respected_after_each_insert(self):
        table = HashTable()
        for index in range(64):
            table.insert(f"/k{index}", index)
            self.assertLessEqual(table.load_factor, LOAD_FACTOR_LIMIT)

    def test_hash_is_deterministic(self):
        self.assertEqual(hash_string("/home/user"), hash_string("/home/user"))
        self.assertNotEqual(hash_string("/a"), hash_string("/b"))
        self.assertGreater(hash_string("/a"), 0)

    def test_last_probes_counts_chain_work(self):
        table = HashTable()
        colliding = keys_in_same_bucket(3)
        for key in colliding:
            table.insert(key, key)
        table.lookup(colliding[2])
        self.assertEqual(table.last_probes, 3)


if __name__ == "__main__":
    unittest.main()
