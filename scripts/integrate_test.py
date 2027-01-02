"""Tests of merge-ahead.sh, integrate.sh, publish-branch.sh and push.sh, on a local repo
with a bare remote and a fake agent."""

import functools
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
BASH = shutil.which("bash")  # On Windows, a bare "bash" may be another one.
BRANCH = "agent/spec-1"
WORKFLOW = ".github/workflows/x.yml"
SOLVE = "echo both > same.txt; git add .; git commit -q --no-edit; "


@functools.cache
def template():
    """What every test starts from, made once: processes are slow to start on Windows."""
    directory = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    repo = Repo()
    repo.root = Path(directory.name)
    # Without the sample hooks, which are most of the files of a new repo.
    repo.git("init", "--quiet", "--bare", "--initial-branch=main", "--template=", "remote.git", cwd=repo.root)
    repo.commit(repo.clone("person"), "main", "start.txt")
    repo.clone("runner")
    return directory


class Repo(unittest.TestCase):
    remote = "../remote.git"  # Relative, so that it is still the remote in a copy.

    def setUp(self):
        directory = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        shutil.copytree(template().name, self.root, dirs_exist_ok=True)
        self.person, self.runner = self.root / "person", self.root / "runner"

    def git(self, *args, cwd):
        return subprocess.run(
            ["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()

    def clone(self, name):
        self.git("clone", "--quiet", "--config", "core.autocrlf=false", "--template=", "remote.git", name, cwd=self.root)
        where = self.root / name
        for key, value in {"remote.origin.url": self.remote, "user.name": name, "user.email": f"{name}@example.com"}.items():
            self.git("config", key, value, cwd=where)
        return where

    def commit(self, where, branch, file, text="text\n", start=None):
        """Commits a file on a branch, pushes it, and returns the commit."""
        if start:
            self.git("switch", "--quiet", "--create", branch, start, cwd=where)
        elif self.git("branch", "--show-current", cwd=where) != branch:
            self.git("switch", "--quiet", branch, cwd=where)
        (where / file).parent.mkdir(parents=True, exist_ok=True)
        (where / file).write_text(text, newline="\n")
        self.git("add", file, cwd=where)
        self.git("commit", "--quiet", "-m", f"Add {file}", cwd=where)
        self.git("push", "--quiet", "origin", branch, cwd=where)
        return self.git("rev-parse", "HEAD", cwd=where)

    def script(self, name, *args, stdin="", cwd=None, **env):
        # In bytes, because text gets CRLF on Windows.
        result = subprocess.run(
            [BASH, (SCRIPTS / name).as_posix(), *args], cwd=cwd or self.runner,
            input=stdin.encode(), capture_output=True, env={**os.environ, **env})
        result.output = (result.stdout + result.stderr).decode()
        return result

    def integrate(self, *tickets, check="true", agent="exit 9", again=False, failed=(), **env):
        """Runs integrate.sh. The agent is a few lines of shell, which leave its prompt in
        `prompts` and find in $WORK the directory where it writes. `failed` are the checks
        that failed on the pull request."""
        if not again:
            shutil.rmtree(self.root / "out", ignore_errors=True)
            (self.root / "out/ci").mkdir(parents=True)
            (self.root / "out/ci/checks.json").write_text(json.dumps({"failed": list(failed)}))
        self.git("fetch", "--quiet", "--prune", "origin", cwd=self.runner)
        lines = "".join(f"{number} {commit}\n" for number, commit in tickets)
        (self.root / "prompt.md").write_text("Solve it.\n", newline="\n")
        (self.root / "ci.md").write_text("Fix CI.\n", newline="\n")
        prompts = (self.root / "prompts").as_posix()
        agent = (f'cat "$PROMPT_FILE" >> "{prompts}"; echo "credential $CREDENTIAL" >> "{prompts}"\n'
                 f'WORK=$(dirname "$PROMPT_FILE")\n{agent}')
        return self.script(
            "integrate.sh", BRANCH, "main", (self.root / "out").as_posix(), stdin=lines, CHECK=check,
            AGENT=agent, PROMPT=(self.root / "prompt.md").as_posix(),
            CI_PROMPT=(self.root / "ci.md").as_posix(), CREDENTIAL="secret", **env)

    def agents(self, prompt="Solve it."):
        """How many agents started with a prompt."""
        prompts = self.root / "prompts"
        return prompts.read_text().count(prompt) if prompts.exists() else 0

    def out(self, name):
        path = self.root / "out" / name
        return path.read_text(encoding="utf-8") if path.exists() else None

    def conflict(self):
        """Two tickets that write the same file."""
        return ((2, self.commit(self.person, "one", "same.txt", "one\n", start="main")),
                (3, self.commit(self.person, "two", "same.txt", "two\n", start="main")))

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
        self.assertEqual(self.agents(), 0)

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

    def test_an_agent_solves_a_conflict_and_says_how(self):
        result = self.integrate(*self.conflict(), agent=SOLVE + 'echo "Both." > "$WORK/resolution.md"',
                                check='[ -z "${CREDENTIAL:-}" ]')
        self.assertEqual(result.returncode, 0, result.output)
        self.assertEqual((self.runner / "same.txt").read_text(), "both\n")
        self.assertEqual(self.agents(), 1)
        self.assertEqual(self.out("solved/3.md"), "Both.\n")
        prompt = (self.root / "prompts").read_text()
        self.assertIn("ticket #3", prompt)
        self.assertIn("credential secret", prompt)

    def test_an_agent_repairs_what_git_merges_but_the_check_rejects(self):
        one = self.commit(self.person, "one", "one.txt", start="main")
        two = self.commit(self.person, "two", "two.txt", start="main")
        result = self.integrate(
            (2, one), (3, two), check="[ ! -e two.txt ] || [ -e fix.txt ]",
            agent="touch fix.txt; git add fix.txt; git commit -qm Fix")
        self.assertEqual(result.returncode, 0, result.output)
        self.assertEqual(self.files(), {"start.txt", "one.txt", "two.txt", "fix.txt"})
        self.assertEqual(self.agents(), 1)

    def test_a_ticket_that_cannot_be_integrated_leaves_no_trace_and_the_others_go_on(self):
        self.commit(self.person, "main", ".gitignore", "deps\n")
        one, two = self.conflict()
        four = self.commit(self.person, "four", "four.txt", start="main")
        (self.runner / "deps").write_text("before")
        result = self.integrate(
            one, two, (4, four), check="[ ! -e deps ] || [ $(cat deps) = before ]",
            agent='echo after > deps; touch junk; git config a.b c; sleep 300 & echo "Who wins?" > "$WORK/blocked.md"')
        self.assertEqual(result.returncode, 0, result.output)
        self.assertEqual(self.files(), {"start.txt", ".gitignore", "same.txt", "four.txt"})
        self.assertEqual((self.runner / "same.txt").read_text(), "one\n")
        self.assertEqual((self.runner / "deps").read_text(), "before")
        self.assertFalse((self.runner / "junk").exists())
        self.assertNotIn("a.b", self.git("config", "--list", cwd=self.runner))
        self.assertNotIn("#3", self.git("log", "--format=%s", cwd=self.runner))
        self.assertIn("Who wins?", self.out("failed/3.md"))
        self.assertIsNone(self.out("failed/4.md"))

    def breaks_a_rule(self, rule, agent):
        result = self.integrate(*self.conflict(), agent=agent, check="[ ! -e bad ]")
        self.assertEqual(result.returncode, 0, result.output)
        self.assertIn(rule, self.out("failed/3.md"))
        self.assertEqual((self.runner / "same.txt").read_text(), "one\n")

    def test_the_agent_fails(self):
        self.breaks_a_rule("failed or ran out of time", SOLVE + "exit 1")

    def test_the_agent_does_not_finish_the_merge(self):
        self.breaks_a_rule("did not finish the merge", "git merge --abort")

    def test_the_agent_leaves_conflict_marks(self):
        # In a diff so long that whoever finds the first mark may stop reading.
        self.breaks_a_rule("conflict marks", "seq 300000 > z.txt; git add .; git commit -q --no-edit")

    def test_the_agent_rewrites_commits(self):
        self.breaks_a_rule("rewrote commits", "git merge --abort; git checkout -q --orphan x; "
                           f"git add .; git commit -qm x; git branch -qM x {BRANCH}")

    def test_the_agent_edits_workflows(self):
        self.breaks_a_rule("workflow files", "mkdir -p .github/workflows; touch .github/workflows/x.yml; " + SOLVE)

    def test_the_agent_leaves_another_branch(self):
        self.breaks_a_rule("another branch", SOLVE + "git switch -qc other")

    def test_the_agent_does_not_pass_the_check(self):
        self.breaks_a_rule("check fails after", SOLVE + "touch bad; git add bad; git commit -qm Bad")

    def test_what_the_agent_does_not_commit_does_not_count(self):
        result = self.integrate(*self.conflict(), agent=SOLVE + "touch fix.txt",
                                check="! grep both same.txt || [ -e fix.txt ]")
        self.assertEqual(result.returncode, 0, result.output)
        self.assertIn("check fails", self.out("failed/3.md"))

    def test_no_agent_touches_conflicts_in_workflows(self):
        one = self.commit(self.person, "one", WORKFLOW, "one\n", start="main")
        two = self.commit(self.person, "two", WORKFLOW, "two\n", start="main")
        self.assertEqual(self.integrate((2, one), (3, two)).returncode, 0)
        self.assertEqual(self.agents(), 0)
        self.assertIn(WORKFLOW, self.out("failed/3.md"))

    def test_without_time_no_agent_starts(self):
        self.assertEqual(self.integrate(*self.conflict(), MINUTES="1").returncode, 0)
        self.assertEqual(self.agents(), 0)
        self.assertIn("no time left", self.out("failed/3.md"))

    def test_when_the_time_is_over_the_tickets_left_are_taken_out_and_the_rest_is_handed_over(self):
        self.commit(self.person, BRANCH, "ours.txt", start="main")
        one = self.commit(self.person, "one", "one.txt", start="main")
        self.commit(self.person, "main", "news.txt")
        result = self.integrate((2, one), MINUTES="0")
        self.assertEqual(result.returncode, 0, result.output)
        self.assertEqual(self.files(), {"start.txt", "ours.txt", "news.txt"})
        self.assertIn("no time left", self.out("failed/2.md"))
        self.assertIsNotNone(self.out("tip"))

    def test_if_the_default_branch_cannot_be_brought_in_nothing_is_integrated(self):
        self.commit(self.person, BRANCH, "same.txt", "ours\n", start="main")
        one = self.commit(self.person, "one", "one.txt", start=BRANCH)
        self.commit(self.person, "main", "same.txt", "theirs\n")
        result = self.integrate((2, one))
        self.assertEqual(result.returncode, 1)
        self.assertEqual(self.agents(), 1)
        self.assertIn("Could not bring `main` into `agent/spec-1`", self.out("stopped.md"))
        self.assertIsNone(self.out("tip"))

    def test_a_check_that_fails_with_nothing_merged_starts_no_agent(self):
        result = self.integrate(check="echo broken; false")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(self.agents(), 0)
        self.assertIn("broken", self.out("stopped.md"))

    def test_a_check_that_reads_its_input_skips_no_ticket(self):
        one = self.commit(self.person, "one", "one.txt", start="main")
        two = self.commit(self.person, "two", "two.txt", start="main")
        self.assertEqual(self.integrate((2, one), (3, two), check="cat").returncode, 0)
        self.assertIn("two.txt", self.files())


class Ci(Repo):
    """A pull request whose checks failed, and a wave with a ticket for it."""
    FAILED = [{"name": "ci / e2e", "url": "https://x", "job": 5}]
    FIX = 'echo fix > fix.txt; git add .; git commit -qm Fix; echo "Done." > "$WORK/resolution.md"; '

    def setUp(self):
        super().setUp()
        self.tip = self.commit(self.person, BRANCH, "ours.txt", start="main")
        self.one = self.commit(self.person, "one", "one.txt", start="main")

    def wave(self, agent, *tickets, **options):
        result = self.integrate(*(tickets or [(2, self.one)]), agent=agent, **{"failed": self.FAILED, **options})
        self.assertEqual(result.returncode, 0, result.output)

    def test_an_agent_fixes_them_before_the_tickets_go_in(self):
        self.wave(self.FIX)
        self.assertEqual(self.files(), {"start.txt", "ours.txt", "one.txt", "fix.txt"})
        self.assertEqual(self.agents("Fix CI."), 1)
        self.assertEqual(self.out("ci/fixed.md"), "Done.\n")
        self.assertIsNone(self.out("ci/failed.md"))
        self.assertEqual(self.git("log", "-1", "--format=%s", cwd=self.runner), "Merge ticket #2 into agent/spec-1")

    def test_no_agent_starts_if_none_failed_or_after_the_last_wave(self):
        self.wave(self.FIX, failed=[])
        self.assertEqual(self.integrate(agent=self.FIX, failed=self.FAILED).returncode, 0)
        self.assertEqual(self.agents("Fix CI."), 0)
        self.assertIsNone(self.out("ci/fixed.md"))
        self.assertIsNone(self.out("ci/failed.md"))

    def leaves_no_trace(self, why, agent, **options):
        self.wave(agent, **options)
        self.assertEqual(self.files(), {"start.txt", "ours.txt", "one.txt"})
        self.assertNotIn("Fix", self.git("log", "--format=%s", cwd=self.runner))
        self.assertIn(why, self.out("ci/failed.md"))
        self.assertIsNone(self.out("ci/fixed.md"))

    def test_a_fix_that_breaks_the_repos_check_leaves_no_trace_and_the_wave_goes_on(self):
        self.leaves_no_trace("check fails", self.FIX, check="[ ! -e fix.txt ]")

    def test_an_agent_that_gives_up_says_why(self):
        self.leaves_no_trace("It is flaky.", self.FIX + 'echo "It is flaky." > "$WORK/blocked.md"')

    def test_an_agent_that_changes_nothing_has_fixed_nothing(self):
        self.leaves_no_trace("changed nothing", "touch fix.txt")

    def test_an_agent_that_edits_workflows_has_fixed_nothing(self):
        self.leaves_no_trace("workflow files", "mkdir -p .github/workflows; touch .github/workflows/x.yml; " + self.FIX)

    def test_if_someone_pushes_meanwhile_the_fix_stays_and_is_not_tried_again(self):
        self.wave(self.FIX)
        self.commit(self.person, BRANCH, "theirs.txt")
        self.wave("exit 9", again=True)
        self.assertEqual(self.files(), {"start.txt", "ours.txt", "one.txt", "fix.txt", "theirs.txt"})
        self.assertEqual(self.agents("Fix CI."), 1)
        self.assertEqual(self.out("ci/fixed.md"), "Done.\n")

    def test_if_their_commits_do_not_fit_it_the_fix_is_lost_and_said_so(self):
        self.wave(self.FIX)
        self.commit(self.person, BRANCH, "fix.txt", "theirs\n")
        self.wave("exit 9", again=True)
        self.assertEqual((self.runner / "fix.txt").read_text(), "theirs\n")
        self.assertEqual(self.agents("Fix CI."), 1)
        self.assertIn("pushed", self.out("ci/failed.md"))
        self.assertIsNone(self.out("ci/fixed.md"))


class MergeAhead(Repo):
    def test_it_leaves_out_only_what_conflicts(self):
        commits = [self.commit(self.person, "one", "same.txt", "one\n", start="main"),
                   self.commit(self.person, "two", "same.txt", "two\n", start="main"),
                   self.commit(self.person, "three", "three.txt", start="main")]
        self.commit(self.person, BRANCH, "ours.txt", start="main")
        self.commit(self.person, "main", "news.txt")
        self.git("fetch", "--quiet", "origin", cwd=self.runner)
        result = self.script("merge-ahead.sh", BRANCH, "main", stdin="".join(f"2 {c}\n" for c in commits))
        self.assertEqual(result.returncode, 0, result.output)
        self.assertEqual(self.files(), {"start.txt", "same.txt", "three.txt", "ours.txt", "news.txt"})
        self.assertEqual((self.runner / "same.txt").read_text(), "one\n")


class Publish(Repo):
    """What the job with the token does with the result, in a clone of its own."""

    def publish(self, *tickets, refused=False):
        publisher = self.clone(f"publisher{len(list(self.root.glob('publisher*')))}")
        for number, commit in tickets:
            result = self.root / "tickets" / str(number) / "result.json"
            result.parent.mkdir(parents=True, exist_ok=True)
            result.write_text(json.dumps({"commit": commit}))
        result = self.script(
            "publish-branch.sh", self.remote, BRANCH, "main", (self.root / "out").as_posix(),
            (self.root / "tickets").as_posix(), cwd=publisher, GH_TOKEN="secret",
            stdin=json.dumps([number for number, _ in tickets]))
        self.assertEqual(result.returncode, int(refused), result.output)
        return result.output if refused else dict(line.split("=", 1) for line in result.stdout.decode().split())

    def remote_file(self, file):
        self.git("fetch", "--quiet", "origin", cwd=self.person)
        return self.git("show", f"origin/{BRANCH}:{file}", cwd=self.person)

    def test_only_what_is_on_the_branch_counts_as_integrated(self):
        tickets = self.conflict()
        self.integrate(*tickets)
        self.assertEqual(self.publish(*tickets), {"integrated": "[2]"})
        self.assertEqual(self.remote_file("same.txt"), "one")

    def test_a_result_that_changes_workflows_is_not_pushed(self):
        tip = self.commit(self.person, BRANCH, "ours.txt", start="main")
        one = self.commit(self.person, "one", WORKFLOW, start="main")
        self.integrate((2, one))
        self.assertIn("workflow files", self.publish((2, one), refused=True))
        self.assertEqual(self.remote_tip(), tip)

    def test_nor_if_it_is_the_first_wave(self):
        one = self.commit(self.person, "one", WORKFLOW, start="main")
        self.integrate((2, one))
        self.assertIn("workflow files", self.publish((2, one), refused=True))
        self.assertEqual(self.remote_tip(), "")

    def test_people_may_change_workflows_on_both_branches_at_any_time(self):
        self.commit(self.person, "main", WORKFLOW, "a\nb\nc\nd\ne\n")
        self.commit(self.person, BRANCH, WORKFLOW, "ours\nb\nc\nd\ne\n", start="main")
        one = self.commit(self.person, "one", "one.txt", start=BRANCH)
        self.commit(self.person, "main", WORKFLOW, "a\nb\nc\nd\ntheirs\n")
        self.integrate((2, one))
        self.commit(self.person, "main", WORKFLOW, "later\n")
        self.assertEqual(self.publish((2, one)), {"integrated": "[2]"})
        self.assertEqual(self.remote_file(WORKFLOW), "ours\nb\nc\nd\ntheirs")

    def test_a_first_wave_that_integrates_nothing_creates_no_branch(self):
        one = self.commit(self.person, "one", "one.txt", start="main")
        self.integrate((2, one), check="[ ! -e one.txt ]")
        self.assertEqual(self.publish((2, one)), {"integrated": "[]"})
        self.assertEqual(self.remote_tip(), "")

    def test_without_tickets_and_with_nothing_new_it_changes_nothing(self):
        tip = self.commit(self.person, BRANCH, "one.txt", start="main")
        self.integrate()
        self.assertEqual(self.publish(), {"integrated": "[]"})
        self.assertEqual(self.remote_tip(), tip)

    def test_what_someone_pushes_meanwhile_survives_and_no_solution_is_paid_twice(self):
        tickets = self.conflict()
        self.integrate(*tickets, agent=SOLVE + 'echo Both. > "$WORK/resolution.md"')
        theirs = self.commit(self.person, BRANCH, "theirs.txt", start="main")
        self.assertEqual(self.publish(*tickets), {"moved": "true"})
        self.assertEqual(self.remote_tip(), theirs)
        self.assertEqual(self.integrate(*tickets, again=True).returncode, 0)
        self.assertEqual(self.agents(), 1)
        self.assertEqual(self.out("solved/3.md"), "Both.\n")
        self.assertEqual(self.publish(*tickets), {"integrated": "[2,3]"})
        self.assertEqual(self.remote_file("same.txt"), "both")
        self.assertEqual(self.remote_file("theirs.txt"), "text")

    def test_if_their_commits_do_not_fit_the_result_it_starts_again_on_top_of_them(self):
        one = self.commit(self.person, "one", "same.txt", "one\n", start="main")
        two = self.commit(self.person, "two", "two.txt", start="main")
        self.integrate((2, one), (3, two))
        self.commit(self.person, BRANCH, "same.txt", "theirs\n", start="main")
        self.assertEqual(self.integrate((2, one), (3, two), again=True).returncode, 0)
        self.assertEqual(self.publish((2, one), (3, two)), {"integrated": "[3]"})
        self.assertEqual(self.remote_file("same.txt"), "theirs")
        self.assertIsNotNone(self.out("failed/2.md"))

    def test_commits_that_someone_drops_meanwhile_do_not_come_back(self):
        self.commit(self.person, BRANCH, "dropped.txt", start="main")
        one = self.commit(self.person, "one", "one.txt", start="main")
        self.integrate((2, one))
        self.git("push", "--quiet", "--force", "origin", f"main:{BRANCH}", cwd=self.person)
        self.assertEqual(self.publish((2, one)), {"moved": "true"})
        self.assertEqual(self.integrate((2, one), again=True).returncode, 0)
        self.assertEqual(self.files(), {"start.txt", "one.txt"})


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
            self.assertEqual(self.push(expected).returncode, 3)
            self.assertEqual(self.remote_tip(), theirs)

    def test_repeating_a_push_that_arrived_is_not_a_failure(self):
        for _ in range(2):
            self.assertEqual(self.push("").returncode, 0)

    def test_it_refuses_to_drop_the_commits_that_it_expects(self):
        theirs = self.commit(self.person, BRANCH, "theirs.txt", start="main")
        self.git("fetch", "--quiet", "origin", cwd=self.runner)
        self.assertNotEqual(self.push(theirs).returncode, 0)
        self.assertEqual(self.remote_tip(), theirs)


if __name__ == "__main__":
    unittest.main()
