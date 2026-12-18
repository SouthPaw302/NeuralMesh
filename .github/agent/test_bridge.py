import base64
import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bridge as b

REPO = "SouthPaw302/GodRender"
BASE = "a" * 40
KEY = "b" * 32


class Fake:
    def __init__(self):
        self.files = {}
        self.commands = []
        self.success = False
        self.fail = False
        self.parent = BASE
        self.extra = False

    def init(self, base):
        pass

    def write(self, doc, previous=None):
        key = doc["id"]
        if self.read(key)[1] != previous:
            return None
        rev = str(int(previous or 0) + 1)
        self.files[key] = (copy.deepcopy(doc), rev)
        return rev

    def read(self, key):
        return copy.deepcopy(self.files.get(key, (None, None)))

    def __call__(self, path, payload=None):
        if path.startswith("/commits/"):
            files = [{"filename": "jobs/requests/" + self.key + ".json",
                      "status": "added", "sha": "d" * 40}]
            return {"parents": [{"sha": self.parent}], "files": files * (1 + self.extra)}
        if path.startswith("/git/blobs/"):
            return {"encoding": "base64", "size": len(self.raw),
                    "content": base64.b64encode(self.raw).decode()}
        if path == "/git/ref/heads/main":
            return {"object": {"sha": BASE}}
        if payload is not None:
            self.commands.append((path, payload))
            if self.fail:
                raise TimeoutError()
            return {"workflow_run_id": 72}
        if path == "/actions/runs/72":
            return {"id": 72, "path": ".github/workflows/godrender-score-specialist.yml",
                    "actor": {"login": "github-actions[bot]"}, "event": "workflow_dispatch",
                    "conclusion": "success" if self.success else None, "status": "queued",
                    "head_sha": BASE, "run_attempt": 1, "updated_at": "now"}
        if path.endswith("/jobs?per_page=100"):
            return {"jobs": []}
        if path.endswith("/artifacts?per_page=100"):
            return {"artifacts": [{"id": 17, "expired": False}]}
        raise AssertionError(path)

    def submit(self, key=KEY, op="score-fixture", **extra):
        self.key = key
        self.raw = json.dumps(dict(v=1, base=BASE, id=key, op=op, **extra)).encode()
        b.handle(self, REPO, BASE, "main",
                 dict(head_repository={"full_name": REPO}, event="push", path=b.SIGNAL,
                      head_branch="agent-request/" + key, head_sha="c" * 40,
                      conclusion="success", id=99))


class Contract(unittest.TestCase):
    def test_end_to_end(self):
        api = Fake()
        api.submit()
        api.submit()
        self.assertEqual(api.commands, [("/actions/workflows/godrender-score-specialist.yml/dispatches",
                                         {"ref": "main", "inputs": {"fixture": True}})])
        self.assertEqual(api.read(KEY)[0]["status"], "queued")
        api.success = True
        b.handle(api, REPO, BASE, "main", dict(event="workflow_dispatch", id=72,
            actor={"login": "github-actions[bot]"}, head_repository={"full_name": REPO}))
        self.assertEqual(api.read(KEY)[0]["artifacts"], [17])
        self.assertEqual(api.read(KEY)[0]["status"], "success")

    def test_reject(self):
        for bad in [dict(command="echo"), dict(op="render"), dict(ref="pr"), dict(op="sync-soak"),
                    dict(op="cancel", target="../x"), dict(op="cancel", target=KEY)]:
            api = Fake()
            api.submit(**bad)
            self.assertEqual(api.read(KEY)[0]["status"], "rejected")
            self.assertFalse(api.commands)

    def test_invalid_blob(self):
        for data in [b'{"id":"x","id":"y"}', b'[]', b' '*1025, b'\xff']:
            with self.assertRaises(ValueError):
                b.validate(data, KEY, BASE, REPO)

    def test_stale_or_extra(self):
        for field, value in [("extra", True), ("parent", "e"*40)]:
            api = Fake()
            setattr(api, field, value)
            api.submit()
            self.assertEqual(api.read(KEY)[0]["status"], "rejected")

    def test_ambiguous_dispatch(self):
        api = Fake()
        api.fail = True
        with self.assertRaises(TimeoutError):
            api.submit()
        api.submit()
        self.assertEqual(len(api.commands), 1)
        self.assertEqual(api.read(KEY)[0]["status"], "dispatch-unconfirmed")

    def test_cancel_and_refresh(self):
        api = Fake()
        api.submit()
        api.submit("e"*32, "refresh", target=KEY)
        api.submit("f"*32, "cancel", target=KEY)
        self.assertEqual(api.commands[-1], ("/actions/runs/72/cancel", {}))
        self.assertEqual(api.read(KEY)[0]["status"], "cancel-requested")

    def test_portability(self):
        self.assertEqual(set(b.routes("different/repo")), {"check"})
        self.assertEqual(set(b.routes("SouthPaw302/Libertas0")), {"check","sync-soak","automix-test"})

    def issue(self):
        return dict(action="opened", sender={"id": 12},
                    repository=dict(full_name=REPO, default_branch="main",
                                    owner=dict(type="User", id=12)),
                    issue=dict(title="[agent] check", number=32, user={"id": 12},
                               body=json.dumps(dict(id=KEY, v=1, op="check", base=BASE))))

    def test_owner_issue(self):
        class Check(Fake):
            def __call__(self, path, payload=None):
                result = super().__call__(path, payload)
                if "path" in result:
                    result["path"] = ".github/workflows/agent-check.yml"
                return result
        api = Check()
        def finish(delay):
            api.success = True
        for _ in range(2):
            b.issue_job(api, REPO, BASE, self.issue(), finish)
        self.assertEqual(api.commands, [("/actions/workflows/agent-check.yml/dispatches",
                                         {"ref": "main", "inputs": {}})])
        self.assertEqual(api.read(KEY)[0]["status"], "success")

    def test_issue_denies(self):
        for mutate in (lambda e: e["sender"].update(id=17),
                       lambda e: e["issue"]["user"].update(id=17),
                       lambda e: e.update(action="edited"),
                       lambda e: e["issue"].update(pull_request={}),
                       lambda e: e["issue"].update(body=e["issue"]["body"].replace("check", "score-fixture")),
                       lambda e: e["issue"].update(body=e["issue"]["body"].replace(BASE, "d"*40)),
                       lambda e: e["issue"].update(body="{}")):
            api, event = Fake(), self.issue()
            mutate(event)
            with self.assertRaises(ValueError):
                b.issue_job(api, REPO, BASE, event)
            self.assertFalse(api.commands)
            self.assertFalse(api.files)

    def test_fork(self):
        with self.assertRaises(ValueError):
            b.handle(Fake(), REPO, BASE, "main", {"head_repository": {"full_name": "fork/repo"}})


if __name__ == "__main__":
    unittest.main()
