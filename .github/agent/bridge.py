"""Only run this broker from the trusted default branch. No request code is loaded."""
import base64
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

LEDGER = "agent-receipts"
ID = r"[0-9a-f]{32}"
SHA = r"[0-9a-f]{40}"
SIGNAL = ".github/workflows/agent-signal.yml"


def routes(repo):
    table = {"check": ("agent-check.yml", {})}
    if repo == "SouthPaw302/GodRender":
        table["score-fixture"] = ("godrender-score-specialist.yml", {"fixture": True})
    if repo == "SouthPaw302/Libertas0":
        table["sync-soak"] = ("sync-soak-v3.yml", {})
        table["automix-test"] = ("automix-transition.yml", {})
    return table


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def unique(items):
    require(len(dict(items)) == len(items), "duplicate-key")
    return dict(items)


def validate(raw, key, sha, repo):
    require(len(raw) <= 1024, "oversized")
    data = json.loads(raw.decode("utf8"), object_pairs_hook=unique)
    require(type(data) is dict, "object-required")
    op = data.get("op")
    require(type(op) is str and op in {*routes(repo), "refresh", "cancel"}, "operation")
    fields = {"v", "id", "op", "base"}
    if op in ("refresh", "cancel"):
        fields.add("target")
        target = data.get("target")
        require(type(target) is str and re.fullmatch(ID, target) and target != key, "target")
    require(set(data) == fields, "unexpected-fields")
    require(type(data["v"]) is int and data["v"] == 1, "version")
    require(data["id"] == key and data["base"] == sha, "id-or-base")
    return data


class API:
    def __init__(self, repo):
        self.url = "https://api.github.com/repos/" + repo
        self.headers = {"Authorization": "Bearer " + os.environ["GH_TOKEN"],
                        "Accept": "application/vnd.github+json",
                        "Content-Type": "application/json",
                        "X-GitHub-Api-Version": "2026-03-10"}

    def __call__(self, path, payload=None, method=None):
        request = urllib.request.Request(self.url + path,
            None if payload is None else json.dumps(payload).encode(), self.headers, method=method)
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.loads(response.read() or b"{}")

    def optional(self, path):
        try:
            return self(path)
        except urllib.error.HTTPError as exc:
            if exc.code != 404:
                raise
            return None

    def init(self, base):
        if not self.optional("/git/ref/heads/" + LEDGER):
            try:
                self("/git/refs", {"ref": "refs/heads/" + LEDGER, "sha": base})
            except urllib.error.HTTPError as exc:
                if exc.code != 422 or not self.optional("/git/ref/heads/" + LEDGER):
                    raise

    def read(self, key):
        require(re.fullmatch(ID + r"|run-[0-9]+", key), "bad-key")
        obj = self.optional("/contents/jobs/receipts/" + key + ".json?ref=" + LEDGER)
        if not obj:
            return None, None
        require(obj["type"] == "file" and obj["size"] <= 8192, "invalid-receipt")
        return json.loads(base64.b64decode(obj["content"])), obj["sha"]

    def write(self, doc, previous=None):
        key = doc["id"]
        require(re.fullmatch(ID + r"|run-[0-9]+", key), "bad-key")
        payload = {"message": "Agent receipt " + key + " [skip ci] [skip vercel]",
                   "branch": LEDGER, "content": base64.b64encode(
                       (json.dumps(doc, sort_keys=True, indent=2) + "\n").encode()).decode()}
        if previous:
            payload["sha"] = previous
        for attempt in range(4):
            try:
                return self("/contents/jobs/receipts/" + key + ".json", payload, "PUT")["content"]["sha"]
            except urllib.error.HTTPError as exc:
                if exc.code not in (409, 422) or attempt == 3:
                    raise
                if self.read(key)[1] != previous:
                    return None
                time.sleep(1 + attempt)


def inspect_request(api, event, key, base, repo):
    head = event["head_sha"]
    require(re.fullmatch(SHA, head), "head")
    commit = api("/commits/" + head)
    require([p["sha"] for p in commit["parents"]] == [base], "stale-or-multiple-commits")
    files = commit["files"]
    path = "jobs/requests/" + key + ".json"
    require(len(files) == 1 and files[0]["filename"] == path and
            files[0]["status"] == "added", "one-new-request-only")
    obj = api("/git/blobs/" + files[0]["sha"])
    require(obj["size"] <= 1024 and obj["encoding"] == "base64", "blob")
    return validate(base64.b64decode(obj["content"]), key, base, repo)


def update(api, repo, key, cancel=False):
    doc, rev = api.read(key)
    require(doc and doc.get("id") == key and doc.get("op") in routes(repo), "unknown-job")
    number = doc.get("run")
    require(type(number) is int and number > 0, "no-confirmed-run")
    path = "/actions/runs/" + str(number)
    run = api(path)
    expected = ".github/workflows/" + routes(repo)[doc["op"]][0]
    require(run["path"] == expected and run["event"] == "workflow_dispatch" and
            run["actor"]["login"] == "github-actions[bot]" and run["id"] == number and
            run["head_sha"] == doc["base"], "run-mismatch")
    status = run["conclusion"] or run["status"]
    if cancel and not run["conclusion"]:
        api(path + "/cancel", {})
        status = "cancel-requested"
    doc.update(status=status, attempt=run["run_attempt"], updated=run["updated_at"])
    if run["conclusion"]:
        jobs = api(path + "/jobs?per_page=100")["jobs"]
        doc["failed_jobs"] = [j["id"] for j in jobs if j["conclusion"] in
                              ("failure", "timed_out", "cancelled")][:20]
        assets = api(path + "/artifacts?per_page=100")["artifacts"]
        doc["artifacts"] = [a["id"] for a in assets if not a["expired"]][:20]
    require(api.write(doc, rev), "receipt-conflict-refresh")
    return status


def issue_request(envelope, repo, base):
    """Only the personal repository owner may open a technical check."""
    issue = envelope["issue"]
    source = envelope["repository"]
    owner = source["owner"]
    require(source["full_name"] == repo and source["default_branch"] == "main" and
            owner["type"] == "User" and owner["id"] == envelope["sender"]["id"] ==
            issue["user"]["id"], "owner-required")
    require(envelope["action"] == "opened" and "pull_request" not in issue and
            issue["title"] == "[agent] check", "issue-type")
    body = issue["body"]
    require(type(body) is str and len(body) <= 1024, "size")
    raw = body.encode("utf8")
    data = json.loads(raw, object_pairs_hook=unique)
    require(type(data) is dict and type(data.get("id")) is str and
            re.fullmatch(ID, data["id"]) and data.get("op") == "check", "only-check")
    return validate(raw, data["id"], base, repo)


def issue_job(api, repo, base, envelope, wait=time.sleep):
    request = issue_request(envelope, repo, base)
    key = request["id"]
    source = {"v": 1, "id": key, "base": base, "issue": envelope["issue"]["number"],
              "broker": os.environ.get("GITHUB_RUN_ID"), "status": "reserved"}
    api.init(base)
    if api.read(key)[0] is not None:
        return
    execute(api, repo, "main", source, request)
    # A bot-dispatched job may not get a workflow_run follow-up.
    for _ in range(12):
        row, _ = api.read(key)
        if row.get("status") not in ("submitted", "queued", "in_progress", "requested",
                                    "pending", "waiting"):
            return
        wait(8)
        update(api, repo, key)


def handle(api, repo, base, default, event):
    require(default == "main" and re.fullmatch(SHA, base), "unsupported-default")
    require(event["head_repository"]["full_name"] == repo, "external-source")
    if event["event"] == "workflow_dispatch":
        if event["actor"]["login"] != "github-actions[bot]":
            return
        link, _ = api.read("run-" + str(event["id"]))
        if link:
            doc, _ = api.read(link["request"])
            require(doc and doc.get("run") == event["id"], "wrong-index")
            update(api, repo, link["request"])
        return
    require(event["event"] == "push" and event["path"] == SIGNAL and
            event["conclusion"] == "success", "bad-signal")
    match = re.fullmatch("agent-request/(" + ID + ")", event["head_branch"])
    require(match, "invalid-branch")
    key = match[1]
    api.init(base)
    if api.read(key)[0] is not None:
        return
    doc = {"v": 1, "id": key, "source": event["head_sha"], "base": base,
           "signal": event["id"], "broker": os.environ.get("GITHUB_RUN_ID"),
           "status": "reserved"}
    try:
        request = inspect_request(api, event, key, base, repo)
    except (ValueError, RecursionError):
        doc["status"] = "rejected"
        api.write(doc)
        print("Rejected request. Check schema, parent, branch and changed paths.")
        return
    execute(api, repo, default, doc, request)


def execute(api, repo, default, doc, request):
    key, base = doc["id"], doc["base"]
    op = doc["op"] = request["op"]
    revision = api.write(doc)
    if not revision:
        return
    dispatched = False
    try:
        if op in ("refresh", "cancel"):
            doc["target"] = request["target"]
            doc["target_status"] = update(api, repo, request["target"], op == "cancel")
            doc["status"] = "processed"
        else:
            workflow, inputs = routes(repo)[op]
            require(api("/git/ref/heads/main")["object"]["sha"] == base, "stale-main")
            dispatched = True
            result = api("/actions/workflows/" + workflow + "/dispatches",
                         {"ref": default, "inputs": inputs})
            number = result["workflow_run_id"]
            require(type(number) is int and number > 0, "missing-run-id")
            doc.update(run=number, status="submitted",
                       url=f"https://github.com/{repo}/actions/runs/{number}")
    except Exception:
        doc["status"] = "dispatch-unconfirmed" if dispatched else "error"
        api.write(doc, revision)
        raise
    require(api.write(doc, revision), "receipt-conflict")
    if dispatched:
        require(api.write({"id": "run-" + str(number), "request": key}), "index-conflict")
        # Close the race if the child finished before the index was saved.
        update(api, repo, key)


if __name__ == "__main__":
    envelope = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    repository = os.environ["GITHUB_REPOSITORY"]
    if os.environ["GITHUB_EVENT_NAME"] == "issues":
        issue_job(API(repository), repository, os.environ["GITHUB_SHA"], envelope)
    else:
        handle(API(repository), repository, os.environ["GITHUB_SHA"],
               envelope["repository"]["default_branch"], envelope["workflow_run"])
