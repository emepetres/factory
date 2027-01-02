"""Tests of summary.py, close-tickets.sh, close-prototypes.sh and spec-pull-request.sh: what is
published on an integrated ticket, and how it reaches the pull request."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
BASH = shutil.which("bash")
MARK = "<!-- factory:summary -->"

# Answers from files as GitHub would, and writes down what it is asked to do. If there is a
# meanwhile.json, it takes the place of pulls.json when the comments of a ticket are read.
GH = r"""#!/usr/bin/env bash
here=$(dirname "$0")
echo "$*" >> "$here/calls"
answer() {
  filter=.
  while [ $# -gt 0 ]; do [ "$1" != --jq ] || filter=$2; shift; done
  jq -rc "$filter" "$here/$file.json" | tr -d '\r'
}
case "$*" in
  *comments*--jq*)
    file=comments answer "$@"
    [ ! -e "$here/meanwhile.json" ] || mv "$here/meanwhile.json" "$here/pulls.json" ;;
  *graphql*) file=spec answer "$@" ;;
  "pr list"*) file=pulls answer "$@" ;;
  *dependencies/blocked_by*) ;;
  *git/ref/heads/agent/t2*) file=tip answer "$@" ;;
  *body=@*)
    [ ! -e "$here/broken" ] || exit 1
    for arg; do case $arg in body=@*) cat "${arg#body=@}" > "$here/body" ;; esac; done ;;
esac
"""


def comment(text, branch="agent/spec-1"):
    result = subprocess.run(
        [sys.executable, "-B", SCRIPTS / "summary.py", branch, "abc123", "https://run"],
        input=text.encode(), capture_output=True, check=True)
    return result.stdout.decode()


class Summary(unittest.TestCase):
    def test_it_says_where_the_ticket_went_and_carries_the_summary_after_a_mark(self):
        self.assertEqual(
            comment("Built café.\n"),
            "Integrated into `agent/spec-1` as abc123, by [this run](https://run).\n\n"
            f"{MARK}\n\nBuilt café.\n")

    def test_it_says_so_if_the_agent_left_none(self):
        self.assertIn(f"{MARK}\n\nThe implementer left no summary.", comment(" \n"))

    def test_nothing_in_it_works_as_a_tag_a_mark_a_mention_or_a_closing_keyword(self):
        text = comment(
            "</details> <!-- factory:findings --> @someone `@org/team`\n"
            "Closes #7, fixes: o/r#8, **Resolved** [#9](x), FIX GH-3\n"
            "_closes_ https://github.com/o/r/issues/4, close\n#5")
        after = text.partition(MARK)[2]
        for bad in ("</", "<!", "@s", "@o", "closes", "fixes", "resolved", "fix ", "close\n"):
            self.assertNotIn(bad, after.lower())
        # It still reads the same.
        self.assertIn("Closes #7, fixes: o/r#8", after.replace("\u2060", ""))

    def test_it_leaves_alone_what_does_no_harm(self):
        for text in ("This fixes the total of #7.", "[how](docs/fix.md)", "a < b", "<https://x.y>",
                     "![after](https://github.com/user-attachments/assets/1)",
                     '<img width="10" src="https://x.y/1">', "me@ 3"):
            self.assertIn(f"\n{text}\n", comment(text))

    def test_a_summary_too_long_for_a_comment_is_cut_and_says_so(self):
        text = comment("😀" * 70_000)
        self.assertLess(len(text.encode("utf-16-le")) / 2, 65_536)
        self.assertIn("The rest did not fit", text)


class Published(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.write("gh", GH)
        self.write("sleep", "#!/usr/bin/env bash\n")
        # On Windows, python3 may be the store's.
        self.write("python3", f'#!/usr/bin/env bash\nexec "{Path(sys.executable).as_posix()}" -B "$@"\n')
        self.write("2/result.json", json.dumps({"ticket": 2, "branch": "agent/t2", "commit": "abc123"}))
        self.write("2/summary.md", "What I did.")
        self.write("tip.json", '{"object": {"sha": "abc123"}}')
        self.pulls()
        self.comments()

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        path.chmod(0o755)

    def comments(self, *bodies, login="carnero-factory[bot]"):
        self.write("comments.json", json.dumps([
            {"html_url": f"https://c/{n}", "body": body, "user": {"login": login}}
            for n, body in enumerate(bodies, 50)]))

    def pulls(self, *pulls, file="pulls"):
        self.write(f"{file}.json", json.dumps([{"isCrossRepository": False, **pull} for pull in pulls]))

    def run_script(self, name, *args, stdin=""):
        result = subprocess.run(
            [BASH, (SCRIPTS / name).as_posix(), *args], input=stdin.encode(), capture_output=True,
            env={**os.environ, "PATH": str(self.root) + os.pathsep + os.environ["PATH"],
                 "GH_REPO": "o/r", "RUN_URL": "https://run"})
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        self.output = (result.stdout + result.stderr).decode()
        return (self.root / "calls").read_text()


class CloseTickets(Published):
    def close(self):
        return self.run_script("close-tickets.sh", "agent/spec-1", self.root.as_posix(), stdin="2\n")

    def test_it_publishes_the_summary_closes_the_ticket_and_deletes_its_branch(self):
        calls = self.close()
        self.assertIn("api --silent repos/o/r/issues/2/comments -F body=@", calls)
        self.assertIn("What I did.", (self.root / "body").read_text())
        self.assertIn("issue close 2", calls)
        self.assertIn("-X DELETE repos/o/r/git/refs/heads/agent/t2", calls)

    def test_running_again_publishes_nothing_else(self):
        self.comments(comment("What I did, as a person corrected it."))
        calls = self.close()
        self.assertNotIn("body=@", calls)
        self.assertIn("issue close 2", calls)

    def test_a_ticket_built_again_gets_another_comment_and_the_old_one_stays(self):
        self.comments("Noise", comment("Old.").replace("abc123", "0ld"))
        calls = self.close()
        self.assertIn("api --silent repos/o/r/issues/2/comments -F body=@", calls)
        self.assertNotIn("PATCH", calls)

    def test_a_branch_that_someone_moved_is_kept(self):
        self.write("tip.json", '{"object": {"sha": "theirs"}}')
        calls = self.close()
        self.assertIn("issue close 2", calls)
        self.assertNotIn("DELETE", calls)
        self.assertIn("::warning::", self.output)

    def test_the_open_prototype_of_a_ticket_is_closed_with_it(self):
        ours = {"author": {"login": "app/carnero-factory"}}
        self.pulls({**ours, "number": 15, "state": "OPEN", "headRefName": "agent/prototype-2-9"},
                   {**ours, "number": 16, "state": "OPEN", "headRefName": "agent/prototype-3-9"})
        calls = self.close()
        self.assertIn("pr close 15", calls)
        self.assertNotIn("pr close 16", calls)

    def test_a_prototype_that_is_closed_is_left_alone(self):
        self.pulls({"author": {"login": "app/carnero-factory"}, "number": 15, "state": "CLOSED",
                    "headRefName": "agent/prototype-2-9"})
        self.assertNotIn("pr close", self.close())

    def test_a_comment_of_someone_else_is_not_a_summary(self):
        self.comments(comment("Fake."), login="someone")
        self.assertIn("issues/2/comments -F body=@", self.close())

    def test_a_ticket_is_closed_even_if_its_summary_cannot_be_published(self):
        self.write("broken", "")
        self.assertIn("issue close 2", self.close())
        self.assertIn("::warning::", self.output)


class SpecPullRequest(Published):
    def test_it_keeps_what_someone_writes_while_it_reads_the_tickets_and_takes_their_newest_summary(self):
        self.write("spec.json", json.dumps({"data": {"repository": {"issue": {
            "number": 1, "title": "Spec", "state": "OPEN", "subIssues": {"totalCount": 1, "nodes": [{
                "number": 2, "databaseId": 20, "title": "Two", "state": "CLOSED", "labels": {"nodes": []},
                "repository": {"nameWithOwner": "o/r"}, "blockedBy": {"totalCount": 0, "nodes": []}}]}}}}}))
        self.comments(comment("First build."), comment("Second build."))
        self.pulls({"number": 9, "body": "Before."})
        self.pulls({"number": 9, "body": "Edited meanwhile."}, file="meanwhile")
        calls = self.run_script("spec-pull-request.sh", "1", "agent/spec-1", "main", self.root.as_posix())
        self.assertIn("-X PATCH repos/o/r/pulls/9", calls)
        body = (self.root / "body").read_text(encoding="utf-8")
        self.assertIn("Edited meanwhile.", body)
        self.assertIn("> Second build.", body)
        self.assertNotIn("First build.", body)


if __name__ == "__main__":
    unittest.main()
