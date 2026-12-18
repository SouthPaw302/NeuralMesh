"""Optional gh client. Agents with only file tools can use jobs/README.md instead."""
import argparse
import json
import re
import subprocess
import uuid
from pathlib import Path

FILES = (".github/agent/bridge.py", ".github/agent/test_bridge.py", ".github/agent/client.py",
         ".github/workflows/agent-bridge.yml", ".github/workflows/agent-check.yml",
         ".github/workflows/agent-signal.yml", "jobs/README.md")
ROOT = Path(__file__).resolve().parents[2]


def api(repo, endpoint, data=None):
    cmd = ["gh", "api", "repos/" + repo + ("/" + endpoint if endpoint else "")]
    if data is not None:
        cmd.extend(["--method", "POST", "--input", "-"])
    result = subprocess.run(cmd, input=json.dumps(data) if data is not None else None,
                            text=True, check=True, capture_output=True, timeout=60)
    return json.loads(result.stdout)


def package():
    return [{"path": p, "mode": "100644", "type": "blob",
             "content": (ROOT / p).read_text(encoding="utf8")} for p in FILES]


def publish(repo, base, tree, branch, entries, title):
    new_tree = api(repo, "git/trees", dict(base_tree=tree, tree=entries))["sha"]
    commit = api(repo, "git/commits", dict(message=title, parents=[base], tree=new_tree))["sha"]
    api(repo, "git/refs", dict(ref="refs/heads/" + branch, sha=commit))
    print(repo, branch, commit)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", help="owner/repo")
    parser.add_argument("operation", choices=["install-pr", "read", "check", "score-fixture",
                                              "sync-soak", "automix-test", "brain-result-fixture", "brain-result-one", "refresh", "cancel"])
    parser.add_argument("--target")
    parser.add_argument("--apply", action="store_true", help="actually create a branch or PR")
    args = parser.parse_args()
    repo, op = args.repo, args.operation
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo) or ".." in repo:
        parser.error("invalid repo")
    if op in ("read", "refresh", "cancel"):
        if not re.fullmatch("[0-9a-f]{32}", args.target or ""):
            parser.error("--target requires a request ID")
    elif args.target:
        parser.error("unexpected target")
    if op == "read":
        import base64
        row = api(repo, "contents/jobs/receipts/" + args.target + ".json?ref=agent-receipts")
        print(json.dumps(json.loads(base64.b64decode(row["content"])), indent=2))
        return
    meta = api(repo, "")
    if meta["archived"] or meta["default_branch"] != "main":
        parser.error("requires active repository with main as default")
    tip = api(repo, "git/ref/heads/main")["object"]["sha"]
    tree = api(repo, "git/commits/" + tip)["tree"]["sha"]
    if op == "install-pr":
        entries = package()
        snapshot = api(repo, "git/trees/" + tree + "?recursive=1")
        if snapshot["truncated"] or set(FILES).intersection(x["path"] for x in snapshot["tree"]):
            parser.error("tree truncated or existing bridge paths detected, review manually")
        branch = "integration/agent-job-bridge"
        print("Review target", repo, tip, FILES)
        if args.apply:
            title = "Review agent request broker and repository-specific checks"
            publish(repo, tip, tree, branch, entries, title + " [skip vercel]")
            pr = api(repo, "pulls", dict(head=branch, base="main", title=title, draft=True,
                body="Review jobs/README.md, branch protections, workflow triggers, permissions "
                     "and runner budgets. Test check and refresh before enabling other routes."))
            print(pr["html_url"])
        return
    import sys
    sys.path.insert(0, str(ROOT / ".github/agent"))
    from bridge import routes
    if op not in {*routes(repo), "refresh", "cancel"}:
        parser.error("operation is not available for this repository")
    api(repo, "contents/.github/workflows/agent-signal.yml?ref=" + tip)
    key = uuid.uuid4().hex
    doc = dict(v=1, id=key, op=op, base=tip)
    if args.target:
        doc["target"] = args.target
    entry = dict(path="jobs/requests/" + key + ".json", mode="100644", type="blob",
                 content=json.dumps(doc) + "\n")
    print(repo, entry)
    if args.apply:
        publish(repo, tip, tree, "agent-request/" + key, [entry], "Agent request " + key)


if __name__ == "__main__":
    main()
