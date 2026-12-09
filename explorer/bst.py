"""One binary search tree per folder, ordered by entry name.

Keys are entry names (unique inside a folder), values are ``Node`` objects.
All traversals are iterative, so a degenerate tree built from 1,000 sorted
names cannot hit the Python recursion limit.

Complexity, with n entries in the tree and h the tree height:
    insert          O(h), O(log n) average, O(n) worst (sorted input)
    search          O(h)
    delete          O(h) (0, 1 or 2 children)
    in-order walk   O(n)
    height          O(n)
    space           O(n)

``last_visited`` counts the nodes examined by the last ``search_counted``
call; the experiments use it to compare sorted and random insertion orders.
"""

from __future__ import annotations

from typing import Any


class _BSTNode:
    __slots__ = ("key", "value", "left", "right")

    def __init__(self, key: str, value: Any) -> None:
        self.key = key
        self.value = value
        self.left: _BSTNode | None = None
        self.right: _BSTNode | None = None


class BST:
    """Name-ordered index of one folder's entries."""

    def __init__(self) -> None:
        self.root: _BSTNode | None = None
        self._size = 0
        self.last_visited = 0

    def __len__(self) -> int:
        return self._size

    def __contains__(self, key: str) -> bool:
        return self.search(key) is not None

    # ---------------------------------------------------------------- insert
    def insert(self, key: str, value: Any) -> bool:
        """Insert a new key. Returns False (and keeps the old value) on a
        duplicate key; duplicate names are rejected by the file system."""
        if self.root is None:
            self.root = _BSTNode(key, value)
            self._size = 1
            return True
        current = self.root
        while True:
            if key == current.key:
                return False
            if key < current.key:
                if current.left is None:
                    current.left = _BSTNode(key, value)
                    self._size += 1
                    return True
                current = current.left
            else:
                if current.right is None:
                    current.right = _BSTNode(key, value)
                    self._size += 1
                    return True
                current = current.right

    # ---------------------------------------------------------------- search
    def search(self, key: str) -> Any | None:
        """Return the value for ``key`` or None (O(h))."""
        value, _ = self.search_counted(key)
        return value

    def search_counted(self, key: str) -> tuple[Any | None, int]:
        """Search and return ``(value, nodes_visited)``."""
        visited = 0
        current = self.root
        while current is not None:
            visited += 1
            if key == current.key:
                self.last_visited = visited
                return current.value, visited
            current = current.left if key < current.key else current.right
        self.last_visited = visited
        return None, visited

    # ---------------------------------------------------------------- delete
    def delete(self, key: str) -> bool:
        """Delete ``key``; handles 0, 1 and 2 children. Returns True when the
        key existed (O(h))."""
        parent: _BSTNode | None = None
        current = self.root
        while current is not None and current.key != key:
            parent = current
            current = current.left if key < current.key else current.right
        if current is None:
            return False

        if current.left is not None and current.right is not None:
            # Replace with the in-order successor, then delete that node,
            # which has no left child.
            successor_parent = current
            successor = current.right
            while successor.left is not None:
                successor_parent = successor
                successor = successor.left
            current.key = successor.key
            current.value = successor.value
            parent, current = successor_parent, successor

        child = current.left if current.left is not None else current.right
        if parent is None:
            self.root = child
        elif parent.left is current:
            parent.left = child
        else:
            parent.right = child
        self._size -= 1
        return True

    # ------------------------------------------------------------------ walk
    def in_order(self) -> list[Any]:
        """Values in ascending key order (O(n))."""
        return [value for _, value in self.items()]

    def items(self) -> list[tuple[str, Any]]:
        """``(key, value)`` pairs in ascending key order (O(n))."""
        result: list[tuple[str, Any]] = []
        stack: list[_BSTNode] = []
        current = self.root
        while stack or current is not None:
            while current is not None:
                stack.append(current)
                current = current.left
            current = stack.pop()
            result.append((current.key, current.value))
            current = current.right
        return result

    def height(self) -> int:
        """Number of nodes on the longest root-to-leaf path; 0 if empty."""
        if self.root is None:
            return 0
        best = 0
        stack: list[tuple[_BSTNode, int]] = [(self.root, 1)]
        while stack:
            node, depth = stack.pop()
            if depth > best:
                best = depth
            if node.left is not None:
                stack.append((node.left, depth + 1))
            if node.right is not None:
                stack.append((node.right, depth + 1))
        return best
