"""Tests of come-back.sh: what it asks GitHub for when a run ends, and every night. When
explore comes back is decided in exploration.py, and tested there. A fake `gh` answers what
GitHub would, and writes down what is asked and with which token."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from exploration_test import added, at, explored, opened, ran

BASH = shutil.which("bash")  # On Windows, a bare "bash" may be another one.
GH = r"""#!/usr/bin/env bash
here=$(dirname "$0")
case "$1 $2" in "issue edit" | "issue comment") echo "$GH_TOKEN: $*" >> "$here/log" ;; esac
if [ "$1 $2" = "issue edit" ]; then
  jq --argjson number "$3" --arg asked " $*," 'walk(if type == "object" and .number == $number
    then .labels |= map(select(.name as $name | $asked | test("-label .*\\b\($name),") | not)) else . end)' \
    "$here/answers.json" > "$here/new.json" && mv "$here/new.json" "$here/answers.json"
fi
[ "$1" != issue ] || exit 0
for arg in "$@"; do case "$arg" in repos/*) path=$arg ;; esac; done
filter=.
while [ $# -gt 0 ]; do [ "$1" != --jq ] || filter=$2; shift; done
jq -e --arg path "$path" 'has($path)' "$here/answers.json" > /dev/null || { echo "404: $path" >&2; exit 1; }
jq --arg path "$path" '.[$path]' "$here/answers.json" | jq -r "$filter" | tr -d "\r"
"""
# The one of Windows ends its lines in another way.
JQ = f"""#!/usr/bin/env bash
'{Path(shutil.which("jq")).as_posix()}' "$@" | tr -d '\\r'
exit "${{PIPESTATUS[0]}}"
"""
ASKS = "app: issue edit 1 --add-label factory:explore"


class ComeBack(unittest.TestCase):
    def run_script(self, *args, tickets=(), status=0, others=(), **issue):
        """Issue 1 has these tickets."""
        answers = {
            "repos/o/r/issues?state=open": [
                {"number": 1, "issue_dependencies_summary": {"total_blocked_by": 1}},
                {"number": 2, "issue_dependencies_summary": {"total_blocked_by": 0}},
                {"number": 3, "pull_request": {}}, *others],
            "repos/o/r/issues/1": {"number": 1, "state": "open", "body": "", "user": {"login": "javi"},
                                   "labels": [{"name": "needs-grilling"}], **issue},
            "repos/o/r/issues/1/events": explored(0, 1),
            "repos/o/r/issues/1/dependencies/blocked_by": list(tickets)}
        for ticket in tickets:
            answers[f"repos/o/r/issues/{ticket['number']}"] = ticket
            answers[f"repos/o/r/issues/{ticket['number']}/events"] = ticket["events"]
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "answers.json").write_text(json.dumps(answers), newline="\n")
            for name, script in (("gh", GH), ("jq", JQ), ("date", f"#!/usr/bin/env bash\necho {at(60)}\n")):
                Path(directory, name).write_text(script, newline="\n")
                Path(directory, name).chmod(0o755)
            Path(directory, "log").touch()
            result = subprocess.run(
                [BASH, Path(__file__).resolve().with_name("come-back.sh").as_posix(), *args], capture_output=True,
                env={**os.environ, "PATH": directory + os.pathsep + os.environ["PATH"], "GH_REPO": "o/r",
                     "GH_TOKEN": "app", "LABELS_TOKEN": "workflow"})
            log = Path(directory, "log").read_text(encoding="utf-8").splitlines()
        self.assertEqual(result.returncode, status, result.stderr.decode())
        return log

    def test_the_end_of_the_last_ticket_brings_explore_back_with_the_token_of_the_app(self):
        both = opened(31, *ran(6, 7, 20)), opened(32, *ran(6, 7, 21))
        self.assertEqual(self.run_script("ended", "32", tickets=both), [ASKS])

    def test_one_that_is_not_the_last_does_not(self):
        both = opened(31, *ran(6, 7, 20)), opened(32, *ran(6, 7))
        self.assertEqual(self.run_script("ended", "31", tickets=both), [])

    def test_an_issue_that_explore_did_not_open_brings_nothing(self):
        self.assertEqual(self.run_script("ended", "1"), [])

    def test_a_run_that_died_without_marking_its_end_counts_as_failed(self):
        edit, comment, asks = self.run_script("ended", "31", tickets=[opened(31, *ran(6, 7))])
        self.assertIn("workflow: issue edit 31", edit)
        self.assertRegex(edit, "--remove-label [^ ]*factory:in-progress")
        self.assertIn("--add-label factory:blocked", edit)
        self.assertIn("app: issue comment 31", comment)
        self.assertIn("add `factory:research` again", comment)
        self.assertEqual(asks, ASKS)

    def test_explore_asks_when_it_was_the_last_to_end(self):
        self.assertEqual(self.run_script("explored", "[1]", tickets=[opened(31, *ran(6, 7, 20))]), [ASKS])
        self.assertEqual(self.run_script("explored", "[1]"), [])

    def test_every_night_it_looks_at_each_open_issue_that_others_block(self):
        self.assertEqual(self.run_script("all", tickets=[opened(31, *ran(6, 7, 20))]), [ASKS])

    def test_every_night_one_that_never_ran_counts_as_failed(self):
        never = opened(31, added(-400, "factory:research"))
        edit, comment, asks = self.run_script("all", tickets=[never])
        self.assertRegex(edit, "issue edit 31 .*factory:research")
        self.assertEqual(asks, ASKS)

    def test_an_issue_that_cannot_be_read_does_not_hold_the_others(self):
        broken = {"number": 9, "issue_dependencies_summary": {"total_blocked_by": 1}}
        self.assertEqual(self.run_script("all", tickets=[opened(31, *ran(6, 7, 20))], others=[broken], status=1), [ASKS])
        self.assertEqual(self.run_script("explored", "[9, 1]", tickets=[opened(31, *ran(6, 7, 20))], status=1), [ASKS])


if __name__ == "__main__":
    unittest.main()
