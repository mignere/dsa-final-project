"""Domain model for the in-memory file system.

This module knows nothing about the CLI and nothing about the index
structures, so every index can store ``Node`` objects without an import
cycle.

Complexity: every operation below is O(1) (attribute access only).
"""

from __future__ import annotations

FOLDER = "folder"
FILE = "file"
LINK = "link"

KINDS = (FOLDER, FILE, LINK)


class Node:
    """One entry of the virtual file system.

    Attributes
    ----------
    node_id:    unique integer id, allocated by the file system
    name:       entry name, unique inside its parent folder
    kind:       FOLDER, FILE or LINK
    size:       file size in bytes (0 for folders and links)
    target_path: absolute path stored by a symlink, else None
    """

    __slots__ = ("node_id", "name", "kind", "size", "target_path")

    def __init__(
        self,
        node_id: int,
        name: str,
        kind: str,
        size: int = 0,
        target_path: str | None = None,
    ) -> None:
        if kind not in KINDS:
            raise ValueError(f"unknown node kind: {kind!r}")
        self.node_id = node_id
        self.name = name
        self.kind = kind
        self.size = size
        self.target_path = target_path

    @property
    def is_folder(self) -> bool:
        return self.kind == FOLDER

    @property
    def is_file(self) -> bool:
        return self.kind == FILE

    @property
    def is_link(self) -> bool:
        return self.kind == LINK

    def __repr__(self) -> str:
        return (
            f"Node(id={self.node_id}, name={self.name!r}, "
            f"kind={self.kind!r}, size={self.size})"
        )
