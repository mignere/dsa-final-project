"""B-tree index of file sizes, key = (size, node_id).

The order is configurable and means "maximum children per node":
order 3 -> at most 2 keys per node, order 16 -> at most 15, and so on.
Insertion goes down to a leaf and splits any node that overflows on the
way back up, so a split root and chained splits are handled by the same
code. Deletion is lazy: the key stays in place and is marked deleted, and
range search skips those keys.

Complexity, with n stored keys and height h = O(log_order n):
    insert            O(h), each split O(order)
    lookup            O(h * order) with linear key scan
    lazy delete       O(h * order)
    range search      O(h * order + k) for k returned keys
    space             O(n)

``last_visited`` counts the nodes examined by the last ``range_search``
call, so the experiments measure real traversals instead of estimates.
"""

from __future__ import annotations

Key = tuple[int, int]


class _BTreeNode:
    __slots__ = ("keys", "deleted", "children", "leaf")

    def __init__(self, leaf: bool = True) -> None:
        self.keys: list[Key] = []
        self.deleted: list[bool] = []
        self.children: list[_BTreeNode] = []
        self.leaf = leaf

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"BTreeNode(keys={self.keys}, leaf={self.leaf})"


class BTree:
    """Order-configurable B-tree with lazy deletion."""

    def __init__(self, order: int = 3) -> None:
        if order < 3:
            raise ValueError("B-tree order must be >= 3")
        self.order = order
        self.max_keys = order - 1
        self.min_keys = (order + 1) // 2 - 1
        self.root = _BTreeNode(leaf=True)
        self._active = 0
        self._stored = 0
        self.deleted_count = 0
        self.last_visited = 0

    def __len__(self) -> int:
        """Number of active (not lazily deleted) keys."""
        return self._active

    @property
    def stored_keys(self) -> int:
        """Keys still inside nodes, including lazily deleted ones."""
        return self._stored

    # ---------------------------------------------------------------- insert
    def insert(self, key: Key) -> None:
        """Insert ``key``; overflowed nodes split on the way back up."""
        split = self._insert(self.root, key)
        if split is not None:
            median_key, median_deleted, right = split
            new_root = _BTreeNode(leaf=False)
            new_root.keys.append(median_key)
            new_root.deleted.append(median_deleted)
            new_root.children.append(self.root)
            new_root.children.append(right)
            self.root = new_root
        self._active += 1
        self._stored += 1

    def _insert(
        self, node: _BTreeNode, key: Key
    ) -> tuple[Key, bool, _BTreeNode] | None:
        if node.leaf:
            position = self._first_index_at_least(node.keys, key)
            node.keys.insert(position, key)
            node.deleted.insert(position, False)
        else:
            position = self._child_index(node.keys, key)
            split = self._insert(node.children[position], key)
            if split is not None:
                median_key, median_deleted, right = split
                position = self._first_index_at_least(node.keys, median_key)
                node.keys.insert(position, median_key)
                node.deleted.insert(position, median_deleted)
                node.children.insert(position + 1, right)
        if len(node.keys) > self.max_keys:
            return self._split(node)
        return None

    def _split(self, node: _BTreeNode) -> tuple[Key, bool, _BTreeNode]:
        """Split an overflowing node; return median and right sibling."""
        middle = len(node.keys) // 2
        median_key = node.keys[middle]
        median_deleted = node.deleted[middle]

        right = _BTreeNode(leaf=node.leaf)
        right.keys = node.keys[middle + 1 :]
        right.deleted = node.deleted[middle + 1 :]
        if not node.leaf:
            right.children = node.children[middle + 1 :]
            node.children = node.children[: middle + 1]
        node.keys = node.keys[:middle]
        node.deleted = node.deleted[:middle]
        return median_key, median_deleted, right

    # ---------------------------------------------------------------- delete
    def delete(self, key: Key) -> bool:
        """Lazily mark ``key`` as deleted. Returns False if it is absent."""
        found = self._locate(key)
        if found is None:
            return False
        node, position = found
        if node.deleted[position]:
            return False
        node.deleted[position] = True
        self._active -= 1
        self.deleted_count += 1
        return True

    def _locate(self, key: Key) -> tuple[_BTreeNode, int] | None:
        node = self.root
        while True:
            position = self._first_index_at_least(node.keys, key)
            if position < len(node.keys) and node.keys[position] == key:
                return node, position
            if node.leaf:
                return None
            node = node.children[position]

    # ----------------------------------------------------------- range query
    def range_search(self, low: int, high: int) -> list[Key]:
        """Return active keys with ``low <= size <= high``, ascending.

        Returns an empty list for an empty tree and raises ValueError when
        ``low > high``.
        """
        if low > high:
            raise ValueError("range start must not be greater than range end")
        self.last_visited = 0
        results: list[Key] = []
        self._range_search(self.root, low, high, results)
        return results

    def _range_search(
        self,
        node: _BTreeNode,
        low: int,
        high: int,
        results: list[Key],
    ) -> None:
        self.last_visited += 1
        count = len(node.keys)
        for position in range(count):
            key = node.keys[position]
            if not node.leaf and key[0] >= low:
                # This child holds keys smaller than ``key`` but it can still
                # contain keys with a size >= low.
                self._range_search(node.children[position], low, high, results)
            if low <= key[0] <= high and not node.deleted[position]:
                results.append(key)
            if key[0] > high:
                return
        if not node.leaf:
            self._range_search(node.children[count], low, high, results)

    def height(self) -> int:
        """Number of nodes on the path root -> deepest leaf (0 if empty)."""
        height = 1
        node = self.root
        while not node.leaf:
            height += 1
            node = node.children[0]
        return height

    # -------------------------------------------------------------- helpers
    @staticmethod
    def _first_index_at_least(keys: list[Key], key: Key) -> int:
        position = 0
        while position < len(keys) and keys[position] < key:
            position += 1
        return position

    @staticmethod
    def _child_index(keys: list[Key], key: Key) -> int:
        position = 0
        while position < len(keys) and key > keys[position]:
            position += 1
        return position
