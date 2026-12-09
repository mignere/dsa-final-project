"""CLI entry point for the in-memory virtual file explorer.

Usage:
    python main.py                 interactive shell (B-tree order 3)
    python main.py --order 16      choose the B-tree order
    printf 'mkdir docs\\n' | python main.py
"""

from __future__ import annotations

import sys

from explorer.commands import execute
from explorer.filesystem import Explorer, ExplorerError


def run(explorer: Explorer, stream_in=sys.stdin, stream_out=sys.stdout) -> int:
    """Read commands until EOF or ``exit``/``quit``."""
    interactive = getattr(stream_in, "isatty", lambda: False)()
    while True:
        if interactive:
            stream_out.write(f"vfs:{explorer.cwd}$ ")
            stream_out.flush()
        line = stream_in.readline()
        if not line:
            break
        line = line.strip()
        if not line:
            continue
        if line in ("exit", "quit"):
            break
        try:
            output = execute(explorer, line)
        except ExplorerError as error:
            print(f"error: {error}", file=stream_out)
        except ValueError as error:
            print(f"error: {error}", file=stream_out)
        else:
            if output:
                print(output, file=stream_out)
    return 0


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    order = 3
    if args and args[0] == "--order":
        if len(args) < 2:
            print("error: --order needs a number", file=sys.stderr)
            return 2
        try:
            order = int(args[1])
        except ValueError:
            print(f"error: invalid B-tree order: {args[1]!r}", file=sys.stderr)
            return 2
        args = args[2:]
    if order < 3:
        print("error: B-tree order must be >= 3", file=sys.stderr)
        return 2
    if args:
        print(f"error: unknown arguments: {' '.join(args)}", file=sys.stderr)
        return 2
    try:
        explorer = Explorer(btree_order=order)
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    return run(explorer)


if __name__ == "__main__":
    raise SystemExit(main())
