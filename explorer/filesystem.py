"""Virtual file system: the only place that mutates the four indexes.

Every mutation goes through a private ``_commit_*`` method, so the hash
table (path -> node), the per-folder BSTs, the global B-tree of sizes and
the graph always change together.

Index roles:
    hash table  path -> Node, used by stat and path lookup
    BST         one per folder, entries ordered by name
    B-tree      (size, node_id) of every file, lazily deleted
    graph       folder -> child edges and symlink -> target edges

Complexity of the user commands (n files, h = BST height):
    mkdir, touch, ln   O(h) BST + O(1) average hash + O(log n) B-tree insert
    cd                 O(len(path)) + O(1) average hash lookup
    ls                 O(entries + h)
    stat               O(1) average
    rm                 O(h) + O(log n) lazy delete + O(V + E) graph cleanup
    tree               O(visited entries)
    find               O(log n + k) B-tree range search for k results
"""

from __future__ import annotations

from .bst import BST
from .btree import BTree
from .graph import DiGraph
from .hash_table import HashTable
from .nodes import FILE, FOLDER, LINK, Node

ROOT_PATH = "/"


class ExplorerError(Exception):
    """User-level mistake; the CLI prints the message and keeps running."""


class Explorer:
    """In-memory file system. It never touches the real disk."""

    def __init__(self, btree_order: int = 3) -> None:
        self._paths = HashTable()
        self._graph = DiGraph()
        self._sizes = BTree(order=btree_order)
        self._nodes: list[Node] = []
        self._node_paths: list[str] = []
        self._folders: list[BST | None] = []
        self._live_count = 0
        self._cwd = ROOT_PATH
        root = self._new_node("", FOLDER)
        self._paths.insert(ROOT_PATH, root)
        self._node_paths[root.node_id] = ROOT_PATH
        self._live_count = 1

    # ------------------------------------------------------------- accessors
    @property
    def cwd(self) -> str:
        return self._cwd

    @property
    def btree_order(self) -> int:
        return self._sizes.order

    @property
    def size_index(self) -> BTree:
        return self._sizes

    @property
    def graph(self) -> DiGraph:
        return self._graph

    # ----------------------------------------------------------------- paths
    def normalize(self, path: str) -> str:
        """Turn a relative or absolute path into an absolute normalized path.

        Supports ``.``, ``..``, repeated slashes and ``/``.
        """
        if not isinstance(path, str) or path.strip() == "":
            raise ExplorerError("path is empty")
        if path.startswith("/"):
            parts: list[str] = []
        else:
            parts = [part for part in self._cwd.split("/") if part]
        for part in path.split("/"):
            if part in ("", "."):
                continue
            if part == "..":
                if parts:
                    parts.pop()
            else:
                parts.append(part)
        return "/" + "/".join(parts) if parts else ROOT_PATH

    def _node_at(self, path: str) -> Node:
        node = self._paths.lookup(path)
        if node is None:
            raise ExplorerError(f"path not found: {path}")
        return node

    def _require_folder(self, path: str) -> Node:
        node = self._node_at(path)
        if node.kind != FOLDER:
            raise ExplorerError(f"not a directory: {path}")
        return node

    @staticmethod
    def _split_path(path: str) -> tuple[str, str]:
        head, _, name = path.rpartition("/")
        return (head if head else ROOT_PATH), name

    @staticmethod
    def _join(parent_path: str, name: str) -> str:
        return f"/{name}" if parent_path == ROOT_PATH else f"{parent_path}/{name}"

    @staticmethod
    def _check_entry_name(name: str) -> None:
        if name in ("", ".", "..") or "/" in name:
            raise ExplorerError(f"invalid entry name: {name!r}")

    # -------------------------------------------------------------- commands
    def mkdir(self, name: str) -> str:
        """Create a folder inside the current directory."""
        self._check_entry_name(name)
        parent = self._require_folder(self._cwd)
        if self._folders[parent.node_id].search(name) is not None:
            raise ExplorerError(f"already exists: {name}")
        path = self._join(self._cwd, name)
        node = self._new_node(name, FOLDER)
        self._commit_create(parent, node, path)
        return f"created folder {path}"

    def touch(self, name: str, size: int) -> str:
        """Create a file with a fixed size inside the current directory."""
        self._check_entry_name(name)
        if not isinstance(size, int) or isinstance(size, bool):
            raise ExplorerError("size must be an integer")
        if size < 0:
            raise ExplorerError("size must be >= 0")
        parent = self._require_folder(self._cwd)
        if self._folders[parent.node_id].search(name) is not None:
            raise ExplorerError(f"already exists: {name}")
        path = self._join(self._cwd, name)
        node = self._new_node(name, FILE, size=size)
        self._commit_create(parent, node, path)
        self._sizes.insert((size, node.node_id))
        return f"created file {path} ({size} B)"

    def ln(self, target: str, name: str) -> str:
        """Create a symlink named ``name`` that points to ``target``."""
        self._check_entry_name(name)
        target_path = self.normalize(target)
        target_node = self._node_at(target_path)
        parent = self._require_folder(self._cwd)
        if self._folders[parent.node_id].search(name) is not None:
            raise ExplorerError(f"already exists: {name}")
        path = self._join(self._cwd, name)
        node = self._new_node(name, LINK, target_path=target_path)
        self._commit_create(parent, node, path)
        self._graph.add_edge(node.node_id, target_node.node_id)
        return f"created symlink {path} -> {target_path}"

    def cd(self, path: str) -> str:
        """Change the current directory."""
        target_path = self.normalize(path)
        target = self._node_at(target_path)
        if target.kind != FOLDER:
            raise ExplorerError(f"not a directory: {path}")
        self._cwd = target_path
        return self._cwd

    def ls(self) -> list[Node]:
        """Return the current directory entries in ascending name order."""
        folder = self._require_folder(self._cwd)
        return self._folders[folder.node_id].in_order()

    def stat(self, path: str) -> str:
        """Look a path up in the hash table and describe the node."""
        absolute = self.normalize(path)
        node = self._node_at(absolute)
        lines = [f"path: {absolute}", f"type: {node.kind}"]
        if node.kind == FILE:
            lines.append(f"size: {node.size} B")
        if node.kind == FOLDER:
            lines.append(f"entries: {len(self._folders[node.node_id])}")
        lines.append(f"node_id: {node.node_id}")
        if node.kind == LINK:
            lines.append(f"target: {node.target_path}")
            status = "ok" if self._paths.lookup(node.target_path) else "broken"
            lines.append(f"link_status: {status}")
        return "\n".join(lines)

    def rm(self, path: str) -> str:
        """Remove a file, a symlink or an empty folder."""
        absolute = self.normalize(path)
        if absolute == ROOT_PATH:
            raise ExplorerError("the root directory cannot be removed")
        if self._cwd == absolute or self._cwd.startswith(absolute + "/"):
            raise ExplorerError("the current directory cannot be removed")
        node = self._node_at(absolute)
        parent_path, name = self._split_path(absolute)
        parent = self._require_folder(parent_path)
        if node.kind == FOLDER and len(self._folders[node.node_id]) > 0:
            raise ExplorerError(
                f"directory not empty: {absolute} (remove its entries first)"
            )
        self._commit_remove(parent, node, absolute, name)
        return f"removed {absolute}"

    def find(self, minimum: int, maximum: int) -> list[tuple[str, Node]]:
        """Return files with ``minimum <= size <= maximum``, ordered by size."""
        if minimum < 0 or maximum < 0:
            raise ExplorerError("size must be >= 0")
        if minimum > maximum:
            raise ExplorerError("minimum size is greater than maximum size")
        keys = self._sizes.range_search(minimum, maximum)
        return [(self._node_paths[node_id], self._nodes[node_id]) for _, node_id in keys]

    def tree(self, follow_links: bool = False) -> list[str]:
        """Render the tree below the current directory, sorted by name."""
        folder = self._require_folder(self._cwd)
        lines: list[str] = []
        self._walk(folder, 0, follow_links, [folder.node_id], lines)
        return lines

    # ------------------------------------------------------------- mutations
    def _new_node(
        self,
        name: str,
        kind: str,
        size: int = 0,
        target_path: str | None = None,
    ) -> Node:
        node = Node(len(self._nodes), name, kind, size=size, target_path=target_path)
        self._nodes.append(node)
        self._node_paths.append("")
        self._folders.append(BST() if kind == FOLDER else None)
        return node

    def _commit_create(self, parent: Node, node: Node, path: str) -> None:
        """Add one new node to every index that needs it."""
        self._paths.insert(path, node)
        self._node_paths[node.node_id] = path
        self._folders[parent.node_id].insert(node.name, node)
        self._graph.add_edge(parent.node_id, node.node_id)
        self._live_count += 1

    def _commit_remove(
        self, parent: Node, node: Node, path: str, name: str
    ) -> None:
        """Remove one node from every index that holds it."""
        self._paths.delete(path)
        self._node_paths[node.node_id] = ""
        self._folders[parent.node_id].delete(name)
        if node.kind == FILE:
            self._sizes.delete((node.size, node.node_id))
        self._folders[node.node_id] = None
        self._graph.remove_node(node.node_id)
        self._live_count -= 1

    # ------------------------------------------------------------- rendering
    @staticmethod
    def _indent(depth: int) -> str:
        return "  " * depth

    def _walk(
        self,
        folder: Node,
        depth: int,
        follow_links: bool,
        ancestors: list[int],
        lines: list[str],
    ) -> None:
        tree = self._folders[folder.node_id]
        if tree is None:
            return
        for child in tree.in_order():
            prefix = self._indent(depth)
            if child.kind == FOLDER:
                lines.append(f"{prefix}{child.name}/")
                ancestors.append(child.node_id)
                self._walk(child, depth + 1, follow_links, ancestors, lines)
                ancestors.pop()
            elif child.kind == FILE:
                lines.append(f"{prefix}{child.name} ({child.size} B)")
            else:
                self._walk_link(child, depth, follow_links, ancestors, lines)

    def _walk_link(
        self,
        link: Node,
        depth: int,
        follow_links: bool,
        ancestors: list[int],
        lines: list[str],
    ) -> None:
        prefix = self._indent(depth)
        if not follow_links:
            suffix = "" if self.link_resolves(link) else " [broken]"
            lines.append(f"{prefix}{link.name} -> {link.target_path}{suffix}")
            return
        final, status = self._resolve_chain(link)
        if status == "cycle":
            lines.append(f"{prefix}{link.name} -> {link.target_path} [cycle]")
            return
        if final is None:
            lines.append(f"{prefix}{link.name} -> {link.target_path} [broken]")
            return
        if final.node_id in ancestors:
            lines.append(f"{prefix}{link.name} -> {link.target_path} [cycle]")
            return
        if final.kind == FOLDER:
            lines.append(f"{prefix}{link.name}/ -> {link.target_path} (followed)")
            ancestors.append(final.node_id)
            self._walk(final, depth + 1, follow_links, ancestors, lines)
            ancestors.pop()
        else:
            lines.append(f"{prefix}{link.name} -> {link.target_path} ({final.size} B)")

    def link_resolves(self, link: Node) -> bool:
        """True when the symlink chain ends at a live node."""
        final, status = self._resolve_chain(link)
        return final is not None and status == "ok"

    def _resolve_chain(self, link: Node) -> tuple[Node | None, str]:
        """Follow symlink -> symlink links; detect broken targets and cycles."""
        seen = [link.node_id]
        current = link
        while current.kind == LINK:
            nxt = self._paths.lookup(current.target_path)
            if nxt is None:
                return None, "broken"
            if nxt.node_id in seen:
                return None, "cycle"
            seen.append(nxt.node_id)
            current = nxt
        return current, "ok"

    # ------------------------------------------------------------ validation
    def validate(self) -> list[str]:
        """Cross-check all four indexes; returns a list of problems."""
        problems: list[str] = []
        counted = 0
        for path, node in self._paths.items():
            counted += 1
            if node.node_id >= len(self._nodes) or self._nodes[node.node_id] is not node:
                problems.append(f"hash entry {path!r} points to a stale node")
                continue
            if self._node_paths[node.node_id] != path:
                problems.append(f"path list mismatch for node {node.node_id}")
            if path == ROOT_PATH:
                continue
            parent_path, name = self._split_path(path)
            parent = self._paths.lookup(parent_path)
            if parent is None or parent.kind != FOLDER:
                problems.append(f"missing parent folder for {path!r}")
                continue
            if self._folders[parent.node_id].search(name) is not node:
                problems.append(f"{path!r} missing from parent BST")
            if not self._graph.has_edge(parent.node_id, node.node_id):
                problems.append(f"missing containment edge for {path!r}")
            if node.kind == LINK:
                target = self._paths.lookup(node.target_path)
                if target is None:
                    if self._graph.neighbours(node.node_id):
                        problems.append(f"symlink {path!r} keeps a dead edge")
                elif not self._graph.has_edge(node.node_id, target.node_id):
                    problems.append(f"symlink {path!r} has no edge to its target")
        if counted != self._live_count:
            problems.append("hash table size does not match live node count")

        live_nodes = [
            node for node in self._nodes if self._node_paths[node.node_id]
        ]
        for node in live_nodes:
            if node.kind != FOLDER:
                continue
            tree = self._folders[node.node_id]
            if tree is None:
                problems.append(f"folder {node.node_id} has no BST")
                continue
            folder_path = self._node_paths[node.node_id]
            for name, child in tree.items():
                child_path = self._join(folder_path, name)
                if self._paths.lookup(child_path) is not child:
                    problems.append(f"BST entry {child_path!r} is not in the hash table")

        files = [(node.size, node.node_id) for node in live_nodes if node.kind == FILE]
        if files:
            highest = max(size for size, _ in files)
            active = self._sizes.range_search(0, highest)
            if sorted(files) != sorted(active):
                problems.append("B-tree does not match the file set")
        elif len(self._sizes) != 0:
            problems.append("B-tree has keys but no files exist")
        return problems
