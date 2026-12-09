"""Full path -> Node hash table with separate chaining.

The table uses its own FNV-1a hash function, power-of-two bucket counts and
a resize when the load factor goes above ``LOAD_FACTOR_LIMIT`` (0.75).

Complexity, with n entries and m buckets:
    insert   average O(1), worst O(n) for a single chain, amortized O(1)
             because a resize runs after size/m > 0.75
    lookup   average O(1), worst O(n)
    delete   average O(1), worst O(n)
    resize   O(n)
    space    O(n + m)

``last_probes`` reports how many stored entries the last lookup, insert or
delete had to examine, so callers can measure real work.
"""

from __future__ import annotations

from typing import Any, Iterator

INITIAL_CAPACITY = 8
LOAD_FACTOR_LIMIT = 0.75
_FNV_OFFSET_BASIS = 0xCBF29CE484222325
_FNV_PRIME = 0x100000001B3
_MASK_64 = 0xFFFFFFFFFFFFFFFF


def hash_string(text: str) -> int:
    """Return a 64-bit FNV-1a hash of ``text`` (O(len(text)))."""
    value = _FNV_OFFSET_BASIS
    for byte in text.encode("utf-8"):
        value ^= byte
        value = (value * _FNV_PRIME) & _MASK_64
    return value


class HashTable:
    """Separate-chaining hash table. Keys must be hashable and comparable."""

    def __init__(self, initial_capacity: int = INITIAL_CAPACITY) -> None:
        if initial_capacity < 1:
            raise ValueError("initial capacity must be >= 1")
        capacity = 1
        while capacity < initial_capacity:
            capacity *= 2
        self._capacity = capacity
        self._buckets: list[list[tuple[str, Any]]] = [[] for _ in range(capacity)]
        self._size = 0
        self.resize_count = 0
        self.last_probes = 0

    # ------------------------------------------------------------------ core
    def _index(self, key: str) -> int:
        return hash_string(key) & (self._capacity - 1)

    def insert(self, key: str, value: Any) -> bool:
        """Insert or update ``key``.

        Returns True when a new key was added, False when an existing key
        was updated.
        """
        bucket = self._buckets[self._index(key)]
        probes = 0
        for position, (stored_key, _) in enumerate(bucket):
            probes += 1
            if stored_key == key:
                bucket[position] = (key, value)
                self.last_probes = probes
                return False
        bucket.append((key, value))
        self._size += 1
        self.last_probes = probes + 1
        if self._size / self._capacity > LOAD_FACTOR_LIMIT:
            self._resize(self._capacity * 2)
        return True

    def lookup(self, key: str) -> Any | None:
        """Return the value stored for ``key`` or None."""
        bucket = self._buckets[self._index(key)]
        probes = 0
        for stored_key, value in bucket:
            probes += 1
            if stored_key == key:
                self.last_probes = probes
                return value
        self.last_probes = probes
        return None

    def contains(self, key: str) -> bool:
        return self.lookup(key) is not None

    def delete(self, key: str) -> bool:
        """Remove ``key``. Returns True when it was present."""
        bucket = self._buckets[self._index(key)]
        for position, (stored_key, _) in enumerate(bucket):
            if stored_key == key:
                del bucket[position]
                self._size -= 1
                self.last_probes = position + 1
                return True
        self.last_probes = len(bucket)
        return False

    # ------------------------------------------------------------------ info
    @property
    def size(self) -> int:
        return self._size

    @property
    def capacity(self) -> int:
        return self._capacity

    @property
    def load_factor(self) -> float:
        return self._size / self._capacity

    def keys(self) -> Iterator[str]:
        for bucket in self._buckets:
            for key, _ in bucket:
                yield key

    def items(self) -> Iterator[tuple[str, Any]]:
        for bucket in self._buckets:
            for item in bucket:
                yield item

    def __len__(self) -> int:
        return self._size

    def __contains__(self, key: str) -> bool:
        return self.lookup(key) is not None

    # ------------------------------------------------------------- internals
    def _resize(self, new_capacity: int) -> None:
        old_items = list(self.items())
        self._capacity = new_capacity
        self._buckets = [[] for _ in range(new_capacity)]
        self._size = 0
        self.resize_count += 1
        for key, value in old_items:
            bucket = self._buckets[self._index(key)]
            bucket.append((key, value))
            self._size += 1
