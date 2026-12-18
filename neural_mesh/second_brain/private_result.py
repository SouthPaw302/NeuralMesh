"""Return one bounded result to an owner-provisioned My Drive file."""
import hashlib
import json
import os
import re
import sys
import traceback

FILES = "https://www.googleapis.com/drive/v3/files"
UPLOAD = "https://www.googleapis.com/upload/drive/v3/files/"
FOLDER_HASH = "d700c9fb76313433a674c57c4d73a85a2ba7388514e7ce98cc188d526643fbb6"
OWNER_HASH = "60a1155cf7a3cc453dc79b88f9215eb7319d0aa2b1d4b21e2d2de8725d20a46c"
WRITER = "neuralmesh-brain@github-aceess-api.iam.gserviceaccount.com"
FIELDS = "id,name,parents,trashed,mimeType,permissions(type,role,emailAddress,deleted),capabilities(canEdit),sha256Checksum,version"
FOLDER = "application/vnd.google-apps.folder"


def require(condition):
    if not condition:
        raise ValueError("private result verification failed")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check_access(meta):
    grants = meta.get("permissions", [])
    require(len(grants) == 2 and not meta["trashed"])
    roles = {}
    for grant in grants:
        require(grant["type"] == "user" and not grant.get("deleted"))
        roles[grant["role"]] = grant["emailAddress"].lower()
    require(roles.get("writer") == WRITER and
            digest(roles.get("owner", "").encode()) == OWNER_HASH)


def find(session, query):
    res = session.get(FILES, params={"q": "trashed = false and " + query,
                      "fields": "nextPageToken,files(id)", "pageSize": 2}, timeout=30)
    res.raise_for_status()
    listing = res.json()
    require(not listing.get("nextPageToken") and len(listing["files"]) == 1)
    return listing["files"][0]["id"]


def metadata(session, fid):
    require(re.fullmatch(r"[A-Za-z0-9_-]+", fid))
    res = session.get(FILES + "/" + fid, params={"fields": FIELDS}, timeout=30)
    res.raise_for_status()
    meta = res.json()
    require(meta["id"] == fid)
    check_access(meta)
    return meta, res.headers.get("ETag")


def write_result(session, request, project, result, *, synthetic_fixture=False):
    require(re.fullmatch(r"[0-9a-f]{32}", request) and project == "NeuralMesh")
    pending = {"request_id": request, "state": "pending", "project": project}
    payload = json.dumps(dict(pending, state="complete", result=result),
                         allow_nan=False).encode()
    require(len(payload) <= 16384)
    folder = find(session, "name = 'NeuralMesh-Private-Results' and mimeType = '" + FOLDER + "'")
    require(digest(folder.encode()) == FOLDER_HASH)
    folder_meta, _ = metadata(session, folder)
    require(folder_meta["mimeType"] == FOLDER)
    name = request + ".json"
    fid = find(session, f"'{folder}' in parents and name = '{name}'")
    slot, tag = metadata(session, fid)
    require(slot["parents"] == [folder] and slot["name"] == name and
            slot["mimeType"] == "application/json" and slot["capabilities"]["canEdit"])
    if slot["sha256Checksum"] != digest(payload):
        require(slot["sha256Checksum"] == digest(json.dumps(pending).encode()))
        headers = {"Content-Type": "application/json"}
        if tag:
            headers["If-Match"] = tag
        else:
            # The fixture owns the pending slot until completion. Private results
            # still require a conditional update when another writer could edit it.
            require(synthetic_fixture and result.get("kind") == "synthetic" and result.get("answer") == 42)
            current, _ = metadata(session, fid)
            require(current == slot and bool(slot.get("version")))
        response = session.patch(UPLOAD + fid, params={"uploadType": "media"},
                                 headers=headers,
                                 data=payload, timeout=30)
        response.raise_for_status()
    final, _ = metadata(session, fid)
    require(final["parents"] == [folder] and final["sha256Checksum"] == digest(payload))


def main():
    from google.auth.transport.requests import AuthorizedSession
    from google.oauth2 import service_account

    info = json.loads(os.environ["NEURALMESH_DRIVE_SA_JSON"])
    require(info["client_email"] == WRITER)
    credentials = service_account.Credentials.from_service_account_info(
        info, scopes=["https://www.googleapis.com/auth/drive"])
    with AuthorizedSession(credentials) as session:
        write_result(session, os.environ["REQUEST_ID"], "NeuralMesh",
                     {"kind": "synthetic", "answer": 42, "run": os.environ["GITHUB_RUN_ID"],
                      "commit": os.environ["GITHUB_SHA"]}, synthetic_fixture=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        frames = traceback.extract_tb(exc.__traceback__)
        location = [frame.lineno for frame in frames if frame.filename == __file__ and frame.name != "require"]
        status = getattr(getattr(exc, "response", None), "status_code", None)
        print("Writer checkpoints:", location, "HTTP:", status if isinstance(status, int) else 0, file=sys.stderr)
        raise SystemExit("PRIVATE_RESULT_WRITE_FAILED") from None
    print("PRIVATE_RESULT_VERIFIED=true")
