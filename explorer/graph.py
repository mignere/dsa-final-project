"""Directed graph of containment and symlink edges.

Adjacency lists live in a plain list indexed by node id: ``_adj[i]`` is the
list of nodes that node ``i`` points to. No dict, set or graph library is
used.

Edges created by the file system:
    folder -> child entry     (containment)
    symlink -> target node    (symbolic link)

Complexity, with V nodes and E edges:
    add_edge      O(out-degree of src), duplicate check
    remove_edge   O(out-degree of src)
    remove_node   O(V + E), must also drop incoming edges
    neighbours    O(out-degree)
    find_cycle    O(V + E)
    space         O(V + E)
"""

from __future__ import annotations


class DiGraph:
    """Directed graph with integer node ids."""

    def __init__(self) -> None:
        self._adj: list[list[int]] = []

    # ---------------------------------------------------------------- edges
    def _ensure(self, node_id: int) -> None:
        while len(self._adj) <= node_id:
            self._adj.append([])

    def add_edge(self, source: int, target: int) -> bool:
        """Add an edge; returns False when it already exists."""
        self._ensure(max(source, target))
        outgoing = self._adj[source]
        if target in outgoing:
            return False
        outgoing.append(target)
        return True

    def remove_edge(self, source: int, target: int) -> bool:
        self._ensure(max(source, target))
        outgoing = self._adj[source]
        if target not in outgoing:
            return False
        outgoing.remove(target)
        return True

    def has_edge(self, source: int, target: int) -> bool:
        if source >= len(self._adj):
            return False
        return target in self._adj[source]

    def neighbours(self, node_id: int) -> list[int]:
        if node_id >= len(self._adj):
            return []
        return list(self._adj[node_id])

    def remove_node(self, node_id: int) -> None:
        """Remove the node and every edge that touches it."""
        if node_id >= len(self._adj):
            return
        self._adj[node_id] = []
        for outgoing in self._adj:
            if node_id in outgoing:
                outgoing.remove(node_id)

    # ----------------------------------------------------------------- info
    @property
    def node_count(self) -> int:
        return len(self._adj)

    @property
    def edge_count(self) -> int:
        return sum(len(outgoing) for outgoing in self._adj)

    def edges(self) -> list[tuple[int, int]]:
        result: list[tuple[int, int]] = []
        for source, outgoing in enumerate(self._adj):
            for target in outgoing:
                result.append((source, target))
        return result

    # ---------------------------------------------------------------- cycle
    def find_cycle(self) -> list[int] | None:
        """Return one directed cycle as a node list, or None (iterative DFS)."""
        colour = [0] * len(self._adj)  # 0 = white, 1 = grey, 2 = black
        for start in range(len(self._adj)):
            if colour[start] != 0:
                continue
            stack: list[tuple[int, int]] = [(start, 0)]
            path: list[int] = [start]
            colour[start] = 1
            while stack:
                node, index = stack[-1]
                if index < len(self._adj[node]):
                    stack[-1] = (node, index + 1)
                    nxt = self._adj[node][index]
                    if colour[nxt] == 1:
                        return path[path.index(nxt) :] + [nxt]
                    if colour[nxt] == 0:
                        colour[nxt] = 1
                        path.append(nxt)
                        stack.append((nxt, 0))
                else:
                    colour[node] = 2
                    stack.pop()
                    path.pop()
        return None

    def has_cycle(self) -> bool:
        return self.find_cycle() is not None
