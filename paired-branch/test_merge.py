"""Tests for merge.py: python -m unittest discover paired-branch"""
import subprocess
import tempfile
import unittest
from pathlib import Path

import merge

BRANCH = "hub-1-new-ammo"
SAME_REPO = {"HEAD_REF": BRANCH, "HEAD_REPO": "org/mod", "GITHUB_REPOSITORY": "org/mod"}


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.autocrlf=false",
                    *args], check=True, capture_output=True)


class PairedBranchTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.other = self.root / "other"
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.other)], check=True)
        self.commit("ammo.txt", "old\n")

    def commit(self, name: str, text: str) -> None:
        (self.other / name).write_text(text, encoding="utf-8")
        git(self.other, "add", name)
        git(self.other, "commit", "-q", "-m", name)

    def commit_to_branch(self, name: str, text: str) -> None:
        git(self.other, "checkout", "-q", BRANCH)
        self.commit(name, text)
        git(self.other, "checkout", "-q", "main")

    def start_branch(self) -> None:
        git(self.other, "branch", BRANCH, "main")

    def clone(self, *options: str) -> Path:
        checkout = self.root / "checkout"
        subprocess.run(["git", "clone", "-q", *options, self.other.as_uri(), str(checkout)], check=True)
        return checkout

    def text(self, checkout: Path, name: str) -> str:
        path = checkout / name
        return path.read_text(encoding="utf-8").replace("\r\n", "\n") if path.exists() else ""

    def test_branch_is_read_on_top_of_a_main_that_moved_on(self) -> None:
        self.start_branch()
        self.commit_to_branch("new.txt", "paired\n")
        self.commit("stock.txt", "added to main later\n")
        checkout = self.clone()
        result = merge.use_branch(checkout, BRANCH)
        self.assertEqual((self.text(checkout, "new.txt"), self.text(checkout, "stock.txt")),
                         ("paired\n", "added to main later\n"))
        self.assertEqual(result.level, "notice")

    def test_no_such_branch_keeps_main(self) -> None:
        checkout = self.clone()
        result = merge.use_branch(checkout, BRANCH)
        self.assertEqual(self.text(checkout, "ammo.txt"), "old\n")
        self.assertIn("has no branch", result.message)

    def test_leftover_merged_branch_keeps_main(self) -> None:
        self.start_branch()
        self.commit("ammo.txt", "newer\n")
        checkout = self.clone()
        result = merge.use_branch(checkout, BRANCH)
        self.assertEqual(self.text(checkout, "ammo.txt"), "newer\n")
        self.assertIn("already in main", result.message)

    def test_branch_that_conflicts_with_main_is_read_as_it_is(self) -> None:
        self.start_branch()
        self.commit_to_branch("ammo.txt", "paired\n")
        self.commit("ammo.txt", "main's\n")
        checkout = self.clone()
        result = merge.use_branch(checkout, BRANCH)
        self.assertEqual(self.text(checkout, "ammo.txt"), "paired\n")
        self.assertEqual(result.level, "warning")

    def test_shallow_checkout_fails_instead_of_reading_main(self) -> None:
        self.start_branch()
        self.commit_to_branch("new.txt", "paired\n")
        self.commit("stock.txt", "x\n")
        checkout = self.clone("--depth", "1")
        with self.assertRaises(SystemExit):
            merge.use_branch(checkout, BRANCH)

    def test_pull_request_from_this_repo_is_paired(self) -> None:
        self.assertEqual(merge.paired_branch(SAME_REPO), BRANCH)

    def test_fork_and_push_read_main(self) -> None:
        self.assertIsNone(merge.paired_branch({**SAME_REPO, "HEAD_REPO": "someone/mod"}))
        self.assertIsNone(merge.paired_branch({**SAME_REPO, "HEAD_REF": "", "HEAD_REPO": ""}))


if __name__ == "__main__":
    unittest.main()
