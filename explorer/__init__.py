"""In-memory virtual file explorer with hand-written data structures.

Modules:
    nodes       domain model (folder, file, symlink)
    hash_table  full path -> node map (separate chaining)
    bst         one sorted index per folder
    btree       global size index, key = (size, node_id)
    graph       containment and symlink edges
    filesystem  keeps the four indexes in sync
    commands    CLI parser, no direct data-structure access
"""
