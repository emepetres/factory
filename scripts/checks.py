"""Decides which checks of a spec's pull request failed because of the spec. checks.sh asks
GitHub and runs it.

Usage: python3 checks.py CALLER < answer.json
CALLER is GITHUB_WORKFLOW_REF, the workflow that called the factory: its own runs are
not the repo's CI. Prints nothing if nothing is known: there is no pull request, or its
last commit has no checks yet. Otherwise:
  {"commit": "<sha>", "running": ["ci / lint"],
   "failed": [{"name": "ci / e2e", "url": "https://...", "job": 12}]}
`job` is the one of GitHub Actions that has the log, and null if it is another service.
Checks that also fail on the default branch are left out.
"""

import json
import sys

FAILED = {"FAILURE", "ERROR", "TIMED_OUT", "STARTUP_FAILURE"}
PASSED = {"SUCCESS", "NEUTRAL"}


def read(check):
    """The same shape for both kinds of check. A `result` of None is still to come."""
    if "context" in check:
        pending = check["state"] in ("PENDING", "EXPECTED")
        return {"key": ("", check["context"]), "event": "", "id": 0, "name": check["context"],
                "result": None if pending else check["state"], "url": check["targetUrl"], "job": None}
    suite = check["checkSuite"]
    run = suite["workflowRun"]
    workflow = run["workflow"]["resourcePath"] if run else suite["app"]["slug"]
    return {
        "key": (workflow, check["name"]), "event": run["event"] if run else "", "id": check["databaseId"],
        "name": f"{run['workflow']['name']} / {check['name']}" if run else check["name"],
        "result": check["conclusion"] if check["status"] == "COMPLETED" else None,
        "url": check["detailsUrl"], "job": check["databaseId"] if run else None}


def checks(commit):
    """The last run of each check. One may run for a push and for the pull request too."""
    nodes = ((commit["statusCheckRollup"] or {}).get("contexts") or {}).get("nodes") or []
    found = sorted(map(read, nodes), key=lambda check: check["id"])
    return list({(check["key"], check["event"]): check for check in found}.values())


def fails_on(history, key):
    """Its newest commits may not have the check, or not have finished it."""
    for commit in history:
        results = {check["result"] for check in checks(commit) if check["key"] == key}
        if results & (FAILED | PASSED):
            return bool(results & FAILED)
    return False


def decide(repository, caller):
    heads = [pull["headRef"]["target"] for pull in repository["pullRequests"]["nodes"]
             if pull["headRef"] and not pull["isCrossRepository"]]
    if not heads:
        return None
    history = repository["ref"]["target"]["history"]["nodes"]
    own = f"/actions/workflows/{caller.partition('@')[0].rpartition('/')[2]}"
    head = [check for check in checks(heads[0]) if not check["key"][0].endswith(own)]
    if not head:
        return None
    failed = {check["key"]: check for check in head
              if check["result"] in FAILED and not fails_on(history, check["key"])}
    return {
        "commit": heads[0]["oid"],
        "running": list(dict.fromkeys(check["name"] for check in head if check["result"] is None)),
        "failed": [{field: check[field] for field in ("name", "url", "job")} for check in failed.values()]}


if __name__ == "__main__":
    found = decide(json.load(sys.stdin)["data"]["repository"], sys.argv[1])
    if found:
        print(json.dumps(found))
