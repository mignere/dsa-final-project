"""CLI commands. This module never touches the data structures directly.

``execute`` parses one line, calls one ``Explorer`` method and formats the
result. It raises ``ExplorerError`` for bad input; the REPL prints the
message and keeps running.
"""

from __future__ import annotations

import shlex

from .filesystem import Explorer, ExplorerError
from .nodes import FOLDER, LINK

HELP_TEXT = """commands:
  mkdir <name>                    create a folder
  touch <name> --size <n>         create a file with n bytes
  cd <path>                       change directory (absolute, relative, .., /)
  ls                              list the current folder, sorted by name
  stat <path>                     look a path up in the hash table
  ln <target> <name>              create a symlink to target
  tree [--follow-links]           show the tree, optionally following links
  find --size <min>..<max>        find files by size (inclusive)
  find --size <min> <max>         same, space-separated form
  help                            show this text
  exit / quit                     leave the shell"""


def execute(explorer: Explorer, line: str) -> str:
    """Run one command line and return the text to print."""
    try:
        tokens = shlex.split(line)
    except ValueError as error:
        raise ExplorerError(f"cannot parse command: {error}") from error
    if not tokens:
        return ""
    command = tokens[0].lower()
    args = tokens[1:]

    if command == "mkdir":
        _expect_args(command, args, 1)
        return explorer.mkdir(args[0])
    if command == "touch":
        name, size = _parse_touch(args)
        return explorer.touch(name, size)
    if command == "cd":
        _expect_args(command, args, 1)
        return explorer.cd(args[0])
    if command == "ls":
        _expect_args(command, args, 0)
        entries = explorer.ls()
        if not entries:
            return "(empty)"
        return "\n".join(_format_entry(explorer, node) for node in entries)
    if command == "stat":
        _expect_args(command, args, 1)
        return explorer.stat(args[0])
    if command == "ln":
        _expect_args(command, args, 2)
        return explorer.ln(args[0], args[1])
    if command == "tree":
        follow = _parse_tree(args)
        lines = explorer.tree(follow_links=follow)
        return "\n".join(lines) if lines else "(empty)"
    if command == "find":
        low, high = _parse_find(args)
        results = explorer.find(low, high)
        if not results:
            return "no files in range"
        return "\n".join(f"{node.size} B\t{path}" for path, node in results)
    if command == "rm":
        _expect_args(command, args, 1)
        return explorer.rm(args[0])
    if command == "help":
        _expect_args(command, args, 0)
        return HELP_TEXT
    raise ExplorerError(f"unknown command: {command} (type 'help')")


# --------------------------------------------------------------- formatting
def _format_entry(explorer: Explorer, node) -> str:
    if node.kind == FOLDER:
        return f"{node.name}/"
    if node.kind == LINK:
        suffix = "" if explorer.link_resolves(node) else " [broken]"
        return f"{node.name} -> {node.target_path}{suffix}"
    return f"{node.name} ({node.size} B)"


# ------------------------------------------------------------------ parsing
def _expect_args(command: str, args: list[str], count: int) -> None:
    if len(args) != count:
        raise ExplorerError(f"usage error for {command}: expected {count} argument(s)")


def _parse_size(text: str) -> int:
    try:
        value = int(text)
    except ValueError as error:
        raise ExplorerError(f"size must be a whole number: {text!r}") from error
    if value < 0:
        raise ExplorerError("size must be >= 0")
    return value


def _parse_touch(args: list[str]) -> tuple[str, int]:
    name: str | None = None
    size: int | None = None
    index = 0
    while index < len(args):
        token = args[index]
        if token == "--size":
            if size is not None:
                raise ExplorerError("touch accepts --size only once")
            if index + 1 >= len(args):
                raise ExplorerError("touch needs a value after --size")
            size = _parse_size(args[index + 1])
            index += 2
        else:
            if name is not None:
                raise ExplorerError("touch takes exactly one name")
            name = token
            index += 1
    if name is None:
        raise ExplorerError("usage: touch <name> --size <n>")
    if size is None:
        raise ExplorerError("touch needs --size <n>")
    return name, size


def _parse_tree(args: list[str]) -> bool:
    if not args:
        return False
    if args == ["--follow-links"]:
        return True
    raise ExplorerError("usage: tree [--follow-links]")


def _parse_find(args: list[str]) -> tuple[int, int]:
    if not args or args[0] != "--size":
        raise ExplorerError("usage: find --size <min>..<max>")
    if len(args) == 2 and ".." in args[1]:
        low_text, _, high_text = args[1].partition("..")
        if not low_text or not high_text:
            raise ExplorerError("usage: find --size <min>..<max>")
        low, high = _parse_size(low_text), _parse_size(high_text)
    elif len(args) == 3:
        low, high = _parse_size(args[1]), _parse_size(args[2])
    else:
        raise ExplorerError("usage: find --size <min>..<max>")
    if low > high:
        raise ExplorerError("minimum size is greater than maximum size")
    return low, high
