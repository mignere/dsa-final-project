"""End-to-end tests: every command must keep all four indexes in sync."""

import unittest

from explorer.commands import execute
from explorer.filesystem import Explorer, ExplorerError


class IntegrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.explorer = Explorer(btree_order=3)

    def run_command(self, line: str) -> str:
        output = execute(self.explorer, line)
        problems = self.explorer.validate()
        self.assertEqual(
            problems, [], msg=f"indexes out of sync after {line!r}: {problems}"
        )
        return output

    def failing(self, line: str) -> None:
        with self.assertRaises(ExplorerError):
            execute(self.explorer, line)
        self.assertEqual(
            self.explorer.validate(), [], msg=f"failed command corrupted {line!r}"
        )

    # ------------------------------------------------------------ consistency
    def test_indexes_consistent_after_every_command(self):
        explain = "indexes out of sync after every command"
        script = [
            "mkdir docs",
            "mkdir empty",
            "cd docs",
            "touch a.txt --size 10",
            "touch b.txt --size 10",
            "touch big.bin --size 500",
            "ln a.txt link-a",
            "ln link-a link-chain",
            "stat link-a",
            "stat .",
            "find --size 5..20",
            "find --size 0 1000",
            "tree",
            "tree --follow-links",
            "rm link-chain",
            "rm a.txt",
            "tree",
            "rm big.bin",
            "rm b.txt",
            "rm link-a",
            "cd ..",
            "rm empty",
            "rm docs",
            "ls",
        ]
        for line in script:
            with self.subTest(command=line, note=explain):
                self.run_command(line)

    def test_each_command_returns_readable_output(self):
        self.assertTrue(self.run_command("mkdir docs").startswith("created folder /docs"))
        self.assertIn("created file /f (12 B)", self.run_command("touch f --size 12"))
        self.assertIn("created symlink /l -> /f", self.run_command("ln /f l"))
        listing = self.run_command("ls")
        self.assertIn("docs/", listing)
        self.assertIn("f (12 B)", listing)
        self.assertIn("l -> /f", listing)
        self.assertIn("type: file", self.run_command("stat /f"))
        self.assertEqual(self.run_command("cd /docs"), "/docs")
        self.assertEqual(self.run_command("ls"), "(empty)")
        self.run_command("cd /")
        self.run_command("rm f")
        self.assertIn("l -> /f [broken]", self.run_command("tree"))

    # --------------------------------------------------------------- duplicates
    def test_duplicate_names_are_rejected(self):
        self.run_command("mkdir d")
        self.failing("mkdir d")
        self.run_command("touch f --size 1")
        self.failing("touch f --size 2")
        self.failing("ln /f d")
        self.failing("mkdir d")
        self.assertEqual(len(self.explorer.ls()), 2)

    # ------------------------------------------------------------- removal rules
    def test_rm_non_empty_folder_is_rejected_and_empty_folder_is_allowed(self):
        self.run_command("mkdir docs")
        self.run_command("cd docs")
        self.run_command("touch inner --size 3")
        self.run_command("cd /")
        with self.assertRaises(ExplorerError) as caught:
            execute(self.explorer, "rm docs")
        self.assertIn("not empty", str(caught.exception))
        self.run_command("rm /docs/inner")
        self.run_command("rm docs")
        self.assertEqual(self.explorer.validate(), [])

    def test_rm_root_and_cwd_are_rejected(self):
        self.failing("rm /")
        self.run_command("mkdir docs")
        self.run_command("cd docs")
        self.failing("rm /docs")
        self.failing("rm .")
        self.failing("rm missing")

    def test_rm_updates_hash_bst_btree_and_graph(self):
        self.run_command("touch same1 --size 40")
        self.run_command("touch same2 --size 40")
        self.run_command("touch other --size 40")
        self.assertEqual(len(self.explorer.find(40, 40)), 3)
        self.run_command("rm same1")
        found = self.explorer.find(40, 40)
        self.assertEqual([path for path, _ in found], ["/same2", "/other"])
        self.assertNotIn("same1", self.run_command("ls"))
        self.failing("stat /same1")
        self.assertEqual(self.explorer.size_index.deleted_count, 1)

    # --------------------------------------------------------------- symlinks
    def test_broken_symlink_after_target_removal(self):
        self.run_command("touch target --size 5")
        self.run_command("ln target shortcut")
        self.run_command("rm target")
        tree = self.run_command("tree")
        self.assertEqual(tree, "shortcut -> /target [broken]")
        listing = self.run_command("ls")
        self.assertIn("shortcut -> /target [broken]", listing)
        stat = self.run_command("stat shortcut")
        self.assertIn("link_status: broken", stat)
        self.assertFalse(self.explorer.link_resolves(self.explorer.ls()[0]))

    def test_symlink_to_symlink_resolves_to_final_file(self):
        self.run_command("touch data --size 7")
        self.run_command("ln data layer1")
        self.run_command("ln layer1 layer2")
        self.assertIn("layer2 -> /layer1 (7 B)", self.run_command("tree --follow-links"))
        self.assertIn("target: /layer1", self.run_command("stat layer2"))
        self.assertIn("link_status: ok", self.run_command("stat layer2"))
        self.run_command("rm data")
        self.assertIn("link_status: broken", self.run_command("stat layer2"))
        self.assertIn("layer2 -> /layer1 [broken]", self.run_command("tree"))

    def test_symlink_cycle_does_not_loop_forever(self):
        self.run_command("mkdir a")
        self.run_command("cd a")
        self.run_command("ln / a-up")
        self.run_command("cd /")
        output = self.run_command("tree --follow-links")
        self.assertIn("a-up -> / [cycle]", output)
        self.assertLess(len(output.splitlines()), 10)

    def test_symlink_to_folder_is_followed(self):
        self.run_command("mkdir sub")
        self.run_command("cd sub")
        self.run_command("touch inside --size 9")
        self.run_command("cd /")
        self.run_command("ln sub sub-link")
        followed = self.run_command("tree --follow-links")
        self.assertIn("sub-link/ -> /sub (followed)", followed)
        self.assertEqual(followed.count("inside (9 B)"), 2)
        plain = self.run_command("tree")
        self.assertIn("sub-link -> /sub", plain)
        self.assertNotIn("(followed)", plain)

    def test_symlink_to_missing_target_is_rejected(self):
        self.failing("ln /missing only-link")
        self.assertEqual(self.explorer.ls(), [])

    # ----------------------------------------------------------------- cd / ls
    def test_cd_handles_relative_absolute_and_parent(self):
        self.run_command("mkdir a")
        self.run_command("cd a")
        self.run_command("mkdir b")
        self.assertEqual(self.run_command("cd b"), "/a/b")
        self.assertEqual(self.run_command("cd .."), "/a")
        self.assertEqual(self.run_command("cd ./"), "/a")
        self.assertEqual(self.run_command("cd /"), "/")
        self.assertEqual(self.run_command("cd a/b/../b"), "/a/b")
        self.failing("cd /a/missing")

    def test_cd_into_file_is_rejected(self):
        self.run_command("touch f --size 1")
        with self.assertRaises(ExplorerError) as caught:
            execute(self.explorer, "cd f")
        self.assertIn("not a directory", str(caught.exception))

    def test_ls_is_sorted_by_name(self):
        for name in ["m", "a", "z", "b"]:
            self.run_command(f"touch {name} --size 1")
        names = [line.split()[0] for line in self.run_command("ls").splitlines()]
        self.assertEqual(names, ["a", "b", "m", "z"])

    def test_ls_on_empty_folder(self):
        self.assertEqual(self.run_command("ls"), "(empty)")

    # ---------------------------------------------------------------- find
    def test_find_range_is_inclusive(self):
        self.run_command("touch small --size 10")
        self.run_command("touch middle --size 20")
        self.run_command("touch large --size 30")
        dotted = self.run_command("find --size 10..20")
        spaced = self.run_command("find --size 10 20")
        self.assertEqual(dotted, spaced)
        self.assertIn("10 B\t/small", dotted)
        self.assertIn("20 B\t/middle", dotted)
        self.assertNotIn("large", dotted)

    def test_find_on_empty_index(self):
        self.assertEqual(self.run_command("find --size 0..100"), "no files in range")

    def test_find_rejects_bad_ranges(self):
        self.failing("find --size 100..10")
        self.failing("find --size -1..10")
        self.failing("find --size a..b")
        self.failing("find --size 10")

    def test_touch_rejects_bad_sizes(self):
        self.failing("touch f --size -5")
        self.failing("touch f --size abc")
        self.failing("touch f")
        self.failing("touch f --size")
        self.assertEqual(self.explorer.ls(), [])

    def test_find_ties_are_ordered_by_node_id(self):
        for name in ["c", "a", "b"]:
            self.run_command(f"touch {name} --size 50")
        paths = [path for path, _ in self.explorer.find(50, 50)]
        self.assertEqual(paths, ["/c", "/a", "/b"])

    # -------------------------------------------------------------- tree shape
    def test_tree_shows_nested_entries_sorted(self):
        self.run_command("mkdir docs")
        self.run_command("cd docs")
        self.run_command("touch b --size 2")
        self.run_command("touch a --size 1")
        self.run_command("cd /")
        output = self.run_command("tree")
        self.assertEqual(output.splitlines(), ["docs/", "  a (1 B)", "  b (2 B)"])

    # --------------------------------------------------------------- misc
    def test_help_and_unknown_command(self):
        self.assertIn("mkdir", self.run_command("help"))
        self.failing("bogus")
        self.failing("mkdir")
        self.failing("ls extra")

    def test_btree_order_16_keeps_indexes_in_sync(self):
        explorer = Explorer(btree_order=16)
        for index in range(50):
            execute(explorer, f"touch file{index:02d} --size {index}")
        self.assertEqual(explorer.validate(), [])
        results = execute(explorer, "find --size 10..15")
        self.assertEqual(len(results.splitlines()), 6)


if __name__ == "__main__":
    unittest.main()
