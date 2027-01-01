"""Tests of spec.sh, with a fake `gh` that answers what GitHub would."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

BASH = shutil.which("bash")


def issue(number, *blockers, state="OPEN", labels=(), repo="o/r", hidden=0):
    return {
        "number": number, "databaseId": number * 10, "title": f"Ticket {number}", "state": state,
        "repository": {"nameWithOwner": repo}, "labels": {"nodes": [{"name": n} for n in labels]},
        "blockedBy": {"totalCount": len(blockers) + hidden, "nodes": [
            {"number": n, "state": s, "repository": {"nameWithOwner": r}} for n, s, r in blockers]},
    }


def spec(*tickets, total=None):
    """Runs spec.sh on a spec with these tickets."""
    answer = {"data": {"repository": {"issue": {
        "number": 1, "title": "The spec", "state": "OPEN", "subIssues": {
            "totalCount": len(tickets) if total is None else total, "nodes": list(tickets)}}}}}
    with tempfile.TemporaryDirectory() as directory:
        Path(directory, "answer.json").write_text(json.dumps(answer), newline="\n")
        Path(directory, "gh").write_text(
            '#!/usr/bin/env bash\ncat "$(dirname "$0")/answer.json"\n', newline="\n")
        Path(directory, "gh").chmod(0o755)
        script = Path(__file__).resolve().with_name("spec.sh").as_posix()
        return subprocess.run(
            [BASH, script, "o/r", "1"], capture_output=True, text=True,
            env={**os.environ, "PATH": directory + os.pathsep + os.environ["PATH"]})


class Spec(unittest.TestCase):
    def test_it_prints_the_spec_with_its_tickets_as_plan_reads_them(self):
        result = spec(issue(2, state="CLOSED", labels=["bug"]),
                      issue(3, (2, "CLOSED", "o/r"), (9, "OPEN", "other/repo")))
        self.assertEqual(json.loads(result.stdout), {
            "number": 1, "title": "The spec", "state": "OPEN", "tickets": [
                {"number": 2, "id": 20, "title": "Ticket 2", "state": "CLOSED", "labels": ["bug"],
                 "blockers": []},
                {"number": 3, "id": 30, "title": "Ticket 3", "state": "OPEN", "labels": [],
                 "blockers": [{"number": 2, "state": "CLOSED"},
                              {"number": "other/repo#9", "state": "OPEN"}]}]})

    def test_it_fails_rather_than_leave_anything_out(self):
        for result in (spec(issue(2), total=101), spec(issue(2, hidden=1)),
                       spec(issue(2, repo="other/repo"))):
            self.assertEqual(result.returncode, 1)
            self.assertIn("::error::", result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
