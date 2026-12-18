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


def conditional_private_upload(session, fid, slot, pending, payload):
    # The v2 file representation includes an entity tag even when v3 omits it.
    response = session.get("https://www.googleapis.com/drive/v2/files/" + fid,
                           params={"fields": "id,etag,version,md5Checksum"}, timeout=30)
    response.raise_for_status()
    rev = response.json()
    require(rev["id"] == fid and str(rev["version"]) == str(slot["version"]))
    require(rev["md5Checksum"] == hashlib.md5(pending, usedforsecurity=False).hexdigest())
    tag = rev["etag"]
    require(isinstance(tag, str) and len(tag) > 2 and tag != "*")
    url = "https://www.googleapis.com/upload/drive/v2/files/" + fid
    def put(data, condition):
        return session.put(url, params={"uploadType": "media", "fields": "id"},
                           headers={"If-Match": condition, "Content-Type": "application/json"},
                           data=data, timeout=30)
    # Exercise the reject path with the original nonsecret pending content.
    require(put(pending, '"invalid-qualification-tag"').status_code == 412)
    put(payload, tag).raise_for_status()


def scoped_record():
    import tempfile
    from pathlib import Path
    from . import authorized_restore, connect
    from .maintenance import project

    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "snapshot.sqlite3"
        authorized_restore(path)
        with connect(path) as db:
            row = db.execute("""
                SELECT k.id, k.title, k.body, s.locator, s.revision
                FROM knowledge k JOIN sources s ON s.id=k.source_id AND s.project_id=k.project_id
                WHERE k.project_id=? AND length(k.body) BETWEEN 1 AND 2048
                  AND length(s.locator) BETWEEN 1 AND 512
                ORDER BY CASE WHEN k.title='Stage 23 restoration proof' THEN 0 ELSE 1 END, k.id
                LIMIT 1
            """, (project(db),)).fetchone()
            require(row is not None)
            return dict(row)


def write_result(session, request, project, result, *, synthetic_fixture=False):
    require(re.fullmatch(r"[0-9a-f]{32}", request) and project == "NeuralMesh")
    pending = {"request_id": request, "state": "pending", "project": project}
    if not synthetic_fixture:
        pending["operation"] = "brain-result-one"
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
        if not synthetic_fixture:
            conditional_private_upload(session, fid, slot, json.dumps(pending).encode(), payload)
        else:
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
        if os.environ.get("PRIVATE_RECORD") == "1":
            record = scoped_record()
            checksum = digest(json.dumps(record, sort_keys=True).encode())
            write_result(session, os.environ["REQUEST_ID"], "NeuralMesh",
                         {"kind": "stored-record", "record": record, "record_sha256": checksum,
                          "run": os.environ["GITHUB_RUN_ID"], "commit": os.environ["GITHUB_SHA"]})
            return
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
