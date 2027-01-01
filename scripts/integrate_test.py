"""Tests of integrate.sh and push.sh, on a local repo with a bare remote."""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
BASH = shutil.which("bash")  # On Windows, a bare "bash" may be another one.
BRANCH = "agent/spec-1"


class Repo(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.git("init", "--quiet", "--bare", "--initial-branch=main", "remote.git", cwd=self.root)
        self.remote = (self.root / "remote.git").as_posix()
        self.person = self.clone("person")
        self.commit(self.person, "main", "start.txt")
        self.runner = self.clone("runner")

    def git(self, *args, cwd):
        return subprocess.run(
            ["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()

    def clone(self, name):
        self.git("clone", "--quiet", self.remote, name, cwd=self.root)
        where = self.root / name
        for key, value in {"user.name": name, "user.email": f"{name}@example.com",
                           "core.autocrlf": "false"}.items():
            self.git("config", key, value, cwd=where)
        return where

    def commit(self, where, branch, file, text="text\n", start=None):
        """Commits a file on a branch, pushes it, and returns the commit."""
        if start:
            self.git("switch", "--quiet", "--create", branch, start, cwd=where)
        elif self.git("branch", "--show-current", cwd=where) != branch:
            self.git("switch", "--quiet", branch, cwd=where)
        (where / file).write_text(text, newline="\n")
        self.git("add", file, cwd=where)
        self.git("commit", "--quiet", "-m", f"Add {file}", cwd=where)
        self.git("push", "--quiet", "origin", branch, cwd=where)
        return self.git("rev-parse", "HEAD", cwd=where)

    def script(self, name, *args, stdin="", **env):
        # In bytes, because text gets CRLF on Windows.
        result = subprocess.run(
            [BASH, (SCRIPTS / name).as_posix(), *args], cwd=self.runner,
            input=stdin.encode(), capture_output=True, env={**os.environ, **env})
        result.output = (result.stdout + result.stderr).decode()
        return result

    def integrate(self, *tickets, check="true"):
        self.git("fetch", "--quiet", "origin", cwd=self.runner)
        lines = "".join(f"{number} {commit}\n" for number, commit in tickets)
        return self.script("integrate.sh", BRANCH, "main", stdin=lines, CHECK=check)

    def files(self, ref="HEAD", where=None):
        return set(self.git("ls-tree", "--name-only", ref, cwd=where or self.runner).split())

    def remote_tip(self, branch=BRANCH):
        return self.git("ls-remote", "origin", f"refs/heads/{branch}", cwd=self.runner)[:40]


class Integrate(Repo):
    def test_the_first_wave_starts_from_the_default_branch(self):
        one = self.commit(self.person, "one", "one.txt", start="main")
        two = self.commit(self.person, "two", "two.txt", start="main")
        result = self.integrate((2, one), (3, two))
        self.assertEqual(result.returncode, 0, result.output)
        self.assertEqual(self.files(), {"start.txt", "one.txt", "two.txt"})

    def test_the_next_wave_keeps_what_is_on_the_branch_and_brings_in_the_default_one(self):
        self.commit(self.person, BRANCH, "person.txt", start="main")
        one = self.commit(self.person, "one", "one.txt", start=BRANCH)
        self.commit(self.person, "main", "news.txt")
        result = self.integrate((2, one))
        self.assertEqual(result.returncode, 0, result.output)
        self.assertEqual(self.files(), {"start.txt", "person.txt", "one.txt", "news.txt"})
        self.git("merge-base", "--is-ancestor", f"origin/{BRANCH}", "HEAD", cwd=self.runner)

    def test_without_tickets_it_only_brings_in_the_default_branch(self):
        tip = self.commit(self.person, BRANCH, "one.txt", start="main")
        self.assertEqual(self.integrate().returncode, 0)
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=self.runner), tip)
        self.commit(self.person, "main", "news.txt")
        self.assertEqual(self.integrate().returncode, 0)
        self.assertEqual(self.files(), {"start.txt", "one.txt", "news.txt"})

    def test_a_conflict_fails_and_names_the_ticket(self):
        one = self.commit(self.person, "one", "same.txt", "one\n", start="main")
        two = self.commit(self.person, "two", "same.txt", "two\n", start="main")
        result = self.integrate((2, one), (3, two))
        self.assertEqual(result.returncode, 1)
        self.assertIn("::error::ticket #3 cannot be merged", result.output)

    def test_the_check_runs_after_each_merge(self):
        one = self.commit(self.person, "one", "one.txt", start="main")
        two = self.commit(self.person, "two", "two.txt", start="main")
        three = self.commit(self.person, "three", "three.txt", start="main")
        result = self.integrate((2, one), (3, two), (4, three), check="! [ -e two.txt ]")
        self.assertEqual(result.returncode, 1)
        self.assertIn("::error::The repo's check fails with ticket #3", result.output)
        self.assertNotIn("three.txt", self.files())

    def test_a_check_that_fails_without_any_ticket_blames_the_default_branch(self):
        result = self.integrate(check="false")
        self.assertEqual(result.returncode, 1)
        self.assertIn("::error::The repo's check fails with main", result.output)

    def test_a_check_that_reads_its_input_skips_no_ticket(self):
        one = self.commit(self.person, "one", "one.txt", start="main")
        two = self.commit(self.person, "two", "two.txt", start="main")
        self.assertEqual(self.integrate((2, one), (3, two), check="cat").returncode, 0)
        self.assertIn("two.txt", self.files())


class Push(Repo):
    def setUp(self):
        super().setUp()
        self.git("switch", "--quiet", "--create", "work", cwd=self.runner)
        self.git("commit", "--quiet", "--allow-empty", "-m", "Work", cwd=self.runner)
        self.head = self.git("rev-parse", "HEAD", cwd=self.runner)
        self.start = self.git("rev-parse", "HEAD^", cwd=self.runner)

    def push(self, expected):
        return self.script("push.sh", self.remote, BRANCH, expected, GH_TOKEN="secret")

    def test_it_creates_a_branch_that_must_not_exist(self):
        self.assertEqual(self.push("").returncode, 0)
        self.assertEqual(self.remote_tip(), self.head)

    def test_it_moves_a_branch_that_is_where_it_was(self):
        self.git("push", "--quiet", "origin", f"{self.start}:refs/heads/{BRANCH}", cwd=self.person)
        self.assertEqual(self.push(self.start).returncode, 0)
        self.assertEqual(self.remote_tip(), self.head)

    def test_it_refuses_when_someone_pushed_meanwhile(self):
        theirs = self.commit(self.person, BRANCH, "theirs.txt", start="main")
        for expected in ("", self.start):
            self.assertNotEqual(self.push(expected).returncode, 0)
            self.assertEqual(self.remote_tip(), theirs)

    def test_it_refuses_to_drop_the_commits_that_it_expects(self):
        theirs = self.commit(self.person, BRANCH, "theirs.txt", start="main")
        self.git("fetch", "--quiet", "origin", cwd=self.runner)
        self.assertNotEqual(self.push(theirs).returncode, 0)
        self.assertEqual(self.remote_tip(), theirs)


if __name__ == "__main__":
    unittest.main()
