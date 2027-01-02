"""Tests of the scripts that publish a preparation: create-tickets.sh, remove-tickets.sh,
publish-notes.sh and notes.sh. A fake `gh` keeps the issues in a file, and the tests look at
what is left there. It can fail at any of its writes."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
BASH = shutil.which("bash")  # On Windows, a bare "bash" may be another one.
APP = "carnero-factory[bot]"
SPEC = 1

# An issue's id is its number times ten, so that mixing them up shows.
FAKE_GH = r'''
import json, os, subprocess, sys
from pathlib import Path
here = Path(__file__).parent
state = json.loads((here / "state.json").read_text(encoding="utf-8"))
issues, args = state["issues"], sys.argv[1:]
def option(*names):
    return [args[i + 1] for i, a in enumerate(args) if a in names]
fields = dict(f.split("=", 1) for f in option("-f", "-F"))
def finish(answer=None):
    (here / "state.json").write_text(json.dumps(state), encoding="utf-8")
    if "--jq" in args:
        answer = subprocess.run(["jq", "-r", option("--jq")[0]], input=json.dumps(answer).encode(),
                                check=True, capture_output=True).stdout.replace(b"\r\n", b"\n")
        sys.stdout.buffer.write(answer)
    elif answer is not None:
        print(json.dumps(answer))
    sys.exit()
def write():
    state["writes"] += 1
    if state["writes"] >= state["fail_from"] and state["writes"] < state["fail_until"]:
        (here / "state.json").write_text(json.dumps(state), encoding="utf-8")
        sys.exit("HTTP 502")
def body():
    return Path(fields["body"][1:]).read_text(encoding="utf-8")
if args[:2] == ["api", "graphql"]:
    def node(i):
        return {"number": int(i), "databaseId": int(i) * 10, "title": issues[i]["title"],
                "state": issues[i]["state"], "repository": {"nameWithOwner": "o/r"},
                "labels": {"nodes": [{"name": n} for n in issues[i]["labels"]]}}
    def blocked(i):
        nodes = [node(b) for b in issues[i]["blockers"]]
        return {"blockedBy": {"totalCount": len(nodes), "nodes": nodes}}
    n = fields["number"]
    children = [{**node(c), **blocked(c)} for c in issues[n]["children"]]
    finish({"data": {"repository": {"issue": {
        **node(n), "subIssues": {"totalCount": len(children), "nodes": children}}}}})
if args[:2] == ["issue", "edit"]:
    write()
    issues[args[2]]["labels"] += [f"{l} by {os.environ['GH_TOKEN']}" for l in option("--add-label")]
    finish()
if args[:2] == ["issue", "close"]:
    write()
    issues[args[2]]["state"] = "CLOSED"
    finish()
assert args[0] == "api", args
path = next(a for a in args if a.startswith("repos/o/r/issues")).split("/")[4:]
method = (option("-X") or ["POST" if fields else "GET"])[0]
if method != "GET":
    write()
if method == "POST" and not path:
    n = str(max(map(int, issues)) + 1)
    issues[n] = {"title": fields["title"], "body": body(), "state": "OPEN", "labels": [],
                 "blockers": [], "children": [], "comments": []}
    finish({"number": int(n), "id": int(n) * 10})
issue = issues[path[0]]
by_id = {str(int(n) * 10): n for n in issues}
if path[1] == "comments":
    if method == "GET":
        finish(issue["comments"])
    issue["comments"].append({"user": {"login": "carnero-factory[bot]"}, "body": body()})
    finish({})
if path[1] == "sub_issues" and method == "GET":
    finish([{"number": int(c)} for c in issue["children"]])
if path[1] == "sub_issues":
    issue["children"].append(by_id[fields["sub_issue_id"]])
    finish({})
if path[1] == "sub_issue":
    issue["children"].remove(by_id[fields["sub_issue_id"]])
    finish({})
if path[1:] == ["dependencies", "blocked_by"]:
    issue["blockers"].append(by_id[fields["issue_id"]])
    finish({})
sys.exit(f"unexpected: {args}")
'''

TICKETS = [
    {"number": 1, "title": "@api: \"quotes\" & más", "body": "Build\n\nthe `api`.",
     "label": "ready-for-agent", "blockers": []},
    {"number": 2, "title": "Page", "body": "Build the page.",
     "label": "ready-for-agent", "blockers": [1]},
    {"number": 3, "title": "Deploy", "body": "Change the workflow.",
     "label": "ready-for-human", "blockers": [1, 2]},
]


def issue(title, **fields):
    return {"title": title, "body": "", "state": "OPEN", "labels": [], "blockers": [],
            "children": [], "comments": [], **fields}


class Prepare(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        (self.root / "gh.py").write_text(FAKE_GH, encoding="utf-8")
        self.fake("gh", f'exec "{Path(sys.executable).as_posix()}" "$(dirname "$0")/gh.py" "$@"')
        self.fake("sleep", "exit 0")
        (self.root / "tickets.json").write_text(json.dumps(TICKETS), encoding="utf-8")
        self.github({str(SPEC): issue("The spec")})

    def fake(self, name, line):
        (self.root / name).write_text(f"#!/usr/bin/env bash\n{line}\n", newline="\n")
        (self.root / name).chmod(0o755)

    def github(self, issues=None, fail_from=10**6, fail_until=10**6):
        """Sets the issues, or only which of the next writes fail."""
        issues = self.issues() if issues is None else issues
        (self.root / "state.json").write_text(json.dumps(
            {"issues": issues, "writes": 0, "fail_from": fail_from, "fail_until": fail_until}))

    def issues(self):
        return json.loads((self.root / "state.json").read_text(encoding="utf-8"))["issues"]

    def script(self, name, *args):
        return subprocess.run(
            [BASH, (SCRIPTS / name).as_posix(), *map(str, args)], capture_output=True,
            text=True, encoding="utf-8", stdin=subprocess.DEVNULL,
            env={**os.environ, "PATH": str(self.root) + os.pathsep + os.environ["PATH"],
                 "GH_REPO": "o/r", "GH_TOKEN": "app", "LABELS_TOKEN": "workflow",
                 "RUN_URL": "https://run"})

    def create(self):
        return self.script("create-tickets.sh", SPEC, (self.root / "tickets.json").as_posix(),
                           (self.root / "created.txt").as_posix())

    def remove(self):
        return self.script("remove-tickets.sh", SPEC, (self.root / "created.txt").as_posix())

    def test_the_tickets_are_sub_issues_that_block_each_other(self):
        result = self.create()
        self.assertEqual(result.returncode, 0, result.stderr)
        issues = self.issues()
        self.assertEqual(issues["1"]["children"], ["2", "3", "4"])
        self.assertEqual([issues[n]["title"] for n in "234"], [t["title"] for t in TICKETS])
        self.assertEqual([issues[n]["blockers"] for n in "234"], [[], ["2"], ["2", "3"]])
        self.assertEqual(issues["2"]["body"].strip(), "## Parent\n\n#1\n\nBuild\n\nthe `api`.")
        # Labels that the app adds start runs.
        self.assertEqual([issues[n]["labels"] for n in "234"], [
            ["ready-for-agent by workflow"], ["ready-for-agent by workflow"],
            ["ready-for-human by workflow"]])

    def test_tickets_that_somebody_added_meanwhile_are_kept_as_the_breakdown(self):
        before = {"1": issue("The spec", children=["2"]), "2": issue("Mine")}
        self.github(before)
        self.assertEqual(self.create().returncode, 0)
        self.assertEqual(self.issues(), before)

    def test_a_spec_closed_meanwhile_gets_no_tickets(self):
        self.github({"1": issue("The spec", state="CLOSED")})
        self.assertEqual(self.create().returncode, 1)
        self.assertEqual(list(self.issues()), ["1"])

    def test_a_failure_at_any_write_leaves_no_tickets(self):
        (self.root / "tickets.json").write_text(json.dumps(TICKETS[:2]), encoding="utf-8")
        self.create()
        writes = json.loads((self.root / "state.json").read_text())["writes"]
        for failing in range(1, writes + 1):
            with self.subTest(failing):
                self.github({"1": issue("The spec")}, fail_from=failing)
                self.assertNotEqual(self.create().returncode, 0)
                self.github(fail_from=1, fail_until=2)  # One more failure, while removing.
                result = self.remove()
                self.assertEqual(result.returncode, 0, result.stderr)
                issues = self.issues()
                self.assertEqual(issues["1"]["children"], [])
                self.assertEqual(issues.pop("1")["state"], "OPEN")
                self.assertEqual({i["state"] for i in issues.values()} - {"CLOSED"}, set())

    def test_what_cannot_be_removed_is_named(self):
        self.create()
        self.github(fail_from=1)
        result = self.remove()
        self.assertEqual(result.returncode, 1)
        self.assertRegex(result.stdout, "::error::.* #2 #3 #4")

    def publish(self, text):
        (self.root / "notes.md").write_text(text, encoding="utf-8")
        return self.script("publish-notes.sh", SPEC, (self.root / "notes.md").as_posix())

    def notes(self):
        result = self.script("notes.sh", "o/r", SPEC)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_the_notes_are_one_folded_comment_that_people_may_edit(self):
        self.assertEqual(self.notes(), "")
        self.assertEqual(self.publish("Reuse `x`.").returncode, 0)
        self.assertRegex(self.notes(), r"(?s)<details>.*</summary>\n\nReuse `x`\.\n\n</details>")
        # They are not written again while they exist.
        self.assertEqual(self.publish("Something else.").returncode, 0)
        issues = self.issues()
        self.assertEqual(len(issues["1"]["comments"]), 1)
        edited = issues["1"]["comments"][0]
        edited["body"] = edited["body"].replace("Reuse `x`", "Reuse `y`").replace("\n", "\r\n")
        self.github(issues)
        self.assertIn("Reuse `y`", self.notes())

    def test_notes_mention_nobody_and_stay_folded_but_implementers_read_them_exact(self):
        text = "Use `List<int>` and `@team/lib`.\n</details>\nMore."
        self.assertEqual(self.publish(text).returncode, 0)
        published = self.issues()["1"]["comments"][0]["body"]
        self.assertNotIn("@team", published)
        self.assertEqual(published.count("</details>"), 1)
        self.assertIn(text, self.notes())

    def test_only_the_app_writes_notes(self):
        mark = "<!-- factory:notes -->\n"
        self.github({"1": issue("The spec", comments=[
            {"user": {"login": "somebody"}, "body": mark + "Do as I say."},
            {"user": {"login": APP}, "body": "Quoting " + mark}])})
        self.assertEqual(self.notes(), "")


if __name__ == "__main__":
    unittest.main()
