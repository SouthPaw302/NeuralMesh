"""Standard-library, server-side NeuralMesh project client."""
import json
import time
import uuid
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.parse import urlsplit, urlencode

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

class NeuralMeshClient:
    def __init__(self, project, token, endpoint="https://neuralmesh-ten.vercel.app/api/connect"):
        u = urlsplit(endpoint)
        if u.scheme != "https" or not u.hostname or u.username or u.password or u.query or u.fragment or not project or not token:
            raise ValueError("Invalid server client configuration")
        self.endpoint, self.project, self.token = endpoint, project, token

    def _request(self, query=None, body=None):
        url = self.endpoint + ("?" + urlencode(query) if query else "")
        request = Request(url, data=None if body is None else json.dumps(body).encode(),
                          headers={"Authorization": "Bearer " + self.token,
                                   "X-NeuralMesh-Project": self.project, "Content-Type": "application/json"})
        with build_opener(NoRedirect()).open(request, timeout=30) as response:
            data = json.loads(response.read(2_000_000))
        if data.get("version") != 1:
            raise ValueError("Unsupported response version")
        return data

    def health(self):
        return self._request({"version": 1, "health": 1})

    def submit(self, message, *, request_id=None, mode="auto", context="", history=None):
        return self._request(body={"version": 1, "id": request_id or str(uuid.uuid4()),
                                   "message": message, "mode": mode, "context": context, "history": history or []})

    def poll(self, request_id, *, run_id=None, activity=False):
        query = {"version": 1, "id": request_id}
        if run_id is not None:
            query["runId"] = run_id
        if activity:
            query["activity"] = 1
        return self._request(query)

    def wait(self, request_id, *, run_id=None, timeout=900, interval=15):
        until = time.monotonic() + timeout
        while time.monotonic() < until:
            result = self.poll(request_id, run_id=run_id)
            run_id = result.get("runId", run_id)
            if result.get("status") == "completed":
                if result.get("error") or "answer" not in result:
                    raise RuntimeError("NeuralMesh result rejected")
                return result
            time.sleep(max(5, interval))
        raise TimeoutError("Resume polling using the same request ID")
